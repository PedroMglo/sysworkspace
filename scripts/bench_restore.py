#!/usr/bin/env python3
"""Offline restore/diff performance budgets; never touches the real HOME or services."""
import argparse
import contextlib
import importlib
import io
import json
import math
from pathlib import Path
import platform
import re
import resource
import statistics
import subprocess
import sys
import tarfile
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
BUDGETS = {'restore': {'seconds': 5.0, 'rss_mib': 128},
           'diff': {'seconds': 1.0, 'rss_mib': 128}}
RESTORE_CONTRACT = 'home-schema3-metadata-restore-source'
LEGACY_CONTRACTS = {'home-legacy', 'home-schema2', 'home-schema3-metadata'}
DIFF_CONTRACT = 'package-diff-5000-v1'


def restore_contract(journal):
    """Identify the completed fixture's format, not prove all recovery semantics."""
    rows = journal.get('records')
    schema = journal.get('schema')
    if (journal.get('status') != 'rolled-back' or not isinstance(rows, list) or not rows
            or any(not isinstance(row, dict) for row in rows)
            or (schema is not None and type(schema) is not int)):
        raise ValueError('Unknown restore benchmark journal')
    if schema in (None, 1):
        if any(set(row) & {'phase', 'metadata', 'restore_source'} for row in rows):
            raise ValueError('Mixed legacy restore contract')
        return 'home-legacy'
    if schema not in (2, 3) or any(row.get('phase') != 'restored' for row in rows):
        raise ValueError('Unknown or incomplete restore contract')
    if schema == 2:
        if any(set(row) & {'metadata', 'restore_source'} for row in rows):
            raise ValueError('Unknown schema2 restore contract')
        return 'home-schema2'
    for row in rows:
        metadata = row.get('metadata')
        if (not isinstance(metadata, dict) or set(metadata) != {'before', 'after', 'policy'}
                or not isinstance(metadata['after'], dict)
                or not re.fullmatch(r'[0-9a-f]{64}', str(row.get('metadata_sha256', '')))):
            raise ValueError('Missing restore metadata contract')
    markers = ['restore_source' in row for row in rows]
    if not any(markers):
        return 'home-schema3-metadata'
    if not all(markers):
        raise ValueError('Mixed restore source contract')
    for row in rows:
        identity = row['restore_source']
        if identity is not None and (not isinstance(identity, dict)
                or set(identity) != {'inode', 'filesystem'}
                or type(identity['inode']) is not int or identity['inode'] <= 0
                or type(identity['filesystem']) is not int or identity['filesystem'] < 0):
            raise ValueError('Invalid restore source identity')
    return RESTORE_CONTRACT


