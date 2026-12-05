#!/usr/bin/env python3
"""Explicit file manifest: preview, install, capture and reversible restoration.

Never installs packages, reloads a compositor or starts/stops a service.
Standard library, Fedora libselinux and TOML Kit for partial TOML editing.
Works with an isolated target home for testing.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile

from workstation_core.paths import pulse_auth_cookie, safe_path
from workstation_core.sources import home_install_policy, home_source
from workstation_core import dms_layout, dms_rules, home_metadata, home_transactions, toml_fragment

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'manifests/files.json'
INI_GROUP = re.compile(r'\[(.+)\]')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def partial_snapshot(path, limit=None):
    """The preimage and merged input must describe the same bytes/inode mode."""
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return {'type': 'absent'}, None
    except OSError:
        raise ValueError('Partial configuration target is unavailable or not regular: ' + str(path)) from None
    with os.fdopen(descriptor, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or limit is not None and info.st_size > limit:
            raise ValueError('Partial configuration requires a supported regular file: ' + str(path))
        raw = stream.read() if limit is None else stream.read(limit + 1)
    if limit is not None and len(raw) > limit:
        raise ValueError('Partial configuration exceeds size limit: ' + str(path))
    try:
        text = raw.decode('utf-8')
    except UnicodeError:
        raise ValueError('Partial configuration must be UTF-8; contents omitted') from None
    return dict(type='file', sha256=digest(raw), mode=stat.S_IMODE(info.st_mode)), text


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



def state(path):
    if path.is_symlink():
        return {'type': 'symlink', 'link': os.readlink(path)}
    if not path.exists():
        return {'type': 'absent'}
    if not path.is_file():
        raise ValueError(f'Refusing to replace a directory/special file: {path}')
    return {'type': 'file', 'sha256': digest(path.read_bytes()),
            'mode': stat.S_IMODE(path.stat().st_mode)}


def atomic_file(path, data, mode, *, exclusive=False, before_publish=None):
    home_transactions.makedirs(path.parent)
    fd, temp = tempfile.mkstemp(prefix='.' + path.name + '.', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fchmod(stream.fileno(), mode)
            os.fsync(stream.fileno())
        if before_publish:
            before_publish(Path(temp))
        if exclusive:
            # Atomic publication without replacing a file created since preview.
            os.link(temp, path, follow_symlinks=False)
        else:
            os.replace(temp, path)
        home_transactions.sync_directory(path.parent)
    finally:
        if os.path.lexists(temp):
            os.unlink(temp)
            home_transactions.sync_directory(path.parent)


def atomic_link(path, target, *, before_publish=None):
    home_transactions.makedirs(path.parent)
    fd, temp = tempfile.mkstemp(prefix='.' + path.name + '.', dir=path.parent)
    os.close(fd)
    os.unlink(temp)
    try:
        os.symlink(target, temp)
        home_transactions.sync_directory(path.parent)
        if before_publish:
            before_publish(Path(temp))
        os.replace(temp, path)
        home_transactions.sync_directory(path.parent)
    finally:
        if os.path.lexists(temp):
            os.unlink(temp)
            home_transactions.sync_directory(path.parent)


def target_selection(targets, only):
    if targets is not None and only is not None:
        raise ValueError('Use targets or legacy only, not both')
    selected = only if only is not None else targets
    if selected is not None and not selected:
        raise ValueError('Empty HOME selection; select exact manifest targets')
    return selected


def selected_entries(manifest, targets=None):
    targets = target_selection(targets, None)
    entries = manifest['files'] + manifest['symlinks']
    names = [e['target'] for e in entries]
    if len(names) != len(set(names)):
        raise ValueError('Duplicate HOME target')
    if targets and not set(targets) <= set(names):
        raise ValueError('Undeclared HOME targets; select exact manifest targets: ' + ', '.join(sorted(set(targets) - set(names))))
    if any(e.get('repository_template') and e.get('capture') for e in entries):
        raise ValueError('Repository pointer must be non-capturable')
    for entry in entries:
        if 'opt_in' in entry and not re.fullmatch(r'[a-z][a-z0-9-]{0,40}', str(entry['opt_in'])):
            raise ValueError('Invalid HOME opt-in component: ' + entry['target'])
        if pulse_auth_cookie(entry['target']):
            raise ValueError('PulseAudio authentication cookie must remain local: ' + entry['target'])
        home_install_policy(entry)
    return [e for e in entries if not targets or e['target'] in targets]


def matches(current, desired):
    if desired.get('install_policy') == 'create-only':
        return current['type'] == 'file'
    return current == desired


def items(home, profile, targets=None, *, only=None, source_root=None):
    targets = target_selection(targets, only)
    root = ROOT if source_root is None else source_root
    manifest_path = MANIFEST if source_root is None else root / 'manifests/files.json'
    manifest = json.loads(manifest_path.read_text())
    seen = set()
    result = []
    for entry in selected_entries(manifest, targets):
        preimage = None
        relative = entry['target']
        if relative in seen:
            raise ValueError(f'Duplicate target: {relative}')
        seen.add(relative)
        try:
            path = safe_path(home, relative)
            if entry.get('opt_in') and not targets and not os.path.lexists(path):
                # Opt-in integrations are never created by a whole-HOME selection.
                continue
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
            source = home_source(root, entry, profile)
            text = source.read_text().replace('@HOME@', str(home))
            if entry.get('json_initial_keys'):
                initial = json.loads(text)
                if not isinstance(initial, dict) or not set(entry['json_initial_keys']) <= set(initial):
                    raise ValueError('Missing reviewed initial JSON metadata: ' + relative)
            if entry.get('repository_template'):
                if entry.get('capture') or '\n' in str(ROOT) or '\r' in str(ROOT):
                    raise ValueError('Repository pointer must be non-capturable and one line')
                text = text.replace('@REPOSITORY@', str(root))
            toml = home_install_policy(entry) == 'toml-fragment'
            if toml or any(key in entry for key in ('json_keys', 'ini_keys', 'dms_window_rules', 'dms_layout_state')):
                preimage, current_text = partial_snapshot(path, toml_fragment.LIMIT if toml else None)
            if toml:
                text = toml_fragment.merge(current_text, text, entry.get('toml_initial_keys', []))
            elif entry.get('dms_window_rules') or entry.get('dms_layout_state'):
                adapter = dms_rules if entry.get('dms_window_rules') else dms_layout
                text = adapter.merge(current_text, text)
            elif 'json_keys' in entry and current_text is not None:
                # Configure only the selected settings; keep application-owned
                # state that is intentionally excluded from version control.
                raw = current_text
                current = json.loads(raw)
                settings = json.loads(text)
                if not isinstance(current, dict) or not isinstance(settings, dict):
                    raise ValueError(f'Expected a JSON object: {path}')
                merged = dict(current, **{key: settings[key] for key in entry['json_keys'] if key in settings})
                # Same values: keep the application's own formatting (DMS omits the final newline).
                text = raw if merged == current else json.dumps(merged, ensure_ascii=False, indent=2) + '\n'
            elif entry.get('ini_keys') and current_text is not None:
                # KDE applications rewrite their rc files with window state, so
                # only the reviewed keys are configured (same idea as json_keys).
                raw = current_text
                merged = ini_merge(raw, text)
                text = raw if ini_entries(merged) == ini_entries(raw) else merged
            content = text.encode()
            wanted = {'type': 'file', 'sha256': digest(content), 'mode': int(entry['mode'], 8)}
            if home_install_policy(entry) == 'create-only':
                wanted = dict(type='file', install_policy='create-only', seed=wanted)
        result.append((relative, path, preimage if preimage is not None else state(path), wanted, content))
    return result


def plan(home, profile, targets=None, *, only=None, source_root=None):
    targets = target_selection(targets, only)
    options = {} if source_root is None else dict(source_root=source_root)
    all_items = items(home, profile, targets, **options) if targets else items(home, profile, **options)
    for relative, _, current, _, _ in all_items:
        if current['type'] == 'external':
            print(f'PRESERVE {relative} (external parent; destination not followed)')
    for relative, _, current, wanted, _ in all_items:
        if wanted.get('install_policy') == 'create-only':
            if current['type'] not in ('absent', 'file'):
                raise ValueError('Create-only refuses an existing non-regular target: ' + relative)
            if current['type'] == 'file':
                print(f'PRESERVE {relative} (application-owned; seed used only when absent)')
    if not targets:
        manifest_path = MANIFEST if source_root is None else source_root / 'manifests/files.json'
        listed = {item[0] for item in all_items}
        for entry in json.loads(manifest_path.read_text())['files']:
            if entry.get('opt_in') and entry['target'] not in listed:
                print(f'OPT-IN {entry["target"]} ({entry["opt_in"]}; absent, not created; select with --home-target)')
    changes = [item for item in all_items if not matches(item[2], item[3])]
    # Read-only inode metadata preflight before creating a transaction or writing.
    # Values stay private; plan shows only the policy, never opaque xattr data.
    for _, path, before, after, _ in changes:
        policy = home_metadata.prepare(path, before, after.get('seed', after))
        print('       Metadata:', policy['policy']['basis'], '; owner/xattrs preserved; ACL mask follows declared mode.')
    manifest_path = MANIFEST if source_root is None else source_root / 'manifests/files.json'
    layout_inputs = {entry['target'] for entry in json.loads(manifest_path.read_text())['files'] if entry.get('dms_layout_state')}
    for relative, _, before, after, _ in changes:
        print(f'{"CREATE" if before["type"] == "absent" else "UPDATE":6} {relative} ({after["type"]})')
        if relative in layout_inputs and before.get('sha256') != after.get('sha256'):
            print('       Xray inputs require DMS regeneration; HOME apply does not restart or reload the application.')
    print(f'{len(changes)} changes; profile={profile}; target={home}')
    return changes


def restore_one(home, backup, record, expected=None):
    path = safe_path(home, record['target'])
    before = record['before']
    def verify_source():
        if expected is not None and home_transactions.observed_inode(sys.modules[__name__], home, record) != expected:
            raise ValueError('Changed during HOME restoration; preserve/review target: ' + record['target'])
    def metadata(staged):
        if 'metadata' in record:
            home_metadata.install(staged, record['metadata']['before'], before.get('mode'))
        else:
            home_metadata.legacy_stage(staged, path, before, state(path))
        home_transactions.sync_directory(staged.parent)
        verify_source()
    if before['type'] == 'absent':
        verify_source()
        if os.path.lexists(path):
            path.unlink()
            home_transactions.sync_directory(path.parent)
    elif before['type'] == 'symlink':
        atomic_link(path, before['link'], before_publish=metadata)
    else:
        data = home_transactions.backup_data(backup, record)
        atomic_file(path, data, before['mode'], before_publish=metadata)


def apply(home, profile, targets=None, *, only=None):
    targets = target_selection(targets, only)
    selected_entries(json.loads(MANIFEST.read_text()), targets)
    return home_transactions.apply(sys.modules[__name__], home.absolute(), profile, targets)


def rollback(home, backup, force=False, dry_run=False):
    return home_transactions.rollback(sys.modules[__name__], home.absolute(), backup, force, dry_run)


def recover(home, backup=None, force=False, legacy_owned=None, dry_run=False):
    return home_transactions.recover(sys.modules[__name__], home.absolute(), backup, force, legacy_owned, dry_run)


def history(home):
    return home_transactions.history(home.absolute())


def capture_updates(home, targets=None, *, source_root=None, profile='original', output=None):
    """Structured projection of the existing capture policy; no writes or output."""
    root = ROOT if source_root is None else source_root
    manifest_path = MANIFEST if source_root is None else root / 'manifests/files.json'
    updates = []
    for entry in selected_entries(json.loads(manifest_path.read_text()), targets):
        if 'link' in entry or not entry.get('capture'):
            continue
        try:
            path = safe_path(home, entry['target'])
        except ValueError as error:
            if entry.get('preserve_external') and str(error).startswith('Refusing symlink parent:'):
                if output:
                    output('PRESERVE', entry['target'], '(external parent; capture skipped)')
                continue
            raise
        if path.is_symlink() or not path.is_file():
            raise ValueError('Missing/changed source type: ' + str(path))
        source = home_source(root, entry, profile)
        initial = None
        if entry.get('json_initial_keys'):
            initial = json.loads(source.read_text())
            if not isinstance(initial, dict) or not set(entry['json_initial_keys']) <= set(initial):
                raise ValueError('Missing reviewed initial JSON metadata: ' + entry['target'])
        toml = home_install_policy(entry) == 'toml-fragment'
        text = partial_snapshot(path, toml_fragment.LIMIT)[1] if toml else path.read_text()
        if toml:
            text = toml_fragment.capture(text, source.read_text().replace('@HOME@', str(home)),
                                         entry.get('toml_initial_keys', []))
        if 'json_keys' in entry:
            data = json.loads(text)
            captured = {k: data[k] for k in entry['json_keys'] if k in data}
            if entry.get('json_initial_keys'):
                captured.update({k: initial[k] for k in entry['json_initial_keys']})
            text = json.dumps(captured, ensure_ascii=False, indent=2) + '\n'
        if entry.get('ini_keys'):
            text = ini_capture(text, source.read_text().replace('@HOME@', str(home)))
        if entry.get('dms_window_rules'):
            text = dms_rules.capture(text)
        elif entry.get('dms_layout_state'):
            text = dms_layout.capture(text, source.read_text())
        text = text.replace(str(home), '@HOME@')
        if text != source.read_text():
            updates.append((source, text))
    return updates


def _capture(home, write=False, targets=None, *, profile='original', before_publish=None, output=print):
    """Recapture only reviewed manifest entries, never recursively scan HOME."""
    updates = capture_updates(home, targets, profile=profile, output=output)
    for path, text in updates:
        output('CAPTURE', path.relative_to(ROOT))
        if write:
            atomic_file(path, text.encode(), stat.S_IMODE(path.stat().st_mode),
                        before_publish=(lambda staged: before_publish(path, staged)) if before_publish else None)
    output(len(updates), 'source updates' + (' written; review git diff before committing.' if write else '; add --write to save.'))
    return updates


def capture(home, write=False, targets=None, *, profile='original', precondition=None, output=print):
    home = home.absolute()
    if write:
        selected_entries(json.loads(MANIFEST.read_text()), targets)
        with home_transactions.locked(home):
            home_transactions.guard(sys.modules[__name__], home)
            if precondition:
                precondition()
            return _capture(home, write, targets, profile=profile,
                            before_publish=(lambda path, staged: precondition()) if precondition else None, output=output)
    return _capture(home, write, targets, profile=profile, output=output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['plan', 'apply', 'capture', 'rollback', 'recover', 'history'])
    parser.add_argument('--profile', choices=['original', 'portable'], default='original')
    parser.add_argument('--target-home', type=Path, default=Path.home())
    parser.add_argument('--target', action='append', help='Only this declared HOME target; repeatable')
    parser.add_argument('--only', action='append', help='Legacy plan/apply selection; use --target for new commands')
    parser.add_argument('--backup', type=Path)
    parser.add_argument('--write', action='store_true', help='capture only: write reviewed file set')
    parser.add_argument('--force', action='store_true', help='rollback/recover: overwrite later edits of confirmed owned targets')
    parser.add_argument('--legacy-owned', nargs='*', default=None,
                        help='recover only: explicitly reviewed owned targets of a legacy prepared journal; empty confirms none')
    parser.add_argument('--dry-run', action='store_true', help='rollback/recover only: read-only preflight, without locking or writes')
    args = parser.parse_args()
    if args.dry_run and args.action not in ('rollback', 'recover'):
        parser.error('--dry-run is only supported by rollback/recover')
    if args.legacy_owned is not None and (args.action != 'recover' or not args.backup):
        parser.error('--legacy-owned requires recover and an explicit --backup')
    if args.action in ('recover', 'history') and args.target:
        parser.error('Recovery/history use complete recorded transactions, not --target')
    if args.only is not None and args.action not in ('plan', 'apply'):
        parser.error('--only is supported by plan/apply; rollback restores its recorded transaction')
    if args.only is not None and args.target is not None:
        parser.error('Use --target or --only, not both')
    targets = args.target if args.target is not None else args.only
    home = args.target_home.absolute()
    if not re.fullmatch(r'/[A-Za-z0-9_./-]+', str(home)) or '..' in home.parts or home == Path('/'):
        parser.error('Target home must be a non-root absolute path without spaces/quotes/metacharacters')
    if home.is_symlink():
        parser.error('Target home must not be a symlink')
    if args.action == 'plan':
        plan(home, args.profile, targets)
    elif args.action == 'apply':
        apply(home, args.profile, targets)
    elif args.action == 'capture':
        capture(home, args.write, targets)
    elif args.action == 'rollback':
        if args.target:
            parser.error('Rollback uses the complete transaction; --target is not supported')
        if not args.backup:
            parser.error('--backup required')
        result = rollback(home, args.backup, args.force, args.dry_run)
        if args.dry_run:
            print(json.dumps(result, indent=2))
    elif args.action == 'recover':
        result = recover(home, args.backup, args.force, args.legacy_owned, args.dry_run)
        if args.dry_run:
            print(json.dumps(result, indent=2))
    elif args.action == 'history':
        print(json.dumps(history(home), indent=2))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        sys.exit(str(error))
