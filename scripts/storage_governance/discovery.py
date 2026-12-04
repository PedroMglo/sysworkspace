"""Native storage/project metadata; no file bodies, full argv or secret env dumps."""
from collections import deque
import json
import os
from pathlib import Path
import re
import time

from .common import command, contains
from . import mounts
from .policy import PATH_ENV, overrides, project_policy

PRUNE = {'.build', '.git', '.venv', 'venv', 'node_modules', 'target', 'vendor',
         '__pycache__', 'graphify-out', '.cache', '.pif', '.codex', '.aws', '.agents'}
RUNTIME_PATH_ENV = set(PATH_ENV) | {'VIRTUAL_ENV', 'CONDA_PREFIX', 'TMPDIR',
                                 'MESA_SHADER_CACHE_DIR', 'CUDA_CACHE_PATH', 'TORCH_HOME',
                                 'HF_HOME', 'OLLAMA_MODELS', 'SCCACHE_DIR', 'PIF_HOME',
                                 'CARGO_BUILD_BUILD_DIR', 'PYTHONPYCACHEPREFIX',
                                 'STHOMEDIR', 'STCONFDIR', 'STDATADIR'}


def path_environment(raw):
    """Keep selected absolute path values; discard credentials and all other keys."""
    output = {}
    for pair in raw.split(b'\0'):
        key, separator, value = pair.partition(b'=')
        name = key.decode(errors='replace')
        if separator and name in RUNTIME_PATH_ENV and value.startswith(b'/'):
            output[name] = value.decode(errors='replace')
    return output


def mount_namespace(rows, proc=Path('/proc')):
    """One read per visible mount namespace; do not retain network sources/options."""
    output = {}
    own = os.readlink('/proc/self/ns/mnt')
    for process in rows:
        namespace = process.get('ns/mnt')
        if not namespace or namespace in output:
            continue
        pid = 'self' if namespace == own else str(process['pid'])
        try:
            data = (proc / pid / 'mountinfo').read_text()
            mounts_in_ns = []
            for line in data.splitlines():
                first, second = line.split(' - ', 1)
                fields, fs = first.split(), second.split()
                target = re.sub(r'\\([0-7]{3})', lambda m: chr(int(m.group(1), 8)), fields[4])
                row = {'target': target, 'maj:min': fields[2], 'fstype': fs[0]}
                if fs[0] == 'overlay':
                    for option in fs[2].split(','):
                        if option.startswith('upperdir=/'):
                            row['upperdir'] = option.removeprefix('upperdir=')
                mounts_in_ns.append(row)
            output[namespace] = {'ok': True, 'mounts': mounts_in_ns}
        except (OSError, ValueError, IndexError):
            output[namespace] = {'ok': False, 'reason': 'namespace-unavailable-or-process-exited'}
    return output


def lexical_mount(path, rows):
    """Container paths must not be resolved using the host's symlinks."""
    matches = [r for r in rows if path == r['target'] or path.startswith(r['target'].rstrip('/') + '/')]
    return max(matches, key=lambda r: len(r['target'])) if matches else None


def projects(roots, depth=3, limit=200):
    found, errors = [], []
    queue = deque((Path(p), 0) for p in roots)
    visited = 0
    seen = set()
    links = []
    while queue and len(found) < limit and visited < 3000:
        path, level = queue.popleft()
        if str(path) in seen:
            continue
        seen.add(str(path))
        visited += 1
        if path.is_symlink():
            row = {'path': str(path), 'kind': 'external-reference',
                   'resolved': str(path.resolve()), 'followed': False}
            (found if path.is_dir() else links).append(row)
            continue
        if not path.is_dir():
            continue
        if level > 0 and path.is_mount():
            links.append({'path': str(path), 'kind': 'mounted-filesystem-reference',
                          'resolved': str(path.resolve()), 'followed': False})
            continue
        if os.path.lexists(path / '.git'):
            result = command(['git', '--no-optional-locks', '-c', 'core.fsmonitor=false',
                              '-C', str(path), 'worktree', 'list', '--porcelain'], timeout=10)
            # Only worktree paths, HEAD and branches, never remotes/credentials.
            worktrees = []
            if result['ok']:
                for block in result['stdout'].strip().split('\n\n'):
                    worktrees.append(dict(line.split(' ', 1) if ' ' in line else (line, True)
                                          for line in block.splitlines()))
            found.append({'path': str(path), 'kind': 'git', 'worktrees': worktrees,
                          'worktree_probe_ok': result['ok']})
            continue
        if level < depth:
            try:
                with os.scandir(path) as entries:
                    for entry in entries:
                        if entry.name not in PRUNE and not entry.name.startswith('.'):
                            if entry.is_dir(follow_symlinks=False) or entry.is_symlink():
                                queue.append((Path(entry.path), level + 1))
            except OSError as error:
                errors.append({'path': str(path), 'error': type(error).__name__})
    return {'projects': found, 'references': links, 'errors': errors, 'complete': not queue, 'visited': visited}


