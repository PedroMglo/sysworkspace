#!/usr/bin/env python3
"""Exercise application-output seeds with installed public DMS tools in Bubblewrap."""
import argparse
import contextlib
import hashlib
import io
import importlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.append(str(ROOT / 'automation/testing'))
manage = importlib.import_module('manage')
safe_path = importlib.import_module('workstation_core.paths').safe_path
home_source = importlib.import_module('workstation_core.sources').home_source
regular_source = importlib.import_module('workstation_core.sources').regular_source
sandbox = importlib.import_module('workstation_core.sandbox').command
dms_rules = importlib.import_module('workstation_core.dms_rules')
layout_probe = importlib.import_module('dms_layout_probe')
gtk_probe = importlib.import_module('gtk_css_probe')

TERMINAL_TARGETS = ('.config/kitty/dank-tabs.conf', '.config/kitty/dank-theme.conf',
                    '.config/wezterm/colors/dank-theme.toml')
EDITOR_TARGETS = ('.config/nvim/colors/dms.lua', '.config/nvim/lua/lualine/themes/dms.lua')
GTK_TARGETS = ('.config/gtk-3.0/dank-colors.css', '.config/gtk-4.0/dank-colors.css')
GTK_IMPORT = '.config/gtk-4.0/gtk.css'
GENERATED_TARGETS = ('.config/hypr/dms/colors.lua', *TERMINAL_TARGETS, *EDITOR_TARGETS, *GTK_TARGETS)
SEED_TARGETS = (*GENERATED_TARGETS, '.config/hypr/dms/cursor.lua')
TARGETS = (*SEED_TARGETS, GTK_IMPORT)
SHELL = Path('/usr/share/quickshell/dms')
BINDING_TARGET = '.config/hypr/dms/binds-user.lua'
BINDING_MARKER = 'sysworkspace-binding-fixture'
RULE_TARGET = '.config/hypr/dms/windowrules.lua'
RULE_ID = 'sysworkspace-rule-fixture'


def generator(mode='dark'):
    # The program may still generate other built-in outputs; all remain private
    # in the disposable directory. User templates and captured scripts are unused.
    if mode not in ('dark', 'light'):
        raise ValueError('Only the reviewed dark/light fixture modes are supported')
    skip = ','.join(sorted(p.stem for p in (SHELL / 'matugen/configs').glob('*.toml')
                           if p.stem not in ('hyprland', 'kitty', 'wezterm', 'neovim', 'gtk3-dark', 'gtk3-light')))
    return ['/usr/bin/dms', 'matugen', 'generate', '--kind', 'hex', '--value', '#113355',
        '--mode', mode, '--shell-dir', str(SHELL), '--config-dir', '/work/account/.config',
        '--state-dir', '/work/account/.local/state/dms', '--run-user-templates=false',
        '--skip-templates', skip]


def color_sandbox(directory):
    # DMS conditionally generates Kitty output when a consumer is discoverable.
    # The fixture supplies no client, socket or host application implementation.
    return sandbox(directory) + ['--setenv', 'PATH', '/work/consumer-bin:/usr/bin']


