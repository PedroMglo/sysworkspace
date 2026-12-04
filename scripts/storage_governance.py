#!/usr/bin/env python3
"""Storage governance: bounded discovery, policy, lineage, build leases and guards."""
import argparse
import json
import os
from pathlib import Path
import resource
import sys
import time

# Resolve a global symlink to the versioned checkout, independent of cwd.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from storage_governance import build_inventory, builds, discovery, health, history, internalize, mounts, policy, producers, remediation, retention, runtime_trace, transactions, validation
from storage_governance.common import command, lock, plain_path, private_directory, write_json

CLI = Path(__file__).resolve()
STATE = Path.home() / '.local/state/storage-governance'


def external_config(state):
    path = Path(state) / 'external.json'
    return json.loads(path.read_text()) if path.is_file() else None


def local_time(epoch):
    return time.strftime('%Y-%m-%d %H:%M', time.localtime(epoch))


def show_rule(rule, state):
    previous = retention.last(rule, state)
    every = rule.get('every_seconds', 3600)
    limits = []
    if rule.get('max_age_seconds'):
        limits.append('idade > ' + retention.human_duration(rule['max_age_seconds']))
    if rule.get('max_bytes'):
        limits.append('tamanho > ' + retention.human_size(rule['max_bytes']))
    limits += [k for k in ('release_marker', 'verified_copy') if rule.get(k)]
    when = 'nunca executada'
    if previous:
        result = (f"erro: {previous['error']}" if 'error' in previous else
                  f"{len(previous['removed'])} removidos ({retention.human_size(previous['bytes_removed'])}), "
                  f"acima do limite {retention.human_size(previous['bytes_over_limit'])}")
        when = f"última {local_time(previous['epoch'])}: {result}; próxima ≥ {local_time(previous['epoch'] + every)}"
    state_text = 'ativa' if rule['enabled'] else 'pausada'
    print(f"{rule['id']:16} {state_text:8} {rule['path']}  [{', '.join(limits)}] a cada {retention.human_duration(every)}; {when}")


