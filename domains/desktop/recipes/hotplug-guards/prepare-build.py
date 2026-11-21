"""Plan/download public, digest-pinned inputs into a private build context only."""
import argparse
import hashlib
from http.client import HTTPSConnection
import json
import os
from pathlib import Path
import sys
import tempfile
from urllib.parse import urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'scripts'))
from workstation_core.paths import safe_path  # noqa: E402

DOWNLOAD_HOSTS = frozenset(('download.copr.fedorainfracloud.org', 'packages.redhat.com',
                            'copr-pulp-prod.s3.amazonaws.com'))


def download(url):
    """Follow only the observed public COPR HTTPS chain; never log signed URLs."""
    for _ in range(4):
        parsed = urlsplit(url)
        if (parsed.scheme != 'https' or parsed.hostname not in DOWNLOAD_HOSTS
                or parsed.port not in (None, 443) or parsed.username or parsed.password or parsed.fragment):
            raise ValueError('Public source redirect is outside the reviewed HTTPS origins')
        connection = HTTPSConnection(parsed.hostname, timeout=30)
        try:
            connection.request('GET', parsed.path + ('?' + parsed.query if parsed.query else ''))
            response = connection.getresponse()
            if response.status in (301, 302, 303, 307, 308):
                location = response.getheader('Location')
                if not location:
                    raise ValueError('Public source redirect has no destination')
                url = urljoin(url, location)
                continue
            if response.status != 200:
                raise ValueError('Pinned public source is unavailable')
            return response.read(64 * 1024 * 1024 + 1)
        finally:
            connection.close()
    raise ValueError('Public source redirect limit exceeded')


def publish(path, data):
    """Publish a complete cache file without replacing existing content or links."""
    if path.is_symlink():
        raise ValueError('Build cache contains a symlink: ' + path.name)
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError('Build cache differs; preserve it and choose a new context: ' + path.name)
        return
    with tempfile.NamedTemporaryFile(dir=path.parent) as temporary:
        temporary.write(data)
        temporary.flush()
        os.fsync(temporary.fileno())
        os.link(temporary.name, path)  # Exclusive publication; never truncate a concurrent file.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true', help='download/copy the reviewed public inputs; no RPM installation or build')
    args = parser.parse_args()
    recipe = Path(__file__).resolve().parent
    source = (recipe / 'source.json').read_bytes()
    data = json.loads(source)
    context = safe_path(ROOT, 'local/hotplug-guards/rpm-context-' + hashlib.sha256(source).hexdigest()[:12])
    downloads = [(row['srpm']['url'], row['srpm']['filename'], row['srpm']['sha256']) for row in data['sources'].values()]
    downloads.append((data['build']['key_url'], 'copr-hyprland.asc', data['build']['public_certificate_sha256']))
    print('Private build context: ' + str(context))
    print('Only pinned public inputs; source signatures are checked in the isolated image. No host RPM changes.')
    for url, name, expected in downloads:
        parsed = urlsplit(url)
        if (parsed.scheme != 'https' or parsed.hostname != 'download.copr.fedorainfracloud.org'
                or parsed.username or parsed.password or parsed.port not in (None, 443)
                or parsed.query or parsed.fragment or Path(name).name != name):
            raise ValueError('Unexpected public source or filename')
        print(name + ' SHA-256 ' + expected)
    if not args.execute:
        print('Plan only. Use --execute to prepare the inputs; no container is started by this command.')
        return
    if os.geteuid() == 0:
        raise ValueError('Prepare the project build context as the normal user, without sudo')
    inputs = context / 'inputs'
    inputs.mkdir(parents=True, exist_ok=True, mode=0o700)
    for url, name, expected in downloads:
        target = safe_path(inputs, name)
        if target.is_file():
            blob = target.read_bytes()
        else:
            blob = download(url)
        if len(blob) > 64 * 1024 * 1024 or hashlib.sha256(blob).hexdigest() != expected:
            raise ValueError('Source digest differs: ' + name)
        publish(target, blob)
    publish(inputs / 'source.json', source)
    for row in data['sources'].values():
        patch = (recipe / row['patch']).read_bytes()
        if hashlib.sha256(patch).hexdigest() != row['patch_sha256']:
            raise ValueError('Patch differs from source.json')
        publish(inputs / row['patch'], patch)
    repo = safe_path(ROOT, data['build']['repository_source']).read_bytes()
    if hashlib.sha256(repo).hexdigest() != data['build']['repository_sha256']:
        raise ValueError('Declared repository source changed; review before building')
    publish(inputs / 'Hyprland.repo', repo)
    for name in ('Containerfile', 'build-rpms.py'):
        publish(context / name, (recipe / name).read_bytes())
    print('Prepared context only; build and host adoption are separate operations.')


if __name__ == '__main__':
    main()
