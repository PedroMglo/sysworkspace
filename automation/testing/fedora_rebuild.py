#!/usr/bin/env python3
"""Plan or run an isolated Fedora rebuild check from the reviewed Git index."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[2]


def execute(argv, cwd=ROOT, timeout=600, transcript=False):
    result = subprocess.run(argv, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True,
                            text=True, timeout=timeout)
    if result.returncode:
        raise ValueError('Command failed: ' + str(argv[0]) + '\n' + result.stdout[-6000:] + result.stderr[-6000:])
    return result.stdout + result.stderr if transcript else result.stdout


def environment(root=ROOT):
    spec = json.loads((root / 'automation/testing/environment.json').read_text())
    if spec['schema'] != 1 or not re.fullmatch(r'registry\.fedoraproject\.org/fedora@sha256:[0-9a-f]{64}', spec['base_image']):
        raise ValueError('Fedora base must have an immutable official digest')
    if not re.fullmatch(r'localhost/sysworkspace-rebuild:[a-zA-Z0-9_.-]+', spec['image_tag']):
        raise ValueError('Test image must use the task-specific local namespace')
    if not spec['packages'] or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9+_.-]*', p) for p in spec['packages']):
        raise ValueError('Invalid test-only package names')
    return spec


def export_index(root, destination):
    # Never export HOME, local/, caches, worktrees, untracked files or .git.
    if execute(['git', 'diff', '--name-only'], root).strip():
        raise ValueError('Working tree differs from index; stage and review before export')
    if execute(['git', 'ls-files', '--others', '--exclude-standard'], root).strip():
        raise ValueError('Untracked sources exist; review and stage before export')
    entries = execute(['git', 'ls-files', '--stage', '-z'], root).split('\0')
    for entry in filter(None, entries):
        metadata, name = entry.split('\t', 1)
        mode, _, stage = metadata.split()
        if mode not in ('100644', '100755') or stage != '0':
            raise ValueError('Export refuses symlinks, submodules and unresolved entries: ' + name)
        if Path(name).parts[0] in ('local', '.cache', '.venv', '.git', 'graphify-out'):
            raise ValueError('Private/generated state must not be tracked: ' + name)
    tree = execute(['git', 'write-tree'], root).strip()
    execute(['git', 'checkout-index', '--all', '--prefix=' + str(destination) + '/'], root)
    return tree


def build_command(spec):
    return ['podman', 'build', '--pull=never', '--http-proxy=false', '--jobs=1', '--memory=1g',
        '--build-arg=FEDORA_BASE=' + spec['base_image'], '--build-arg=TEST_PACKAGES=' + ' '.join(spec['packages']),
        '-t', spec['image_tag'], '-f', str(ROOT / 'automation/testing/Containerfile.fedora'), str(ROOT / 'automation/testing')]


def create_command(spec, name):
    return ['podman', 'create', '--name', name, '--label=io.sysworkspace.purpose=rebuild-test',
        '--network=none', '--http-proxy=false', '--read-only', '--user=1000:1000', '--cap-drop=all', '--security-opt=no-new-privileges',
        '--cpus=1', '--memory=768m', '--pids-limit=256', '--tmpfs=/tmp:rw,nosuid,nodev,size=768m',
        '--env=HOME=/tmp/account', '--workdir=/workspace', spec['image_tag'],
        '/bin/bash', '-c', 'python3 scripts/check.py && python3 automation/testing/rebuild_check.py && python3 -m unittest discover -s tests']


def bundle_command(spec, name):
    # Disk-backed private overlay: the pinned bundle exceeds the default tmpfs.
    # Remains rootless UID1000, no capabilities/network/devices/host mounts.
    command = create_command(spec, name)
    command = [value for value in command if value != '--read-only' and not value.startswith('--tmpfs=')]
    return command[:-3] + ['/usr/bin/python3', '-I', 'automation/testing/ollama_bundle.py',
                           '--artifact', '/artifact.tar.zst']


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true')
    parser.add_argument('--build', action='store_true')
    parser.add_argument('--scenario', choices=('ollama-bundle',))
    parser.add_argument('--candidate', type=Path)
    args = parser.parse_args(argv)
    spec = environment()
    if args.candidate is not None and args.scenario != 'ollama-bundle':
        parser.error('--candidate requires --scenario ollama-bundle')
    creator = bundle_command if args.scenario == 'ollama-bundle' else create_command
    if not args.run:
        print(json.dumps(dict(build=build_command(spec) if args.build else None,
            create=creator(spec, 'sysworkspace-rebuild-UNIQUE'), execute=False,
            source='Reviewed Git index only; no host mounts or credentials'), indent=2))
        return 0
    if os.geteuid() == 0:
        parser.error('Run with rootless Podman as the account, without sudo')
    container = None
    report = dict(schema=1, passed=False, environment=spec,
                  head=execute(['git', 'rev-parse', 'HEAD']).strip())
    if args.scenario:
        report['scenario'] = args.scenario
    try:
        with tempfile.TemporaryDirectory(prefix='sysworkspace-export-') as temp:
            report['source_tree'] = export_index(ROOT, Path(temp))
            artifact = None
            if args.scenario == 'ollama-bundle':
                if args.candidate is None:
                    raise ValueError('Ollama bundle test requires an explicit pinned --candidate')
                sys.path.insert(0, str(ROOT / 'scripts'))
                from workstation_core.artifact_review import snapshot
                from workstation_core.manual_apps import contract
                recipe = json.loads((ROOT / 'domains/services/recipes/ollama-release.json').read_text())
                pinned = contract(ROOT, recipe)
                # Separate from /workspace: this public artifact is never a Git source.
                artifact = Path(temp) / 'ollama-test-artifact.tar.zst'
                snapshot(args.candidate, artifact, size=pinned['artifact_size'], sha256=pinned['artifact_sha256'])
                artifact.chmod(0o444)
                report['artifact_sha256'] = pinned['artifact_sha256']
            if args.build:
                print('Building the test-only Fedora image...', flush=True)
                execute(build_command(spec))
            report['image_id'] = execute(['podman', 'image', 'inspect', spec['image_tag'], '--format', '{{.Id}}']).strip()
            name = 'sysworkspace-rebuild-' + uuid.uuid4().hex[:12]
            container = execute(creator(spec, name)).strip()
            if not re.fullmatch(r'[0-9a-f]{64}', container):
                raise ValueError('Invalid test container identity')
            if artifact is not None:
                # Move out before the source copy so the artifact cannot appear there.
                with tempfile.TemporaryDirectory(prefix='sysworkspace-public-artifact-') as public:
                    copied = Path(public) / artifact.name
                    artifact.rename(copied)
                    execute(['podman', 'cp', str(Path(temp)) + '/.', container + ':/workspace'])
                    execute(['podman', 'cp', str(copied), container + ':/artifact.tar.zst'])
            else:
                execute(['podman', 'cp', str(Path(temp)) + '/.', container + ':/workspace'])
            print('Running the network-isolated rebuild and test suite...', flush=True)
            report['log'] = execute(['podman', 'start', '--attach', container], transcript=True)
            # A stopped container's state, rather than start/attach alone, proves success.
            status = json.loads(execute(['podman', 'inspect', container, '--format', '{{json .State}}']))
            report['exit_code'] = status['ExitCode']
            report['passed'] = report['exit_code'] == 0
            if args.scenario == 'ollama-bundle':
                result = json.loads(report['log'])
                if (not isinstance(result, dict) or result.get('passed') is not True
                        or result.get('artifact_sha256') != report['artifact_sha256']):
                    raise ValueError('Bundle report does not prove the pinned artifact')
                daemon = result.get('daemon', {})
                if (not isinstance(daemon, dict) or result.get('daemon_started') is not True
                        or daemon.get('daemon_api_version') != pinned['version']
                        or any(daemon.get(key) is not True for key in (
                            'empty_model_inventory', 'no_loaded_models', 'daemon_restart',
                            'owned_child_reaped', 'listener_closed_after_stop', 'fixture_home_and_models',
                            'cloud_disabled_in_fixture'))):
                    raise ValueError('Bundle report does not prove the isolated daemon controls')
                report['bundle'] = result
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        report.update(passed=False, error=str(error))
    finally:
        if container and re.fullmatch(r'[0-9a-f]{64}', container):
            try:
                execute(['podman', 'rm', '--force', container])
            except (OSError, ValueError, subprocess.TimeoutExpired) as error:
                report.update(passed=False, cleanup_error=str(error))
        output = ROOT / ('local/fedora-ollama-bundle-report.json' if args.scenario else 'local/fedora-rebuild-report.json')
        if any(p.is_symlink() for p in (output, *output.parents)):
            raise ValueError('Report destination has a symlink')
        output.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, 'w') as stream:
            json.dump(report, stream, indent=2)
        print('Passed:' if report['passed'] else 'Failed:', output)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
