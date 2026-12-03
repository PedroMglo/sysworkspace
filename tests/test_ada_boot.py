"""Exercise the actual early shell gate with a private PCI sysfs fixture."""
import importlib.util
import json
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
BOOT = ROOT / "scripts/benchmarks/ada-boot"
SPEC = importlib.util.spec_from_file_location("ada_boot", BOOT / "prepare.py")
PREPARE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PREPARE)


class AdaBootTests(unittest.TestCase):
    def test_retirement_retains_exact_bls_and_preserves_images_and_normal_default(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            bls = folder / "own.conf"
            bls.write_text("private fixture")
            image = folder / "image"
            image.write_bytes(b"retained")
            (folder / "prepared.json").write_text(json.dumps({
                "saved_entry": "normal", "artifact_hashes": {str(bls): PREPARE.sha(bls), str(image): PREPARE.sha(image)}}))
            with mock.patch.object(PREPARE, "STATE", folder), mock.patch.object(PREPARE, "BLS", bls), \
                    mock.patch.object(PREPARE, "IMAGE", image), \
                    mock.patch.object(PREPARE, "grubenv", return_value={"saved_entry": "normal"}):
                PREPARE.retire()
            self.assertFalse(bls.exists())
            self.assertEqual(bls.with_suffix(".conf.retired-sysworkspace").read_text(), "private fixture")
            self.assertEqual(image.read_bytes(), b"retained")
            self.assertTrue(json.loads((folder / "retired.json").read_text())["default_preserved"])

    def test_loaded_bootstrap_and_stale_preparation_do_not_claim_live_unlock(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            inputs = folder / "input"
            inputs.write_text("new kernel or driver")
            plan = {"status": "prepared_not_armed", "input_hashes": {str(inputs): "old hash"}}
            (folder / "prepared.json").write_text(json.dumps(plan))
            exists = Path.exists

            def loaded(path):
                return str(path) == "/sys/module/gpu_unlock" or exists(path)

            with mock.patch.object(PREPARE, "STATE", folder), \
                    mock.patch.object(PREPARE, "DEVICE", folder / "no-device"), \
                    mock.patch.object(PREPARE, "grubenv", return_value={"saved_entry": "normal"}), \
                    mock.patch.object(Path, "exists", loaded):
                result = PREPARE.status()
            self.assertFalse(result["prepared_inputs_current"])
            self.assertEqual(result["changed_or_missing_inputs"], [str(inputs)])
            self.assertTrue(result["live"]["bootstrap_module_loaded"])
            self.assertEqual(result["live"]["unlock_state"], "not_measured")
            self.assertFalse(result["live"]["daily_qualified"])

    def gate(self, folder, message, enabled=True, override="(null)", bound=False, expected_rc=0,
             hold=False, hold_rc=0, d3hot=False, initial_d3cold="1"):
        hook = (BOOT / "00-sysworkspace-ada.sh").read_text()
        pci = folder / "pci"
        pci.mkdir()
        for field, value in (("vendor", "0x10de"), ("device", "0x28a0"), ("driver_override", override),
                             ("d3cold_allowed", initial_d3cold)):
            (pci / field).write_text(value + "\n")
        if bound:
            (pci / "driver").symlink_to(folder)
        hook = hook.replace("PCI_DIR=/sys/bus/pci/devices/0000:c4:00.0", "PCI_DIR=" + shlex.quote(str(pci)))
        hook = hook.replace("LOG_DIR=/run/initramfs", "LOG_DIR=" + shlex.quote(str(folder / "logs")))
        # Only the OS/hardware boundary is mocked. In particular modprobe
        # returns 0 even when the GPU transaction was unsuccessful upstream.
        functions = f"""
getarg() {{ case "$1" in
sysworkspace.ada_canary) echo {int(enabled)};;
gpu_unlock.targets) echo 0000:c4:00.0;;
gpu_unlock.ad107_experimental) echo 1;; esac; }}
uname() {{ echo 7.3.6-200.fc44.x86_64; }}
cat() {{ case "$1" in
*/product_name) echo ProArt PX13 HN7306WV_HN7306WV;;
*) command cat "$@";; esac; }}
info() {{ :; }}
warn() {{ :; }}
modprobe() {{
 if [ "$1" = sw_ada_hold ]; then
  printf attempted > {shlex.quote(str(folder / 'hold-attempt'))}; return {hold_rc};
 fi
 printf attempted > {shlex.quote(str(folder / 'attempt'))}; return 0;
}}
dmesg() {{ printf '%s\\n' {shlex.quote(message)}; }}
"""
        if hold:
            functions = functions.replace("sysworkspace.ada_canary)", "sysworkspace.ada_hold) echo 1;;\nsysworkspace.ada_canary)")
        if d3hot:
            functions = functions.replace("sysworkspace.ada_canary)", "sysworkspace.ada_d3hot) echo 1;;\nsysworkspace.ada_canary)")
        script = folder / "hook.sh"
        script.write_text(hook)
        result = subprocess.run(["/bin/sh", "-c", functions + "\n. " + shlex.quote(str(script))], timeout=5)
        self.assertEqual(result.returncode, expected_rc)

    def test_zero_modprobe_status_without_gpu_success_keeps_pci_binding_held(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            self.gate(folder, "pci 0000:c4:00.0: gpu_unlock: unlock failed (-16)")
            self.assertEqual((folder / "pci/driver_override").read_text().strip(), "sysworkspace_ada_hold")
            self.assertIn("PCI binding held", (folder / "logs/sysworkspace-ada-status").read_text())

    def test_only_exact_card_transaction_success_releases_the_hold(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            self.gate(folder, "[ 2.123] pci 0000:c4:00.0: gpu_unlock: unlocked")
            self.assertEqual((folder / "pci/driver_override").read_text().strip(), "")
            self.assertIn("handoff permitted", (folder / "logs/sysworkspace-ada-status").read_text())

    def test_success_for_a_different_card_does_not_release_the_hold(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            self.gate(folder, "pci 0000:01:00.0: gpu_unlock: unlocked")
            self.assertEqual((folder / "pci/driver_override").read_text().strip(), "sysworkspace_ada_hold")

    def test_no_optin_never_calls_modprobe(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            self.gate(folder, "", enabled=False)
            self.assertFalse((folder / "attempt").exists())

    def test_foreign_override_is_preserved_without_firmware_attempt(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            self.gate(folder, "", override="vfio-pci", expected_rc=1)
            self.assertFalse((folder / "attempt").exists())
            self.assertEqual((folder / "pci/driver_override").read_text().strip(), "vfio-pci")

    def test_bound_device_is_preserved_without_override_or_firmware_attempt(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            self.gate(folder, "", bound=True)
            self.assertFalse((folder / "attempt").exists())
            self.assertEqual((folder / "pci/driver_override").read_text().strip(), "(null)")

    def test_held_variant_acquires_reference_before_releasing_pci_hold(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            self.gate(folder, "pci 0000:c4:00.0: gpu_unlock: unlocked", hold=True)
            self.assertTrue((folder / "hold-attempt").exists())
            self.assertEqual((folder / "pci/driver_override").read_text().strip(), "")

    def test_failed_pm_reference_keeps_pci_binding_held(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            self.gate(folder, "pci 0000:c4:00.0: gpu_unlock: unlocked", hold=True, hold_rc=1, expected_rc=1)
            self.assertEqual((folder / "pci/driver_override").read_text().strip(), "sysworkspace_ada_hold")

    def test_d3hot_variant_changes_only_target_policy_and_does_not_load_holder(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            self.gate(folder, "pci 0000:c4:00.0: gpu_unlock: unlocked", d3hot=True)
            self.assertEqual((folder / "pci/d3cold_allowed").read_text().strip(), "0")
            self.assertEqual((folder / "pci/driver_override").read_text().strip(), "")
            self.assertFalse((folder / "hold-attempt").exists())

    def test_d3hot_variant_preserves_unexpected_policy_without_firmware_transaction(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            self.gate(folder, "", d3hot=True, initial_d3cold="0", expected_rc=1)
            self.assertFalse((folder / "attempt").exists())
            self.assertEqual((folder / "pci/d3cold_allowed").read_text().strip(), "0")

    def test_conflicting_variants_do_not_execute_firmware(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            self.gate(folder, "", hold=True, d3hot=True, expected_rc=1)
            self.assertFalse((folder / "attempt").exists())

    def test_bls_changes_only_candidate_title_image_and_exact_arguments(self):
        source = ("title Fedora\nlinux /vmlinuz-" + PREPARE.KERNEL +
                  "\ninitrd /initramfs-" + PREPARE.KERNEL +
                  ".img $tuned_initrd\noptions root=UUID=fixture ro quiet\ngrub_users $grub_users\n")
        candidate = PREPARE.candidate_bls(source)
        self.assertIn("options root=UUID=fixture ro quiet " + " ".join(PREPARE.ARGS), candidate)
        self.assertIn("linux /vmlinuz-" + PREPARE.KERNEL + "\n", candidate)
        self.assertIn("initrd /" + PREPARE.IMAGE.name + " $tuned_initrd\n", candidate)
        self.assertIn("grub_users $grub_users\n", candidate)
        with self.assertRaises(ValueError):
            PREPARE.candidate_bls(source.replace(" ro quiet", " ro quiet gpu_unlock.targets=all"))
