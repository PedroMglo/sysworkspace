"""Dependency-free content boundary shared by hooks and interactive capture."""
from pathlib import PurePosixPath
import re

from .paths import pulse_auth_cookie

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
