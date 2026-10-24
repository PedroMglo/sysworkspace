"""Runtime aliases are metadata references, not persistent files or loaded instances."""
from contextlib import contextmanager, redirect_stdout
import io
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import boot_policy, catalog, generated_units as gen, ownership

UNIT = 'fixture-runtime@.service'
TARGET = '/usr/lib/systemd/system/fixture-vendor@.service'
PROVIDERS = [dict(package='vendor', summary='Vendor template')]


@contextmanager
def fixture(scope='system', phase='normal', *, extra=False, link_target=TARGET,
            link_type=stat.S_IFLNK, target_type=stat.S_IFREG, owner=None, target_owner=0,
            target_mode=0o644, changing=False, state='alias', providers=PROVIDERS):
    suffix = {'normal':'', 'early':'.early', 'late':'.late'}[phase]
    base = Path('/run/systemd') if scope == 'system' else Path('/run/user') / str(os.getuid()) / 'systemd'
    path = base / ('generator' + suffix) / UNIT
    other = base / ('generator.early' if phase != 'early' else 'generator.late') / UNIT
    actual_target = Path(link_target)
    if scope == 'user' and link_target == TARGET:
        actual_target = Path(TARGET.replace('/system/', '/user/'))
    original = Path.lstat
    calls = 0
    def metadata(p):
        nonlocal calls
        if p == path or extra and p == other:
            calls += 1
            return SimpleNamespace(st_mode=link_type | 0o777, st_uid=(0 if scope == 'system' else os.getuid()) if owner is None else owner,
                st_dev=1, st_ino=calls if changing else 1, st_ctime_ns=1)
        if p.parent.name in ('generator', 'generator.early', 'generator.late') and p.name == UNIT:
            raise FileNotFoundError
        if p == actual_target:
            return SimpleNamespace(st_mode=target_type | target_mode, st_uid=target_owner)
        return original(p)
    def readlink(p):
        if p != path:
            raise AssertionError('Only the selected runtime link may be read')
        return actual_target
    response = SimpleNamespace(returncode=0, stdout=json.dumps([dict(unit_file=UNIT, state=state,
        private='PRIVATE_SENTINEL')]), stderr='PRIVATE_SENTINEL')
    with (patch.object(Path, 'lstat', metadata), patch.object(Path, 'readlink', readlink),
            patch.object(Path, 'read_bytes', side_effect=AssertionError('No file body')),
            patch.object(ownership, 'execute', return_value=response) as command,
            patch.object(ownership, 'rpm_candidates', return_value=providers) as rpm):
        yield command, rpm


