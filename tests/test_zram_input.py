"""File-only Zram management must never activate the live swap/generator."""
import base64
import contextlib
import copy
import hashlib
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
import system
import system_root as sr
from workstation_core import catalog

TARGET = '/etc/systemd/zram-generator.conf'
PUBLIC = b'[zram0]\nzram-size = ram / 2\ncompression-algorithm = zstd\n'


class Crash(BaseException):
    pass


class ZramInputTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.calls = []
        self.output = io.StringIO()
        self.env = sr.Env(Path(temp.name), run=self.run_command,
                          ids=lambda owner: (os.getuid(), os.getgid()), out=self.output)

    def run_command(self, argv, **kwargs):
        self.calls.append(argv)
        if argv[0] in ('systemctl', 'swapoff', 'swapon', 'mkswap') or 'zram-generator' in argv[0]:
            raise AssertionError('No generator, manager or swap action is allowed')
        return SimpleNamespace(returncode=0, stdout='', stderr='')

    def payload(self, data=PUBLIC):
        result = system.transaction(['zram'], compile_selinux=False)
        result['files'][0].update(content_b64=base64.b64encode(data).decode(), sha256=hashlib.sha256(data).hexdigest())
        return result

    def existing(self):
        path = self.env.p(TARGET)
        path.parent.mkdir(parents=True)
        path.write_bytes(b'PRIVATE_PREVIOUS_INPUT\n')
        path.chmod(0o600)
        return path

    def test_opt_in_source_and_transaction_have_no_activation_actions(self):
        self.assertEqual(system.wanted(TARGET), PUBLIC)
        self.assertFalse(system.MANIFEST['groups']['zram']['default'])
        with patch.object(system, 'unit_exists', side_effect=AssertionError('No unit probe')):
            self.assertEqual(system.selected(['zram']), ['zram'])
        self.assertEqual(system.actions_for(['zram']), [])
        self.assertEqual(self.payload()['actions'], [])
        self.assertEqual(system.predict(['zram'], [('CREATE', {'path': TARGET, 'group': 'zram'}, None)]), [])

    def test_mixed_duplicate_or_action_bearing_groups_fail_before_native_reads(self):
        for names in (['zram', 'network'], ['network', 'zram'], ['zram', 'zram']):
            for function in (system.selected, system.files_for, system.actions_for):
                with self.subTest(names=names, function=function.__name__), \
                        patch.object(system, 'unit_exists', side_effect=AssertionError('No probe')), \
                        patch.object(system, 'live', side_effect=AssertionError('No native read')), self.assertRaises(ValueError):
                    function(names)
        for extra in ({'default': True}, {'activation': 'immediate'}, {'restart': []}, {'requires_unit': 'x.service'}):
            manifest = copy.deepcopy(system.MANIFEST)
            manifest['groups']['zram'].update(extra)
            with self.subTest(extra=extra), patch.object(system, 'MANIFEST', manifest), self.assertRaises(ValueError):
                system.selected(['zram'])

    def test_public_subset_has_no_commands_devices_or_general_expression_evaluation(self):
        for size in ('ram', 'ram / 2', 'ram / 999', '0', '1024'):
            self.assertEqual(sr.zram_input(PUBLIC.replace(b'ram / 2', size.encode()))['zram-size'], size)
        invalid = [PUBLIC + b'\nset!secret = PRIVATE_VALUE\n', PUBLIC + b'writeback-device = /private\n',
                   PUBLIC + b'[zram1]\n', b'[DEFAULT]\n' + PUBLIC, PUBLIC + b'\0', b'x' * (16 * 1024 + 1),
                   PUBLIC.replace(b'zram-size', b'Zram-Size'), PUBLIC + b'compression-algorithm = lz4\n',
                   PUBLIC.replace(b'zstd', b'zstd\n PRIVATE_VALUE'), PUBLIC.replace(b'zstd', b'unknown'),
                   PUBLIC.replace(b'ram / 2', b'min(ram / 2,4096)'), PUBLIC.replace(b'ram / 2', b'ram / 0'),
                   PUBLIC.replace(b'ram / 2', b'-1'), PUBLIC.replace(b'ram / 2', b'99999999'), b'\xff']
        for data in invalid:
            with self.subTest(size=len(data)), self.assertRaises(sr.StepError) as error:
                sr.zram_input(data)
            self.assertNotIn('PRIVATE_VALUE', str(error.exception))

    def test_root_refuses_untagged_mixed_wrong_metadata_or_action_payload_before_writes(self):
        variants = []
        for key, value in [('validation', None), ('mode', '0o600'), ('owner', 'nobody:nobody'),
                           ('group', 'network'), ('path', '/etc/systemd/other.conf')]:
            payload = self.payload()
            payload['files'][0][key] = value
            variants.append(payload)
        payload = self.payload()
        payload['files'][0].pop('validation')
        variants.append(payload)
        for alias in ('/etc/systemd/./zram-generator.conf', '/etc//systemd/zram-generator.conf'):
            payload = self.payload()
            payload['files'][0].update(path=alias)
            payload['files'][0].pop('validation')
            variants.append(payload)
        payload = self.payload()
        payload['actions'] = [{'kind': 'daemon-reload', 'group': '*', 'watch': ['/etc/systemd/']}]
        variants.append(payload)
        payload = self.payload()
        payload['groups'].append('network')
        variants.append(payload)
        payload = self.payload()
        payload['files'].append(dict(payload['files'][0], path='/etc/other.conf'))
        variants.append(payload)
        for payload in variants:
            with self.subTest(payload=payload), self.assertRaises(sr.StepError):
                sr.apply(self.env, payload)
            self.assertFalse(self.env.p('/etc').exists())
            self.assertFalse(self.env.p(sr.BACKUPS).exists())
        self.assertEqual(self.calls, [])

    def test_root_revalidates_content_even_with_matching_checksum_before_writes(self):
        for data in (PUBLIC + b'set!variable = PRIVATE_VALUE\n', b'[zram0]\n', PUBLIC.replace(b'zstd', b'unknown')):
            with self.subTest(size=len(data)), self.assertRaises(sr.StepError):
                sr.apply(self.env, self.payload(data))
        self.assertFalse(self.env.p('/etc').exists())
        self.assertFalse(self.env.p(sr.BACKUPS).exists())
        self.assertNotIn('PRIVATE_VALUE', self.output.getvalue())

    def test_manifest_and_dry_run_reject_invalid_contract_or_source_without_native_calls(self):
        for changes in ({'validation': None}, {'capture': True}, {'mode': '0o600'}, {'group': 'network'}):
            manifest = copy.deepcopy(system.MANIFEST)
            next(f for f in manifest['files'] if f['path'] == TARGET).update(changes)
            # A group change removes the only file; prevent it silently producing an empty deferred transaction.
            with self.subTest(changes=changes), patch.object(system, 'MANIFEST', manifest):
                if changes.get('group') == 'network':
                    with self.assertRaises(ValueError):
                        system.files_for(['network'])
                    with self.assertRaises(ValueError):
                        system.files_for(['zram'])
                else:
                    with self.assertRaises(ValueError):
                        system.files_for(['zram'])
        with tempfile.TemporaryDirectory() as temp:
            candidate = Path(temp) / 'input'
            candidate.write_bytes(PUBLIC + b'set!variable = PRIVATE_VALUE\n')
            with patch.object(system, 'repo_file', return_value=candidate), \
                    patch.object(system.subprocess, 'run', side_effect=AssertionError('No process')), \
                    self.assertRaises(ValueError):
                system.apply(['zram'], dry=True)

    def test_plan_and_preview_explain_limits_without_generator_or_swap_probe(self):
        with patch.object(system, 'diff', return_value=[]), patch.object(system, 'last_transaction', return_value=None), \
                patch.object(system.subprocess, 'run', side_effect=AssertionError('Static only')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(system.plan(['zram']), 0)
        self.assertIn('sem reload/restart/swapoff/reboot', output.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(system.apply(['zram'], dry=True), 0)
        preview = json.loads(output.getvalue())
        self.assertEqual(preview['actions'], [])
        self.assertEqual(preview['files'][0]['validation'], 'zram-input')
        self.assertFalse(preview['preflight_performed'])
        self.assertNotIn('content_b64', preview['files'][0])

    def test_capture_never_opens_native_input_with_a_command_capable_language(self):
        with patch.object(system, 'live', side_effect=AssertionError('No native input read')), \
                patch.object(system, 'read_privileged', return_value={}) as privileged, \
                contextlib.redirect_stdout(io.StringIO()) as output:
            system.capture(['zram'], write=True)
        privileged.assert_called_once_with([])
        self.assertIn('capture=false', output.getvalue())

    def test_apply_idempotence_private_backup_and_rollback_without_activation(self):
        path = self.existing()
        self.assertEqual(sr.apply(self.env, self.payload()), 0)
        first = sr.last(self.env)
        backup = self.env.p(first['dir']) / 'files' / TARGET.lstrip('/')
        self.assertEqual(path.read_bytes(), PUBLIC)
        self.assertEqual(backup.read_bytes(), b'PRIVATE_PREVIOUS_INPUT\n')
        self.assertEqual(stat.S_IMODE(backup.stat().st_mode), 0o600)
        self.assertNotIn('PRIVATE_PREVIOUS_INPUT', (self.env.p(first['dir']) / 'journal.json').read_text())
        self.assertEqual(sr.apply(self.env, self.payload()), 0)
        self.assertEqual(sr.rollback(self.env, first['dir']), 0)
        self.assertEqual(path.read_bytes(), backup.read_bytes())
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_interrupted_file_write_recovers_and_preserves_later_external_edits(self):
        path = self.existing()
        with patch.object(sr.Transaction, 'apply_actions', side_effect=Crash), self.assertRaises(Crash):
            sr.apply(self.env, self.payload())
        self.assertEqual(path.read_bytes(), PUBLIC)
        self.assertEqual(sr.recover(self.env), 0)
        self.assertEqual(path.read_bytes(), b'PRIVATE_PREVIOUS_INPUT\n')
        self.assertEqual(sr.apply(self.env, self.payload()), 0)
        path.write_bytes(b'LATER_PRIVATE_INPUT\n')
        self.assertEqual(sr.rollback(self.env), 0)
        self.assertEqual(path.read_bytes(), b'LATER_PRIVATE_INPUT\n')

    def test_managed_input_is_separate_from_external_dynamic_output(self):
        data = catalog.build()
        resource = catalog.resolve(data, 'system:' + TARGET)
        self.assertTrue(resource['declarative'])
        self.assertEqual(resource['manager'], 'system')
        self.assertEqual(resource['source'], 'domains/hardware/files/etc/systemd/zram-generator.conf')
        self.assertIn(resource['id'], catalog.members(data, 'component:zram'))
        output = 'service:system:dev-zram0.swap'
        self.assertFalse(any(r['source'] == output and r['target'] == resource['id'] and r['relation'] == 'generated-from'
                             for r in data['relations']))


if __name__ == '__main__':
    unittest.main()
