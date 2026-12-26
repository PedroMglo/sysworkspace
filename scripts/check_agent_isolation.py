"""Non-mutating preflight for a separately provisioned development-agent identity.

This reports Unix identity and effective access, not Docker daemon or sudo policy.
The operator must validate actual isolation and builds separately (#33).
"""
import argparse
import grp
import json
import os
from pathlib import Path
import stat


def check(canary):
    groups = {os.getegid(), *os.getgroups()}
    administrative = []
    for name in ('root', 'docker', 'wheel', 'sudo'):
        try:
            if grp.getgrnam(name).gr_gid in groups:
                administrative.append(name)
        except KeyError:
            continue
    sockets = {}
    for path in ('/run/docker.sock', '/var/run/docker.sock'):
        try:
            st = os.stat(path)
        except FileNotFoundError:
            state = 'not-visible'
        except OSError:
            state = 'unverified'
        else:
            if not stat.S_ISSOCK(st.st_mode):
                state = 'unverified'
            else:
                state = 'writable' if os.access(path, os.W_OK, effective_ids=True) else 'not-writable'
        sockets[path] = state
    canary_access = os.access(canary, os.R_OK, effective_ids=True)
    ready = (os.geteuid() != 0 and not administrative and not canary_access
             and all(state in ('not-visible', 'not-writable') for state in sockets.values()))
    return dict(preflight='pass' if ready else 'fail', administrative_groups=administrative,
                root_identity=os.geteuid() == 0, rootful_sockets=sockets,
                operator_canary_readable=canary_access,
                limitations=['operator must verify canary exists and is protected',
                             'no daemon connection, sudo policy, alternate endpoints, inherited FDs or actual build tested'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--operator-canary', type=Path, required=True,
                        help='Existing harmless operator-only canary; no contents are read')
    args = parser.parse_args()
    if not args.operator_canary.is_absolute():
        parser.error('canary must be an absolute path')
    result = check(args.operator_canary)
    print(json.dumps(result, indent=2))
    return int(result['preflight'] != 'pass')


if __name__ == '__main__':
    raise SystemExit(main())
