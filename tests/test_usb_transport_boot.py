import importlib.util
import contextlib
import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest import mock

PATH = Path(__file__).resolve().parents[1] / "scripts/benchmarks/usb-transport-boot.py"
SPEC = importlib.util.spec_from_file_location("usb_transport_boot_test", PATH)
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)


class USBTransportBoot(unittest.TestCase):
    def bls(self):
        return ("title normal\nversion " + M.C.KERNEL + "\nlinux /vmlinuz-" + M.C.KERNEL
                + "\ninitrd /initramfs-" + M.C.KERNEL + ".img $tuned_initrd\noptions $kernelopts $tuned_params\n")

    def test_only_title_and_single_argument_change_without_rebuilding_an_image(self):
        text = self.bls()
        result = M.render(text, {"kernelopts": "root=UUID=fixture ro", "tuned_params": ""})
        self.assertIn("options $kernelopts $tuned_params " + M.ARG + "\n", result)
        self.assertEqual(result.count(M.ARG), 1)
        before = [row for row in text.splitlines() if not row.startswith(("title ", "options "))]
        after = [row for row in result.splitlines() if not row.startswith(("title ", "options "))]
        self.assertEqual(before, after)
        self.assertNotIn("nvidia.NVreg", result)

    def test_ambiguous_or_different_boot_inputs_fail_closed(self):
        for text in (self.bls() + "options extra\n", self.bls().replace(M.C.KERNEL, "different"),
                     self.bls().replace(".img $tuned_initrd", ".img /extra.img")):
            with self.subTest(text=text), self.assertRaises(ValueError):
                M.render(text, {})

    def test_existing_usb_or_gpu_overrides_are_preserved_by_refusal(self):
        for arg in ("usb_storage.quirks=0781:55ae:u", "usbcore.quirks=0781:55ae:k",
                    "nvidia.NVreg_EnableS0ixPowerManagement=0", "sysworkspace.ada_canary=1"):
            with self.subTest(arg=arg), self.assertRaises(ValueError):
                M.render(self.bls(), {"kernelopts": arg})

    def test_nested_or_unknown_expansion_and_extra_initrd_fail_closed(self):
        for text, env in ((self.bls(), {"kernelopts": "$nested"}),
                          (self.bls().replace("$kernelopts", "$unknown"), {}),
                          (self.bls(), {"tuned_initrd": "/extra.img"})):
            with self.subTest(text=text, env=env), self.assertRaises(ValueError):
                M.render(text, env)

    def test_foreign_boot_selections_and_default_changes_are_preserved(self):
        env = {"saved_entry": "normal", "kernelopts": "root=fixture"}
        M.check_env(env, M.P.boot_fields(env), efi_pending=False)
        for state, pending in (({**env, "next_entry": "foreign"}, False), (env, True),
                               ({**env, "saved_entry": M.ENTRY}, False),
                               ({**env, "kernelopts": "changed"}, False)):
            with self.subTest(state=state, pending=pending), self.assertRaises(ValueError):
                M.check_env(state, M.P.boot_fields(env), efi_pending=pending)

    def test_only_exact_owned_next_is_accepted_when_explicitly_requested(self):
        env = {"saved_entry": "normal", "next_entry": M.ENTRY}
        M.check_env(env, own_next=True, efi_pending=False)
        with self.assertRaises(ValueError):
            M.check_env(env, efi_pending=False)
        with self.assertRaises(ValueError):
            M.check_env({**env, "next_entry": "foreign"}, own_next=True, efi_pending=False)

    def test_retirement_renames_only_exact_owned_entry_and_keeps_receipt(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            state, entry = root / "state", root / "own.conf"
            state.mkdir()
            entry.write_text("reviewed candidate")
            env = {"saved_entry": "normal"}
            plan = {"boot_fields": M.P.boot_fields(env), "candidate_sha256": M.C.sha(entry)}

            def secure(path, **kwargs):
                self.assertTrue(Path(path).is_relative_to(root), "host path forbidden")

            with mock.patch.object(M, "STATE", state), mock.patch.object(M, "BLS", entry), \
                    mock.patch.object(M, "read_plan", return_value=plan), \
                    mock.patch.object(M.P, "grubenv", return_value=env), \
                    mock.patch.object(M.C, "secure_path", side_effect=secure), contextlib.redirect_stdout(io.StringIO()):
                M.retire()
            self.assertFalse(entry.exists())
            self.assertEqual(entry.with_suffix(".conf.retired-sysworkspace").read_text(), "reviewed candidate")
            self.assertTrue((state / "retired.json").exists())

    def test_replaced_entry_is_preserved_and_cannot_be_retired(self):
        with tempfile.TemporaryDirectory() as name:
            entry = Path(name) / "own.conf"
            entry.write_text("foreign replacement")
            env = {"saved_entry": "normal"}
            plan = {"boot_fields": M.P.boot_fields(env), "candidate_sha256": hashlib.sha256(b"original").hexdigest()}
            with mock.patch.object(M, "BLS", entry), mock.patch.object(M, "read_plan", return_value=plan), \
                    mock.patch.object(M.P, "grubenv", return_value=env), mock.patch.object(M.C, "secure_path"), \
                    self.assertRaisesRegex(ValueError, "entry changed"):
                M.retire()
            self.assertEqual(entry.read_text(), "foreign replacement")

    def test_disarm_preserves_foreign_next_selection_without_native_mutation(self):
        env = {"saved_entry": "normal", "next_entry": "foreign"}
        with mock.patch.object(M, "read_plan", return_value={"boot_fields": M.P.boot_fields(env)}), \
                mock.patch.object(M.P, "grubenv", return_value=env), mock.patch.object(M.subprocess, "run") as run, \
                contextlib.redirect_stdout(io.StringIO()):
            M.disarm()
        run.assert_not_called()

    def test_arm_confirms_owned_one_shot_and_preserves_normal_boot_fields(self):
        with tempfile.TemporaryDirectory() as name:
            state = Path(name)
            env = {"saved_entry": "normal", "kernelopts": "root=fixture"}
            plan = {"boot_fields": M.P.boot_fields(env)}
            original_check = M.check_env

            def check(value, expected=None, *, own_next=False):
                original_check(value, expected, own_next=own_next, efi_pending=False)

            with mock.patch.object(M, "STATE", state), mock.patch.object(M, "read_plan", return_value=plan), \
                    mock.patch.object(M, "verify_inputs") as verify, mock.patch.object(M.P, "native_checks"), \
                    mock.patch.object(M.C, "secure_path", side_effect=lambda path, **kw:
                                      self.assertTrue(Path(path).is_relative_to(state))), \
                    mock.patch.object(M.P, "grubenv", side_effect=[env, {**env, "next_entry": M.ENTRY}]), \
                    mock.patch.object(M, "check_env", side_effect=check), mock.patch.object(M.subprocess, "run") as run, \
                    contextlib.redirect_stdout(io.StringIO()):
                M.arm()
            verify.assert_called_once_with(plan)
            run.assert_called_once_with(["/usr/bin/grub2-reboot", M.ENTRY], check=True, timeout=15)
            self.assertEqual(len(list(state.glob("armed-*.json"))), 1)


if __name__ == "__main__":
    unittest.main()