def exercise(directory):
    home = directory / 'account'
    # Validate the contract before using any selected manifest sources.
    entries = manage.selected_entries(json.loads(manage.MANIFEST.read_text()), list(TARGETS))
    if (len(entries) != len(TARGETS) or any(e.get('install_policy') != 'create-only'
            for e in entries if e['target'] in SEED_TARGETS)
            or next(e for e in entries if e['target'] == GTK_IMPORT).get('install_policy', 'replace') != 'replace'):
        raise ValueError('This exercise requires create-only outputs and the persistent GTK4 import')
    hashes = {str(manage.MANIFEST.relative_to(ROOT)): hashlib.sha256(manage.MANIFEST.read_bytes()).hexdigest()}
    for entry in entries:
        source = home_source(ROOT, entry, 'portable')
        hashes[str(source.relative_to(ROOT))] = hashlib.sha256(source.read_bytes()).hexdigest()
    for relative in ('scripts/manage.py', 'scripts/workstation_core/paths.py', 'scripts/workstation_core/sources.py',
                     'scripts/workstation_core/sandbox.py',
                     'scripts/workstation_core/dms_rules.py', 'scripts/workstation_core/dms_layout.py',
                     'scripts/workstation_core/dms_layout_geometry.py',
                     'scripts/workstation_core/home_transactions.py',
                     'scripts/workstation_core/home_metadata.py',
                     'automation/testing/dms_outputs.py', 'automation/testing/dms_layout_probe.py',
                     'automation/testing/gtk_css_probe.py'):
        hashes[relative] = hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()
    consumer = safe_path(directory, 'consumer-bin/kitty')
    consumer.parent.mkdir(mode=0o700)
    with consumer.open('xb') as stream:
        stream.write(b'#!/bin/sh\nexit 0\n')
    consumer.chmod(0o700)
    with contextlib.redirect_stdout(io.StringIO()):
        backup = manage.apply(home, 'portable', list(TARGETS))
    gtk_checks = [dict(stage='seed', **gtk_probe.check(directory, version)) for version in ('3.0', '4.0')]
    palette = safe_path(home, GTK_TARGETS[1])
    initial, mode = palette.read_bytes(), palette.stat().st_mode & 0o777
    palette.unlink()  # Negative import fixture only, inside this disposable HOME.
    try:
        missing_import = gtk_probe.check(directory, '4.0', expect_invalid=True)
    finally:
        manage.atomic_file(palette, initial, mode)
    imported = manage.state(safe_path(home, GTK_IMPORT))
    logs, generated = [], {}
    for mode in ('dark', 'light'):
        # Canaries prove writes even for a constant template equal to its seed.
        for relative in GENERATED_TARGETS:
            safe_path(home, relative).write_text('SYSWORKSPACE_GENERATOR_CANARY\n')
        before = {relative: manage.state(safe_path(home, relative)) for relative in GENERATED_TARGETS}
        result = subprocess.run(color_sandbox(directory) + generator(mode), stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=90)
        if result.returncode:
            raise ValueError('Isolated DMS generator failed; exit=' + str(result.returncode)
                             + '; ' + (result.stderr or result.stdout)[-2000:])
        logs.append(result.stdout + result.stderr)
        # Reject redirected parents before any follow-up read outside the namespace.
        generated = {relative: manage.state(safe_path(home, relative)) for relative in GENERATED_TARGETS}
        for relative, state in generated.items():
            if state['type'] != 'file' or state['sha256'] == before[relative]['sha256']:
                raise ValueError('Generator did not produce a different regular output: ' + relative)
        if manage.state(safe_path(home, GTK_IMPORT)) != imported:
            raise ValueError('Generator changed the persistent GTK4 import')
        gtk_checks.extend(dict(stage=mode, **gtk_probe.check(directory, version)) for version in ('3.0', '4.0'))
        with contextlib.redirect_stdout(io.StringIO()):
            if manage.apply(home, 'portable', list(TARGETS)) is not None:
                raise ValueError('Reapply changed the generated output')
    try:
        manage.rollback(home, backup)
    except ValueError as error:
        if 'Changed after installation' not in str(error):
            raise
    else:
        raise ValueError('Rollback failed to preserve later generation')
    if any(manage.state(safe_path(home, relative)) != state for relative, state in generated.items()):
        raise ValueError('Refused rollback changed the output')
    with contextlib.redirect_stdout(io.StringIO()):
        # Force only on this synthetic disposable HOME, after verifying conflict.
        manage.rollback(home, backup, force=True)
    if any((home / name).exists() for name in TARGETS):
        raise ValueError('Reviewed fixture rollback did not restore initial absence')
    return dict(passed=True, source_hashes=hashes, seed_created=True, real_color_generation=True,
        terminal_outputs_generated=list(TERMINAL_TARGETS),
        terminal_consumer_fixture='kitty-exit-only', native_terminal_session_exercised=False,
        editor_outputs_generated=list(EDITOR_TARGETS), native_editor_session_exercised=False,
        gtk_outputs_generated=list(GTK_TARGETS), gtk_css_load_checks=gtk_checks,
        gtk4_missing_palette_rejected=True, gtk4_missing_palette_check=missing_import,
        gtk4_import_preserved=True, modes=['dark', 'light'],
        native_gtk_rendering_proven=False,
        reapply_preserved_generation=True, default_rollback_preserved_generation=True,
        explicit_fixture_force_restored_absence=True, log='\n'.join(logs),
        cursor_real_generation_proven=False, full_session_rebuild_proven=False)


