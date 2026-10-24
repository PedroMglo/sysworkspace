"""The only permitted baseline transition is the pinned guest C++ pair."""
import copy
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import vm_guest
import vm_session_packages as artifacts
import vm_session_bootstrap as fixture


class SessionBootstrapTests(unittest.TestCase):
    def setUp(self):
        self.spec = artifacts.specification()
        self.change = self.spec['replacements'][0]
        self.old = 'libstdc++\t' + self.change['before']
        self.new = 'libstdc++\t' + self.change['after']
        self.before = sorted([self.old, 'filesystem\t0:3.18-52.fc44.x86_64'])

    def test_host_guard_precedes_metadata_trust_and_commands(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-the-disposable-guest')), patch.object(
                artifacts, 'specification', side_effect=AssertionError('No metadata')), patch.object(
                fixture, 'execute', side_effect=AssertionError('No commands')):
            for operation in (fixture.install, fixture.rollback):
                with self.subTest(operation=operation.__name__), self.assertRaises(ValueError):
                    operation('a' * 32)

    def test_guest_command_runner_also_refuses_host(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-the-disposable-guest')), patch.object(
                fixture.subprocess, 'run', side_effect=AssertionError('No process')), self.assertRaises(ValueError):
            fixture.execute('a' * 32, ['rpmkeys', '--list'])

    def test_non_enforcing_guest_refused_before_any_specification(self):
        with patch.object(vm_guest, 'guard'), patch.object(fixture, 'execute', return_value='Permissive'), \
                patch.object(artifacts, 'specification', side_effect=AssertionError('No metadata')):
            for operation in (fixture.install, fixture.rollback):
                with self.subTest(operation=operation.__name__), self.assertRaises(ValueError):
                    operation('a' * 32)

    def test_layout_keeps_baseline_and_names_the_exact_replacement(self):
        added, old, new = fixture.layout(self.spec, self.before)
        self.assertEqual((old, new), (self.old, self.new))
        self.assertEqual(len(added), 373)
        self.assertNotIn(new, added)

    def test_another_preexisting_package_version_cannot_be_replaced(self):
        for before in ([self.new], [self.old, self.new], [], sorted([*self.before, 'gdm\t1:1-1.fc44.x86_64'])):
            with self.subTest(before=before), self.assertRaises(ValueError):
                fixture.layout(self.spec, before)

    def test_recovery_tolerates_only_declared_partial_install_and_trust(self):
        added, old, new = fixture.layout(self.spec, self.before)
        data = dict(before=self.before, added=added, old=old, new=new, keys_before=['A' * 40], keys_added=['B' * 40])
        for current in (self.before, sorted([r for r in self.before if r != old] + [new]), sorted([*self.before, added[0]])):
            fixture.consistent(data, current, data['keys_before'])
        errors = [([old], ['A' * 40]), ([*self.before, new], ['A' * 40]),
                  ([*self.before, 'unexpected\t0:1-1.fc44.noarch'], ['A' * 40]),
                  (self.before, []), (self.before, ['A' * 40, 'C' * 40])]
        for current, trust in errors:
            with self.subTest(current=current, trust=trust), self.assertRaises(ValueError):
                fixture.consistent(copy.deepcopy(data), current, trust)

    def test_key_inventory_records_fingerprints_without_identity_text(self):
        lines = 'a' * 40 + ' public identity one\n' + 'b' * 64 + ' public identity two\n'
        self.assertEqual(fixture.keys(lambda _: lines), ['A' * 40, 'B' * 64])
        for value in ('', 'invalid public-key\n', lines + lines):
            with self.subTest(value=value), self.assertRaises(ValueError):
                fixture.keys(lambda _: value)

    def test_virtual_key_headers_do_not_hide_other_package_changes(self):
        packages = [*self.before, 'gpg-pubkey\t0:1234-5678.(none)', 'gpg-pubkey-helper\t0:1-1.fc44.noarch']
        with patch.object(fixture.bundle, 'inventory', return_value=packages):
            self.assertEqual(fixture.inventory(), [*self.before, packages[-1]])

    def test_store_is_self_contained_without_adding_the_rollback_rpm(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(fixture, 'DIRECTORY', Path(temporary) / 'private'), \
                patch.object(fixture, 'private_directory', side_effect=lambda p: p.mkdir(mode=0o700, parents=True, exist_ok=True)):
            pairs = []
            for name in ('forward.rpm', 'rollback.rpm'):
                source = Path(temporary) / name
                source.write_bytes(name.encode())
                pairs.append((dict(filename=name, size=len(name), sha256=hashlib.sha256(name.encode()).hexdigest()), source))
            result = fixture.store_inputs(dict(packages=[pairs[0][0]]), pairs)
            self.assertEqual(len(result), 1)
            value, target = result[0]
            self.assertEqual(target, fixture.DIRECTORY / 'forward-plan/packages/forward.rpm')
            self.assertEqual(target.stat().st_ino, pairs[0][1].stat().st_ino)
            self.assertEqual(target.read_bytes(), b'forward.rpm')
            self.assertFalse((target.parent / 'rollback.rpm').exists())
            # An existing target cannot be replaced, including a symlink to another file.
            target.unlink()
            target.symlink_to(pairs[1][1])
            with self.assertRaises(FileExistsError):
                fixture.store_inputs(dict(packages=[value]), pairs)
            self.assertEqual(pairs[1][1].read_bytes(), b'rollback.rpm')


if __name__ == '__main__':
    unittest.main()
