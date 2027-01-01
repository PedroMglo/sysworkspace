"""No host changes: boot recovery and maintenance compose read-only observations."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import workstation  # noqa: E402
from workstation_core import boot_policy, maintenance, queries  # noqa: E402


class BootRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.boot, self.esp = self.root / 'boot', self.root / 'esp'
        self.boot.mkdir()
        self.esp.mkdir()

    def write(self, root, name, data=b'fixture'):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def generation(self, name):
        self.write(self.boot, f'loader/entries/private-{name}.conf',
                   f'title PRIVATE_LABEL\nlinux /vmlinuz-{name}\ninitrd /initramfs-{name}.img\noptions root=PRIVATE_ROOT\n'.encode())
        self.write(self.boot, f'vmlinuz-{name}')
        self.write(self.boot, f'initramfs-{name}.img')

    def efi(self):
        for path in boot_policy.EFI_FILES[:2]:
            self.write(self.esp, path)

    def test_two_generations_and_efi_are_only_file_evidence(self):
        self.generation('old')
        self.generation('new')
        self.efi()
        before = {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        with patch.object(workstation.subprocess, 'run', side_effect=AssertionError('no commands')):
            report = boot_policy.collect_recovery(self.boot, self.esp)
        self.assertEqual(report['boot']['distinct_complete_kernels'], 2)
        self.assertEqual(report['verdict'], 'files-present')
        self.assertEqual(report['bootability'], 'not-assessed')
        self.assertNotIn('PRIVATE', json.dumps(report))
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()})

    def test_aliases_do_not_count_as_distinct_kernel_files(self):
        self.generation('new')
        self.efi()
        self.write(self.boot, 'loader/entries/alias.conf',
                   b'linux /./vmlinuz-new\ninitrd /initramfs-new.img\n')
        report = boot_policy.collect_recovery(self.boot, self.esp)
        self.assertEqual(report['boot']['distinct_complete_kernels'], 1)
        self.assertEqual(report['verdict'], 'attention')

    def test_missing_image_and_esp_are_attention(self):
        self.generation('old')
        self.generation('new')
        self.efi()
        (self.boot / 'vmlinuz-old').unlink()
        (self.esp / boot_policy.EFI_FILES[1]).write_bytes(b'')
        report = boot_policy.collect_recovery(self.boot, self.esp)
        self.assertEqual(report['verdict'], 'attention')
        self.assertEqual(report['esp']['grub'], 'empty')
        self.assertEqual(report['boot']['distinct_complete_kernels'], 1)

    def test_known_missing_files_survive_incomplete_boot_and_esp(self):
        self.generation('old')
        self.generation('new')
        self.generation('broken')
        (self.boot / 'vmlinuz-broken').unlink()
        self.write(self.boot, 'loader/entries/unsupported.conf',
                   b'linux /$kernel\ninitrd /initramfs-unsupported.img\n')
        shim = self.esp / boot_policy.EFI_FILES[0]
        shim.parent.mkdir(parents=True)
        shim.symlink_to(self.boot / 'vmlinuz-new')

        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = workstation.main(['boot', '--recovery', '--boot-root', str(self.boot),
                                     '--esp-root', str(self.esp), '--json', '--check'])
        report = json.loads(out.getvalue())
        self.assertEqual(code, 1)
        self.assertFalse(report['complete_in_supported_scope'])
        self.assertEqual(report['boot']['distinct_complete_kernels'], 2)
        self.assertEqual(report['esp']['shim'], 'unknown')
        self.assertEqual(len(report['findings']), 2)
        self.assertIn('BLS/kernel/initrd missing', report['findings'][0])
        self.assertIn('EFI files missing', report['findings'][1])

    def test_unknown_entries_cannot_prove_a_kernel_shortfall(self):
        self.generation('old')
        self.efi()
        self.write(self.boot, 'loader/entries/unsupported.conf', b'efi /EFI/Linux/uki.efi\n')
        report = boot_policy.collect_recovery(self.boot, self.esp)
        self.assertEqual(report['boot']['distinct_complete_kernels'], 1)
        self.assertEqual(report['verdict'], 'incomplete')
        self.assertEqual(report['findings'], [])

    def test_tuned_initrd_suffix_keeps_literal_image_evidence(self):
        self.efi()
        self.write(self.boot, 'vmlinuz')
        self.write(self.boot, 'loader/entries/tuned.conf',
                   b'linux /vmlinuz\ninitrd /initramfs.img $tuned_initrd\n')

        report = boot_policy.collect_recovery(self.boot, self.esp)
        self.assertEqual(report['boot']['entries'][0]['initrd'], ['missing', 'unknown'])
        self.assertEqual(report['verdict'], 'attention')
        self.assertFalse(report['complete_in_supported_scope'])

        self.write(self.boot, 'initramfs.img')
        report = boot_policy.collect_recovery(self.boot, self.esp)
        self.assertEqual(report['boot']['entries'][0]['initrd'], ['present', 'unknown'])
        self.assertEqual(report['boot']['distinct_complete_kernels'], 0)
        self.assertEqual(report['verdict'], 'incomplete')

    def test_omitted_esp_unknown_even_if_kernel_files_present(self):
        self.generation('old')
        self.generation('new')
        report = boot_policy.collect_recovery(self.boot)
        self.assertEqual(report['verdict'], 'incomplete')
        self.assertFalse(report['complete_in_supported_scope'])

    def test_reject_traversal_and_external_symlinks_without_reading_images(self):
        self.generation('new')
        self.efi()
        (self.boot / 'vmlinuz-new').unlink()
        (self.boot / 'vmlinuz-new').symlink_to(self.esp / boot_policy.EFI_FILES[0])
        self.write(self.boot, 'loader/entries/traverse.conf', b'linux /../esp/x\ninitrd /initramfs-new.img\n')
        report = boot_policy.collect_recovery(self.boot, self.esp)
        self.assertEqual(report['boot']['state'], 'unknown')
        self.assertFalse(report['complete_in_supported_scope'])
        self.assertEqual(report['boot']['distinct_complete_kernels'], 0)
        self.assertNotIn(str(self.root), json.dumps(report))

    def test_cli_recovery_mode_uses_explicit_paths_and_exit_codes(self):
        self.generation('old')
        self.generation('new')
        self.efi()
        with contextlib.redirect_stdout(io.StringIO()) as out, patch.object(workstation.subprocess, 'run', side_effect=AssertionError('no commands')):
            code = workstation.main(['boot', '--recovery', '--boot-root', str(self.boot), '--esp-root', str(self.esp), '--json', '--check'])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.getvalue())['bootability'], 'not-assessed')
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(workstation.main(['boot', '--recovery', '--boot-root', str(self.boot), '--check']), 2)
        (self.boot / 'vmlinuz-old').unlink()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(workstation.main(['boot', '--recovery', '--boot-root', str(self.boot), '--check']), 1)
        with self.assertRaises(ValueError):
            workstation.main(['boot', '--recovery'])
        with self.assertRaises(ValueError):
            workstation.main(['boot', '--boot-root', str(self.boot)])


class MaintenanceTests(unittest.TestCase):
    def fixtures(self, *, status=None, recovery=None, pending=None, services=None, doctor=None, boot=None):
        status = status or dict(packages=dict(available=True, missing=[], version_changed=[]),
                                flatpak=dict(available=True, missing=[]), home=dict(available=True, data=[]),
                                system=dict(available=True, data=[]))
        with patch.object(queries, 'doctor_report', return_value=doctor or dict(recovery_required=False, runtime_review_required=False, transaction_status='done', recovery_status_complete=True)), \
             patch.object(maintenance.package_review, 'offline_state', return_value=pending or dict(status='absent', pending=False)), \
             patch.object(maintenance.recovery_readiness, 'collect', return_value=recovery or dict(summary=dict(verdict='published', complete=True, risks=[]), publication_evidence='local-refs')), \
             patch.object(maintenance.boot_policy, 'collect_recovery', return_value=boot or dict(verdict='files-present', boot=dict(state='files-present', distinct_complete_kernels=2), esp=dict(state='files-present'), complete_in_supported_scope=True)), \
             patch.object(maintenance.platform, 'freedesktop_os_release', return_value={'ID': 'fedora'}), \
             patch.object(maintenance.platform, 'machine', return_value='x86_64'), \
             patch.object(maintenance.service_health, 'collect', return_value=services or dict(available=True, services=[])), \
             patch.object(workstation.subprocess, 'run', side_effect=AssertionError('no new commands')):
            return maintenance.collect(workstation, status, Path.home(), 'original')

    def test_no_findings_does_not_authorize_updates_or_claim_backup(self):
        report = self.fixtures()
        self.assertEqual(report['preflight'], 'no-current-findings')
        self.assertEqual(maintenance.exit_code(report), 0)
        self.assertFalse(report['update_authorized'])
        self.assertFalse(report['execute'])
        self.assertEqual(report['candidate_qualification'], 'not-assessed')
        self.assertEqual(report['independent_backup_restore'], 'not-assessed')

    def test_pending_dnf_is_attention_and_unreadable_is_unknown(self):
        self.assertEqual(maintenance.exit_code(self.fixtures(pending=dict(status='ready', pending=True))), 1)
        self.assertEqual(maintenance.exit_code(self.fixtures(pending=dict(status='unavailable', pending=True))), 2)
        self.assertEqual(maintenance.exit_code(self.fixtures(doctor=dict(recovery_required=False,
            runtime_review_required=False, transaction_status='unknown', recovery_status_complete=False))), 2)

    def test_unreadable_file_is_incomplete_and_preserved_external_is_excluded(self):
        status = dict(packages=dict(available=True, missing=[], version_changed=[]),
                      flatpak=dict(available=True, missing=[]),
                      home=dict(available=True, data=[dict(status='external')]),
                      system=dict(available=True, data=[dict(status='ROOT?')]))
        report = self.fixtures(status=status)
        self.assertEqual(maintenance.exit_code(report), 2)
        self.assertEqual(report['checks'][0]['detail'],
                         dict(differences=0, unknown_file_comparisons=1, unavailable=[]))
        status['system']['data'].append(dict(status='MODE'))
        report = self.fixtures(status=status)
        self.assertEqual(maintenance.exit_code(report), 1)
        self.assertEqual(report['checks'][0]['detail']['unknown_file_comparisons'], 1)

    def test_project_failure_is_reported_without_claiming_host_failure(self):
        report = self.fixtures(services=dict(available=True, services=[dict(reasons=['failed'], ownership='project-name-hint')]))
        self.assertEqual(report['preflight'], 'no-current-findings')
        self.assertEqual(next(row for row in report['checks'] if row['check'] == 'units-system')['detail']['project_hints'], 1)
        self.assertEqual(maintenance.exit_code(self.fixtures(services=dict(available=True, services=[dict(reasons=['failed'], ownership='unknown')]))), 1)

    def test_cli_emits_and_returns_preflight(self):
        report = self.fixtures()
        with patch.object(workstation, 'status', return_value={}), patch.object(maintenance, 'collect', return_value=report), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(workstation.main(['status', '--maintenance', '--json']), 0)
            self.assertEqual(json.loads(out.getvalue())['candidate_qualification'], 'not-assessed')


if __name__ == '__main__':
    unittest.main()