def reviewed_hyprland_fixture(directory):
    """Copy declared sources and trusted manager code outside the writer mount."""
    entries = manage.selected_entries(json.loads(manage.MANIFEST.read_text()))
    entries = [e for e in entries if e['target'].startswith('.config/hypr/')]
    repository = directory / 'repository'
    hashes = {str(manage.MANIFEST.relative_to(ROOT)): hashlib.sha256(manage.MANIFEST.read_bytes()).hexdigest(),
              'automation/testing/dms_outputs.py': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    for relative in ('scripts/manage.py', 'scripts/workstation_core/__init__.py',
                     'scripts/workstation_core/paths.py', 'scripts/workstation_core/sources.py',
                     'scripts/workstation_core/sandbox.py',
                     'scripts/workstation_core/dms_rules.py', 'scripts/workstation_core/dms_layout.py',
                     'scripts/workstation_core/dms_layout_geometry.py',
                     'scripts/workstation_core/home_transactions.py', 'scripts/workstation_core/home_metadata.py',
                     'scripts/workstation_core/toml_fragment.py'):
        source = safe_path(ROOT, relative)
        if not source.is_file() or source.is_symlink():
            raise ValueError('Missing/external test manager source')
        target = repository / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        hashes[relative] = hashlib.sha256(target.read_bytes()).hexdigest()
    sources = {e['source'] for e in entries}
    sources.update(p for e in entries for p in e.get('profiles', {}).values())
    for relative in sorted(sources):
        target = repository / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(regular_source(ROOT, relative), target)
        hashes[relative] = hashlib.sha256(target.read_bytes()).hexdigest()
    manifest = repository / 'manifests/files.json'
    manifest.parent.mkdir()
    manifest.write_text(json.dumps(dict(schema=1, files=entries, symlinks=[])))

    def execute(command):
        result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=90)
        if result.returncode:
            raise ValueError('Isolated DMS input exercise command failed: ' + str(result.returncode)
                             + '; program=' + command[0] + '; ' + (result.stderr or result.stdout)[-2000:])
        return result.stdout

    def cli(action, account, extra=()):
        bootstrap = ('import runpy,sys; scripts=sys.argv.pop(1); sys.path.insert(0,scripts); '
                     'sys.argv[0]=scripts+"/manage.py"; runpy.run_path(sys.argv[0],run_name="__main__")')
        return execute([sys.executable, '-I', '-c', bootstrap, str(repository / 'scripts'),
                        action, '--target-home', str(account), '--profile', 'portable', *extra])
    return entries, hashes, cli, execute


def exercise_bindings(directory):
    """Use the native editor, then capture/rebuild only reviewed Hyprland inputs."""
    writer = directory / 'writer'
    writer.mkdir()
    home = writer / 'account'
    entries, hashes, cli, execute = reviewed_hyprland_fixture(directory)
    binding = next(e for e in entries if e['target'] == BINDING_TARGET)
    if binding.get('capture') is not True or binding.get('install_policy', 'replace') != 'replace':
        raise ValueError('Bindings exercise requires a capturable persistent input')
    repository = directory / 'repository'

    cli('apply', home)
    path = safe_path(home, BINDING_TARGET)
    seed = path.read_bytes()
    args = ['keybinds', 'set', 'hyprland', 'SUPER+CTRL+ALT+F12',
            'exec printf ' + BINDING_MARKER, '--desc', BINDING_MARKER, '--json']
    mutation = json.loads(execute(sandbox(writer) + ['/usr/bin/dms', *args]))
    if mutation.get('success') is not True:
        raise ValueError('DMS did not confirm the persistent binding edit')
    path = safe_path(home, BINDING_TARGET)
    changed = path.read_bytes()
    if changed == seed:
        raise ValueError('DMS did not change the declared user input')
    shown = json.loads(execute(sandbox(writer) + ['/usr/bin/dms', 'keybinds', 'show', 'hyprland']))
    if BINDING_MARKER not in json.dumps(shown.get('binds')):
        raise ValueError('Hyprland include graph did not expose the edited user input')
    source = regular_source(repository, binding['source'])
    before_capture = source.read_bytes()
    cli('capture', home, ['--target', BINDING_TARGET, '--write'])
    if source.read_bytes() != changed or source.read_bytes() == before_capture:
        raise ValueError('Selected capture did not reproduce the persistent input')
    rebuilt = directory / 'rebuilt'
    account = rebuilt / 'account'
    cli('apply', account)
    if safe_path(account, BINDING_TARGET).read_bytes() != changed:
        raise ValueError('Rebuild lost the captured binding')
    journals = list(safe_path(account, '.local/state/hyprland-setup/backups').iterdir())
    cli('apply', account)
    if list(safe_path(account, '.local/state/hyprland-setup/backups').iterdir()) != journals:
        raise ValueError('Rebuilt HOME is not idempotent')
    shown = json.loads(execute(sandbox(rebuilt) + ['/usr/bin/dms', 'keybinds', 'show', 'hyprland']))
    if BINDING_MARKER not in json.dumps(shown.get('binds')):
        raise ValueError('Rebuilt include graph lost the user binding')
    backup, = journals
    cli('rollback', account, ['--backup', str(backup)])
    if safe_path(account, BINDING_TARGET).exists():
        raise ValueError('Fixture rollback did not restore initial absence')
    return dict(passed=True, real_persistent_binding_edit=True, loaded_user_include=True,
        selected_capture_preserved_input=True, rebuilt_binding_visible=True, idempotent=True,
        rollback_restored_absence=True, native_configuration_changed=False,
        original_repository_modified=False, full_session_rebuild_proven=False,
        profile='portable', source_hashes=hashes)


