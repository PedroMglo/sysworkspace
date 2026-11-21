#!/usr/bin/env python3
"""Run one reversible, interactive PX13 CUDA policy trial in the owner's local session."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

SOURCES = Path(__file__).resolve().parent
HASHES = {
    'px13_cuda.cil': '12be64ce043aaa0f6924bb79472b5ed51c7d535b7f78bbeb7c2a8a516708d3ee',
    'run.py': 'a1317cd8299d9364052ba32b8dd14359f011dd9a82ace0661be26b8cabc5b8ee',
    'check.c': '229766e8c723a68ca5c85b3e2f02e49ac6bf5b33a6e33b9f06819f0fcf31a171',
    'increment.ptx': '23ef08cec061e4be56b9aabf7997a05a20fdc5ea07cf2dbb78f4228602fd6e4d',
    'nodes.c': '88de4ec51f6e4b5106d16f05046e34beb24f17bd4ad09d599907575b44a23f50',
    'verify-policy.py': '3c176c28e80055d129df5d0bfd5b0c085423945c809f86e2b4e1927adf39f333',
    'transaction_supervisor.py': 'b496738930f9f10988cd541fefea53a92263adb56455c639c7d6763954978f23',
}


def checked(name):
    data = (SOURCES / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != HASHES[name]:
        raise ValueError('Reviewed file hash mismatch: ' + name)
    return data


def root_command(mode, cil):
    # sudo sees an immutable argv and a trusted system interpreter. The root process
    # reads no code, config, Python module or path from the caller's checkout.
    supervisor = base64.b64encode(checked('transaction_supervisor.py')).decode()
    bootstrap = ('import base64,hashlib,sys\n'
                 'src=base64.b64decode(sys.argv.pop(1),validate=True)\n'
                 f'if hashlib.sha256(src).hexdigest()!="{HASHES["transaction_supervisor.py"]}": '
                 'raise SystemExit("Supervisor hash mismatch")\n'
                 'exec(compile(src,"<reviewed-px13-supervisor>","exec"))')
    return ['/usr/bin/sudo', '--', '/usr/bin/python3', '-ISB', '-c', bootstrap, supervisor,
            mode, base64.b64encode(cil).decode()]


def proof(files, receipt):
    with (receipt / 'run.json').open('wb') as output, (receipt / 'run.stderr').open('wb') as errs:
        job = subprocess.Popen(['/usr/bin/python3', '-IB', files / 'run.py', '--opt-in'],
                               stdin=subprocess.DEVNULL, stdout=output, stderr=errs, start_new_session=True)
        try:
            code = job.wait(timeout=95)
        finally:
            if job.poll() is None:
                os.killpg(job.pid, signal.SIGINT)
                try:
                    job.wait(timeout=12)
                except subprocess.TimeoutExpired:
                    os.killpg(job.pid, signal.SIGKILL)
                    job.wait()
    if code:
        return None
    data = (receipt / 'run.json').read_bytes()
    if json.loads(data).get('passed') is not True:
        return None
    return hashlib.sha256(data).hexdigest()


def send(link, message):
    link.stdin.write(message + '\n')
    link.stdin.flush()


def event(link):
    line = link.stdout.readline(2049)
    if len(line) > 2048 or not line:
        raise RuntimeError('Supervisor disconnected. Check the transaction journal.')
    return json.loads(line)


def transact(files, receipt, mode):
    args = root_command(mode, (files / 'px13_cuda.cil').read_bytes())
    # The sudo prompt uses its controlling terminal. The pipes carry only the protocol.
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as link:
        try:
            first = event(link)
            if first.get('event') == 'ready':
                checksum = proof(files, receipt)
                send(link, 'PASS ' + checksum if checksum else 'FAIL')
                final = event(link)
                if final.get('event') == 'confirm_keep':
                    if mode != 'keep' or not checksum or final.get('proof_sha256') != checksum:
                        raise RuntimeError('Unexpected adoption acknowledgement')
                    send(link, 'COMMIT ' + checksum)
                    final = event(link)
            else:
                final = first
            if final.get('event') != 'finished':
                raise RuntimeError('Missing final receipt')
            (receipt / 'transaction.json').write_text(json.dumps(final, indent=2) + '\n')
            print(json.dumps(final, ensure_ascii=False), flush=True)
        finally:
            # EOF orders the privileged supervisor to roll back on client failure/cancellation.
            link.stdin.close()
        return link.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--keep-on-success', action='store_true', help='adopt only after every live check passes')
    args = parser.parse_args()
    if os.geteuid() == 0 or not os.environ.get('XDG_RUNTIME_DIR') or not sys.stdin.isatty():
        parser.error('Use an unprivileged terminal in the owner’s local session')
    if Path('/sys/class/power_supply/AC0/online').read_text().strip() != '1':
        parser.error('Connect AC for this trial')
    os.umask(0o077)
    for sig in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(sig, lambda number, frame: sys.exit(128 + number))
    evidence = SOURCES.parents[2] / 'local/cuda-container-check'
    evidence.mkdir(parents=True, exist_ok=True)
    receipt = Path(tempfile.mkdtemp(prefix='trial-', dir=evidence))
    print(f'Recibo privado em {receipt}', flush=True)
    with tempfile.TemporaryDirectory(prefix='px13-checked-sources-') as tmp:
        files = Path(tmp)
        for name in HASHES:
            if name != 'transaction_supervisor.py':
                (files / name).write_bytes(checked(name))
        with (receipt / 'offline.json').open('wb') as output:
            subprocess.run(['/usr/bin/python3', '-IB', files / 'verify-policy.py'],
                           stdin=subprocess.DEVNULL, stdout=output, check=True, timeout=60)
        return transact(files, receipt, 'keep' if args.keep_on_success else 'remove')


if __name__ == '__main__':
    raise SystemExit(main())