def resource(row, mount_rows, measure=False):
    path = Path(row['path'])
    result = dict(row, resolved=str(path.resolve()), exists=path.exists(),
                  symlink=path.is_symlink(), accounted_bytes=None, recoverable_bytes=None)
    result['filesystem'] = mounts.for_path(path, mount_rows)
    if row['placement'] == 'external':
        fs = result['filesystem'] or {}
        if fs.get('target') != '/mnt/sdisk-ssd-ext' or fs.get('fstype') != 'ext4':
            result.update(available=False, error='external-mount-unavailable')
            return result
    result['available'] = path.exists()
    if measure and path.exists() and not path.is_symlink():
        probe = command(['du', '-x', '-B1', '-s', '--', str(path)], timeout=90)
        if probe['ok']:
            result['accounted_bytes'] = int(probe['stdout'].split()[0])
        else:
            result['measurement_error'] = {k: v for k, v in probe.items() if k != 'stdout'}
    return result


def critical_paths(paths, mount_rows):
    result = []
    expanded = set(paths)
    # Resolve links beneath critical roots as well as the root itself. A local
    # ~/.config with an external Code child is still an offline dependency.
    for value in paths:
        root = Path(value)
        if root.is_dir() and not root.is_symlink():
            try:
                with os.scandir(root) as children:
                    for child in children:
                        if child.is_symlink():
                            expanded.add(child.path)
            except OSError:
                pass
    for value in sorted(expanded):
        path = Path(value)
        fs = mounts.for_path(path, mount_rows)
        retained = ('.broken-backup-' in path.name or path.name.endswith('.external-ssd-link')
                    or path.name.startswith('.Code.internal-'))
        declared_external = contains('/mnt/sdisk-ssd-ext', path.resolve())
        internal = mounts.for_path(Path.home(), mount_rows)
        # Missing cache is allowed; its closest existing parent's FS still matters.
        result.append({'path': value, 'resolved': str(path.resolve()),
                       'exists': path.exists(), 'symlink': path.is_symlink(),
                       'role': 'retained-recovery-reference' if retained else 'active-path',
                       'filesystem': fs,
                       'external_dependency': bool(not retained and (declared_external or (fs and internal
                                                   and fs.get('maj:min') != internal.get('maj:min')
                                                   and fs.get('fstype') != 'tmpfs')))})
    for name, value in overrides().items():
        fs = mounts.for_path(value, mount_rows)
        internal = mounts.for_path(Path.home(), mount_rows)
        result.append({'environment': name, 'path': value, 'filesystem': fs,
                       'external_dependency': bool(contains('/mnt/sdisk-ssd-ext', Path(value).resolve())
                                                   or (fs and internal and fs.get('maj:min') != internal.get('maj:min')
                                                       and fs.get('fstype') != 'tmpfs'))})
    return result


