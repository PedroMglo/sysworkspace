"""Boot reads retain uncertainty and selected tokens, never identities or side effects."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import audit_extra, boot_policy as boot, catalog, coverage, drift


class BootPolicyTests(unittest.TestCase):
    def file(self, root, path, text):
        target = root / path.lstrip('/')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        return target

    def test_allowlist_excludes_unknown_values_even_for_known_option_names(self):
        value = boot.arguments('root=UUID=PRIVATE_ROOT password=PRIVATE_VALUE audit=1 quiet '
                               'lockdown=PRIVATE_SECRET nvidia_drm.modeset=1 rd.driver.blacklist=nouveau')
        self.assertEqual(value['selected_arguments'], {'audit': ['1'], 'quiet': [True],
                         'nvidia_drm.modeset': ['1'], 'rd.driver.blacklist': ['nouveau']})
        self.assertEqual(value['omitted_arguments'], 3)
        self.assertEqual(value['unsupported_value_options'], ['lockdown'])
        self.assertNotIn('PRIVATE', json.dumps(value))

    def test_repeated_tokens_remain_occurrences_without_guessing_effective_value(self):
        value = boot.arguments('audit=0 audit=1 quiet quiet')
        self.assertEqual(value['selected_arguments'], {'audit': ['0', '1'], 'quiet': [True, True]})

    def test_zram_occurrences_do_not_expose_unsupported_values_or_imply_effective_policy(self):
        value = boot.arguments('systemd.zram systemd.zram=0 systemd.zram=1 '
                               'systemd.zram=PRIVATE_VALUE systemd.zram_extra=PRIVATE_EXTRA root=UUID=PRIVATE_ROOT')
        self.assertEqual(value['selected_arguments'], {'systemd.zram': [True, '0', '1']})
        self.assertEqual(value['unsupported_value_options'], ['systemd.zram'])
        self.assertEqual(value['omitted_arguments'], 3)
        self.assertNotIn('PRIVATE', json.dumps(value))
        self.assertIn('duplicates are not resolved', value['semantics'])

    def test_reviewed_nova_core_blacklists_are_observed_without_accepting_arbitrary_module_names(self):
        value = boot.arguments('rd.driver.blacklist=nouveau,nova_core modprobe.blacklist=nouveau,nova_core '
                               'module_blacklist=PRIVATE_MODULE')
        self.assertEqual(value['selected_arguments'], {'rd.driver.blacklist': ['nouveau,nova_core'],
                         'modprobe.blacklist': ['nouveau,nova_core']})
        self.assertEqual(value['unsupported_value_options'], ['module_blacklist'])
        self.assertNotIn('PRIVATE', json.dumps(value))

    def test_unresolved_expressions_malformed_quotes_and_oversized_input_are_not_empty_success(self):
        for text in ('$kernelopts', 'quiet `PRIVATE_COMMAND`', '"unclosed', 'x' * (boot.MAX_BYTES + 1)):
            with self.subTest(text=text[:30]), self.assertRaises(ValueError):
                boot.arguments(text)

    def test_grub_literal_assignments_keep_occurrences_and_ignore_other_settings(self):
        text = ('GRUB_PASSWORD=PRIVATE_HASH\nGRUB_CMDLINE_LINUX="root=UUID=PRIVATE audit=1 quiet"\n'
                'export GRUB_CMDLINE_LINUX="audit=0"\nGRUB_CMDLINE_LINUX_DEFAULT="rhgb" # comment\n'
                'GRUB_ENABLE_BLSCFG=true\n')
        value = boot.grub_defaults(text)
        self.assertEqual(len(value['variables']['GRUB_CMDLINE_LINUX']), 2)
        self.assertEqual(value['bls_flag_occurrences'], [True])
        self.assertNotIn('PRIVATE', json.dumps(value))

    def test_grub_shell_expressions_and_unsupported_assignments_are_never_evaluated(self):
        for text in ('GRUB_CMDLINE_LINUX="${PRIVATE}"', 'GRUB_CMDLINE_LINUX="`PRIVATE`"',
                     'GRUB_CMDLINE_LINUX="quiet"; PRIVATE', 'GRUB_ENABLE_BLSCFG=PRIVATE',
                     'GRUB_CMDLINE_LINUX=quiet rhgb'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                boot.grub_defaults(text)

    def test_snapshot_separates_sources_and_anonymizes_bls_without_opening_images(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.file(root, '/proc/cmdline', 'audit=1 root=UUID=PRIVATE_RUNTIME quiet')
            self.file(root, '/etc/kernel/cmdline', 'audit=0 root=UUID=PRIVATE_FUTURE')
            self.file(root, '/etc/default/grub', 'GRUB_CMDLINE_LINUX="rhgb root=UUID=PRIVATE_GRUB"')
            self.file(root, boot.BLS + '/PRIVATE_MACHINE_ID.conf', 'title PRIVATE_HOSTNAME\nlinux /PRIVATE_IMAGE\n'
                      'initrd /PRIVATE_INITRAMFS\noptions root=UUID=PRIVATE_DISK audit=1\n')
            with patch.object(ws.subprocess, 'run', side_effect=AssertionError('No commands')):
                value = boot.collect(root)
        self.assertTrue(value['complete_in_supported_scope'])
        self.assertEqual(value['sources']['runtime']['data']['selected_arguments']['audit'], ['1'])
        self.assertEqual(value['sources']['kernel-install-admin']['data']['selected_arguments']['audit'], ['0'])
        entry = value['sources']['bls-entries']['entries'][0]
        self.assertTrue(entry['kernel_path_recorded'])
        self.assertEqual(entry['initrd_records'], 1)
        self.assertNotIn('PRIVATE', json.dumps(value))
        self.assertFalse(value['desired_state_declared'])

    def test_missing_paths_are_distinct_from_unreadable_bls_and_missing_runtime(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            value = boot.collect(root)
            self.assertFalse(value['complete_in_supported_scope'])
            self.assertTrue(value['sources']['runtime']['available'])
            self.assertFalse(value['sources']['runtime']['exists'])
            self.file(root, '/proc/cmdline', 'quiet')
            (root / boot.BLS.lstrip('/')).mkdir(parents=True)
            with patch.object(Path, 'iterdir', side_effect=PermissionError('PRIVATE_ERROR')):
                value = boot.collect(root)
            self.assertFalse(value['sources']['bls-entries']['available'])
            self.assertIsNone(value['sources']['bls-entries']['exists'])
            self.assertTrue(value['sources']['runtime']['available'])
            self.assertNotIn('PRIVATE', json.dumps(value))

    def test_one_unresolved_bls_entry_preserves_other_observations_and_marks_partial_scope(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.file(root, '/proc/cmdline', 'quiet')
            self.file(root, boot.BLS + '/one.conf', 'options audit=1')
            self.file(root, boot.BLS + '/two.conf', 'options $kernelopts')
            value = boot.collect(root)
        self.assertFalse(value['complete_in_supported_scope'])
        rows = value['sources']['bls-entries']['entries']
        self.assertEqual([r['available'] for r in rows], [True, False])

    def test_symlink_leaf_parent_and_fifo_metadata_are_not_followed_or_blocked(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = self.file(root, '/etc/kernel/cmdline', 'quiet')
            target.unlink()
            target.symlink_to(root / 'PRIVATE_EXTERNAL')
            self.assertFalse(boot.source(root, '/etc/kernel/cmdline', boot.arguments)['available'])
            target.unlink()
            os.mkfifo(target)
            self.assertFalse(boot.source(root, '/etc/kernel/cmdline', boot.arguments)['available'])
            target.unlink()
            target.parent.rmdir()
            target.parent.symlink_to(root / 'PRIVATE_PARENT')
            self.assertFalse(boot.source(root, '/etc/kernel/cmdline', boot.arguments)['available'])

    def test_metadata_and_directory_limits_fail_closed_without_raw_content(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.file(root, '/etc/kernel/cmdline', 'PRIVATE' * 10)
            self.file(root, boot.BLS + '/one.conf', 'options quiet')
            self.file(root, boot.BLS + '/two.conf', 'options quiet')
            with patch.object(boot, 'MAX_BYTES', 16):
                self.assertFalse(boot.source(root, '/etc/kernel/cmdline', boot.arguments)['available'])
            with patch.object(boot, 'MAX_ENTRIES', 1):
                value = boot.bls_entries(root)
            self.assertFalse(value['available'])
            self.assertFalse(value['complete'])
            self.assertNotIn('PRIVATE', json.dumps(value))

    def test_efi_presence_is_metadata_only_and_external_symlink_is_unknown(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / 'sys/firmware/efi'
            target.parent.mkdir(parents=True)
            target.symlink_to(root / 'private')
            self.assertEqual(boot.collect(root)['efi'], {'available': False, 'present': None})

    def test_offline_catalog_paths_and_recovery_link_have_no_deployment_source(self):
        real_open = os.open
        def repository_only(path, *args, **kwargs):
            self.assertTrue(Path(path).is_relative_to(ws.ROOT), 'Offline query must not open host metadata')
            return real_open(path, *args, **kwargs)
        with patch.object(os, 'open', side_effect=repository_only):
            data = catalog.build()
            value = catalog.inspect(data, 'boot')
            mapping = coverage.paths(ws.ROOT, data, resource='boot')
        resource = value['resource']
        self.assertEqual(resource['manager'], 'external')
        self.assertFalse(resource['declarative'])
        self.assertNotIn('desired', resource)
        self.assertEqual(set(resource['configuration_locations']), {*boot.FILES.values(), boot.BLS})
        self.assertEqual(mapping['resources'], [])
        self.assertTrue(all(r['source'] is None for r in mapping['external_locations']))
        self.assertEqual(value['procedures']['recover'], 'domains/system/BOOT.md')

    def test_external_locations_cannot_duplicate_managed_ownership_or_use_unsafe_paths(self):
        original = catalog.read(ws.ROOT, 'catalog')
        for changes in ({'manager': 'system'}, {'configuration_locations': ['relative']},
                        {'configuration_locations': ['/etc/kernel', '/etc/kernel']}, {'procedure': '../private.md'}):
            metadata = json.loads(json.dumps(original))
            item = next(c for c in metadata['components'] if c['id'] == 'boot')
            item.update(changes)
            read = catalog.read
            with patch.object(catalog, 'read', side_effect=lambda root, name: metadata if name == 'catalog' else read(root, name)), \
                    self.assertRaises((ValueError, KeyError)):
                catalog.build()

    def test_boot_cli_json_check_and_private_output_never_invoke_boot_tools(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.file(root, '/proc/cmdline', 'audit=1 quiet')
            value = boot.collect(root)
            output = root / 'report.json'
            with patch.object(boot, 'collect', return_value=value), \
                    patch.object(ws.subprocess, 'run', side_effect=AssertionError('No commands')), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(ws.main(['boot', '--check', '--json', '--output', str(output)]), 0)
                value['complete_in_supported_scope'] = False
                self.assertEqual(ws.main(['boot', '--check', '--json']), 2)
            self.assertEqual(output.stat().st_mode & 0o777, 0o600)
            self.assertEqual(json.loads(output.read_text())['classification'], 'OBSERVED')

    def test_legacy_audit_projection_exposes_duplicates_and_unavailable_runtime_explicitly(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.file(root, '/proc/cmdline', 'audit=0 audit=1')
            value = boot.collect(root)
        with patch.object(boot, 'collect', return_value=value):
            legacy = audit_extra.kernel_policy()
            self.assertEqual(legacy['selected_arguments']['audit'], '1')
            self.assertEqual(legacy['argument_occurrences']['audit'], ['0', '1'])
            value['sources']['runtime']['available'] = False
            with self.assertRaises(ValueError):
                audit_extra.kernel_policy()

    def test_boot_drift_excludes_external_policy_explicitly_without_native_queries(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('No command')):
            value = drift.collect(ws, Path('/unused'), 'portable', component='boot')
        self.assertEqual(len(value['resources']), 1)
        self.assertEqual(value['resources'][0]['status'], 'excluded')
