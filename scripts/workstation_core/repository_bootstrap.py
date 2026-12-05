"""Adapt the existing package plan to the shared privileged transaction engine."""
import base64
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import stat
import subprocess
import sys
import tempfile

from .sources import package_directories, regular_source

LIMIT = 1024 * 1024
POLICY = 'create-or-verify'
TARGET = re.compile(r'/etc/(?:yum\.repos\.d/[A-Za-z0-9_][A-Za-z0-9_.:+-]*\.repo|pki/rpm-gpg/[A-Za-z0-9_][A-Za-z0-9_.:+-]*)\Z')
KEY_NAME = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.:+-]*\Z')


def validate_key_links(links):
    if (not isinstance(links, dict) or any(not isinstance(k, str) or not isinstance(v, str)
            or not KEY_NAME.fullmatch(k) or not KEY_NAME.fullmatch(v) or v in links for k, v in links.items())):
        raise ValueError('Public key links must name distinct regular siblings, without paths or chains')
    return dict(links)


def repository_content_hash(content):
    """Hash repo configuration while ignoring extra blank lines at EOF."""
    normalized = content.rstrip(b'\r\n')
    return hashlib.sha256(normalized + (b'\n' if normalized else b'')).hexdigest()


def key_links(root, manifest):
    links = validate_key_links(manifest.get('repository_key_links', {}))
    if links:
        directory = package_directories(root, manifest)['keys']
        for name in links:
            regular_source(root, str((directory / name).relative_to(root)))
    return links


def transaction(root, commands, *, key_links=None):
    """Read reviewed sources only; never inspect a target or invoke a command."""
    files, seen = [], set()
    links = validate_key_links({} if key_links is None else key_links)
    for command in commands:
        if len(command) != 6 or command[:4] != ['sudo', 'install', '-m', '0644']:
            raise ValueError('Unsupported package repository plan command')
        source, target = Path(command[4]), command[5]
        if not TARGET.fullmatch(target) or target in seen:
            raise ValueError('Unsafe or duplicate repository bootstrap destination')
        seen.add(target)
        source = regular_source(root, str(source.relative_to(root)))
        with os.fdopen(os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > LIMIT:
                raise ValueError('Repository/key source must be regular and bounded')
            data = stream.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError('Repository/key source exceeds its bound')
        files.append(dict(path=target, group='package-repositories', owner='root:root', mode='0o644',
            sha256=hashlib.sha256(data).hexdigest(), content_b64=base64.b64encode(data).decode(),
            install_policy=POLICY))
        if target.startswith('/etc/pki/rpm-gpg/') and Path(target).name in links:
            files[-1]['existing_key_link'] = links[Path(target).name]
    return dict(version=3, user=pwd.getpwuid(os.getuid()).pw_name, groups=['package-repositories'],
                files=files, actions=[])


def describe(payload):
    for item in payload['files']:
        print('# BOOTSTRAP', item['path'], 'root:root 0644 sha256=' + item['sha256'])
        if 'existing_key_link' in item:
            print('# Existing public key alias may be preserved:', item['existing_key_link'], '(never created)')
    if payload['files']:
        print('# Shared system transaction: create absent files; verify identical existing files; refuse differences.')
        print('# Preview does not inspect targets or run privileged preflight. Recovery: system.py history/recover/rollback.')


def apply(root, payload):
    if not payload['files']:
        return
    descriptor, name = tempfile.mkstemp(prefix='sysworkspace-package-repositories-', suffix='.json')
    try:
        with os.fdopen(descriptor, 'w') as stream:
            json.dump(payload, stream)
        subprocess.run(['sudo', sys.executable, str(root / 'scripts/system_root.py'), 'apply', name], check=True)
    finally:
        os.unlink(name)
