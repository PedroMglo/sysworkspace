"""Read-only composition of existing pre-update observations, not an update engine."""
import datetime as dt
from pathlib import Path
import platform
import subprocess

from . import boot_policy, package_review, queries, recovery_readiness, service_health


def collect(adapter, status, home, profile):
    checks = []

    def record(name, state, detail):
        checks.append(dict(check=name, state=state, detail=detail))

    unavailable = [key for key in ('packages', 'home', 'system', 'flatpak') if not status[key]['available']]
    known_differences = {'missing', 'changed', 'CREATE', 'UPDATE', 'MODE', 'SYMLINK'}
    known_states = known_differences | {'ok', 'OK', 'external'}
    file_states = [row['status'] for key in ('home', 'system') for row in status[key]['data'] or []]
    unknown = sum(state not in known_states for state in file_states)
    changed = (len(status['packages']['missing'] or []) + len(status['packages']['version_changed'] or []) +
               len(status['flatpak']['missing'] or []) + sum(state in known_differences for state in file_states))
    record('declared-state', 'attention' if changed else 'unknown' if unavailable or unknown else 'observed-ok',
           dict(differences=changed, unknown_file_comparisons=unknown, unavailable=unavailable))
    try:
        data = queries.doctor_report(adapter)
        state = ('attention' if data['recovery_required'] or data['runtime_review_required'] else
                 'observed-ok' if data['recovery_status_complete'] else 'unknown')
        record('transaction-recovery', state, dict(system=data['transaction_status'],
              recovery_required=data['recovery_required'], runtime_review_required=data['runtime_review_required'],
              complete=data['recovery_status_complete']))
    except (OSError, ValueError, KeyError, TypeError):
        record('transaction-recovery', 'unknown', 'Existing journal/catalogue observation unavailable')
    pending = package_review.offline_state()
    record('dnf-offline', 'unknown' if pending['status'] in ('unavailable', 'unknown') else
           'attention' if pending['pending'] else 'observed-ok', pending)
    try:
        data = recovery_readiness.collect(adapter.ROOT, home, profile)
        state = {'published': 'observed-ok', 'at-risk': 'attention', 'incomplete': 'unknown'}[data['summary']['verdict']]
        record('published-configuration', state, dict(risks=len(data['summary']['risks']),
               complete=data['summary']['complete'], evidence=data['publication_evidence']))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        record('published-configuration', 'unknown', 'Cached remote configuration comparison unavailable')
    try:
        supported = platform.freedesktop_os_release().get('ID') == 'fedora' and platform.machine() == 'x86_64'
    except OSError:
        supported = False
    if supported:
        data = boot_policy.collect_recovery(Path('/boot'), Path('/boot/efi'))
        state = {'files-present': 'observed-ok', 'attention': 'attention', 'incomplete': 'unknown'}[data['verdict']]
        record('boot-files', state, dict(boot=data['boot']['state'], esp=data['esp']['state'],
               distinct_complete_kernels=data['boot']['distinct_complete_kernels'], bootability='not-assessed',
               complete=data['complete_in_supported_scope']))
    else:
        record('boot-files', 'unknown', 'Only Fedora x86_64 Type 1 BLS/ESP is supported')
    for scope in ('user', 'system'):
        services = service_health.collect(scope)
        rows = [r for r in services['services'] or [] if r['reasons']]
        host_or_unknown = [r for r in rows if r.get('ownership') != 'project-name-hint']
        record('units-' + scope, 'attention' if host_or_unknown else 'observed-ok' if services['available'] else 'unknown',
               dict(host_or_unknown_findings=len(host_or_unknown), project_hints=len(rows)-len(host_or_unknown),
                    application_health='not-assessed'))
    states = {c['state'] for c in checks}
    verdict = 'attention' if 'attention' in states else 'incomplete' if 'unknown' in states else 'no-current-findings'
    return dict(schema=1, captured_at=dt.datetime.now(dt.timezone.utc).isoformat(),
                classification='OBSERVED', preflight=verdict, checks=checks,
                candidate_qualification='not-assessed', independent_backup_restore='not-assessed',
                execute=False, update_authorized=False,
                limitations=['Snapshot of selected observations, not a DNF transaction plan or approval.',
                             'Check correct boot mounts, independent backups and restore evidence before changes.',
                             'No install, refresh, capture, reboot, new daemon or automatic recovery.'])


def render(report):
    print('Maintenance preflight:', report['preflight'])
    for row in report['checks']:
        detail = row['detail']
        print(f"  {row['state']:12} {row['check']}: {detail}")
    print('Candidate qualification:', report['candidate_qualification'])
    print('Independent backup/restore:', report['independent_backup_restore'])
    for line in report['limitations']:
        print('  -', line)


def exit_code(report):
    return {'attention': 1, 'incomplete': 2, 'no-current-findings': 0}[report['preflight']]
