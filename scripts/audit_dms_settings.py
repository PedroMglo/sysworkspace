#!/usr/bin/env python3
"""Inventory every DMS search entry and check rendering and isolated persistence.

--live briefly opens each visible settings page. A temporary read-only plugin is
removed afterwards. No setting's action is triggered by this audit. --roundtrip
uses public packaged JavaScript and synthetic/reviewed Git values in isolated Qt.
"""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from manage import atomic_file
from workstation_core.paths import safe_path
from workstation_core.sandbox import command as sandbox_command
from workstation_core.sources import regular_source

DIAGNOSTICS = Path(__file__).resolve().parent / 'diagnostics'
PLUGIN_ID = 'sysworkspaceSettingsAudit'
TARGET = 'sysworkspace-settings-audit'


def ipc(*args):
    return subprocess.check_output(['dms', 'ipc', 'call', *args], text=True, timeout=15).strip()


def wait_state():
    for _ in range(50):
        try:
            state = json.loads(ipc(TARGET, 'state'))
            if state.get('tabs') and state.get('connected'):
                return state
        except (ValueError, subprocess.SubprocessError):
            pass
        time.sleep(0.2)
    raise ValueError('DMS settings probe did not become ready')


def collect_live():
    config = Path(os.environ.get('XDG_CONFIG_HOME', Path.home() / '.config')) / 'dms'
    plugin = config / 'plugins' / 'SysworkspaceSettingsAudit'
    settings = config / 'plugin_settings.json'
    existing = json.loads(settings.read_text()) if settings.exists() else {}
    if PLUGIN_ID in existing or plugin.exists() or plugin.is_symlink():
        raise ValueError('An audit plugin already exists; finish or remove that audit first')
    before_open = None
    before_tab = None
    snapshots = []
    released = False
    with tempfile.TemporaryDirectory(prefix='sysworkspace-dms-audit-') as temp:
        source = Path(temp)
        shutil.copy2(DIAGNOSTICS / 'DmsSettingsAudit.qml', source)
        (source / 'plugin.json').write_text(json.dumps({
            'id': PLUGIN_ID, 'name': 'Auditoria temporária', 'version': '1.0.0',
            'author': 'sysworkspace', 'type': 'daemon', 'icon': 'fact_check',
            'component': './DmsSettingsAudit.qml', 'permissions': [],
        }))
        plugin.parent.mkdir(parents=True, exist_ok=True)
        plugin.symlink_to(source, target_is_directory=True)
        try:
            ipc('plugin-scan', 'scan')
            time.sleep(0.8)
            result = ipc('plugins', 'enable', PLUGIN_ID)
            if 'SUCCESS' not in result:
                raise ValueError(result)
            time.sleep(0.5)
            initial = json.loads(ipc(TARGET, 'state'))
            before_open, before_tab = initial['open'], initial.get('index')
            ipc('settings', 'open')
            initial = wait_state()
            if before_open and before_tab is not None:
                before_tab = next((tab['id'] for tab in initial['tabs']
                                   if tab['index'] == before_tab), None)
            # Capability probes (greeter, updater, CUPS) complete asynchronously.
            time.sleep(2)
            initial = wait_state()
            for tab in initial['tabs']:
                if not tab['visible']:
                    continue
                ipc('settings', 'openWith', tab['id'])
                time.sleep(0.7)
                state = wait_state()
                if state['index'] != tab['index']:
                    raise ValueError('Settings page changed during audit; retry while the menu is idle')
                snapshots.append({'tab': tab, 'state': state})
                print(f"Checked {tab['id']}", flush=True)
            return snapshots
        finally:
            try:
                if before_open and before_tab is not None:
                    ipc('settings', 'openWith', before_tab)
                elif before_open is not None:
                    ipc('settings', 'close')
                try:
                    released = ipc(TARGET, 'release') == 'RELEASED'
                except subprocess.SubprocessError:
                    released = False
                    ipc('plugins', 'disable', PLUGIN_ID)
            finally:
                plugin.unlink(missing_ok=True)
                ipc('plugin-scan', 'scan')
                # Merge just our temporary entry, preserving concurrent plugin edits.
                if not released and settings.exists():
                    time.sleep(0.5)
                    current = json.loads(settings.read_text())
                    current.pop(PLUGIN_ID, None)
                    with tempfile.NamedTemporaryFile(mode='w', dir=config, delete=False) as handle:
                        json.dump(current, handle, indent=2)
                        handle.write('\n')
                        replacement = Path(handle.name)
                    replacement.chmod(settings.stat().st_mode & 0o777)
                    replacement.replace(settings)


