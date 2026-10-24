"""Host-side boundaries for disposable Fedora VM tests; no libvirt or host policy writes."""
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[2]
PROC = Path('/proc')


def run(argv, timeout=300, stdin=None):
    result = subprocess.run(argv, stdin=stdin if stdin is not None else subprocess.DEVNULL,
        capture_output=True, text=True, timeout=timeout, cwd=ROOT)
    if result.returncode:
        raise ValueError(Path(argv[0]).name + ' failed with code ' + str(result.returncode))
    return result.stdout


def safe(path):
    path = path.absolute()
    if any(ord(c) < 32 or ord(c) == 127 for c in str(path)):
        raise ValueError('VM paths cannot contain control characters')
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('VM state/source path has a symlink')
    return path


def write_private(path, value):
    safe(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, temporary = tempfile.mkstemp(prefix='.' + path.name + '-', dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, 'w') as stream:
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.lexists(temporary):
            os.unlink(temporary)


def environment():
    spec = json.loads(safe(ROOT / 'automation/testing/vm-environment.json').read_text())
    base = 'https://dl.fedoraproject.org/pub/fedora/linux/releases/44/Cloud/x86_64/images/'
    if (spec['schema'] != 1 or spec['fedora_release'] != '44'
            or not re.fullmatch(r'Fedora-Cloud-Base-Generic-44-[0-9.]+\.x86_64\.qcow2', spec['name'])
            or spec['url'] != base + spec['name']
            or not re.fullmatch(re.escape(base) + r'Fedora-Cloud-44-[0-9.]+-x86_64-CHECKSUM', spec['checksum_url'])
            or not re.fullmatch('[a-f0-9]{64}', spec['sha256'])
            or not re.fullmatch('[A-F0-9]{40}', spec['signer_fingerprint'])
            or spec['certificate_source'] != 'automation/testing/keys/fedora-44.asc'
            or spec['memory_mib'] != 2048 or spec['vcpus'] != 2
            or spec['product'] != 'sysworkspace-disposable'
            or spec['guest_repository'] != '/home/fedora/sysworkspace-test/repository'):
        raise ValueError('Unsupported or unpinned VM environment')
    key = safe(ROOT / spec['certificate_source'])
    if hashlib.sha256(key.read_bytes()).hexdigest() != spec['certificate_sha256']:
        raise ValueError('Test public certificate differs from its pinned hash')
    return spec


def fetch(url, path, limit):
    if path.exists():
        return
    temporary = safe(path.with_suffix(path.suffix + '.partial'))
    if temporary.exists():
        raise ValueError('Partial download exists; inspect its original process before retrying')
    run(['curl', '--disable', '--fail', '--silent', '--show-error', '--location', '--proto', '=https',
         '--proto-redir', '=https', '--max-filesize', str(limit), '--connect-timeout', '20',
         '--max-time', '900', '--output', str(temporary), url], timeout=930)
    temporary.replace(path)


def verified_base(spec, cache, download=False):
    safe(cache).mkdir(parents=True, exist_ok=True, mode=0o700)
    image = safe(cache / spec['name'])
    checksum = safe(cache / spec['checksum_url'].rsplit('/', 1)[-1])
    if download:
        fetch(spec['checksum_url'], checksum, 1024 * 1024)
    if not checksum.is_file() or checksum.stat().st_size > 1024 * 1024:
        raise ValueError('Signed checksum missing; use --fetch with --run')
    with tempfile.TemporaryDirectory(prefix='sysworkspace-public-verification-') as temporary:
        keyring, verified = Path(temporary) / 'public.gpg', Path(temporary) / 'verified.txt'
        run(['gpg', '--no-options', '--homedir', temporary, '--batch', '--dearmor',
             '--output', str(keyring), str(safe(ROOT / spec['certificate_source']))])
        status = run(['gpgv', '--homedir', temporary, '--status-fd=1', '--keyring', str(keyring),
                      '--output', str(verified), str(checksum)])
        if not any(line.startswith('[GNUPG:] VALIDSIG ' + spec['signer_fingerprint'] + ' ') for line in status.splitlines()):
            raise ValueError('Unexpected Fedora checksum signer')
        expected = re.search(r'^SHA256 \(' + re.escape(spec['name']) + r'\) = ([0-9a-f]{64})$', verified.read_text(), re.M)
        if expected is None or expected[1] != spec['sha256']:
            raise ValueError('Image digest differs from signed and reviewed release metadata')
    if download:
        fetch(spec['url'], image, 1024 * 1024 * 1024)
    if not image.is_file():
        raise ValueError('Base image missing; use --fetch with --run')
    if image_digest(image) != spec['sha256']:
        raise ValueError('Base image checksum mismatch; preserved, never booted')
    info = json.loads(run(['qemu-img', 'info', '--output=json', str(image)]))
    if info['format'] != 'qcow2' or info.get('backing-filename') or info['virtual-size'] > 20 * 1024**3:
        raise ValueError('Unsupported base disk layout')
    image.chmod(0o400)
    return image


def image_digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def seed_config(run_id, client_public, host_private, host_public):
    if not re.fullmatch('[a-f0-9]{32}', run_id):
        raise ValueError('Invalid VM run identity')
    return {'users': [{'name': 'fedora', 'groups': ['wheel'], 'shell': '/bin/bash', 'lock_passwd': True,
                      'sudo': ['ALL=(ALL) NOPASSWD:ALL'], 'ssh_authorized_keys': [client_public]}],
        'disable_root': True, 'ssh_pwauth': False, 'ssh_deletekeys': True,
        # The identity guard uses SMBIOS/UUID and a root-owned marker, not DNS.
        # Avoid an unrelated early hostname change in the isolated guest.
        'preserve_hostname': True,
        'ssh_keys': {'ed25519_private': host_private, 'ed25519_public': host_public},
        'ssh_publish_hostkeys': {'enabled': False}, 'ssh_quiet_keygen': True,
        'package_update': False, 'package_upgrade': False,
        'write_files': [{'path': '/var/lib/sysworkspace-rebuild/identity.json', 'owner': 'root:root',
                         'permissions': '0644', 'content': json.dumps({'run_id': run_id})}]}


def qemu_command(spec, run_id, directory, base, port, accel, *, graphics=False):
    if (not re.fullmatch('[a-f0-9]{32}', run_id) or accel not in ('kvm', 'tcg')
            or not 1024 <= port <= 65535 or type(graphics) is not bool):
        raise ValueError('Invalid VM launch parameters')
    root_disk = {'driver': 'qcow2', 'node-name': 'rootdisk',
        'file': {'driver': 'file', 'filename': str(directory / 'overlay.qcow2')},
        'backing': {'driver': 'qcow2', 'read-only': True, 'file': {'driver': 'file', 'filename': str(base)}}}
    seed_disk = {'driver': 'raw', 'node-name': 'seed', 'read-only': True,
                 'file': {'driver': 'file', 'filename': str(directory / 'seed.iso')}}
    return ['qemu-system-x86_64', '-machine', 'q35,accel=' + accel + ',dump-guest-core=off,mem-merge=off',
        '-cpu', 'host' if accel == 'kvm' else 'max', '-m', str(spec['memory_mib']), '-smp', str(spec['vcpus']),
        '-nodefaults', '-display', 'none', '-monitor', 'none', '-serial', 'stdio', '-no-reboot',
        '-uuid', str(uuid.UUID(hex=run_id)), '-smbios', 'type=1,manufacturer=sysworkspace,product=' + spec['product'],
        '-blockdev', json.dumps(root_disk), '-device', 'virtio-blk-pci,drive=rootdisk,bootindex=1',
        '-blockdev', json.dumps(seed_disk), '-device', 'virtio-blk-pci,drive=seed',
        '-netdev', 'user,id=network,restrict=on,ipv6=off,hostfwd=tcp:127.0.0.1:' + str(port) + '-:22',
        '-device', 'virtio-net-pci,netdev=network'] + ([
            '-device', 'virtio-vga', '-device', 'virtio-keyboard-pci', '-device', 'virtio-mouse-pci'
        ] if graphics else [])  # Emulated 2D only; no GL, host renderer, input source or passthrough.


def ssh_command(directory, port, argv):
    return ['ssh', '-F', '/dev/null', '-i', str(directory / 'client-key'), '-p', str(port),
        '-oBatchMode=yes', '-oIdentitiesOnly=yes', '-oIdentityAgent=none', '-oForwardAgent=no',
        '-oPasswordAuthentication=no', '-oKbdInteractiveAuthentication=no', '-oStrictHostKeyChecking=yes',
        '-oUserKnownHostsFile=' + json.dumps(str(directory / 'known-hosts'), ensure_ascii=False), '-oGlobalKnownHostsFile=/dev/null',
        '-oConnectTimeout=5', '-oConnectionAttempts=1', '-oControlMaster=no',
        'fedora@127.0.0.1', shlex.join(argv)]


def process_stamp(pid, run_id, expected_start=None):
    """Identify only our QEMU process; a reused/foreign PID is never a cleanup target."""
    if not isinstance(pid, int) or isinstance(pid, bool) or pid < 2 or not re.fullmatch('[a-f0-9]{32}', run_id):
        raise ValueError('Invalid test process identity')
    directory = PROC / str(pid)
    try:
        if directory.stat().st_uid != os.getuid():
            raise ValueError('VM process belongs to another account')
        fields = (directory / 'stat').read_text().rpartition(')')[2].split()
        if fields[0] == 'Z':
            return None
        executable = shutil.which('qemu-system-x86_64')
        if executable is None or (directory / 'exe').resolve() != Path(executable).resolve():
            raise ValueError('PID is not the test QEMU executable')
        argv = (directory / 'cmdline').read_bytes().decode().rstrip('\0').split('\0')
        if argv.count('-uuid') != 1 or argv[argv.index('-uuid') + 1] != str(uuid.UUID(hex=run_id)):
            raise ValueError('PID does not match this VM run UUID')
        start = fields[19]
        if expected_start is not None and start != expected_start:
            raise ValueError('PID was reused after the recorded QEMU launch')
        return start
    except FileNotFoundError:
        return None
    except IndexError as error:
        raise ValueError('Incomplete process identity; cleanup refused') from error
