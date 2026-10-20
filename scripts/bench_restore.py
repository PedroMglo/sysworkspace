#!/usr/bin/env python3
"""Offline restore/diff performance budgets; never touches the real HOME or services."""
import argparse
import contextlib
import importlib
import io
import json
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
    return {'available': True, 'seconds': time.perf_counter() - started,
            'rss_mib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024}


def measure(repo, scenario, samples):
    values = []
    for _ in range(samples):
        command = [sys.executable, str(Path(__file__).resolve()), '--child', scenario, '--repo', str(repo)]
        result = subprocess.run(command, capture_output=True, text=True, timeout=60, check=True)
        values.append(json.loads(result.stdout))
    if not all(v['available'] for v in values):
        return values[0]
    return {'available': True, 'seconds': statistics.median(v['seconds'] for v in values),
            'rss_mib': max(v['rss_mib'] for v in values), 'samples': samples}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--samples', type=int, default=5)
    parser.add_argument('--baseline-ref')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--child', choices=BUDGETS)
    parser.add_argument('--repo', type=Path, default=ROOT)
    args = parser.parse_args(argv)
    if not 1 <= args.samples <= 20:
        parser.error('--samples must be between 1 and 20')
    if args.child:
        print(json.dumps(child(args.repo, args.child)))
        return 0
    if args.baseline_ref and not re.fullmatch(r'[0-9a-f]{40,64}', args.baseline_ref):
        parser.error('--baseline-ref must be a full immutable Git commit SHA')
    report = {'schema': 1, 'python': platform.python_version(), 'budgets': BUDGETS,
              'head': {}, 'baseline': {}, 'failures': []}
    with tempfile.TemporaryDirectory(prefix='sysworkspace-baseline-') as temp:
        baseline = Path(temp)
        if args.baseline_ref:
            tree = subprocess.run(['git', 'ls-tree', '--name-only', '-z', args.baseline_ref],
                cwd=ROOT, capture_output=True, text=True, check=True)
            sources = sorted(set(tree.stdout.split('\0')) & {'scripts', 'manifests', 'home', 'profiles', 'domains'})
            if not {'scripts', 'manifests'} <= set(sources):
                raise ValueError('Baseline lacks management scripts/manifests')
            archive = subprocess.run(['git', 'archive', args.baseline_ref, *sources],
                cwd=ROOT, capture_output=True, check=True)
            with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as files:
                files.extractall(baseline, filter='data')
        for scenario, budget in BUDGETS.items():
            head = measure(ROOT, scenario, args.samples)
            report['head'][scenario] = head
            if head['seconds'] > budget['seconds'] or head['rss_mib'] > budget['rss_mib']:
                report['failures'].append(scenario + ': absolute performance budget exceeded')
            if args.baseline_ref:
                old = measure(baseline, scenario, args.samples)
                report['baseline'][scenario] = old
                if old.get('available') and head['seconds'] > max(old['seconds'] * 2, old['seconds'] + 0.1):
                    report['failures'].append(scenario + ': more than 2x slower and over 100 ms slower than base')
            print(f'{scenario}: {head["seconds"]:.4f} s median; {head["rss_mib"]:.1f} MiB peak RSS')
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + '\n')
    for failure in report['failures']:
        print(failure, file=sys.stderr)
    return 1 if report['failures'] else 0


if __name__ == '__main__':
    sys.exit(main())