def process_snapshot(spec, proc=Path('/proc')):
    rows, errors = [], 0
    candidates = sorted((p for p in proc.iterdir() if p.name.isdigit()), key=lambda p: int(p.name))
    for p in candidates[:spec['max_processes']]:
        try:
            fields = (p / 'stat').read_text().rsplit(')', 1)[1].split()
            item = {'pid': int(p.name), 'start_ticks': int(fields[19]),
                    'comm': (p / 'comm').read_text().strip(), 'ppid': int(fields[1])}
            for name in ('cwd', 'exe', 'ns/mnt'):
                try:
                    item[name] = os.readlink(p / name)
                except OSError:
                    pass
            try:
                # Read locally and immediately discard non-path keys. Never
                # retain the raw environment, tokens, DSNs or authentication.
                with (p / 'environ').open('rb') as stream:
                    raw = stream.read(1024 * 1024 + 1)
                if len(raw) > 1024 * 1024:
                    item['path_environment_unavailable'] = True
                else:
                    item['path_environment'] = path_environment(raw)
                del raw
            except OSError:
                item['path_environment_unavailable'] = True
            try:
                item['cgroup'] = (p / 'cgroup').read_text().strip()
                item['io'] = {k: int(v) for line in (p / 'io').read_text().splitlines()
                              for k, v in [line.split(':', 1)]}
            except OSError:
                item['io_unavailable'] = True
            fds = []
            try:
                entries = sorted((p / 'fd').iterdir(), key=lambda e: int(e.name))
                item['fds_truncated'] = len(entries) > spec['max_fds_per_process']
                for entry in entries[:spec['max_fds_per_process']]:
                    try:
                        target = os.readlink(entry)
                        if not target.startswith('/'):
                            continue
                        info = (p / 'fdinfo' / entry.name).read_text()
                        flags = re.search(r'^flags:\s+(\d+)', info, re.M)
                        mode = int(flags.group(1), 8) & os.O_ACCMODE if flags else None
                        fds.append({'path': target, 'write_open': mode in (os.O_WRONLY, os.O_RDWR)})
                    except OSError:
                        continue
                item['files'] = fds
            except OSError:
                item['fds_unavailable'] = True
            # No full environment, command line, maps, file bodies or authenticated IPC.
            rows.append(item)
        except (OSError, ValueError, IndexError):
            errors += 1
    return {'processes': rows, 'inaccessible_or_exited': errors,
            'complete': len(candidates) <= spec['max_processes']}


def io_delta(before, after):
    index = {(r['pid'], r['start_ticks']): r for r in before['processes']}
    output = []
    for row in after['processes']:
        prior = index.get((row['pid'], row['start_ticks']))
        if not prior or 'io' not in prior or 'io' not in row:
            continue
        delta = {key: row['io'].get(key, 0) - prior['io'].get(key, 0)
                 for key in ('write_bytes', 'read_bytes', 'wchar', 'cancelled_write_bytes')}
        if any(value < 0 for value in delta.values()):
            continue
        output.append(dict(pid=row['pid'], start_ticks=row['start_ticks'], comm=row['comm'],
                           cwd=row.get('cwd'), cgroup=row.get('cgroup'), **delta))
    return output


