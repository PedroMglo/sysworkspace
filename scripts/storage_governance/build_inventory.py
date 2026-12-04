"""Bounded build topology with protected references, without declaring orphans."""
import ast
from collections import deque
import json
from itertools import islice
import os
from pathlib import Path
import time

from .common import command, contains, plain_path
from .discovery import process_snapshot

SKIP = {'.git', 'node_modules', 'registry', 'toolchains', 'site-packages',
        '__pycache__', 'vendor', '.npm', 'native-root', 'share', 'lib', 'lib64',
        'src', 'tests', 'docs', 'assets', 'dist', 'include', 'usr', '.cargo', '.rustup'}


def inspect(project, spec, measure=False, recipe=None):
    started = time.monotonic()
    project = plain_path(project)
    root = plain_path(project / '.build')
    if not root.is_dir():
        raise ValueError('project has no .build directory')
    runtime = process_snapshot(spec)
    references = []
    if recipe:
        data = json.loads(plain_path(recipe).read_text())
        def walk(value, key='recipe'):
            if isinstance(value, dict):
                for k, v in value.items():
                    walk(v, key + '.' + k)
            elif isinstance(value, list):
                for v in value:
                    walk(v, key)
            elif isinstance(value, str) and value.startswith('.build/'):
                references.append({'source': key, 'path': str(project / value), 'kind': 'release-or-source-reference'})
        walk(data)
    for process in runtime['processes']:
        for value in [process.get('cwd', ''), process.get('exe', ''),
                      *[r['path'] for r in process.get('files', [])]]:
            if value and contains(root, value):
                references.append({'source': f"pid:{process['pid']}:{process['start_ticks']}",
                                   'path': value, 'kind': 'runtime-reference'})
    git = command(['git', '--no-optional-locks', '-c', 'core.fsmonitor=false', '-C', str(project), 'worktree', 'list', '--porcelain'])
    if git['ok']:
        for line in git['stdout'].splitlines():
            if line.startswith('worktree '):
                if contains(root, line[9:]):
                    references.append({'source': 'git-worktree', 'path': line[9:], 'kind': 'worktree-reference'})
    nodes, scripts, errors = [], [], []
    queue = deque([(root, 0)])
    visited = 0
    while queue and visited < spec.get('build_directory_limit', 150000) and len(nodes) < spec.get('build_node_limit', 12000):
        parent, depth = queue.popleft()
        visited += 1
        try:
            with os.scandir(parent) as entries:
                for entry in entries:
                    path = Path(entry.path)
                    if entry.is_symlink():
                        if contains(root, path.resolve()):
                            references.append({'source': str(path), 'path': str(path.resolve()), 'kind': 'symlink-reference'})
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        if entry.name in ('target', 'release-checkpoints', 'cache', '.cache', 'profile'):
                            kind = {'target': 'cargo-target', 'release-checkpoints': 'protected-release-checkpoints',
                                    'profile': 'protected-test-profile', 'cache': 'application-cache',
                                    '.cache': 'application-cache'}[entry.name]
                            nodes.append({'path': str(path), 'kind': kind,
                                          'tier': 'T1',
                                          'proposed_tier': 'T2' if kind in ('cargo-target', 'application-cache') else 'T1',
                                          'classification_basis': 'protected until inputs, references and regeneration are reviewed; directory names alone do not authorize retirement',
                                          'recoverable_bytes': None})
                            continue
                        if entry.name not in SKIP and depth < 8:
                            queue.append((path, depth + 1))
                    elif entry.is_file(follow_symlinks=False):
                        if entry.name in ('Cargo.toml', 'SOURCE-MANIFEST.json', 'ENVIRONMENT.json', '.git'):
                            nodes.append({'path': str(path), 'kind': 'protected-source-or-build-input', 'tier': 'T1',
                                          'recoverable_bytes': None})
                        if path.suffix in ('.py', '.sh') and depth <= 3 and len(scripts) < 10000:
                            scripts.append(str(path))
        except OSError as error:
            errors.append({'path': str(parent), 'error': type(error).__name__})
    reuse = {'reflink_scripts': 0, 'target_dir_scripts': 0, 'common_lock_scripts': 0, 'sccache_scripts': 0}
    for script in scripts:
        path = Path(script)
        if path.stat().st_size > 256000:
            continue
        try:
            source = path.read_text()
            for key, token in [('reflink_scripts', '--reflink'), ('target_dir_scripts', 'CARGO_TARGET_DIR'),
                               ('common_lock_scripts', 'podman-shared-mount.lock'), ('sccache_scripts', 'sccache')]:
                reuse[key] += token in source
            if path.suffix == '.py':
                tree = ast.parse(source)
                for n in ast.walk(tree):
                    if isinstance(n, ast.Constant) and isinstance(n.value, str):
                        if n.value.startswith('.build/') or n.value.startswith(str(root) + '/'):
                            target = project / n.value if n.value.startswith('.build/') else Path(n.value)
                            references.append({'source': script, 'path': str(target), 'kind': 'static-path-literal',
                                               'resolution': 'declared literal; dynamic joins and executions still require review'})
        except (OSError, UnicodeError, SyntaxError):
            errors.append({'path': script, 'error': 'source-inspection-unavailable'})
    index = {node['path']: node for node in nodes}
    for node in nodes:
        node['references'] = []
    # Index by path ancestors, rather than a quadratic cross product of the
    # source literals and every build node (large agent trees have thousands).
    unique = {(r['source'], r['path'], r['kind']): r for r in references}
    references = list(unique.values())
    for reference in references:
        path = Path(reference['path'])
        for ancestor in (path, *path.parents):
            if str(ancestor) in index:
                index[str(ancestor)]['references'].append(reference)
        if reference['kind'] == 'worktree-reference':
            for node in nodes:
                if contains(reference['path'], node['path']):
                    node['references'].append(reference)
    for node in nodes:
        node['classification'] = ('protected' if node['references'] or node.get('proposed_tier', node['tier']) == 'T1'
                                  else 'requires-static-reference-and-owner-review')
    sizes = command(['du', '-x', '-B1', '--max-depth=1', '--', str(root)], timeout=120) if measure else None
    allocation = []
    if sizes and sizes['ok']:
        for line in sizes['stdout'].splitlines():
            size, path = line.split('\t', 1)
            allocation.append({'path': path, 'accounted_bytes': int(size), 'recoverable_bytes': None})
    return {'schema': 1, 'project': str(project), 'root': str(root), 'timestamp': time.time(),
            'nodes': nodes, 'references': references, 'build_scripts': scripts,
            'top_level_allocation': sorted(allocation, key=lambda r: r['accounted_bytes'], reverse=True),
            'complete': not queue, 'pending_roots': [str(p) for p, d in islice(queue, 15)],
            'scripts_truncated': len(scripts) >= 10000, 'reuse_mechanisms': reuse,
            'errors': errors, 'directories_visited': visited,
            'runtime_complete': runtime['complete'], 'worktree_probe_ok': git['ok'],
            'elapsed_seconds': time.monotonic() - started,
            'limitations': ['no orphan declaration from missing sampled runtime references',
                            'source snapshots and source manifests remain protected',
                            'hardlinks and BTRFS shared extents are different mechanisms',
                            'script inventory is not proof of resolved dynamic dependencies',
                            'du referenced bytes are not recoverable physical bytes']}