def exercise_rules(directory):
    """Exercise the native rule editor, split capture, rebuild and file recovery."""
    writer = directory / 'writer'
    writer.mkdir()
    home = writer / 'account'
    entries, hashes, cli, execute = reviewed_hyprland_fixture(directory)
    entry = next(e for e in entries if e['target'] == RULE_TARGET)
    if entry.get('dms_window_rules') is not True or entry.get('capture') is not True:
        raise ValueError('Rules exercise requires the persistent user-rule fragment')
    cli('apply', home)

    def add(work, identifier, opacity):
        rule = dict(id=identifier, name='Synthetic rule fixture', enabled=True,
                    matchCriteria={'appId': '^org.sysworkspace.fixture$'},
                    actions={'openFloating': True, 'opacity': opacity})
        result = json.loads(execute(sandbox(work) + [
            '/usr/bin/dms', 'config', 'windowrules', 'add', 'hyprland', json.dumps(rule)]))
        if result.get('success') is not True:
            raise ValueError('Native DMS rule edit failed')

    def shown(work):
        result = json.loads(execute(sandbox(work) + [
            '/usr/bin/dms', 'config', 'windowrules', 'list', 'hyprland']))
        if result.get('dmsStatus', {}).get('included') is not True:
            raise ValueError('DMS window rule module is not included')
        return {row['id']: row for row in result['rules']}

    automatic, = dms_rules.APPLICATION_RULE_IDS
    add(writer, automatic, 0.91)
    add(writer, RULE_ID, 0.8)
    original = shown(writer)[RULE_ID]
    source = regular_source(directory / 'repository', entry['source'])
    cli('capture', home, ['--target', RULE_TARGET, '--write'])
    captured = source.read_text()
    if automatic in captured or RULE_ID not in captured:
        raise ValueError('Capture failed to separate persistent and automatic rule inputs')
    rebuilt = directory / 'rebuilt'
    account = rebuilt / 'account'
    cli('apply', account)
    rules = shown(rebuilt)
    if automatic in rules or rules[RULE_ID]['actions'] != original['actions']:
        raise ValueError('Rebuilt persistent rules differ or invent an automatic output')
    add(rebuilt, automatic, 0.73)
    path = safe_path(account, RULE_TARGET)
    before = manage.state(path)
    journals = list(safe_path(account, '.local/state/hyprland-setup/backups').iterdir())
    backup, = journals
    cli('apply', account)
    if manage.state(safe_path(account, RULE_TARGET)) != before or list(
            safe_path(account, '.local/state/hyprland-setup/backups').iterdir()) != journals:
        raise ValueError('Reapply did not preserve the native automatic rule output')
    # A later native user edit must be reconciled while the automatic block stays.
    add(rebuilt, RULE_ID, 0.42)
    automatic_before = dict(dms_rules.rules(safe_path(account, RULE_TARGET).read_text()))[automatic]
    cli('apply', account, ['--target', RULE_TARGET])
    current = shown(rebuilt)
    if current[RULE_ID]['actions'] != original['actions'] or dict(
            dms_rules.rules(safe_path(account, RULE_TARGET).read_text()))[automatic] != automatic_before:
        raise ValueError('User rule reconciliation changed an automatic block or lost the input')
    # Whole-file backup compatibility intentionally protects later application edits.
    if path.read_text() == captured:
        raise ValueError('Expected independently added automatic output for rollback conflict')
    try:
        cli('rollback', account, ['--backup', str(backup)])
    except ValueError as error:
        if 'Changed after installation' not in str(error):
            raise
    else:
        raise ValueError('Rollback unexpectedly discarded later application output')
    cli('rollback', account, ['--backup', str(backup), '--force'])
    if safe_path(account, RULE_TARGET).exists():
        raise ValueError('Explicit fixture rollback did not restore absence')
    return dict(passed=True, native_rule_editor=True, selected_capture_excludes_automatic_rule=True,
        rebuilt_user_rule_visible=True, automatic_rule_reapply_preserved=True,
        user_reconciliation_preserved_automatic_block=True, default_rollback_preserved_later_output=True,
        explicit_fixture_force_restored_absence=True, native_configuration_changed=False,
        source_hashes=hashes, captured_input_sha256=hashlib.sha256(captured.encode()).hexdigest(),
        full_session_rebuild_proven=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true')
    parser.add_argument('--scenario', choices=('colors', 'bindings', 'rules', 'layout'), default='colors')
    args = parser.parse_args(argv)
    report_name = {'colors': 'dms-output-sandbox-report.json', 'bindings': 'dms-bindings-sandbox-report.json',
                   'rules': 'dms-rules-sandbox-report.json', 'layout': 'dms-layout-sandbox-report.json'}[args.scenario]
    if not args.run:
        command = (layout_probe.command(Path('/TEMPORARY_TEST_DIRECTORY'), sandbox) if args.scenario == 'layout' else
            generator() if args.scenario == 'colors' else
            ['/usr/bin/dms', 'config', 'windowrules', 'add', 'hyprland', 'SYNTHETIC_RULE_JSON'] if args.scenario == 'rules' else
            ['/usr/bin/dms', 'keybinds', 'set', 'hyprland', 'SUPER+CTRL+ALT+F12', 'exec printf ' + BINDING_MARKER, '--desc', BINDING_MARKER, '--json'])
        target = layout_probe.TARGET if args.scenario == 'layout' else RULE_TARGET if args.scenario == 'rules' else BINDING_TARGET
        print(json.dumps(dict(execute=False, scenario=args.scenario, targets=TARGETS if args.scenario == 'colors' else [target],
            command=command if args.scenario == 'layout' else
                    (color_sandbox(Path('/TEMPORARY_TEST_DIRECTORY')) if args.scenario == 'colors'
                     else sandbox(Path('/TEMPORARY_TEST_DIRECTORY'))) + command,
            prerequisites=(['Bubblewrap', 'Quickshell/Qt', 'installed public HyprlandService.qml'] if args.scenario == 'layout' else ['Bubblewrap', 'installed dms/dms-cli']) +
                          (['Matugen with Hyprland/Kitty/WezTerm/Neovim/GTK templates; Kitty uses an exit-only sandbox fixture',
                            'System Python with PyGObject and GTK3/GTK4 typelibs; CSS load only, no host display/session']
                           if args.scenario == 'colors' else []),
            scope='Private temporary HOME only; public /usr read-only; no host session or credentials'), indent=2))
        return 0
    if os.geteuid() == 0:
        parser.error('Run as the account without sudo')
    report = dict(schema=1, passed=False, native_configuration_changed=False, scenario=args.scenario)
    try:
        for executable in ('/usr/bin/bwrap',) + (('/usr/bin/qs',) if args.scenario == 'layout' else ('/usr/bin/dms',)) + (('/usr/bin/matugen',) if args.scenario == 'colors' else ()):
            if not Path(executable).is_file():
                raise ValueError('Missing prerequisite: ' + executable)
        if args.scenario == 'colors' and any(not (SHELL / ('matugen/configs/' + family + '.toml')).is_file()
                                             for family in ('hyprland', 'kitty', 'wezterm', 'neovim', 'gtk3-dark', 'gtk3-light')):
            raise ValueError('Installed DMS Hyprland/terminal/editor/GTK template unavailable')
        safe_path(ROOT, 'local/' + report_name)
        (ROOT / 'local').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='dms-output-sandbox-', dir=ROOT / 'local') as temporary:
            if args.scenario == 'layout':
                report.update(layout_probe.exercise_layout(Path(temporary), reviewed_hyprland_fixture, sandbox))
            else:
                report.update({'colors': exercise, 'bindings': exercise_bindings, 'rules': exercise_rules}[args.scenario](Path(temporary)))
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        report['error'] = str(error)
    output = safe_path(ROOT, 'local/' + report_name)
    manage.atomic_file(output, (json.dumps(report, indent=2) + '\n').encode(), 0o600)
    print('Passed:' if report['passed'] else 'Failed:', output)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
