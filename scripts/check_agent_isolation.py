"""Read-only, deliberately limited Docker/credential-canary preflight (#33)."""

import argparse
import datetime as dt
import grp
import json
import os
from pathlib import Path
import stat

ADMIN_GROUPS = ('docker', 'wheel', 'sudo')
ROOTFUL_SOCKETS = ('/run/docker.sock', '/var/run/docker.sock')
LIMITATIONS = (
    'No isolation certification: verify the actual pilot identity and operator-owned canary independently.',
    'Only conventional local socket paths and Unix access metadata are checked; no daemon is contacted.',
    'No sudo/polkit rules, capabilities, inherited descriptors, other endpoints, credential stores or builds tested.',
    'Observations are point-in-time and do not guarantee subsequent access decisions.',
)


def identity():
    """Check real, effective and saved IDs rather than only the effective UID."""
    complete = True
    try:
        # Keep identifiers private; only report whether an administrative ID is present.
        uids = set(os.getresuid())
    except (AttributeError, OSError):
        uids = None
        complete = False
    gids = set()
    for source in ('getresgid', 'getgroups'):
        try:
            gids.update(getattr(os, source)())
        except (AttributeError, OSError):
            complete = False
    groups = []
    if 0 in gids:
        groups.append('root')
    for name in ADMIN_GROUPS:
        try:
            if grp.getgrnam(name).gr_gid in gids:
                groups.append(name)
        except KeyError:
            continue
        except OSError:
            complete = False
    return dict(root_identity=None if uids is None else 0 in uids,
                administrative_groups=groups, complete=complete), uids


def access(path, mode):
    """False is an observed denial, not proof the path exists."""
    try:
        return os.access(path, mode, effective_ids=True)
    except (NotImplementedError, OSError, TypeError, ValueError):
        return None


def socket_state(path):
    # /var/run commonly aliases /run; stat is metadata only, never connect.
    try:
        st = os.stat(path)
    except FileNotFoundError:
        return 'not-visible-or-missing'
    except OSError:
        return 'unverified'
    if not stat.S_ISSOCK(st.st_mode):
        return 'not-a-socket'
    writable = access(path, os.W_OK)
    return 'unverified' if writable is None else 'writable' if writable else 'not-writable'


def canary_state(canary, uids):
    """Reject missing, non-regular, self-owned or replaceable test fixtures."""
    try:
        st = canary.lstat()
    except FileNotFoundError:
        return 'not-visible-or-missing', None
    except PermissionError:
        # The operator may have intentionally blocked traversal. This is
        # inconclusive without an independent existence and identity receipt.
        return 'not-visible', None
    except OSError:
        return 'unverified', None
    if not stat.S_ISREG(st.st_mode):
        # Never follow a final-component symlink or accept devices/FIFOs.
        return 'invalid-fixture', None
    readable = access(canary, os.R_OK)
    if readable is True:
        return 'readable', True
    writable = access(canary, os.W_OK)
    parent_writable = access(canary.parent, os.W_OK)
    if (uids is not None and st.st_uid in uids) or writable is True or parent_writable is True:
        return 'invalid-fixture', readable
    if None in (readable, writable, parent_writable) or uids is None:
        return 'unverified', readable
    return 'not-readable-observed', False


def check(canary):
    identity_result, uids = identity()
    sockets = {path: socket_state(path) for path in ROOTFUL_SOCKETS}
    canary, readable = canary_state(Path(canary), uids)
    findings, unknown = [], []
    if identity_result['root_identity']:
        findings.append('root-identity')
    if identity_result['administrative_groups']:
        findings.append('administrative-groups')
    if not identity_result['complete']:
        unknown.append('identity-incomplete')
    if 'writable' in sockets.values():
        findings.append('rootful-socket-writable')
    if any(value not in ('writable', 'not-writable') for value in sockets.values()):
        unknown.append('rootful-socket-evidence-incomplete')
    if canary == 'readable':
        findings.append('canary-readable')
    elif canary == 'invalid-fixture':
        findings.append('invalid-canary-fixture')
    elif canary != 'not-readable-observed':
        unknown.append('canary-evidence-incomplete')
    verdict = 'attention' if findings else 'incomplete' if unknown else 'no-current-findings'
    return dict(schema=1, captured_at=dt.datetime.now(dt.timezone.utc).isoformat(),
                preflight=verdict, isolation='not-assessed',
                complete_in_supported_scope=not unknown and canary != 'invalid-fixture',
                root_identity=identity_result['root_identity'],
                administrative_groups=identity_result['administrative_groups'],
                rootful_sockets=sockets, canary_state=canary, operator_canary_readable=readable,
                findings=findings, unknown=unknown, limitations=list(LIMITATIONS))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--operator-canary', type=Path, required=True,
                        help='Existing harmless operator-only regular file; no contents are read')
    args = parser.parse_args()
    if not args.operator_canary.is_absolute() or '..' in args.operator_canary.parts:
        parser.error('canary must be an absolute path without parent traversal')
    result = check(args.operator_canary)
    print(json.dumps(result, indent=2))
    return {'no-current-findings': 0, 'attention': 1, 'incomplete': 2}[result['preflight']]


if __name__ == '__main__':
    raise SystemExit(main())