def retention_command(args, spec):
    data = retention.load()
    rules = {rule['id']: rule for rule in data['rules']}
    action = args.retention_action
    if action == 'list':
        if not rules:
            print('Sem regras. Criar: storage-governance retention add ID PATH --max-age 48h [--max-size 10G] --write')
        for rule in rules.values():
            show_rule(rule, args.state)
        return 0
    if action == 'run-due':
        now = time.time()
        results = [retention.run(rule, spec, args.state, external=external_config(args.state), now=now)
                   for rule in rules.values() if retention.due(rule, args.state, now)]
        print(json.dumps(results, indent=2) if args.json else f'{len(results)} regra(s) executada(s).')
        return 1 if any('error' in r for r in results) else 0
    if action in ('add', 'pause', 'resume', 'remove'):
        if action == 'add':
            path = str(Path(args.path).expanduser().absolute()).replace(str(Path.home()), '@HOME@', 1)
            rule = {'id': args.id, 'path': path, 'enabled': not args.paused,
                    'max_age_seconds': retention.duration(args.max_age) if args.max_age else None,
                    'max_bytes': retention.size(args.max_size) if args.max_size else None,
                    'every_seconds': retention.duration(args.every),
                    'release_marker': args.release_marker, 'verified_copy': args.verified_copy}
            rule = {k: v for k, v in rule.items() if v is not None}
            retention.validate_rule(rule)
            retention.evaluate(rule, spec, external=external_config(args.state))  # refuse unsafe roots now
            rules[args.id] = rule
        elif args.id not in rules:
            raise SystemExit(f'regra desconhecida: {args.id}')
        elif action == 'remove':
            rules.pop(args.id)
        else:
            rules[args.id]['enabled'] = action == 'resume'
        if not args.write:
            print(json.dumps(rules.get(args.id, {'removed': args.id}), indent=2, ensure_ascii=False))
            print('Pré-visualização; acrescentar --write. Ativar uma regra autoriza execuções automáticas com estas condições.')
            return 0
        data['rules'] = list(rules.values())
        retention.save(data)
        print(f'Regra {args.id}: {action} gravada em {retention.RULES}; rever git diff e commitar.')
        return 0
    if args.id not in rules:
        raise SystemExit(f'regra desconhecida: {args.id}')
    rule = rules[args.id]
    if action == 'history':
        log = Path(args.state) / 'retention' / rule['id'] / 'receipts.jsonl'
        rows = [json.loads(line) for line in log.read_text().splitlines()[-20:]] if log.exists() else []
        print(json.dumps(rows, indent=2, ensure_ascii=False) if args.json else
              '\n'.join(f"{r['time']} removidos={len(r['removed'])} " + (r.get('error') or f"{retention.human_size(r['bytes_removed'])} preservados={r['preserved']}") for r in rows) or 'Sem execuções.')
        return 0
    if action == 'preview':
        plan = retention.evaluate(rule, spec, external=external_config(args.state))
    else:
        plan = retention.run(rule, spec, args.state, external=external_config(args.state))
    if args.json:
        print(json.dumps(plan, indent=2, ensure_ascii=False))
    else:
        items = plan.get('remove', plan.get('removed', []))
        verb = 'Removeria' if action == 'preview' else 'Removidos'
        print(f"{verb} {len(items)} ficheiro(s), {retention.human_size(sum(r['bytes'] for r in items))}; preservados {plan.get('preserved', {})}; "
              f"acima do limite {retention.human_size(plan.get('bytes_over_limit', 0))}" + (f"; erro: {plan['error']}" if 'error' in plan else ''))
        for row in items[:20]:
            print(f"  {row['reason']:4} {row['path']}")
    return 1 if 'error' in plan else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--policy', type=Path, default=policy.DEFAULT)
    parser.add_argument('--state', type=Path, default=STATE)
    sub = parser.add_subparsers(dest='action', required=True)
    audit = sub.add_parser('audit', help='native metadata and short IO sample')
    audit.add_argument('--measure', action='store_true', help='bounded recursive du; referenced bytes only')
    audit.add_argument('--containers', action='store_true')
    audit.add_argument('--save', action='store_true', help='save private report and bounded SQLite history')
    audit.add_argument('--summary', action='store_true')
    audit.add_argument('--notify', action='store_true', help='deduplicated local desktop notification')
    audit.add_argument('--producers', action='store_true', help='selected read-only producer receipts and native backup status')
    sub.add_parser('report', help='read latest private report')
    sub.add_parser('plan', help='review resource actions; never deletes')
    configure = sub.add_parser('configure-external', help='record explicit private mount identity')
    configure.add_argument('--mountpoint', default='/mnt/sdisk-ssd-ext')
    configure.add_argument('--uuid', required=True)
    guard = sub.add_parser('external-run', help='fail closed and execute in a private mount namespace')
    guard.add_argument('command', nargs=argparse.REMAINDER)
    child = sub.add_parser('_external-child', help=argparse.SUPPRESS)
    child.add_argument('--mountpoint', required=True)
    child.add_argument('--uuid', required=True)
    child.add_argument('command', nargs=argparse.REMAINDER)
    build = sub.add_parser('build-run', help='project-owned Cargo reuse and exclusive lease')
    build.add_argument('--project', type=Path, required=True)
    build.add_argument('--sdk-id', required=True, help='reviewed identity of native SDK/linker/container inputs')
    build.add_argument('--isolation', default='shared')
    build.add_argument('--existing-target', type=Path, help='reuse in place; never adopt this target for deletion')
    build.add_argument('--compatibility-lock', type=Path, help='honor an existing project flock protocol')
    build.add_argument('command', nargs=argparse.REMAINDER)
    bp = sub.add_parser('build-plan', help='review completed managed build retention')
    bp.add_argument('--project', type=Path, required=True)
    bi = sub.add_parser('build-inventory', help='bounded topology of legacy .build trees')
    bi.add_argument('--project', type=Path, required=True)
    bi.add_argument('--recipe', type=Path)
    bi.add_argument('--measure', action='store_true')
    bi.add_argument('--save', action='store_true')
    profile = sub.add_parser('internalize-vscode', help='review/apply the specific reversible external profile migration')
    profile.add_argument('--apply', action='store_true')
    sub.add_parser('validate-offline', help='disposable offline checks with SSD present and namespace-hidden')
    vc = sub.add_parser('_validate-child', help=argparse.SUPPRESS)
    vc.add_argument('--work', type=Path, required=True)
    vc.add_argument('--output', type=Path, required=True)
    vc.add_argument('--absent', action='store_true')
    shader = sub.add_parser('shader-plan', help='review exact generated Mesa cache candidates in recorded Coucou QA profiles')
    shader.add_argument('--project', type=Path, required=True)
    prune = sub.add_parser('shader-prune', help='operator must have explicit user approval of this exact plan before invoking')
    prune.add_argument('--approved-plan-sha256', required=True)
    trace = sub.add_parser('trace', help='explicit, bounded eBPF open-for-write sample; native authentication required')
    trace.add_argument('--seconds', type=int, default=10)
    tx = sub.add_parser('transactions', help='read-only retention report of HOME/system transaction backups; never deletes')
    tx.add_argument('--json', action='store_true')
    ret = sub.add_parser('retention', help='user retention rules for chosen paths (age/size); receipts per run')
    rsub = ret.add_subparsers(dest='retention_action', required=True)
    rsub.add_parser('list', help='rules, state, next and last run')
    add = rsub.add_parser('add', help='create or replace a rule; preview unless --write')
    add.add_argument('id')
    add.add_argument('path')
    add.add_argument('--max-age', help='e.g. 48h, 7d (counted from last modification)')
    add.add_argument('--max-size', help='e.g. 10G; oldest eligible files go first')
    add.add_argument('--every', default='1h', help='automatic frequency, e.g. 30m, 1h, 1d')
    add.add_argument('--release-marker', help='only files below a directory holding this file are eligible')
    add.add_argument('--verified-copy', help='only files with identical size+SHA-256 at this path on the configured external mount')
    add.add_argument('--paused', action='store_true')
    add.add_argument('--write', action='store_true')
    for name, text in (('pause', 'stop automatic runs'), ('resume', 'allow automatic runs'), ('remove', 'delete the rule (not data)')):
        r = rsub.add_parser(name, help=text)
        r.add_argument('id')
        r.add_argument('--write', action='store_true')
    for name, text in (('preview', 'what would be removed now; deletes nothing'), ('run', 'apply one rule now'), ('history', 'recent receipts')):
        r = rsub.add_parser(name, help=text)
        r.add_argument('id')
        r.add_argument('--json', action='store_true')
    due = rsub.add_parser('run-due', help='timer entry point: run enabled rules whose interval elapsed')
    due.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    if args.action == '_external-child':
        mounts.effective_probe({'mountpoint': args.mountpoint, 'uuid': args.uuid, 'fstype': 'ext4'})
        cmd = args.command[1:] if args.command[:1] == ['--'] else args.command
        if not cmd:
            raise ValueError('external command is required')
        os.chdir(args.mountpoint)
        os.execvp(cmd[0], cmd)
    if args.action == 'build-run':
        cmd = args.command[1:] if args.command[:1] == ['--'] else args.command
        return builds.run(args.project, cmd, args.sdk_id, args.isolation,
                          args.existing_target, args.compatibility_lock)
    if args.action == 'build-plan':
        print(json.dumps(builds.plan(args.project), indent=2))
        return 0
    spec = policy.load(args.policy)
    if args.action == 'retention':
        return retention_command(args, spec)
    if args.action == 'transactions':
        result = transactions.report(spec)
        print(json.dumps(result, indent=2) if args.json else transactions.render(result))
        return 0
    if args.action == 'trace':
        private_directory(args.state)
        result = runtime_trace.sample(args.state, spec, args.seconds)
        print(json.dumps({key: value for key, value in result.items() if key not in ('events', 'io_activity', 'mount_namespaces')}, indent=2))
        print(f"Captured events: {len(result['events'])}")
        return 0 if result['native_probe']['ok'] else 1
    if args.action == 'shader-plan':
        private_directory(args.state)
        result = remediation.shader_plan(args.project, args.state, spec)
        print(json.dumps({key: value for key, value in result.items() if key not in ('paths', 'blocked')}, indent=2))
        print(f"Candidate paths: {len(result['paths'])}; blocked paths: {len(result['blocked'])}")
        return 0
    if args.action == 'shader-prune':
        print(json.dumps(remediation.shader_prune(args.state, args.approved_plan_sha256, spec), indent=2))
        return 0
    if args.action == 'build-inventory':
        result = build_inventory.inspect(args.project, spec, args.measure, args.recipe)
        if args.save:
            private_directory(args.state)
            write_json(args.state / 'build-inventory.json', result)
            summary = {key: value for key, value in result.items() if key not in ('nodes', 'references', 'build_scripts', 'top_level_allocation', 'errors')}
            summary['source_inspection_errors'] = len(result['errors'])
            summary['build_nodes'] = len(result['nodes'])
            print(json.dumps(summary, indent=2))
        else:
            print(json.dumps(result, indent=2))
        return 0
    if args.action == 'configure-external':
        config = {'mountpoint': args.mountpoint, 'uuid': args.uuid, 'fstype': 'ext4'}
        mounts.validate(config)
        private_directory(args.state)
        write_json(args.state / 'external.json', config)
        print('External identity validated and saved privately.')
        return 0
    external_path = plain_path(args.state / 'external.json')
    external = json.loads(external_path.read_text()) if external_path.is_file() else None
    if args.action == 'validate-offline':
        if not external:
            raise ValueError('configure-external before validating host')
        result = validation.run(args.state, CLI, external)
        print(json.dumps(result, indent=2))
        return 0 if result['ok'] else 1
    if args.action == '_validate-child':
        result = validation.child(args.work, CLI, external, args.absent)
        write_json(args.output, result)
        return 0 if result['ok'] else 1
    if args.action == 'internalize-vscode':
        if not external:
            raise ValueError('configure-external before profile migration')
        private_directory(args.state)
        print(json.dumps(internalize.vscode(Path.home(), external, args.state, args.apply), indent=2))
        return 0
    if args.action == 'external-run':
        if not external:
            raise ValueError('configure-external first; no assumed mount identity')
        cmd = args.command[1:] if args.command[:1] == ['--'] else args.command
        return mounts.external_run(external, cmd, CLI)
    if args.action in ('report', 'plan'):
        report = json.loads(plain_path(args.state / 'latest.json').read_text())
        measured = plain_path(args.state / 'latest-measurement.json')
        if measured.is_file():
            previous = json.loads(measured.read_text())
            report['last_measurement'] = {'timestamp': previous['timestamp'], 'resources': previous['resources'],
                                          'growth': previous.get('growth', [])}
        if args.action == 'plan':
            report = {'schema': 1, 'source_timestamp': report['timestamp'], 'actions': [
                {'component': r['id'], 'source': r['path'], 'destination': None,
                 'action': 'review-retention' if r['tier'] in ('T2', 'T4') else 'preserve-and-review',
                 'justification': r['retention'], 'dependencies': 'see lineage; source and rollback references must be checked',
                 'impact': 'no mutation in plan', 'risk': 'unknown until owner review',
                 'estimated_recoverable_bytes': None, 'accounted_bytes': r.get('accounted_bytes'),
                 'rollback': 'required before a specific mutation', 'destructive_approval_required': True,
                 'validation': 'recheck native references, active leases, filesystem identity and before/after physical usage'}
                for r in report['resources']]}
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    private_directory(args.state)
    with lock(args.state / 'audit.lock'):
        started = time.monotonic()
        report = discovery.audit(spec, args.measure, external)
        report['storage_health'] = health.collect(report['mounts'].get('mounts', []))
        if args.containers:
            report['containers'] = {engine: discovery.containers(engine) for engine in ('podman', 'docker')}
            report['lineage'] = discovery.lineage(report)
        if args.producers:
            report['producers'] = producers.collect()
        if args.measure:
            report['btrfs'] = command(['btrfs', 'filesystem', 'usage', '-b', str(Path.home())], timeout=20)
            report['btrfs_device_stats'] = command(['btrfs', 'device', 'stats', str(Path.home())], timeout=20)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        children = resource.getrusage(resource.RUSAGE_CHILDREN)
        report['overhead'] = {'self_cpu_seconds': usage.ru_utime + usage.ru_stime,
                              'children_cpu_seconds': children.ru_utime + children.ru_stime,
                              'self_peak_rss_kib': usage.ru_maxrss,
                              'children_peak_rss_kib': children.ru_maxrss}
        report['elapsed_seconds'] = time.monotonic() - started
        if args.save:
            history.save(args.state, report, spec)
        else:
            report['alerts'] = history.alerts(report, spec)
        if args.notify and report['alerts']:
            last_path = plain_path(args.state / 'last-notification.json')
            last = json.loads(last_path.read_text()) if last_path.is_file() else {}
            identifiers = sorted({row['id'] for row in report['alerts']})
            if identifiers != last.get('ids') or time.time() - last.get('timestamp', 0) > 21600:
                result = command(['notify-send', '--app-name=Storage governance', '--urgency=normal',
                                  'Revisão de armazenamento', f'{len(identifiers)} alertas locais. Consultar storage-governance report.'], timeout=5)
                if result['ok']:
                    write_json(last_path, {'timestamp': time.time(), 'ids': identifiers})
    if args.summary:
        print(json.dumps({'timestamp': report['timestamp'], 'elapsed_seconds': report['elapsed_seconds'],
                          'internal': report['internal'], 'external_identity': report['external_identity'],
                          'projects': len(report['projects']['projects']), 'processes': len(report['runtime']['processes']),
                          'lineage_edges': len(report['lineage']), 'alerts': report['alerts']}, indent=2))
    else:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except BlockingIOError:
        print('storage-governance: an audit already holds the lease', file=sys.stderr)
        raise SystemExit(75)
    except (ValueError, OSError, json.JSONDecodeError) as error:
        print(f'storage-governance: {error}', file=sys.stderr)
        raise SystemExit(1)