def store_probe(source):
    # Execute only installed public libraries, never a captured checkout or a
    # complete shell. Their relative imports remain intact under read-only /usr.
    if source != Path('/usr/share/quickshell/dms'):
        raise ValueError('Roundtrip requires the installed public DMS source path')
    if os.geteuid() == 0:
        raise ValueError('Run the isolated roundtrip without sudo')
    versions = {}
    for name in ('Settings', 'Session'):
        text = (source / f'Common/{name}Data.qml').read_text()
        match = re.search(rf'\b{name.lower()}ConfigVersion:\s*(\d+)\b', text)
        if not match:
            raise ValueError('Unsupported native settings version declaration')
        versions[name.lower()] = int(match[1])
    root = Path(__file__).resolve().parents[1]
    entries = json.loads((root / 'manifests/files.json').read_text())['files']
    desired = {}
    for name, relative in [('settings', '.config/dms/settings.json'), ('session', '.local/state/dms/session.json')]:
        entry = next(e for e in entries if e['target'] == relative)
        desired[name] = dict(values=json.loads(regular_source(root, entry['source']).read_text()),
                             keys=entry['json_keys'])
    with tempfile.TemporaryDirectory(prefix='sysworkspace-dms-store-') as temp:
        target = Path(temp)
        (target / 'account').mkdir()
        (target / 'runtime').mkdir(mode=0o700)
        program = DIAGNOSTICS.joinpath('DmsStoreProbe.qml').read_text()
        util = source / 'DCommon/Common/settings/SpecUtil.js'
        if not util.is_file():
            util = source / 'Common/settings/SpecUtil.js'
        program = program.replace('@UTIL@', str(util)).replace('@DESIRED@', json.dumps(json.dumps(desired)))
        program = program.replace('@SETTINGS_VERSION@', str(versions['settings'])).replace('@SESSION_VERSION@', str(versions['session']))
        (target / 'shell.qml').write_text(program)
        argv = sandbox_command(target) + ['--setenv', 'QT_QPA_PLATFORM', 'offscreen',
                '--setenv', 'XDG_RUNTIME_DIR', '/work/runtime',
                '/usr/bin/qs', '--no-color', '-p', '/work/shell.qml']
        result = subprocess.run(argv, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=30, check=True)
        match = re.search(r'SYSWORKSPACE_STORE_RESULT (\{[^\n]+\})', result.stdout + result.stderr)
        if not match:
            raise ValueError('The isolated settings store probe did not produce a result')
        return json.loads(match[1])


def inventory(source, snapshots):
    index = json.loads((source / 'translations/settings_search_index.json').read_text())
    states = {entry['tab']['index']: entry['state'] for entry in snapshots}
    conditions = snapshots[-1]['state'].get('conditions', {}) if snapshots else {}
    sources = {}
    for path in sorted((source / 'Modules/Settings').rglob('*.qml')):
        for number, line in enumerate(path.read_text().splitlines(), 1):
            match = re.search(r'settingKey:\s*"([^"]+)"', line)
            if match:
                sources.setdefault(match[1], []).append(f'{path.relative_to(source)}:{number}')
    rows = []
    for entry in index:
        section = entry['section']
        state = states.get(entry['tabIndex'])
        control = next((row for row in (state or {}).get('rows', []) if row.get('section') == section), None)
        condition = entry.get('conditionKey')
        if not snapshots:
            status = 'static-only'
        elif condition in conditions and not conditions[condition]:
            status = 'capability-unavailable'
        elif state is None:
            status = 'tab-unavailable'
        elif section.startswith('_tab_') or section in ('windowRules', 'islandHomeLayout'):
            status = 'page-or-dynamic-section'
        elif control is None:
            status = 'missing-control'
        elif not control.get('visible'):
            status = 'conditional-hidden'
        elif not control.get('enabled'):
            status = 'disabled'
        else:
            status = 'rendered'
        row = dict(tab=entry['tabIndex'], section=section, label=entry['label'], status=status)
        if condition:
            row['condition'] = condition
        if section in sources:
            row['source'] = sources[section]
        if control:
            row.update({key: control[key] for key in ['rangeValid', 'valueInRange'] if key in control})
        # Rendering and serialization are evidence, not an assertion of backend effects.
        row['action_test'] = 'not-exercised'
        rows.append(row)
    errors = [{'tab': tab, 'kind': 'active-loader-error'} for tab, state in states.items()
              for row in state['rows'] if row.get('active') and row.get('status') == 3]
    errors.extend({'tab': row['tab'], 'section': row['section'], 'kind': 'control-validation'}
                  for row in rows if row['status'] == 'missing-control'
                  or row.get('rangeValid') is False or row.get('valueInRange') is False)
    index_hash = hashlib.sha256((source / 'translations/settings_search_index.json').read_bytes()).hexdigest()
    return {'schema': 1, 'source_index_sha256': index_hash, 'entries': len(rows), 'pages_checked': len(states),
            'summary': dict(Counter(row['status'] for row in rows)), 'errors': errors, 'settings': rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path('/usr/share/quickshell/dms'))
    parser.add_argument('--live', action='store_true')
    parser.add_argument('--roundtrip', action='store_true')
    parser.add_argument('--snapshot', type=Path, help='previous sanitized probe snapshots')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.live and args.snapshot:
        parser.error('--live and --snapshot are mutually exclusive')
    snapshots = collect_live() if args.live else json.loads(args.snapshot.read_text()) if args.snapshot else []
    report = inventory(args.source, snapshots)
    if args.roundtrip:
        report['persistence'] = store_probe(args.source)
    output = safe_path(Path('/'), str(args.output.absolute()).lstrip('/'))
    atomic_file(output, (json.dumps(report, indent=2, ensure_ascii=False) + '\n').encode(), 0o600)
    print(json.dumps({key: value for key, value in report.items() if key != 'settings'}, indent=2))
    return int(bool(report['errors']) or any(value['failures'] for value in report.get('persistence', {}).values()))


if __name__ == '__main__':
    raise SystemExit(main())
