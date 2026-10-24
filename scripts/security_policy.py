#!/usr/bin/env python3
"""Offline repository policy. Reports filenames and rules, never secret values."""
import argparse
import configparser
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

import yaml

from workstation_core.paths import pulse_auth_cookie

ROOT = Path(__file__).resolve().parents[1]
PRIVATE_KEY = re.compile(rb'-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----')
KEESHARE = re.compile(rb'<Private' rb'Key>\s*[^<\s][^<]*</PrivateKey>', re.IGNORECASE)
FORBIDDEN_DIRS = {'.ssh', '.gnupg', 'keyrings'}


def content_issues(name, data):
    path = PurePosixPath(name)
    issues = []
    if (path.is_absolute() or '..' in path.parts or set(path.parts) & FORBIDDEN_DIRS
            or path.suffix.lower() in {'.kdbx', '.keyx', '.p12', '.pfx'}
            or (path.name.startswith('.env') and not path.name.endswith('.example'))):
        issues.append('private or unsafe path is forbidden')
    if PRIVATE_KEY.search(data):
        issues.append('private key material is forbidden')
    if KEESHARE.search(data):
        issues.append('KeeShare private identity is forbidden')
    if pulse_auth_cookie(name):
        issues.append('PulseAudio authentication cookie path is forbidden')
    if data.startswith(b'\x03\xd9\xa2\x9a'):
        issues.append('KeePass database content is forbidden')
    return issues


def workflow_issues(text):
    doc = yaml.safe_load(text)
    if not isinstance(doc, dict):
        return ['workflow must be a mapping']
    issues = []
    # PyYAML uses YAML 1.1, where the GitHub Actions key "on" becomes True.
    triggers = doc.get('on', doc.get(True, {}))
    if isinstance(triggers, str):
        triggers = {triggers: {}}
    if any(event in triggers for event in ('pull_request_target', 'workflow_run')):
        issues.append('privileged event requires a separately reviewed policy')
    if doc.get('permissions') != {'contents': 'read'}:
        issues.append('workflow token must have only contents: read')
    for job in doc.get('jobs', {}).values():
        if 'permissions' in job and job['permissions'] != {'contents': 'read'}:
            issues.append('job cannot widen token permissions')
        if 'timeout-minutes' not in job:
            issues.append('each job needs a timeout')
        steps = job.get('steps', [])
        for step in steps:
            action = step.get('uses', '')
            if action and not re.fullmatch(r'[^\s@]+@[0-9a-f]{40}', action):
                issues.append('actions must be pinned to a full commit SHA')
            if (action.startswith('actions/checkout@')
                    and step.get('with', {}).get('persist-credentials') not in (False, 'false')):
                issues.append('checkout must disable persisted credentials')
            if re.search(r'\$\{\{[^}]*\b(?:github\.event|inputs\.)', step.get('run', '')):
                issues.append('event/input expressions belong in env, not shell code')
            if re.search(r'\$\{\{\s*secrets\.', json.dumps(step)):
                issues.append('validation workflows must not receive secrets')
    return sorted(set(issues))


def manifest_issues(files):
    issues = []
    system = json.loads(files.get('manifests/system.json', b'{"files": []}'))
    home = json.loads(files.get('manifests/files.json', b'{"files": [], "symlinks": []}'))
    for entry in home['files'] + home.get('symlinks', []):
        if pulse_auth_cookie(entry['target']):
            issues.append('manifests/files.json: PulseAudio authentication cookie target is forbidden')
    for entry in system['files']:
        if pulse_auth_cookie(entry['path']):
            issues.append('manifests/system.json: PulseAudio authentication cookie target is forbidden')
    overrides = {entry.get('source', 'system/root' + entry['path']) for entry in system['files']
                 if entry['path'].startswith('/etc/dnf/repos.override.d/')}
    assets = json.loads(files['manifests/assets.json'])
    for asset in assets:
        path = PurePosixPath(asset['path'])
        if path.is_absolute() or '..' in path.parts:
            issues.append('manifests/assets.json: asset escapes the repository/cache')
        if not re.fullmatch(r'[0-9a-f]{64}', asset['sha256']):
            issues.append('manifests/assets.json: assets need SHA-256 digests')
    for name, data in files.items():
        if name.endswith('.repo'):
            config = configparser.ConfigParser(interpolation=None)
            config.read_string(data.decode())
            for section in config.sections():
                locations = ('baseurl', 'metalink', 'mirrorlist', 'gpgkey')
                # A declared DNF override may only filter an existing repository.
                # It inherits signature policy; it must never disable verification.
                inherited = name in overrides and not any(config.get(section, k, fallback='') for k in locations)
                signature = config.get(section, 'gpgcheck', fallback='1' if inherited else '')
                if signature != '1':
                    issues.append(f'{name}: RPM signature verification must be enabled')
                for key in locations:
                    value = config.get(section, key, fallback='')
                    if value and any(not url.startswith(('https://', 'file:///etc/pki/rpm-gpg/'))
                                     for url in value.split()):
                        issues.append(f'{name}: {key} requires HTTPS or a local RPM public key')
    coverage = json.loads(files['manifests/observed/coverage.json'])
    if any(item['kind'] == 'review' or not item.get('reason') for item in coverage['requested_packages']):
        issues.append('manifests/observed/coverage.json: all requested packages need a reviewed disposition')
    return issues


def git_files(staged=False):
    names = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
    files = {}
    for name in filter(None, names):
        if staged:
            files[name] = subprocess.check_output(['git', 'show', ':' + name], cwd=ROOT)
        else:
            path = ROOT / name
            if path.is_symlink():
                files[name] = path.readlink().as_posix().encode()
            elif path.is_file():
                files[name] = path.read_bytes()
    return files


def inspect(files):
    issues = []
    for name, data in files.items():
        issues.extend(f'{name}: {issue}' for issue in content_issues(name, data))
        if name.startswith('.github/workflows/') and name.endswith(('.yaml', '.yml')):
            issues.extend(f'{name}: {issue}' for issue in workflow_issues(data.decode()))
    issues.extend(manifest_issues(files))
    return issues


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staged', action='store_true', help='inspect Git index blobs, including new files')
    args = parser.parse_args()
    files = git_files(args.staged)
    issues = inspect(files)
    for issue in issues:
        print(issue, file=sys.stderr)
    if issues:
        return 1
    print(f'OK: security policy ({len(files)} versioned files)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
