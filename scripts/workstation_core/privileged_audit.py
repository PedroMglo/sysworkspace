"""Fixed privileged diagnostics. No prompt, mutation, unit content or credentials."""
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess

from . import audit_extra

READ_COMMANDS = (
    ('/usr/sbin/nft', '-j', 'list', 'tables'),
    ('/usr/sbin/sshd', '-T'),
    ('/usr/bin/find', '/etc/polkit-1/rules.d', '-maxdepth', '1', '-type', 'f', '-printf', '%f\n'),
    ('/usr/sbin/visudo', '-c'),
    ('/usr/sbin/semodule', '-lfull'),
)
SEAHORSE_ASKPASS = Path('/usr/libexec/seahorse/ssh-askpass')


def authenticated_command():
    # One authentication also works when sudo credentials are not cached.
    # Root imports only isolated stdlib, never repository/user modules. No input
    # or caller-supplied commands are accepted by this fixed diagnostic batch.
    script = '''import json, subprocess
commands = COMMANDS
rows = []
for argv in commands:
    try:
        p = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=12)
        rows.append(dict(argv=argv, available=p.returncode == 0, output=p.stdout if p.returncode == 0 else None))
    except (OSError, subprocess.TimeoutExpired):
        rows.append(dict(argv=argv, available=False, output=None))
print(json.dumps(rows))
'''.replace('COMMANDS', repr(READ_COMMANDS))
    environment = dict(os.environ, LC_ALL='C', LANG='C')
    # This optional native frontend affects only the explicit diagnostic child,
    # never global sudo policy/session, SSH signing or noninteractive inventory.
    if 'SUDO_ASKPASS' not in environment and SEAHORSE_ASKPASS.is_file():
        environment['SUDO_ASKPASS'] = str(SEAHORSE_ASKPASS)
    try:
        result = subprocess.run(['sudo', '-A', '--', '/usr/bin/python3', '-I', '-c', script],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=180,
            env=environment)
        if result.returncode:
            raise ValueError('Local authentication or diagnostic batch unavailable')
        values = {tuple(r['argv']): r for r in json.loads(result.stdout)}
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError) as error:
        raise ValueError('Local authentication or diagnostic batch unavailable') from error

    def command(argv):
        if argv[:3] != ['sudo', '-n', '--'] or tuple(argv[3:]) not in READ_COMMANDS:
            raise ValueError('Diagnostic outside fixed allowlist')
        value = values.get(tuple(argv[3:]))
        if not value or not value['available']:
            raise ValueError('Privileged diagnostic unavailable')
        return value['output']
    return command


def probes(command):
    def run(argv):
        return command(['sudo', '-n', '--', *argv])

    def tables():
        data = json.loads(run(['/usr/sbin/nft', '-j', 'list', 'tables']))
        return [{key: entry['table'][key] for key in ('family', 'name')}
                for entry in data['nftables'] if 'table' in entry]

    def ssh(argv):
        if argv != ['sshd', '-T']:
            raise ValueError('Unsupported SSH diagnostic')
        return run(['/usr/sbin/sshd', '-T'])

    def polkit():
        names = run(['/usr/bin/find', '/etc/polkit-1/rules.d', '-maxdepth', '1', '-type', 'f', '-printf', '%f\n'])
        return dict(entries=sorted(names.splitlines()))

    def sudo_policy():
        run(['/usr/sbin/visudo', '-c'])
        return dict(syntax_valid=True, note='Syntax only; does not prove login or every sudo authorization')

    def modules():
        rows = []
        for line in run(['/usr/sbin/semodule', '-lfull']).splitlines():
            fields = line.split()
            if len(fields) < 3 or not fields[0].isdigit() or not re.fullmatch(r'[A-Za-z0-9_.-]+', fields[1]):
                raise ValueError('Unrecognized SELinux module metadata')
            rows.append(dict(priority=int(fields[0]), name=fields[1], format=fields[2], disabled='disabled' in fields[3:]))
        return rows

    return {'nft_tables': ('DYNAMIC', tables), 'ssh_policy': ('SENSITIVE', lambda: audit_extra.ssh_policy(ssh)),
        'polkit_files': ('OBSERVED', polkit), 'sudo_policy_validation': ('SENSITIVE', sudo_policy),
        'selinux_modules': ('OBSERVED', modules)}


def collect(command=None, authenticate=False):
    if authenticate:
        command = authenticated_command()
    if command is None:
        from .audit import command
    sections = {}
    for name, (classification, probe) in probes(command).items():
        try:
            result = dict(available=True, data=probe())
        except (OSError, ValueError, KeyError, TypeError):
            result = dict(available=False, data=None, error='Privileged diagnostic unavailable')
        sections[name] = dict(classification=classification, **result)
    return dict(schema=1, captured_at=dt.datetime.now(dt.timezone.utc).isoformat(), sections=sections,
        limitations=['Fixed read-only diagnostics; authentication only with explicit --authenticate; no policy changes.',
            'Unavailable is not absent or invalid. No raw command errors, rule contents or credentials exported.',
            'Table/module names and syntax checks do not prove effective firewall or authorization behavior.'])


def publishable(report):
    """Publish reviewed fields, summarizing distribution SELinux modules."""
    expected = {'nft_tables', 'ssh_policy', 'polkit_files', 'sudo_policy_validation', 'selinux_modules'}
    if set(report['sections']) != expected or not all(s['available'] for s in report['sections'].values()):
        raise ValueError('Incomplete privileged audit; published baseline preserved')
    sections = json.loads(json.dumps(report['sections']))
    modules = sections['selinux_modules']['data']
    sections['selinux_modules']['data'] = dict(count=len(modules),
        priority_400_or_higher=[m for m in modules if m['priority'] >= 400])
    return dict(schema=1, captured_at=report['captured_at'], sections=sections,
        note='Sanitized dated observation only; not desired policy, authorization proof or complete rule contents.')
