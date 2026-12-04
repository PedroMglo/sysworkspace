"""Explicit, short eBPF open-event sampling using the installed BCC tool."""
import json
import os
from pathlib import Path
import re
import time

from .common import command, write_json
from .discovery import io_delta, mount_namespace, process_snapshot

ROW = re.compile(r'^(\d+(?:\.\d+)?)\s+(\d+)\s+(\d+)\s+(.{16})\s+(-?\d+)\s+(\d+)\s+([0-7]+)\s+(\S+)\s+(.*)$')


def parse(text, max_events=10000, max_json_bytes=6_000_000):
    events, unparsed, omitted, used = [], 0, 0, 0
    for line in text.splitlines():
        if not line.strip() or line.startswith('TIME(s)'):
            continue
        match = ROW.match(line)
        if not match:
            unparsed += 1
            continue
        timestamp, uid, pid, comm, fd, error, flags, mode, path = match.groups()
        number = int(flags, 8)
        event = {'relative_seconds': float(timestamp), 'uid': int(uid), 'pid': int(pid),
                 'comm': comm.strip(), 'fd': int(fd), 'errno': int(error), 'flags': number,
                 'path': path, 'operation': 'open', 'write_capable': number & os.O_ACCMODE in (os.O_WRONLY, os.O_RDWR),
                 'succeeded': int(fd) >= 0 and int(error) == 0}
        size = len(json.dumps(event).encode())
        if len(events) >= max_events or used + size > max_json_bytes:
            omitted += 1
            continue
        used += size
        events.append(event)
    return {'events': events, 'unparsed_lines': unparsed, 'omitted_by_retention_limit': omitted}


def sample(state, spec, seconds=10):
    if not 1 <= seconds <= 30:
        raise ValueError('trace duration must be between 1 and 30 seconds')
    tool = Path('/usr/share/bcc/tools/opensnoop')
    if not tool.is_file():
        raise ValueError('optional bcc-tools opensnoop is unavailable; no automatic installation')
    started = time.monotonic()
    before = process_snapshot(spec)
    # Native authentication is explicit here, never in the background timers.
    # Root timeout and rlimits remain effective even if the caller exits.
    argv = ['pkexec', '--disable-internal-agent', '/usr/bin/timeout', '--signal=INT', '--kill-after=3s',
            str(seconds + 10) + 's', '/usr/bin/prlimit', '--fsize=8388608:8388608', '--core=0:0',
            '--cpu=45:45', '--', '/usr/bin/python3', '-u', str(tool), '-u', str(os.getuid()),
            '-d', str(seconds), '-T', '-U', '-e', '-F', '-b', '8', '-f', 'O_WRONLY', '-f', 'O_RDWR']
    probe = command(argv, timeout=55, limit=8_000_000)
    after = process_snapshot(spec)
    parsed = parse(probe.get('stdout', ''))
    prior = {r['pid']: r for r in before['processes']}
    current = {r['pid']: r for r in after['processes']}
    for event in parsed['events']:
        one, two = prior.get(event['pid']), current.get(event['pid'])
        stable = bool(one and two and one['start_ticks'] == two['start_ticks'])
        event['start_ticks'] = one['start_ticks'] if stable else None
        event['mount_namespace'] = one.get('ns/mnt') if stable else None
        event['pid_identity_verified'] = stable
    report = {'schema': 1, 'timestamp': time.time(), 'collector': 'native-bcc-opensnoop',
              'uid_filter': os.getuid(), 'requested_seconds': seconds,
              'elapsed_seconds_including_authentication': time.monotonic() - started,
              'native_probe': {k: v for k, v in probe.items() if k != 'stdout'},
              'mount_namespaces': mount_namespace(before['processes']),
              'io_activity': io_delta(before, after), **parsed,
              'limits': ['open-for-write is an operation/capability, not proof of bytes subsequently written',
                         'process write_bytes measures IO separately from net storage growth',
                         'short-lived PID/starttime/namespace attribution may remain unknown',
                         'perf ring loss is possible; this bounded trace is not an exhaustive audit',
                         '10,000 events / 6 MB structured events; root output 8 MiB / CPU 45s / duration <=30s',
                         'no file bodies, buffers, network payloads or credentials are captured']}
    write_json(state / 'latest-trace.json', report)
    return report
