"""Scenario-only signed PAM prerequisites; DNF runs solely in the guarded guest."""
import argparse
import json
from pathlib import Path
import re
import stat
import sys

import vm_common as vm
import vm_runtime as runtime
import vm_guest_packages as bundle

NAMES = ('libcbor', 'libfido2', 'pam-u2f', 'pamtester')
JOURNAL = Path('/var/lib/sysworkspace-rebuild/authentication-packages.json')
MODULE = Path('/usr/lib64/security/pam_u2f.so')
CACHE = 'authentication'
STAGING = 'authentication-rpms'
MANIFEST = 'authentication-packages.json'
records = bundle.records
inventory = bundle.inventory
expected = bundle.expected
artifact_identity = bundle.artifact_identity
protect = bundle.protect
unchanged_base = bundle.unchanged_base
PACKAGE = bundle.PACKAGE
EVRA = bundle.EVRA


def packages(root=vm.ROOT):
    data = json.loads(vm.safe(root / 'automation/testing' / MANIFEST).read_text())
    if (not isinstance(data, dict) or set(data) != {'schema', 'packages'}
            or type(data['schema']) is not int or data['schema'] != 1
            or not isinstance(data['packages'], list) or len(data['packages']) != len(NAMES)):
        raise ValueError('Invalid authentication prerequisite manifest')
    for name, value in zip(NAMES, data['packages']):
        if (not isinstance(value, dict)
                or set(value) != {'name', 'evra', 'filename', 'url', 'size', 'sha256'}
                or value['name'] != name or not isinstance(value['evra'], str)
                or not re.fullmatch(r'0:[0-9A-Za-z._+~-]+\.fc44\.x86_64', value['evra'])
                or value['filename'] != name + '-' + value['evra'][2:] + '.rpm'
                or value['url'] != 'https://dl.fedoraproject.org/pub/fedora/linux/releases/44/Everything/x86_64/os/Packages/'
                                  + name[0] + '/' + value['filename']
                or type(value['size']) is not int or not 1 <= value['size'] <= 10 * 1024 * 1024
                or not isinstance(value['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', value['sha256'])):
            raise ValueError('Unpinned or unsupported authentication prerequisite RPM')
    return data['packages']


def prepare(root, cache, download=False):
    return bundle.prepare(sys.modules[__name__], root, cache, download)


def checkpoint(run_id, values):
    return bundle.checkpoint(sys.modules[__name__], run_id, values)


def save(data):
    return bundle.save(sys.modules[__name__], data)


def install(run_id):
    return bundle.install(sys.modules[__name__], run_id)


def module_check(run_id):
    import vm_guest as guest
    guest.guard(run_id, root_phase=True)
    vm.safe(MODULE)
    info = MODULE.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022 or info.st_size > 4 * 1024 * 1024:
        raise ValueError('Unsupported guest PAM module')
    rows = guest.execute(['/usr/bin/rpm', *runtime.RPM_OPTIONS, '-q', '--qf',
                          'A\t%{FILEDIGESTALGO}\n[F\t%{FILENAMES}\t%{FILEDIGESTS}\n]',
                          'pam-u2f.x86_64']).splitlines()
    expected_hashes = [fields[2] for row in rows if len(fields := row.split('\t')) == 3
                       and fields[:2] == ['F', str(MODULE)]]
    if (not rows or rows[0] != 'A\t8' or len(expected_hashes) != 1
            or not re.fullmatch('[0-9a-f]{64}', expected_hashes[0])):
        raise ValueError('Guest PAM module digest metadata unavailable')
    runtime.verified_bytes(MODULE, dict(size=info.st_size, sha256=expected_hashes[0]))
    # Load/resolve symbols in an isolated child, never invoke a PAM entry point.
    guest.execute(['/usr/bin/python3', '-I', '-c',
        'import ctypes,os; m=ctypes.CDLL("/usr/lib64/security/pam_u2f.so", mode=os.RTLD_NOW|os.RTLD_LOCAL); '
        'assert m.pam_sm_authenticate and m.pam_sm_setcred'])
    guest.execute(['matchpathcon', '-V', str(MODULE)])
    return dict(module_available=True, rpm_digest_matches=True, native_loader_resolved_symbols=True,
                selinux_default_label_valid=True, pam_authentication_invoked=False,
                enrollment_or_real_token_used=False)


def rollback(run_id):
    return bundle.rollback(sys.modules[__name__], run_id)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('action', choices=('install', 'rollback', 'check-module'))
    args = parser.parse_args()
    action = {'install': install, 'rollback': rollback, 'check-module': module_check}[args.action]
    print(json.dumps(action(args.run_id)))


if __name__ == '__main__':
    main()
