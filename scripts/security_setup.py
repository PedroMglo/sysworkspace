#!/usr/bin/env python3
"""Install reviewed native scanners; never execute downloaded installation scripts."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import tarfile
import tempfile
import urllib.request
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / '.cache/security-bin'
MAX_ARCHIVE = 30_000_000


def member_name(name, spec):
    value = spec.get('member', name)
    if not isinstance(value, str) or not 1 <= len(value) <= 256:
        raise ValueError('Invalid native tool archive member')
    path = PurePosixPath(value)
    if (path.is_absolute() or str(path) != value or '..' in path.parts or path.name != name
            or any(not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*', part) for part in path.parts)):
        raise ValueError('Native tool member must be a canonical relative path with the tool basename')
    return value


def lock():
    data = json.loads((ROOT / 'requirements/native-tools.json').read_text())
    if data['schema'] != 1 or data['platform'] != 'Linux-x86_64':
        raise ValueError('Unsupported tool lock schema/platform')
    for name, spec in data['tools'].items():
        url = urlsplit(spec['url'])
        if not re.fullmatch(r'[a-z][a-z0-9-]*', name):
            raise ValueError('Unsafe tool name')
        member_name(name, spec)
        if (url.scheme != 'https' or url.hostname != 'github.com' or url.username or url.password
                or '/releases/download/' not in url.path):
            raise ValueError('Native tools require public HTTPS GitHub release URLs')
        for field in ('archive_sha256', 'binary_sha256'):
            if not re.fullmatch(r'[0-9a-f]{64}', spec[field]):
                raise ValueError('Missing immutable native tool digest')
    return data['tools']


def checked_binary(name, spec=None):
    spec = spec or lock()[name]
    path = BIN / name
    if path.is_symlink() or not path.is_file():
        raise ValueError(f'{name}: run python3 scripts/security_setup.py first')
    if hashlib.sha256(path.read_bytes()).hexdigest() != spec['binary_sha256']:
        raise ValueError(f'{name}: cached executable checksum mismatch; reinstall security tools')
    return str(path)


def payload(data, name, spec):
    member = member_name(name, spec)
    if len(data) > MAX_ARCHIVE or hashlib.sha256(data).hexdigest() != spec['archive_sha256']:
        raise ValueError(f'{name}: archive checksum mismatch')
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
        matches = [entry for entry in archive.getmembers() if entry.name == member]
        if len(matches) != 1 or not matches[0].isfile() or matches[0].size > MAX_ARCHIVE:
            raise ValueError(f'{name}: invalid archive member')
        # Read only this regular member. Never extract archive paths or links.
        blob = archive.extractfile(matches[0]).read(MAX_ARCHIVE + 1)
    if hashlib.sha256(blob).hexdigest() != spec['binary_sha256']:
        raise ValueError(f'{name}: executable checksum mismatch')
    return blob


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='verify installed digests without network')
    args = parser.parse_args()
    if platform.system() != 'Linux' or platform.machine() != 'x86_64':
        parser.error('Reviewed native tools currently support Linux x86_64 only')
    specs = lock()
    for name, spec in specs.items():
        try:
            checked_binary(name, spec)
        except ValueError:
            if args.check:
                raise
            BIN.mkdir(parents=True, exist_ok=True)
            # The lock validates the HTTPS URL before use, then both digests are checked.
            with urllib.request.urlopen(spec['url'], timeout=60) as response:  # nosec B310
                blob = payload(response.read(MAX_ARCHIVE + 1), name, spec)
            with tempfile.NamedTemporaryFile(dir=BIN, delete=False) as output:
                temporary = Path(output.name)
                try:
                    output.write(blob)
                    output.flush()
                    os.fchmod(output.fileno(), 0o700)
                    temporary.replace(BIN / name)
                finally:
                    temporary.unlink(missing_ok=True)
        print(f'OK {name} {spec["version"]}: verified SHA-256')


if __name__ == '__main__':
    main()