def child(repo, scenario):
    sys.path.insert(0, str(repo / 'scripts'))
    if scenario == 'diff' and not (repo / 'scripts/workstation.py').exists():
        return {'available': False, 'reason': 'Baseline has no workstation diff implementation'}
    module = importlib.import_module('manage' if scenario == 'restore' else 'workstation')
    started = time.perf_counter()
    if scenario == 'restore':
        with tempfile.TemporaryDirectory(prefix='sysworkspace-bench-') as temp:
            home = Path(temp) / 'home'
            home.mkdir()
            original = home / '.config/hypr/hyprland.lua'
            original.parent.mkdir(parents=True)
            original.write_text('original user configuration\n')
            with contextlib.redirect_stdout(io.StringIO()):
                backup = module.apply(home, 'portable')
                if module.apply(home, 'portable') is not None:
                    raise ValueError('Restore is not idempotent')
                module.rollback(home, backup)
            if original.read_text() != 'original user configuration\n':
                raise ValueError('Rollback failed to preserve user configuration')
            contract = restore_contract(json.loads((backup / 'transaction.json').read_text()))
    else:
        before = {'schema': 1, 'profile': 'portable'}
        for key in ['rpm', 'requested', 'flatpak', 'user_units', 'system_units', 'managed']:
            before[key] = {'available': True, 'data': []}
        before['rpm']['data'] = [{'name': f'pkg-{i}', 'arch': 'x86_64', 'evra': '1'} for i in range(5000)]
        after = json.loads(json.dumps(before))
        after['rpm']['data'][2500]['evra'] = '2'
        result = module.diff_snapshots(before, after)
        if len(result['rpm']['changed']) != 1:
            raise ValueError('Diff result is incorrect')
        contract = DIFF_CONTRACT
    return {'available': True, 'contract': contract, 'seconds': time.perf_counter() - started,
            'rss_mib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024}


def measure(repo, scenario, samples):
    values = []
    for _ in range(samples):
        command = [sys.executable, str(Path(__file__).resolve()), '--child', scenario, '--repo', str(repo)]
        result = subprocess.run(command, capture_output=True, text=True, timeout=60, check=True)
        values.append(json.loads(result.stdout))
    if any(type(v.get('available')) is not bool for v in values):
        raise ValueError('Invalid benchmark availability')
    if len({v['available'] for v in values}) != 1:
        raise ValueError('Inconsistent benchmark availability')
    if not values[0]['available']:
        return values[0]
    contracts = {v.get('contract') for v in values}
    if len(contracts) != 1 or not isinstance(values[0].get('contract'), str):
        raise ValueError('Inconsistent benchmark contracts')
    for value in values:
        for key in ('seconds', 'rss_mib'):
            number = value.get(key)
            if type(number) not in (int, float) or not math.isfinite(number) or number < 0:
                raise ValueError('Invalid benchmark metric: ' + key)
        if value['seconds'] == 0:
            raise ValueError('Invalid zero benchmark duration')
    return {'available': True, 'contract': values[0]['contract'],
            'seconds': statistics.median(v['seconds'] for v in values),
            'rss_mib': max(v['rss_mib'] for v in values), 'samples': samples}


def needs_contract_baseline(scenario, head, old):
    return (scenario == 'restore' and head.get('contract') == RESTORE_CONTRACT
            and old.get('available') and old.get('contract') in LEGACY_CONTRACTS)


def assess(scenario, head, old=None, alternative=None):
    """Absolute budgets always apply; a fallback never overrides an equal contract."""
    failures, comparison = [], {}
    if not head.get('available'):
        return [scenario + ': HEAD scenario unavailable'], comparison
    expected = RESTORE_CONTRACT if scenario == 'restore' else DIFF_CONTRACT
    if head.get('contract') != expected:
        failures.append(scenario + ': HEAD lost the expected benchmark contract')
    budget = BUDGETS[scenario]
    if head['seconds'] > budget['seconds'] or head['rss_mib'] > budget['rss_mib']:
        failures.append(scenario + ': absolute performance budget exceeded')
    if old is None:
        return failures, comparison
    if not old.get('available'):
        comparison['reason'] = 'Primary baseline scenario unavailable'
        if scenario == 'restore':
            failures.append(scenario + ': primary restore baseline unavailable')
        return failures, comparison
    comparison.update(primary_contract=old['contract'], head_contract=head['contract'],
                      primary_ratio=head['seconds'] / old['seconds'])
    reference, kind = old, 'baseline'
    if old['contract'] != head['contract']:
        if not needs_contract_baseline(scenario, head, old):
            failures.append(scenario + ': unknown contract transition')
            return failures, comparison
        if (not alternative or not alternative.get('available')
                or alternative.get('contract') != expected):
            failures.append(scenario + ': explicit matching contract baseline required')
            return failures, comparison
        reference, kind = alternative, 'contract_baseline'
    comparison.update(gating_reference=kind, gating_contract=reference['contract'],
                      gating_ratio=head['seconds'] / reference['seconds'],
                      threshold_seconds=max(reference['seconds'] * 2, reference['seconds'] + 0.1))
    if head['seconds'] > comparison['threshold_seconds']:
        failures.append(scenario + ': more than 2x slower and over 100 ms slower than ' + kind)
    return failures, comparison


def export_baseline(ref, target):
    kind = subprocess.run(['git', 'cat-file', '-t', ref],
        cwd=ROOT, capture_output=True, text=True, check=True)
    if kind.stdout.strip() != 'commit':
        raise ValueError('Baseline reference must identify a Git commit')
    tree = subprocess.run(['git', 'ls-tree', '--name-only', '-z', ref],
        cwd=ROOT, capture_output=True, text=True, check=True)
    sources = sorted(set(tree.stdout.split('\0')) & {'scripts', 'manifests', 'home', 'profiles', 'domains'})
    if not {'scripts', 'manifests'} <= set(sources):
        raise ValueError('Baseline lacks management scripts/manifests')
    archive = subprocess.run(['git', 'archive', ref, *sources], cwd=ROOT, capture_output=True, check=True)
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as files:
        files.extractall(target, filter='data')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--samples', type=int, default=5)
    parser.add_argument('--baseline-ref')
    parser.add_argument('--contract-baseline-ref', help='Explicit approved reference for an older restore contract')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--child', choices=BUDGETS)
    parser.add_argument('--repo', type=Path, default=ROOT)
    args = parser.parse_args(argv)
    if not 1 <= args.samples <= 20:
        parser.error('--samples must be between 1 and 20')
    for name in ('baseline_ref', 'contract_baseline_ref'):
        if getattr(args, name) and not re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', getattr(args, name)):
            parser.error('--' + name.replace('_', '-') + ' must be a full immutable Git commit SHA')
    if args.contract_baseline_ref and not args.baseline_ref:
        parser.error('--contract-baseline-ref requires --baseline-ref')
    if args.child:
        print(json.dumps(child(args.repo, args.child)))
        return 0
    report = {'schema': 2, 'python': platform.python_version(), 'budgets': BUDGETS,
              'references': {'baseline': args.baseline_ref, 'contract_baseline': args.contract_baseline_ref},
              'head': {}, 'baseline': {}, 'contract_baseline': {}, 'comparisons': {}, 'failures': []}
    with tempfile.TemporaryDirectory(prefix='sysworkspace-baseline-') as temp:
        baseline = Path(temp)
        if args.baseline_ref:
            export_baseline(args.baseline_ref, baseline / 'primary')
        for scenario in BUDGETS:
            head = measure(ROOT, scenario, args.samples)
            report['head'][scenario] = head
            old, alternative = None, None
            if args.baseline_ref:
                old = measure(baseline / 'primary', scenario, args.samples)
                report['baseline'][scenario] = old
                if needs_contract_baseline(scenario, head, old) and args.contract_baseline_ref:
                    export_baseline(args.contract_baseline_ref, baseline / 'contract')
                    alternative = measure(baseline / 'contract', scenario, args.samples)
                    report['contract_baseline'][scenario] = alternative
            failures, comparison = assess(scenario, head, old, alternative)
            report['failures'].extend(failures)
            report['comparisons'][scenario] = comparison
            if head.get('available'):
                print(f'{scenario}: {head["seconds"]:.4f} s median; {head["rss_mib"]:.1f} MiB peak RSS; {head["contract"]}')
            if comparison:
                print(json.dumps({'scenario': scenario, **comparison}, sort_keys=True))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + '\n')
    for failure in report['failures']:
        print(failure, file=sys.stderr)
    return 1 if report['failures'] else 0


if __name__ == '__main__':
    sys.exit(main())
