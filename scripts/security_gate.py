#!/usr/bin/env python3
"""Shared local hook and CI gates. No application/system configuration is applied."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import security_setup

ROOT = Path(__file__).resolve().parents[1]


def run(*command, env=None):
    print('+ ' + ' '.join(map(str, command)), flush=True)
    subprocess.run(list(map(str, command)), cwd=ROOT, check=True, env=env)


def isolated_git_environment():
    # Hooks export repository-local variables (absolute GIT_DIR in worktrees).
    # Temporary test repos must discover their own Git directory and index.
    variables = subprocess.check_output(['git', 'rev-parse', '--local-env-vars'], cwd=ROOT, text=True)
    env = os.environ.copy()
    for name in variables.splitlines():
        env.pop(name, None)
    return env


def scanner(name):
    path = Path(sys.executable).parent / name
    if not path.is_file():
        raise ValueError('Use .venv/security/bin/python; see docs/SECURITY.md for setup')
    return str(path)


def secrets(staged):
    command = [security_setup.checked_binary('gitleaks'), 'git', '--redact=100', '--no-banner',
               '--no-color', '--ignore-gitleaks-allow', '--config', '.gitleaks.toml']
    if staged:
        command += ['--pre-commit', '--staged']
    with tempfile.TemporaryDirectory(prefix='sysworkspace-secrets-') as temp:
        report = Path(temp) / 'redacted.json'
        command += ['--report-format', 'json', '--report-path', str(report)]
        print('+ gitleaks: ' + ('Git index' if staged else 'reachable Git history'), flush=True)
        result = subprocess.run(command, cwd=ROOT, check=False)
        if result.returncode and report.is_file():
            for finding in json.loads(report.read_text()):
                # Never echo Match/Secret, even though the scanner already redacts them.
                print(f'{finding["File"]}:{finding["StartLine"]}: {finding["RuleID"]}', file=sys.stderr)
        result.check_returncode()


def python_sources():
    names = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
    selected = []
    for name in filter(None, names):
        path = ROOT / name
        if not path.is_file() or path.is_symlink():
            continue
        first = path.read_bytes().split(b'\n', 1)[0]
        if path.suffix == '.py' or (first.startswith(b'#!') and b'python' in first):
            selected.append(name)
    return selected


def correctness():
    run(scanner('ruff'), 'check', '--select', 'E9,F821,F822,F823', *python_sources())


def code():
    # Legacy scripts follow their original style; correctness rules apply to all Python.
    correctness()
    run(scanner('ruff'), 'check', 'scripts/workstation.py', 'scripts/tooling.py',
        'scripts/workstation_core', 'sysworkspace',
        'scripts/capture_inventory.py', 'scripts/bench_restore.py', 'scripts/security_setup.py',
        'scripts/security_policy.py', 'scripts/security_gate.py', 'tests/test_security.py')
    run(scanner('bandit'), '-ll', '-iii', '--quiet',
        *[name for name in python_sources() if not name.startswith('tests/')])
    shellcheck = security_setup.checked_binary('shellcheck')
    run(security_setup.checked_binary('actionlint'), '-color', '-shellcheck=' + shellcheck)
    # Offline: pinned actions and policy are checked without API responses at hook time.
    run(scanner('zizmor'), '--offline', '--no-progress', '--min-severity', 'medium', '.github/workflows')
    run(shellcheck, '--severity=warning', 'scripts/post-install.sh', 'domains/desktop/home/.local/bin/abrir-terminal',
        'domains/networking/files/usr/local/sbin/proton-tailscale-routing',
        'domains/networking/files/usr/local/sbin/netmap-dump',
        'domains/networking/files/etc/NetworkManager/dispatcher.d/90-proton-tailscale-routing',
        'domains/hardware/home/.local/bin/solaar-safe', 'domains/desktop/home/.local/bin/hypr-plugins-build',
        'domains/hardware/home/.local/bin/performance-run', 'domains/storage/home/.local/share/kio_filenamesearch/kio-filenamesearch-grep')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['commit', 'push', 'ci', 'audit'])
    args = parser.parse_args()
    os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
    if args.stage == 'audit':
        # Audit the locked scanner environment, never the host's private Python packages.
        run(scanner('pip-audit'), '--strict', '--disable-pip', '--require-hashes',
            '-r', 'requirements/security.txt')
        run(scanner('pip-audit'), '--strict', '--disable-pip', '--require-hashes',
            '-r', 'automation/ansible/requirements.txt')
        run(scanner('pip-audit'), '--strict', '--disable-pip', '--require-hashes',
            '-r', 'requirements/ui.txt')
        return 0
    if args.stage == 'commit':
        run('git', 'diff', '--cached', '--check')
    run(sys.executable, 'scripts/security_policy.py', *(['--staged'] if args.stage == 'commit' else []))
    secrets(staged=args.stage == 'commit')
    run(sys.executable, 'scripts/check.py')
    if args.stage == 'commit':
        correctness()
        from workstation_core.experience.commit_guard import verify_environment
        verify_environment(ROOT)
        return 0
    code()
    if args.stage == 'push':
        env = isolated_git_environment()
        run(sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', env=env)
        run(sys.executable, 'scripts/bench_restore.py', '--samples', '3', env=env)
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, subprocess.CalledProcessError) as error:
        print(f'Security gate failed: {error}', file=sys.stderr)
        raise SystemExit(1)