def services(user=True):
    base = ['systemctl', *(['--user'] if user else [])]
    units = command([*base, 'list-units', '--all', '--type=service,timer', '--output=json',
                     '--no-pager'], timeout=15)
    if not units['ok']:
        return {'ok': False, 'probe': units}
    rows = json.loads(units['stdout'])
    files = command([*base, 'list-unit-files', '--type=service,timer', '--output=json', '--no-pager'], timeout=15)
    selected = {r['unit'] for r in rows if not r['unit'].startswith(('session-', 'user@'))}
    states = {}
    if files['ok']:
        states = {r['unit_file']: r['state'] for r in json.loads(files['stdout'])}
        # A template is a declaration; never invent/start an instance from it.
        selected.update(name for name in states if '@.' not in name)
    props = 'Id,LoadState,FragmentPath,DropInPaths,ActiveState,SubState,Result,ExecMainStatus,MainPID,ExecMainPID,ExecMainStartTimestampMonotonic,ExecMainExitTimestampMonotonic,ControlGroup,IOReadBytes,IOWriteBytes,WorkingDirectory,ReadWritePaths,StateDirectory,CacheDirectory,LogsDirectory,RuntimeDirectory,RequiresMountsFor,Triggers,ExecStart'
    probe = command([*base, 'show', *selected, '--property=' + props], timeout=20)
    if not probe.get('stdout'):
        return {'ok': False, 'probe': {k: v for k, v in probe.items() if k != 'stdout'}}
    output = []
    for block in probe['stdout'].strip().split('\n\n'):
        row = dict(line.split('=', 1) for line in block.splitlines() if '=' in line)
        start = row.pop('ExecStart', '')
        # Retain declared paths, never the full argv (which may contain secrets).
        row['execution_paths'] = sorted(set(re.findall(r'(?:path=|argv\[\]=)(/[^\s;{}]+)', start)))
        row['scope'] = 'user' if user else 'system'
        row['unit_file_state'] = states.get(row.get('Id'))
        output.append(row)
    return {'ok': probe['ok'], 'units': output, 'unit_files_available': files['ok'],
            'probe_status': {k: v for k, v in probe.items() if k != 'stdout'},
            'templates': sorted(name for name in states if '@.' in name)}


def containers(engine):
    probe = command([engine, 'ps', '-aq'], timeout=10)
    if not probe['ok']:
        return {'ok': False, 'probe': probe}
    ids = probe['stdout'].split()[:100]
    # Templates keep Env, labels with arbitrary data, argv and secrets out of output.
    template = '{"mounts":{{json .Mounts}},"pid":{{.State.Pid}},"name":{{json .Name}}}'
    rows = []
    for identifier in ids:
        result = command([engine, 'inspect', '--format', template, identifier], timeout=10)
        detail = json.loads(result['stdout']) if result['ok'] else {}
        rows.append({'id': identifier, 'ok': result['ok'], **detail})
    usage = command([engine, 'system', 'df'], timeout=20)
    return {'ok': True, 'containers': rows, 'usage': usage, 'truncated': len(ids) == 100}


def lineage(report):
    edges = []
    resources = report['resources']
    def owners(path):
        return [r['id'] for r in resources if contains(r['resolved'], path)]
    for row in resources:
        fs = row.get('filesystem')
        if fs:
            edges.append({'from': row['path'], 'to': fs['target'], 'relation': 'resolves-on', 'evidence': 'findmnt'})
            edges.append({'from': fs['target'], 'to': fs.get('source'), 'relation': 'mounted-from', 'evidence': 'findmnt'})
        edges.append({'from': row['owner'], 'to': row['path'], 'relation': 'policy-resource', 'evidence': 'policy-or-discovered-project'})
    for row in report['runtime']['processes']:
        pid = f"pid:{row['pid']}:{row['start_ticks']}"
        for field in ('cwd', 'exe'):
            if value := row.get(field):
                edges.append({'from': pid, 'to': value, 'relation': field, 'evidence': '/proc'})
        if row.get('cgroup'):
            edges.append({'from': row['cgroup'], 'to': pid, 'relation': 'contains-process', 'evidence': '/proc/cgroup'})
        for key, path in row.get('path_environment', {}).items():
            edges.append({'from': pid, 'to': path, 'relation': 'path-environment:' + key, 'evidence': '/proc/path-allowlist'})
        namespace = row.get('ns/mnt')
        ns = report.get('mount_namespaces', {}).get(namespace, {})
        for fd in row.get('files', []):
            # Open-for-write is an observed capability, not proof of an actual write.
            if owners(fd['path']):
                edges.append({'from': pid, 'to': fd['path'], 'relation': 'write-open' if fd['write_open'] else 'read-open', 'evidence': '/proc/fdinfo'})
            if ns.get('ok'):
                fs = lexical_mount(fd['path'].removesuffix(' (deleted)'), ns['mounts'])
                if fs and owners(fd['path']):
                    identity = namespace + ':' + fs['target']
                    edges.append({'from': fd['path'], 'to': identity, 'relation': 'resolves-in-process-namespace', 'evidence': '/proc/mountinfo'})
                    edges.append({'from': identity, 'to': 'fs-device:' + fs['maj:min'], 'relation': 'filesystem-device', 'evidence': '/proc/mountinfo'})
    for scope in report['services'].values():
        for unit in scope.get('units', []):
            for value in [unit.get('WorkingDirectory', ''), *unit['execution_paths']]:
                if value.startswith('/'):
                    edges.append({'from': unit['scope'] + ':' + unit['Id'], 'to': value,
                                  'relation': 'declares-path', 'evidence': 'systemctl-show'})
            if unit.get('ControlGroup'):
                edges.append({'from': unit['scope'] + ':' + unit['Id'], 'to': unit['ControlGroup'],
                              'relation': 'service-cgroup', 'evidence': 'systemctl-show'})
    for engine, data in report.get('containers', {}).items():
        for container in data.get('containers', []):
            identity = engine + ':' + container['id']
            for mount in container.get('mounts', []):
                if mount.get('Source'):
                    edges.append({'from': identity, 'to': mount['Source'],
                                  'relation': 'container-volume-rw' if mount.get('RW') else 'container-volume-ro',
                                  'container_destination': mount.get('Destination'), 'evidence': engine + '-inspect-filtered'})
    return edges


