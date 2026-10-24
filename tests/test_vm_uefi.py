"""Public firmware copies and guest-only EFI indicators never touch native NVRAM."""
import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import fedora_vm
import vm_firmware as fw
import vm_guest as guest
import vm_uefi as uefi
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws


class FirmwareTests(unittest.TestCase):
    def fixture(self, root):
        value = copy.deepcopy(fw.specification())
        descriptor = dict(**{'interface-types':['uefi']},
            mapping=dict(device='flash', mode='split', executable=dict(filename=fw.PATHS['code'], format='raw'),
                         **{'nvram-template':dict(filename=fw.PATHS['variables'], format='raw')}),
            targets=[dict(architecture='x86_64', machines=['pc-q35-*'])],
            features=['secure-boot', 'enrolled-keys', 'requires-smm'])
        blobs = dict(descriptor=json.dumps(descriptor).encode(), code=b'public synthetic ROM',
                     variables=b'public synthetic factory template')
        cache = root / 'cache'
        (cache / 'firmware').mkdir(parents=True)
        for role, blob in blobs.items():
            value['files'][role].update(size=len(blob), sha256=hashlib.sha256(blob).hexdigest())
            (cache / 'firmware' / Path(value['files'][role]['path']).name).write_bytes(blob)
        manifest = root / 'automation/testing/uefi-firmware.json'
        manifest.parent.mkdir(parents=True)
        manifest.write_text(json.dumps(value))
        directory = root / 'run'
        directory.mkdir(mode=0o700)
        return value, blobs, cache, directory, manifest

    def test_specification_refuses_unpinned_or_native_nvram_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            value, _, _, _, manifest = self.fixture(root)
            mutations = [dict(schema=True), dict(source_reference='https://unreviewed.example/firmware.rpm'),
                         dict(version='../../escape')]
            for mutation in mutations:
                manifest.write_text(json.dumps(dict(value, **mutation)))
                with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                    fw.specification(root)
            for fields in (dict(path='/sys/firmware/efi/efivars/private'), dict(size=True),
                           dict(size=9 * 1024 * 1024), dict(sha256='unverified')):
                changed = copy.deepcopy(value)
                changed['files']['variables'].update(fields)
                manifest.write_text(json.dumps(changed))
                with self.subTest(fields=fields), self.assertRaises(ValueError):
                    fw.specification(root)

    def test_qemu_receives_private_raw_copies_with_read_only_code_and_smm(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            value, blobs, cache, directory, _ = self.fixture(root)
            result = fw.prepare(root, cache, directory)
            code, variables = Path(result['code']), Path(result['variables'])
            self.assertEqual(code.read_bytes(), blobs['code'])
            self.assertEqual(variables.read_bytes(), blobs['variables'])
            self.assertEqual((code.stat().st_mode & 0o777, variables.stat().st_mode & 0o777), (0o400, 0o600))
            command = fw.configure(['qemu-system-x86_64', '-machine', 'q35,accel=kvm'], result)
            self.assertIn('smm=on,pflash0=fwcode,pflash1=fwvars', command[2])
            self.assertIn('driver=cfi.pflash01,property=secure,value=on', command)
            block = [json.loads(command[i + 1]) for i, token in enumerate(command) if token == '-blockdev']
            self.assertEqual([b['driver'] for b in block], ['raw', 'raw'])
            self.assertEqual([b['read-only'] for b in block], [True, False])
            self.assertEqual({b['file']['filename'] for b in block}, {str(code), str(variables)})
            for role, row in value['files'].items():
                self.assertEqual((cache / 'firmware' / Path(row['path']).name).read_bytes(), blobs[role])
            fw.verify_unchanged(root, cache, result)
            with self.assertRaises(FileExistsError):
                fw.prepare(root, cache, directory)

    def test_bad_cache_and_aliases_are_not_replaced_or_followed(self):
        for invalid in ('bytes', 'symlink'):
            with self.subTest(invalid=invalid), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                value, _, cache, directory, _ = self.fixture(root)
                path = cache / 'firmware' / Path(value['files']['code']['path']).name
                if invalid == 'bytes':
                    path.write_bytes(b'changed public artifact')
                else:
                    other = root / 'private-state'
                    other.write_bytes(b'must not be read')
                    path.unlink()
                    path.symlink_to(other)
                with self.assertRaises(ValueError):
                    fw.prepare(root, cache, directory)
                self.assertEqual(list(directory.iterdir()), [])

    def test_an_alternate_valid_copy_cannot_hide_a_missing_original_source(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            value, blobs, cache, directory, _ = self.fixture(root)
            prepared = fw.prepare(root, cache, directory)
            Path(prepared['sources']['code']).unlink()
            read = fw.vm_runtime.verified_bytes

            def alternate(path, row):
                if path == Path(value['files']['code']['path']):
                    return blobs['code']
                return read(path, row)

            with patch.object(fw.vm_runtime, 'verified_bytes', side_effect=alternate):
                with self.assertRaises(FileNotFoundError):
                    fw.verify_unchanged(root, cache, prepared)

    def test_changed_specification_cannot_redefine_the_post_run_integrity_check(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            value, _, cache, directory, manifest = self.fixture(root)
            prepared = fw.prepare(root, cache, directory)
            value['files']['code']['sha256'] = 'a' * 64
            manifest.write_text(json.dumps(value))
            with self.assertRaisesRegex(ValueError, 'specification'):
                fw.verify_unchanged(root, cache, prepared)

    def test_missing_enrollment_or_wrong_descriptor_fails_before_any_copy(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            value, blobs, cache, directory, manifest = self.fixture(root)
            descriptor = json.loads(blobs['descriptor'])
            descriptor['features'].remove('enrolled-keys')
            data = json.dumps(descriptor).encode()
            row = value['files']['descriptor']
            row.update(size=len(data), sha256=hashlib.sha256(data).hexdigest())
            (cache / 'firmware' / Path(row['path']).name).write_bytes(data)
            manifest.write_text(json.dumps(value))
            with self.assertRaisesRegex(ValueError, 'enrolled Secure Boot'):
                fw.prepare(root, cache, directory)
            self.assertEqual(list(directory.iterdir()), [])

    def test_native_paths_cannot_be_mapped_as_writable_pflash(self):
        command = ['qemu-system-x86_64', '-machine', 'q35,accel=kvm']
        for machine in ('pc,accel=kvm', 'q35,smm=off', 'q35,pflash0=unreviewed'):
            with self.subTest(machine=machine), self.assertRaises(ValueError):
                fw.configure([command[0], '-machine', machine], {})
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _, _, cache, directory, _ = self.fixture(root)
            prepared = fw.prepare(root, cache, directory)
            with self.assertRaisesRegex(ValueError, 'private OVMF copies'):
                fw.configure(command, dict(prepared, variables=fw.PATHS['variables']))
            with self.assertRaises(ValueError):
                fw.configure(command + ['-bios', 'unreviewed'], prepared)


class UEFITests(unittest.TestCase):
    def test_every_guest_phase_refuses_the_host_before_efi_or_tools(self):
        with patch.object(guest, 'ROOT', Path('/not-a-test-guest')), patch.object(
                guest, 'execute', side_effect=AssertionError('No native host command')), patch.object(
                uefi, 'observe', side_effect=AssertionError('No native EFI read')), patch.object(
                guest, 'save', side_effect=AssertionError('No native state write')):
            for phase in uefi.PHASES:
                with self.subTest(phase=phase), self.assertRaisesRegex(ValueError, 'only runs'):
                    uefi.check('a' * 32, phase)

    def test_public_switches_require_known_boolean_shape_and_attributes(self):
        for attributes in (6, 7):
            for flag in (0, 1):
                self.assertEqual(uefi.decode_switch(attributes.to_bytes(4, 'little') + bytes([flag])), bool(flag))
        for invalid in (b'', b'\6\0\0\0', b'\6\0\0\0\1\0', b'\0\0\0\0\1', b'\6\0\0\0\2'):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                uefi.decode_switch(invalid)
        with patch.object(os, 'open', side_effect=AssertionError('Unapproved EFI variable')):
            for name in ('PK', 'KEK', 'db', 'BootOrder', 'MokListRT', '../private'):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    uefi.read_switch(name)

    def test_inactive_secure_boot_setup_mode_and_unlocked_kernel_cannot_pass(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'lockdown'
            for secure, setup, text in ((False, False, 'none [integrity] confidentiality'),
                                        (True, True, 'none [integrity] confidentiality'),
                                        (True, False, '[none] integrity confidentiality'),
                                        (True, False, 'unsupported')):
                path.write_text(text)
                with self.subTest(secure=secure, setup=setup, text=text), patch.object(uefi, 'LOCKDOWN', path), \
                        patch.object(uefi, 'read_switch', side_effect=[secure, setup]), \
                        patch.object(guest, 'execute', side_effect=AssertionError('No mode changes')):
                    with self.assertRaisesRegex(ValueError, 'do not confirm'):
                        uefi.observe()
            path.write_text('none [integrity] confidentiality')
            with patch.object(uefi, 'LOCKDOWN', path), patch.object(uefi, 'read_switch', side_effect=[True, False]), \
                    patch.object(guest, 'execute', return_value='Enforcing\n'):
                self.assertEqual(uefi.observe()['lockdown'], 'integrity')

    def test_preview_never_reads_native_firmware_or_creates_pflash(self):
        with patch.object(fw, 'input_bytes', side_effect=AssertionError('No native input read')), patch.object(
                fw, 'prepare', side_effect=AssertionError('No copy')), patch.object(
                fedora_vm, 'export_index', side_effect=AssertionError('No export')), patch.object(
                fedora_vm.subprocess, 'Popen', side_effect=AssertionError('No QEMU')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'uefi-boot']), 0)
        plan = json.loads(output.getvalue())
        self.assertFalse(plan['execute'])
        self.assertEqual(plan['boots'], 2)
        self.assertEqual(plan['power_cuts'], 0)
        self.assertEqual(set(plan['firmware_inputs']['files']), {'descriptor', 'code', 'variables'})

    def test_central_cli_keeps_uefi_exclusive_to_the_explicit_vm_scenario(self):
        with patch.object(ws.subprocess, 'run') as execute, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'uefi-boot', '--json']), 0)
        execute.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', 'uefi-boot'])
        with patch.object(ws.subprocess, 'run') as execute, self.assertRaises(ValueError):
            ws.main(['test', '--environment', 'container', '--scenario', 'uefi-boot', '--execute'])
        execute.assert_not_called()


if __name__ == '__main__':
    unittest.main()
