"""Pinned supervisor. The unprivileged launcher supplies the verified CIL bytes, never paths."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import select
import signal
import subprocess
import sys
import time

MODULE = 'px13_cuda'
PRIORITY = '400'
DIGEST = '12be64ce043aaa0f6924bb79472b5ed51c7d535b7f78bbeb7c2a8a516708d3ee'
STAGE = Path('/run/px13-cuda-transaction')
SAFE_ENV = {'PATH': '/usr/sbin:/usr/bin', 'LANG': 'C', 'HOME': '/root'}


def command(args):
    return subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, check=True, timeout=90,
                          cwd='/', env=SAFE_ENV, start_new_session=True).stdout


def module_priorities():
    listing = command(['/usr/bin/semodule', '-lfull'])
    rows = [line.split() for line in listing.splitlines() if line.strip()]
    if not rows or any(len(row) < 3 or not row[0].isdigit() for row in rows):
        raise ValueError('Unrecognised semodule listing')
    return [row[0] for row in rows if row[1] == MODULE]


class PolicyConflict(RuntimeError):
    pass


def lib_result(ret):
    code = ret[0] if isinstance(ret, (list, tuple)) else ret
    if code < 0:
        raise RuntimeError('libsemanage operation failed')
    return ret


def update_locked(api, handle, kind, path):
    """Caller owns the libsemanage write transaction through the subsequent commit."""
    _, entries, count = lib_result(api.semanage_module_list_all(handle))
    matches = []
    for i in range(count):
        info = api.semanage_module_list_nth(entries, i)
        if lib_result(api.semanage_module_info_get_name(handle, info))[1] == MODULE:
            matches.append((lib_result(api.semanage_module_info_get_priority(handle, info))[1],
                            lib_result(api.semanage_module_info_get_lang_ext(handle, info))[1]))
    if kind == 'install':
        if matches:
            raise PolicyConflict('pre-existing module detected inside the store transaction')
        lib_result(api.semanage_set_default_priority(handle, int(PRIORITY)))
        lib_result(api.semanage_module_install_file(handle, str(path)))
        return
    if matches != [(int(PRIORITY), 'cil')]:
        raise PolicyConflict('module disappeared or its priority or source format changed')
    _, key = lib_result(api.semanage_module_key_create(handle))
    try:
        lib_result(api.semanage_module_key_set_name(handle, key, MODULE))
        lib_result(api.semanage_module_key_set_priority(handle, key, int(PRIORITY)))
        checksum = lib_result(api.semanage_module_compute_checksum(handle, key, 0))[1]
        enabled = lib_result(api.semanage_module_get_enabled(handle, key))[1]
        if checksum != 'sha256:' + DIGEST or enabled != 1:
            raise PolicyConflict('module changed during trial; preserving the current entry')
        if kind == 'remove':
            lib_result(api.semanage_module_remove_key(handle, key))
    finally:
        api.semanage_module_key_destroy(handle, key)


def change_module(kind, path):
    # -I -S avoids executing site customizations. Import only Fedora's fixed system bindings.
    system_bindings = '/usr/lib64/python%d.%d/site-packages' % sys.version_info[:2]
    if system_bindings not in sys.path:
        sys.path.append(system_bindings)
    import semanage as api
    handle = api.semanage_handle_create()
    if not handle:
        raise RuntimeError('cannot create libsemanage handle')
    try:
        lib_result(api.semanage_connect(handle))
        lib_result(api.semanage_begin_transaction(handle))
        update_locked(api, handle, kind, path)
        if kind != 'verify':
            lib_result(api.semanage_commit(handle))
    finally:
        if api.semanage_is_connected(handle):
            api.semanage_disconnect(handle)
        api.semanage_handle_destroy(handle)


def check_global_state():
    fs = Path('/sys/fs/selinux')
    if (fs / 'enforce').read_text().strip() != '1':
        raise ValueError('Expected SELinux Enforcing')
    for name, expected in [('container_use_devices', 0), ('container_use_xserver_devices', 0),
                           ('container_use_dri_devices', 1)]:
        if (fs / 'booleans' / name).read_text().split() != [str(expected)] * 2:
            raise ValueError('Unexpected active or pending SELinux boolean')


def receive(deadline, interrupted):
    data = b''
    while time.monotonic() < deadline and not interrupted():
        if select.select([0], [], [], min(0.25, max(0, deadline - time.monotonic())))[0]:
            chunk = os.read(0, 96 - len(data))
            if not chunk:
                raise EOFError('controller disconnected')
            data += chunk
            if data.endswith(b'\n'):
                return data[:-1].decode('ascii')
            if len(data) >= 96:
                raise ValueError('invalid verdict length')
    raise TimeoutError('interrupted or timed out')


def emit(event):
    print(json.dumps(event, separators=(',', ':')), flush=True)


def transact(mode, path, priorities, execute, check, read, send, interrupted):
    result = {'event': 'finished', 'outcome': 'aborted_before_install', 'verified': False}
    own = False
    committed = False
    try:
        check()
        if priorities():
            raise ValueError('module already present at one or more priorities')
        if interrupted():
            raise InterruptedError('cancelled')
        own = True  # Recheck the store even when semodule reports an installation failure.
        try:
            execute('install', path)
        except PolicyConflict:
            own = False
            raise
        if priorities() != [PRIORITY]:
            raise RuntimeError('unexpected module state after install')
        check()
        send({'event': 'ready'})
        deadline = time.monotonic() + 150
        verdict = read(deadline, interrupted)
        match = re.fullmatch(r'PASS ([a-f0-9]{64})', verdict)
        if not match:
            raise ValueError('missing successful functional result')
        result.update(verified=True, proof_sha256=match[1])
        check()
        if mode == 'keep':
            send({'event': 'confirm_keep', 'proof_sha256': match[1]})
            if read(deadline, interrupted) != 'COMMIT ' + match[1] or interrupted():
                raise ValueError('missing final adoption acknowledgement')
            execute('verify', path)
            if interrupted():
                raise InterruptedError('cancelled')
            committed = True
            result['outcome'] = 'kept'
    except Exception as exc:
        result['reason'] = str(exc)[:200]
    finally:
        if own and not committed:
            result['outcome'] = 'rollback_unverified'
            try:
                if PRIORITY in priorities():
                    execute('remove', path)
                if priorities():
                    raise RuntimeError('module still present after rollback')
                check()
                result['outcome'] = 'removed'
            except PolicyConflict as exc:
                result.update(outcome='rollback_conflict', rollback_error=str(exc))
            except Exception as exc:
                result['rollback_error'] = str(exc)[:200]
    return result


def main():
    if os.geteuid() != 0 or not os.environ.get('SUDO_UID', '').isdigit() or os.environ['SUDO_UID'] == '0':
        raise SystemExit('Requires sudo from the unprivileged station account')
    mode, encoded = sys.argv[1:]
    if mode not in ('keep', 'remove') or len(encoded) > 4096:
        raise SystemExit('Invalid transaction arguments')
    data = base64.b64decode(encoded, validate=True)
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise SystemExit('CIL hash mismatch')
    os.chdir('/')
    os.umask(0o077)
    interrupted = []
    for sig in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT, signal.SIGQUIT):
        signal.signal(sig, lambda number, frame: interrupted.append(number))
    STAGE.mkdir(mode=0o700)  # O_EXCL equivalent for this root-owned name, concurrent attempts stop.
    path = STAGE / (MODULE + '.cil')
    try:
        path.write_bytes(data)
        result = transact(mode, path, module_priorities, change_module, check_global_state,
                          receive, emit, lambda: bool(interrupted))
    finally:
        path.unlink(missing_ok=True)
        STAGE.rmdir()
    result.update(mode=mode, cil_sha256=DIGEST)
    try:
        command(['/usr/bin/logger', '-t', 'px13-cuda-transaction', '--', json.dumps(result)])
    finally:
        try:
            emit(result)
        except BrokenPipeError:
            pass
    return 0 if result.get('verified') and result['outcome'] in ('removed', 'kept') and 'reason' not in result else 1


if __name__ == '__main__':
    raise SystemExit(main())