class RuntimeAliasTests(unittest.TestCase):
    def test_alias_to_public_vendor_unit_is_dynamic_without_loading_or_reading_bodies(self):
        with fixture() as (command, rpm):
            result = gen.runtime_alias('system', UNIT)
        self.assertTrue(result['complete'])
        self.assertEqual(result['classification'], 'DYNAMIC')
        self.assertEqual(result['vendor_target'], TARGET)
        self.assertEqual(result['phase'], 'normal')
        self.assertEqual(result['providers'], PROVIDERS)
        self.assertNotIn('PRIVATE', json.dumps(result))
        args = command.call_args.args[0]
        self.assertEqual(args[-2:], ['--', UNIT])
        self.assertIn('list-unit-files', args)
        self.assertNotIn('show', args)
        self.assertNotIn('start', args)
        self.assertNotIn('cat', args)
        rpm.assert_called_once_with(TARGET)

    def test_all_generator_phases_are_supported_without_selecting_between_duplicates(self):
        for phase in ('normal', 'early', 'late'):
            with fixture(phase=phase):
                result = gen.runtime_alias('system', UNIT)
            self.assertTrue(result['complete'])
            self.assertEqual(result['phase'], phase)
        with fixture(extra=True) as (_, rpm):
            result = gen.runtime_alias('system', UNIT)
        self.assertFalse(result['complete'])
        rpm.assert_not_called()

    def test_private_relative_wrong_scope_and_cross_type_targets_are_never_exported_or_queried(self):
        for target in ('/home/PRIVATE_SENTINEL/file.service', '../PRIVATE_SENTINEL.service',
                       '/usr/lib/systemd/user/fixture.service', '/usr/lib/systemd/system/fixture.socket'):
            with fixture(link_target=target) as (_, rpm):
                result = gen.runtime_alias('system', UNIT)
            self.assertFalse(result['complete'])
            self.assertIsNone(result['vendor_target'])
            self.assertNotIn('PRIVATE', json.dumps(result))
            rpm.assert_not_called()

    def test_bad_owner_type_permissions_replacement_or_listing_do_not_establish_an_alias(self):
        for options in (dict(link_type=stat.S_IFREG), dict(owner=99999), dict(target_type=stat.S_IFLNK),
                        dict(target_owner=99999), dict(target_mode=0o666), dict(changing=True), dict(state='generated')):
            with self.subTest(options=options), fixture(**options) as (_, rpm):
                result = gen.runtime_alias('system', UNIT)
            self.assertFalse(result['complete'])
            rpm.assert_not_called()

    def test_user_runtime_identity_is_symbolic_and_queries_only_the_current_user_manager(self):
        with fixture(scope='user', phase='late') as (command, _):
            result = gen.runtime_alias('user', UNIT)
        self.assertTrue(result['complete'])
        self.assertEqual(result['runtime_location'], '@XDG_RUNTIME_DIR@/systemd/generator.late/' + UNIT)
        self.assertEqual(result['vendor_target'], TARGET.replace('/system/', '/user/'))
        self.assertIn('--user', command.call_args.args[0])

    def test_unknown_rpm_association_is_partial_and_does_not_erase_observed_link(self):
        with fixture(providers=None):
            result = gen.runtime_alias('system', UNIT)
        self.assertFalse(result['complete'])
        self.assertEqual(result['classification'], 'DYNAMIC')
        self.assertEqual(result['vendor_target'], TARGET)
        self.assertIsNone(result['providers'])

    def test_bad_identity_fails_before_any_native_query(self):
        with patch.object(ownership, 'execute') as command:
            for scope, unit in (('project', UNIT), ('system', '../private.service')):
                with self.assertRaises(ValueError):
                    gen.runtime_alias(scope, unit)
            command.assert_not_called()

    def test_errors_and_malformed_or_oversized_listing_are_unknown_without_native_error_text(self):
        cases = [SimpleNamespace(returncode=1, stdout='PRIVATE_SENTINEL'),
                 SimpleNamespace(returncode=0, stdout='PRIVATE_SENTINEL'),
                 SimpleNamespace(returncode=0, stdout='x' * 65537),
                 SimpleNamespace(returncode=0, stdout='[]'), SimpleNamespace(returncode=0, stdout='[null]')]
        for response in cases:
            with patch.object(ownership, 'execute', return_value=response):
                result = gen.runtime_alias('system', UNIT)
            self.assertFalse(result['complete'])
            self.assertNotIn('PRIVATE', json.dumps(result))

    def test_cli_query_outputs_private_json_and_never_updates_generated_baseline(self):
        with fixture():
            result = gen.runtime_alias('system', UNIT)
        for complete, code in ((True, 0), (False, 2)):
            data = dict(result, complete=complete)
            with tempfile.TemporaryDirectory() as temporary:
                path = Path(temporary) / 'report.json'
                with patch.object(gen, 'runtime_alias', return_value=data), \
                        patch.object(ws, 'write_json', wraps=ws.write_json) as save, redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(ws.main(['generated', '--alias', UNIT, '--json', '--check', '--output', str(path)]), code)
                self.assertEqual(json.loads(out.getvalue()), data)
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                save.assert_called_once()
        with patch.object(gen, 'runtime_alias') as query:
            for args in (['generated', '--alias', UNIT, '--write'], ['generated', '--scope', 'system']):
                with self.assertRaises(ValueError):
                    ws.main(args)
            query.assert_not_called()

    def test_ssh_lookup_relates_native_alias_to_vendor_without_deploying_outputs(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline catalog')):
            data = catalog.build()
        component = catalog.resolve(data, 'ssh-local')
        self.assertEqual(component['manager'], 'external')
        self.assertFalse(component['declarative'])
        alias = catalog.resolve(data, 'service:system:sshd-unix-local@.service')
        self.assertNotIn('desired', alias)
        edges = [r for r in data['relations'] if r['source'] == alias['id'] and r['relation'] == 'observed-runtime-alias-of']
        edge, = edges
        self.assertEqual(edge['target'], 'service:system:sshd@.service')
        self.assertFalse(edge['effective'])
        self.assertEqual(edge['confidence'], 'confirmed')


class SSHBootArgumentsTests(unittest.TestCase):
    def test_auto_boolean_occurrences_are_public_without_resolving_effective_policy(self):
        values = ['0', '1', 'yes', 'no', 'true', 'false', 'on', 'off']
        text = 'systemd.ssh_auto ' + ' '.join('systemd.ssh_auto=' + value for value in values)
        result = boot_policy.arguments(text)
        self.assertEqual(result['selected_arguments']['systemd.ssh_auto'], [True, *values])

    def test_endpoints_credentials_and_unknown_auto_values_stay_out_of_selected_arguments(self):
        result = boot_policy.arguments('systemd.ssh_listen=PRIVATE_SENTINEL systemd.set_credential=PRIVATE_SENTINEL '
                                       'systemd.ssh_auto=PRIVATE_SENTINEL')
        self.assertNotIn('PRIVATE', json.dumps(result))
        self.assertEqual(result['selected_arguments'], {})
        self.assertEqual(result['unsupported_value_options'], ['systemd.ssh_auto'])


if __name__ == '__main__':
    unittest.main()