def audit(spec, measure=False, external=None):
    started = time.monotonic()
    fs = mounts.inventory()
    rows = fs.get('mounts', [])
    before = process_snapshot(spec)
    time.sleep(min(max(spec['sample_seconds'], 0), 10))
    after = process_snapshot(spec)
    home_usage = os.statvfs(Path.home())
    external_status = None
    if external:
        try:
            external_status = {'ok': True, 'mount': mounts.validate(external, rows)}
        except (ValueError, OSError) as error:
            external_status = {'ok': False, 'error': str(error)}
    discovered = projects(spec['project_roots'], spec['project_depth'], spec['project_limit'])
    resources = list(spec['resources'])
    known = {r['path'] for r in resources}
    for project in discovered['projects']:
        if project['path'] not in known:
            resources.append({'id': 'project:' + project['path'], 'path': project['path'],
                              'tier': 'T1', 'placement': 'internal', 'offline': True,
                              'soft_gib': 60, 'owner': 'project-owner',
                              'retention': 'Unclassified project: preserve source, worktrees, environments and data until owner review.'})
    # Do not enumerate data on an absent or different external disk. A matching
    # pathname and filesystem type alone do not identify the approved device.
    resource_rows = []
    for row in resources:
        if row['placement'] == 'external' and not (external_status or {}).get('ok'):
            resource_rows.append(dict(row, resolved=str(Path(row['path']).resolve()),
                                      available=False, error='external-identity-unverified',
                                      accounted_bytes=None, recoverable_bytes=None))
        else:
            resource_rows.append(resource(row, rows, measure))
        resource_rows[-1]['project_policy'] = project_policy(row['path'], spec)
    report = {'schema': 1, 'timestamp': time.time(),
              'boot_id': Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
              'mounts': fs, 'external_identity': external_status,
              'internal': {'total_bytes': home_usage.f_blocks * home_usage.f_frsize,
                           'free_bytes': home_usage.f_bavail * home_usage.f_frsize},
              'projects': discovered,
              'resources': resource_rows,
              'critical_paths': critical_paths(spec['critical_paths'], rows),
              'services': {'user': services(True), 'system': services(False)},
              'runtime': after, 'io_activity': io_delta(before, after),
              'mount_namespaces': mount_namespace(after['processes']),
              'io_interval_seconds': spec['sample_seconds'],
              'measurement': 'du-allocated-referenced-not-physical' if measure else 'no-recursive-size-scan',
              'limits': ['short-lived processes and closed files may be missed',
                         'write_bytes is process IO, not net growth or per-file attribution',
                         'du counts reflinks repeatedly; overlapping resource totals must not be added',
                         'no recovery or orphan conclusion from inactivity alone']}
    report['lineage'] = lineage(report)
    report['elapsed_seconds'] = time.monotonic() - started
    return report
