#!/usr/bin/env python3
"""Link the proposed CUDA domain against a private copy of the loaded SELinux policy."""
import ctypes as ct
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import setools

POLICY = Path('/sys/fs/selinux/policy')
CANDIDATE = Path(__file__).with_name('px13_cuda.cil')
GRANTS = {'getattr', 'open', 'read', 'write', 'ioctl', 'map'}
BOOLEAN_STATE = {'container_use_devices': False, 'container_use_xserver_devices': False}
DOMAIN = 'px13_cuda.process'


def link(base, candidate, output):
    # Fedora ships the CIL compiler in libsepol even without a secilc CLI.
    lib = ct.CDLL('libsepol.so.2')
    ptr = ct.c_void_p

    def api(name, argtypes, returns):
        func = getattr(lib, name)
        func.argtypes, func.restype = argtypes, returns
        return func

    db, policy, image = ptr(), ptr(), ptr()
    size = ct.c_size_t()
    api('cil_db_init', [ct.POINTER(ptr)], None)(ct.byref(db))
    api('cil_set_mls', [ptr, ct.c_int], None)(db, 1)
    api('cil_set_policy_version', [ptr, ct.c_int], None)(db, 35)
    api('cil_set_multiple_decls', [ptr, ct.c_int], None)(db, 1)
    inputs = [p.read_bytes() for p in (base, candidate)]
    for name, data in zip((b'loaded-policy.cil', b'px13_cuda.cil'), inputs):
        if api('cil_add_file', [ptr, ct.c_char_p, ct.c_char_p, ct.c_size_t], ct.c_int)(db, name, data, len(data)):
            raise ValueError('Invalid CIL input')
    if api('cil_compile', [ptr], ct.c_int)(db):
        raise ValueError('CIL compilation failed')
    if api('cil_build_policydb', [ptr, ct.POINTER(ptr)], ct.c_int)(db, ct.byref(policy)):
        raise ValueError('CIL linkage failed')
    if api('sepol_policydb_to_image', [ptr, ptr, ct.POINTER(ptr), ct.POINTER(ct.c_size_t)],
           ct.c_int)(None, policy, ct.byref(image), ct.byref(size)):
        raise ValueError('Could not serialize alternative policy')
    output.write_bytes(ct.string_at(image, size.value))
    api('sepol_policydb_free', [ptr], None)(policy)
    api('cil_db_destroy', [ct.POINTER(ptr)], None)(ct.byref(db))
    libc = ct.CDLL(None)
    libc.free.argtypes = [ptr]
    libc.free.restype = None
    libc.free(image)


def allowed(policy, domain):
    rules = setools.TERuleQuery(policy, ruletype=['allow'], source=domain,
                                target='xserver_misc_device_t', tclass=['chr_file'])
    return {str(p) for rule in rules.results() if rule.enabled(**BOOLEAN_STATE) for p in rule.perms}


def main():
    with tempfile.TemporaryDirectory(prefix='px13-policy-') as name:
        tmp = Path(name)
        before, cil, after = tmp/'before.bin', tmp/'base.cil', tmp/'after.bin'
        original = POLICY.read_bytes()
        before.write_bytes(original)
        subprocess.run(['checkpolicy', '-b', '-C', '-M', '-o', cil, before], check=True,
                       stdout=subprocess.DEVNULL)
        link(cil, CANDIDATE, after)
        old, new = setools.SELinuxPolicy(str(before)), setools.SELinuxPolicy(str(after))
        default_before, default_after = allowed(old, 'container_t'), allowed(new, 'container_t')
        opt_in = allowed(new, DOMAIN)
        attributes = {str(a) for a in new.lookup_type(DOMAIN).attributes()}
        needed = {'domain', 'container_domain', 'svirt_sandbox_domain', 'mcs_constrained_type'}
        result = {'mode': 'offline type enforcement, conditional rules evaluated with specified booleans',
                  'loaded_policy_sha256': hashlib.sha256(original).hexdigest(),
                  'candidate_source_sha256': hashlib.sha256(CANDIDATE.read_bytes()).hexdigest(),
                  'booleans_for_comparison': BOOLEAN_STATE,
                  'default_before': sorted(default_before), 'default_after': sorted(default_after),
                  'opt_in_permissions': sorted(opt_in), 'opt_in_attributes': sorted(attributes & needed),
                  'checked_domain_present_before': any(str(t) == DOMAIN for t in old.types())}
        result['passed'] = (not result['checked_domain_present_before'] and needed <= attributes and
                            default_before == default_after and not default_after & GRANTS and
                            GRANTS == opt_in)
        print(json.dumps(result, indent=2))
        return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
