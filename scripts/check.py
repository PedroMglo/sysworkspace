#!/usr/bin/env python3
"""Offline structural checks. Does not execute captured application scripts."""
import ast
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
import tomllib

import manage

ROOT = Path(__file__).resolve().parents[1]


def main():
    count = 0
    for folder in ['home', 'profiles', 'scripts', 'manifests', 'tests']:
        for path in (ROOT / folder).rglob('*'):
            if not path.is_file() or '__pycache__' in path.parts:
                continue
            text = path.read_text()
            assert not re.search(r'(?m)^-----BEGIN (?:OPENSSH|RSA|EC) PRIVATE KEY-----$', text), str(path)
            if path.suffix == '.json':
                json.loads(text)
            elif path.suffix == '.toml':
                tomllib.loads(text)
            elif path.suffix == '.py' or (text.startswith('#!') and 'python' in text.splitlines()[0]):
                ast.parse(text, filename=str(path))
            if folder in ('home', 'profiles'):
                assert '/home/pmglo' not in text, str(path)
            count += 1
    for asset in json.loads((ROOT / 'manifests/assets.json').read_text()):
        if asset['kind'] != 'remote-rpm':
            assert hashlib.sha256((ROOT / asset['path']).read_bytes()).hexdigest() == asset['sha256'], asset['path']
    with tempfile.TemporaryDirectory() as temp:
        for profile in ['original', 'portable']:
            paths = manage.items(Path(temp) / profile, profile)
            assert paths and all('@HOME@' not in str(item[4]) for item in paths)
    print(f'OK: {count} text files; JSON/TOML/Python, home templates, manifests and asset hashes')


if __name__ == '__main__':
    main()
