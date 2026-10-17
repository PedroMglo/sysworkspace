#!/usr/bin/env python3
"""Explicit file manifest: preview, install, capture and reversible restoration.

Never installs packages, reloads a compositor or starts/stops a service.
Python standard library only; works with an isolated target home for testing.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'manifests/files.json'
INI_GROUP = re.compile(r'\[(.+)\]')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def ini_lines(text):
    """Yield (group, key, line) for a KDE-style INI file; key is None for non-entries."""
    group = ''
    for line in text.splitlines():
        stripped = line.strip()
        header = INI_GROUP.fullmatch(stripped)
        if header:
            group = header.group(1)
            yield group, None, line
        elif '=' in stripped and not stripped.startswith(('#', ';')):
            yield group, stripped.split('=', 1)[0].strip(), line
        else:
            yield group, None, line


def ini_entries(text):
    entries = {}
    for group, key, line in ini_lines(text):
        if key is not None:
            if not group:
                raise ValueError(f'INI key outside a group: {key}')
            entries[(group, key)] = line.split('=', 1)[1].strip()
    return entries


def ini_merge(current, settings):
    """Set only the managed keys; every other line (application state) keeps its place."""
    wanted = ini_entries(settings)
    written, merged = set(), []
    for group, key, line in ini_lines(current):
        if (group, key) in wanted:
            if (group, key) in written:
                continue
            line = f'{key}={wanted[(group, key)]}'
            written.add((group, key))
        merged.append(line)
    missing = [item for item in wanted if item not in written]
    for group in dict.fromkeys(name for name, _ in missing):
        lines = [f'{key}={wanted[(name, key)]}' for name, key in missing if name == group]
        header = next((i for i, line in enumerate(merged) if line.strip() == f'[{group}]'), None)
        if header is None:
            if merged and merged[-1].strip():
                merged.append('')
            merged += [f'[{group}]', *lines]
            continue
        end = header + 1
        while end < len(merged) and not INI_GROUP.fullmatch(merged[end].strip()):
            end += 1
        while end > header + 1 and not merged[end - 1].strip():
            end -= 1
        merged[end:end] = lines
    return '\n'.join(merged) + '\n'


def ini_capture(current, settings):
    """Rewrite the reviewed fragment with live values; keys the application dropped (default) go."""
    live = ini_entries(current)
    captured = []
    for group, key, line in ini_lines(settings):
        if key is not None:
            if (group, key) not in live:
                continue
            line = f'{key}={live[(group, key)]}'
        captured.append(line)
    return '\n'.join(captured) + '\n'


def safe_path(root, relative):
    # A target nested below a symlink can escape even when root itself is not
    # a symlink (for example /tmp/alias/user). Check the entire ancestry.
    for parent in (root, *root.parents):
        if parent.is_symlink():
            raise ValueError(f'Refusing symlink ancestor: {parent}')
    path = Path(relative)
    if path.is_absolute() or '..' in path.parts or not path.parts:
        raise ValueError(f'Unsafe relative path: {relative}')
    result = root / path
    # Do not follow parent symlinks, including ones pointing back into HOME.
    current = root
    for part in path.parts[:-1]:
        current /= part
        if current.is_symlink():
            raise ValueError(f'Refusing symlink parent: {current}')
    return result


def state(path):
    if path.is_symlink():
        return {'type': 'symlink', 'link': os.readlink(path)}
    if not path.exists():
        return {'type': 'absent'}
    if not path.is_file():
        raise ValueError(f'Refusing to replace a directory/special file: {path}')
    return {'type': 'file', 'sha256': digest(path.read_bytes()),
            'mode': stat.S_IMODE(path.stat().st_mode)}


def atomic_file(path, data, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix='.' + path.name + '.', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temp, mode)
        os.replace(temp, path)
    finally:
        if os.path.lexists(temp):
            os.unlink(temp)


def atomic_link(path, target):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix='.' + path.name + '.', dir=path.parent)
    os.close(fd)
    os.unlink(temp)
    try:
        os.symlink(target, temp)
        os.replace(temp, path)
    finally:
        if os.path.lexists(temp):
            os.unlink(temp)


def items(home, profile, only=None):
    manifest = json.loads(MANIFEST.read_text())
    entries = manifest['files'] + manifest['symlinks']
    selected = set(only) if only is not None else None
    if selected is not None:
        unknown = selected - {entry['target'] for entry in entries}
        if unknown or not selected:
            raise ValueError('Select exact manifest targets with --only: ' + ', '.join(sorted(unknown)))
    seen = set()
    result = []
    for entry in entries:
        relative = entry['target']
        if relative in seen:
            raise ValueError(f'Duplicate target: {relative}')
        seen.add(relative)
        if selected is not None and relative not in selected:
            continue
        try:
            path = safe_path(home, relative)
        except ValueError as error:
            if entry.get('preserve_external') and str(error).startswith('Refusing symlink parent:'):
                # A reviewed application may keep its data on another volume.
                # Do not follow that link or touch its destination during restore.
                external = {'type': 'external'}
                result.append((relative, home / relative, external, dict(external), None))
                continue
            raise
        if 'link' in entry:
            content = entry['link'].replace('@HOME@', str(home))
            wanted = {'type': 'symlink', 'link': content}
        else:
            source = safe_path(ROOT, entry['source'])
            override = ROOT / 'profiles' / profile / 'home' / relative
            if override.is_file():
                source = override
            text = source.read_text().replace('@HOME@', str(home))
            if 'json_keys' in entry and path.is_file() and not path.is_symlink():
                # Configure only the selected settings; keep application-owned
                # state that is intentionally excluded from version control.
                raw = path.read_text()
                current = json.loads(raw)
                settings = json.loads(text)
                if not isinstance(current, dict) or not isinstance(settings, dict):
                    raise ValueError(f'Expected a JSON object: {path}')
                merged = dict(current, **{key: settings[key] for key in entry['json_keys'] if key in settings})
                # Same values: keep the application's own formatting (DMS omits the final newline).
                text = raw if merged == current else json.dumps(merged, ensure_ascii=False, indent=2) + '\n'
            elif entry.get('ini_keys') and path.is_file() and not path.is_symlink():
                # KDE applications rewrite their rc files with window state, so
                # only the reviewed keys are configured (same idea as json_keys).
                raw = path.read_text()
                merged = ini_merge(raw, text)
                text = raw if ini_entries(merged) == ini_entries(raw) else merged
            content = text.encode()
            wanted = {'type': 'file', 'sha256': digest(content), 'mode': int(entry['mode'], 8)}
        result.append((relative, path, state(path), wanted, content))
    return result


def plan(home, profile, only=None):
    all_items = items(home, profile, only)
    for relative, _, current, _, _ in all_items:
        if current['type'] == 'external':
            print(f'PRESERVE {relative} (external parent; destination not followed)')
    changes = [item for item in all_items if item[2] != item[3]]
    for relative, _, before, after, _ in changes:
        print(f'{"CREATE" if before["type"] == "absent" else "UPDATE":6} {relative} ({after["type"]})')
    print(f'{len(changes)} changes; profile={profile}; target={home}')
    return changes


def restore_one(home, backup, record):
    path = safe_path(home, record['target'])
    before = record['before']
    if before['type'] == 'absent':
        if os.path.lexists(path):
            path.unlink()
    elif before['type'] == 'symlink':
        atomic_link(path, before['link'])
    else:
        data = safe_path(backup / 'files', record['target']).read_bytes()
        if digest(data) != before['sha256']:
            raise ValueError('Backup checksum mismatch: ' + record['target'])
        atomic_file(path, data, before['mode'])


def apply(home, profile, only=None):
    changes = plan(home, profile, only)
    if not changes:
        return None
    base = home / '.local/state/hyprland-setup/backups'
    safe_path(home, '.local/state/hyprland-setup/backups/check')
    base.mkdir(parents=True, exist_ok=True)
    backup = Path(tempfile.mkdtemp(prefix='repo-' + dt.datetime.now().strftime('%Y%m%d-%H%M%S-'), dir=base))
    records = []
    # All originals are saved before the first managed target is changed.
    for relative, path, before, after, _ in changes:
        if before['type'] == 'file':
            saved = backup / 'files' / relative
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, saved)
        records.append({'target': relative, 'before': before, 'after': after})
    metadata = {'home': str(home), 'profile': profile, 'status': 'prepared', 'records': records}
    journal = backup / 'transaction.json'
    atomic_file(journal, (json.dumps(metadata, indent=2) + '\n').encode(), 0o600)
    completed = []
    try:
        for item, record in zip(changes, records):
            _, path, before, wanted, content = item
            if state(path) != before:
                raise ValueError(f'File changed since preview: {path}')
            if wanted['type'] == 'file':
                atomic_file(path, content, wanted['mode'])
            else:
                atomic_link(path, content)
            completed.append(record)
    except Exception:
        for record in reversed(completed):
            restore_one(home, backup, record)
        metadata['status'] = 'reverted-after-error'
        atomic_file(journal, (json.dumps(metadata, indent=2) + '\n').encode(), 0o600)
        raise
    metadata['status'] = 'applied'
    atomic_file(journal, (json.dumps(metadata, indent=2) + '\n').encode(), 0o600)
    print('Backup:', backup)
    print('No running service or compositor was reloaded.')
    return backup


def rollback(home, backup, force=False):
    journal = backup / 'transaction.json'
    metadata = json.loads(journal.read_text())
    if metadata['home'] != str(home) or metadata['status'] != 'applied':
        raise ValueError('Backup belongs to a different home or is not applied')
    # Preflight the whole transaction before restoring any file.
    for record in metadata['records']:
        current = state(safe_path(home, record['target']))
        if current != record['after'] and not force:
            raise ValueError('Changed after installation; preserve/review it first: ' + record['target'])
        if record['before']['type'] == 'file':
            data = safe_path(backup / 'files', record['target']).read_bytes()
            if digest(data) != record['before']['sha256']:
                raise ValueError('Backup checksum mismatch: ' + record['target'])
    for record in reversed(metadata['records']):
        restore_one(home, backup, record)
    metadata['status'] = 'rolled-back'
    atomic_file(journal, (json.dumps(metadata, indent=2) + '\n').encode(), 0o600)
    print('Restored', len(metadata['records']), 'paths. Packages and services unchanged.')


def capture(home, write=False):
    """Recapture only reviewed manifest entries, never recursively scan HOME."""
    updates = []
    for entry in json.loads(MANIFEST.read_text())['files']:
        if not entry.get('capture'):
            continue
        try:
            path = safe_path(home, entry['target'])
        except ValueError as error:
            if entry.get('preserve_external') and str(error).startswith('Refusing symlink parent:'):
                print('PRESERVE', entry['target'], '(external parent; capture skipped)')
                continue
            raise
        if path.is_symlink() or not path.is_file():
            raise ValueError('Missing/changed source type: ' + str(path))
        text = path.read_text()
        if 'json_keys' in entry:
            data = json.loads(text)
            text = json.dumps({k: data[k] for k in entry['json_keys'] if k in data}, ensure_ascii=False, indent=2) + '\n'
        source = safe_path(ROOT, entry['source'])
        if entry.get('ini_keys'):
            text = ini_capture(text, source.read_text().replace('@HOME@', str(home)))
        text = text.replace(str(home), '@HOME@')
        if text != source.read_text():
            updates.append((source, text))
    for path, text in updates:
        print('CAPTURE', path.relative_to(ROOT))
        if write:
            atomic_file(path, text.encode(), stat.S_IMODE(path.stat().st_mode))
    print(len(updates), 'source updates' + (' written; review git diff before committing.' if write else '; add --write to save.'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['plan', 'apply', 'capture', 'rollback'])
    parser.add_argument('--profile', choices=['original', 'portable'], default='original')
    parser.add_argument('--target-home', type=Path, default=Path.home())
    parser.add_argument('--backup', type=Path)
    parser.add_argument('--write', action='store_true', help='capture only: write reviewed file set')
    parser.add_argument('--force', action='store_true', help='rollback only: overwrite later edits')
    parser.add_argument('--only', action='append', metavar='TARGET',
                        help='plan/apply only: exact manifest target relative to HOME; repeat to select more')
    args = parser.parse_args()
    if args.only is not None and args.action not in ('plan', 'apply'):
        parser.error('--only is supported by plan/apply; rollback restores its recorded transaction')
    home = args.target_home.absolute()
    if not re.fullmatch(r'/[A-Za-z0-9_./-]+', str(home)) or '..' in home.parts or home == Path('/'):
        parser.error('Target home must be a non-root absolute path without spaces/quotes/metacharacters')
    if home.is_symlink():
        parser.error('Target home must not be a symlink')
    if args.action == 'plan':
        plan(home, args.profile, args.only)
    elif args.action == 'apply':
        apply(home, args.profile, args.only)
    elif args.action == 'capture':
        capture(home, args.write)
    elif args.action == 'rollback':
        if not args.backup:
            parser.error('--backup required')
        rollback(home, args.backup, args.force)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        sys.exit(str(error))
