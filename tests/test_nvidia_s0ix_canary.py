"""Synthetic guards and filesystem mutations only: no host/GPU/sleep calls."""
import contextlib
import importlib.util
import io
import json
import lzma
from pathlib import Path
import struct
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "scripts/benchmarks/nvidia-s0ix"


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, SOURCE / file)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


C = load("s0ix_test_loader", "load-canary.py")
P = load("s0ix_test_prepare", "prepare.py")


def plan():
    return {"schema": 1, "experiment": "s0ix-zero-one-boot", "prepared_boot_id": "old",
            "kernel": C.KERNEL, "kernel_build_id": C.KERNEL_ID, "candidate_build_id": C.CORE_ID}


def bls():
    return ("# retained comment\ntitle Fedora normal\nversion " + C.KERNEL + "\n"
            "linux /vmlinuz-" + C.KERNEL + "\ninitrd /initramfs-" + C.KERNEL + ".img $tuned_initrd\n"
            "options root=PRIVATE ro $tuned_params\ngrub_arg --unrestricted\n")


def native_unit(unit):
    action = {"nvidia-suspend.service": "suspend", "nvidia-resume.service": "resume",
              "nvidia-hibernate.service": "hibernate"}[unit]
    ordering = "After" if action == "resume" else "Before"
    tag = "hibernate" if action == "hibernate" else "suspend"
    return ("# /usr/lib/systemd/system/" + unit + "\n[Unit]\n"
            + "".join(ordering + "=" + target + "\n" for target in C.NATIVE_TARGETS[unit])
            + "[Service]\nType=oneshot\n"
            + 'ExecCondition=sh -c "/usr/bin/grep -qs \'UseKernelSuspendNotifiers: 0\' /proc/driver/nvidia/params"\n'
            + "ExecStart=/usr/bin/logger -t " + tag + ' -s "' + unit + '"\n'
            + 'ExecStart=/usr/bin/nvidia-sleep.sh "' + action + '"\n[Install]\n'
            + "".join("WantedBy=" + target + "\n" for target in C.NATIVE_TARGETS[unit])
            + "# /usr/lib/systemd/system/service.d/10-timeout-abort.conf\n"
            + "[Service]\nTimeoutStopFailureMode=abort\n")


class S0ixCanaryTests(unittest.TestCase):
    def tearDown(self):
        C.configure_profile("s0ix-zero")
        P.configure_profile("s0ix-zero")

    def test_exact_opt_ins_kernel_and_loaded_driver_guard(self):
        cmdline = "root=PRIVATE ro " + " ".join(C.OPT_INS)
        C.validate_plan(plan(), "new", C.KERNEL, cmdline, False)
        for boot, kernel, args, loaded in (
                ("old", C.KERNEL, cmdline, False), ("new", "changed", cmdline, False),
                ("new", C.KERNEL, cmdline, True), ("new", C.KERNEL, "", False),
                ("new", C.KERNEL, C.OPT_INS[0], False),
                ("new", C.KERNEL, cmdline + " " + C.OPT_INS[0], False),
                ("new", C.KERNEL, cmdline + " sysworkspace.nvidia_s0ix_canary=0", False),
                ("new", C.KERNEL, cmdline + " sysworkspace.ada_canary=1", False),
                ("new", C.KERNEL, cmdline + " gpu_unlock.targets=0000:c4:00.0", False),
                ("new", C.KERNEL, cmdline + " nvidia.NVreg_EnableS0ixPowerManagement=1", False),
                ("new", C.KERNEL, cmdline + " nvidia.NVreg_DynamicPowerManagement=3", False),
                ("new", C.KERNEL, cmdline + " init=/bin/sh", False)):
            with self.subTest(args=args, loaded=loaded), self.assertRaises(ValueError):
                C.validate_plan(plan(), boot, kernel, args, loaded)
        for field in ("schema", "experiment", "kernel_build_id", "candidate_build_id"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                C.validate_plan({**plan(), field: "changed"}, "new", C.KERNEL, cmdline, False)

    def test_already_loaded_is_preserved_before_any_native_command(self):
        with patch.object(C.Path, "read_text", return_value=" ".join(C.OPT_INS)), \
                patch.object(C.Path, "exists", return_value=True), \
                patch.object(C.os, "uname") as uname, patch.object(C, "command") as command, \
                patch.object(C.subprocess, "run") as run:
            uname.return_value.release = C.KERNEL
            with self.assertRaisesRegex(ValueError, "preserve"):
                C.attempt(plan(), "new", {})
        command.assert_not_called()
        run.assert_not_called()

    def test_early_boot_input_never_silently_skipped(self):
        with patch.object(C, "fingerprint") as fingerprint:
            with self.assertRaisesRegex(ValueError, "preboot"):
                C.verify_inputs({"/boot/initramfs-fixture.img": {}}, runtime=True)
        fingerprint.assert_not_called()
        with self.assertRaisesRegex(ValueError, "empty"):
            C.verify_inputs({})

    def test_missing_changed_or_retargeted_inputs_block_loading(self):
        expected = {"sha256": "digest", "links": [["/fixture", "/reviewed"]], "resolved": "/reviewed"}
        for current in ({**expected, "sha256": "changed"}, {**expected, "resolved": "/other"},
                        {**expected, "links": [["/fixture", "/other"]]}):
            with patch.object(C, "fingerprint", return_value=current), self.assertRaisesRegex(ValueError, "changed"):
                C.verify_inputs({"/fixture": expected}, runtime=True)
        with patch.object(C, "fingerprint", side_effect=FileNotFoundError), self.assertRaises(FileNotFoundError):
            C.verify_inputs({"/fixture": expected}, runtime=True)

    def test_preview_comes_from_native_command_with_explicit_final_option(self):
        args = C.modprobe_args()
        self.assertEqual(args[-2:], ["nvidia", "NVreg_EnableS0ixPowerManagement=0"])
        with patch.object(C, "command", return_value="native unchanged bytes\n") as command:
            self.assertEqual(C.preview(args), "native unchanged bytes\n")
        command.assert_called_once_with(args + ["--show-depends"], timeout=10)
        core = "insmod " + str(C.CORE)
        good = core + " NVreg_EnableS0ixPowerManagement=1 NVreg_DynamicPowerManagement=0x03 " + C.OPTION + "\n"
        self.assertEqual(C.validate_preview(good), [str(C.CORE)])
        for invalid in (core + "\n", good + good, good + "install nvidia /unreviewed\n",
                        good.replace(str(C.CORE), "/stock/nvidia.ko.xz"),
                        good.rstrip() + " NVreg_EnableS0ixPowerManagement=1\n"):
            with self.assertRaises(ValueError):
                C.validate_preview(invalid)

    def test_actual_proc_parameters_are_required_and_checked(self):
        raw = ("EnableS0ixPowerManagement: 0\nDynamicPowerManagement: 0x03\n"
               "PreserveVideoMemoryAllocations: 2\nUseKernelSuspendNotifiers: 1\n")
        values = C.params(raw)
        C.check_actual(values, s0ix=0)
        for field in values:
            with self.subTest(field=field), self.assertRaises(ValueError):
                C.check_actual({**values, field: 99}, s0ix=0)
        for invalid in (raw.replace("EnableS0ixPowerManagement: 0\n", ""), raw + raw):
            with self.assertRaises(ValueError):
                C.params(invalid)

    def test_build_id_note_and_compressed_elf_core(self):
        note = struct.pack("<III", 4, 20, 3) + b"GNU\0" + bytes.fromhex(C.CORE_ID)
        self.assertEqual(C.note_build_id(note), C.CORE_ID)
        with self.assertRaises(ValueError):
            C.note_build_id(note[:-1])
        raw = bytearray(128)
        raw[:6] = b"\x7fELF\x02\x01"
        struct.pack_into("<Q", raw, 40, 64)
        struct.pack_into("<HH", raw, 58, 64, 1)
        struct.pack_into("<I", raw, 68, 7)
        struct.pack_into("<QQ", raw, 88, 128, len(note))
        with tempfile.TemporaryDirectory() as folder:
            module = Path(folder) / "module.xz"
            module.write_bytes(lzma.compress(bytes(raw) + note))
            self.assertEqual(C.core_file_build_id(module), C.CORE_ID)

    def test_kernel_build_id_accepts_native_perf_label_without_weakening_pin(self):
        self.assertEqual(C.kernel_id(C.KERNEL_ID + " [kernel.kallsyms]\n"), C.KERNEL_ID)
        self.assertEqual(C.kernel_id(C.KERNEL_ID + "\n"), C.KERNEL_ID)
        for invalid in (None, "", "bad [kernel.kallsyms]", C.KERNEL_ID[:-1]):
            with self.assertRaises(ValueError):
                C.kernel_id(invalid)

    def test_marker_consumed_before_bad_json_and_receipt_preserved(self):
        boot = "12345678-1234-1234-1234-123456789abc"
        real_read_text = Path.read_text

        def read_text(path, *args, **kwargs):
            if str(path) == "/proc/sys/kernel/random/boot_id":
                return boot
            return real_read_text(path, *args, **kwargs)

        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            lib = base / "lib"
            state = base / "state"
            lib.mkdir()
            state.mkdir()
            installed = lib / "load-canary.py"
            installed.write_text("reviewed source")
            (state / "loader-armed").write_text("{broken")
            with patch.object(C, "LIB", lib), patch.object(C, "STATE", state), \
                    patch.object(C, "__file__", str(installed)), patch.object(C, "secure_path"), \
                    patch.object(C.os, "getuid", return_value=0), patch.object(C.os, "umask"), \
                    patch.object(Path, "read_text", read_text), patch.object(C, "attempt") as attempt:
                self.assertEqual(C.main(), 2)
                receipt = state / (boot + ".loader.json")
                first = receipt.read_bytes()
                self.assertEqual(json.loads(first)["status"], "failed_or_partial")
                self.assertFalse(json.loads(first)["daily_qualified"])
                self.assertEqual(receipt.stat().st_mode & 0o777, 0o600)
                self.assertFalse((state / "loader-armed").exists())
                self.assertTrue((state / (boot + ".loader-claimed")).exists())
                with self.assertRaises(FileExistsError):
                    C.main()
                self.assertEqual(receipt.read_bytes(), first)
            attempt.assert_not_called()

    def test_bls_preserves_normal_images_and_all_other_fields(self):
        original = bls()
        result = P.candidate_bls(original, {})
        self.assertEqual(original, bls())
        for old, new in zip(original.splitlines(), result.splitlines(), strict=True):
            if old.startswith("title "):
                self.assertIn("S0ix=0", new)
            elif old.startswith("options "):
                self.assertEqual(new, old + " " + " ".join(C.OPT_INS))
            else:
                self.assertEqual(old, new)
        for invalid in (original + "options ro\n", original.replace(C.KERNEL, "other"),
                        original.replace("$tuned_initrd", "/other.img"),
                        original.replace("ro $tuned_params", "ro sysworkspace.ada_canary=1"),
                        original.replace("$tuned_params", "$unreviewed")):
            with self.assertRaises(ValueError):
                P.candidate_bls(invalid, {})
        for env in ({"tuned_initrd": "/other.img"}, {"tuned_params": "sysworkspace.ada_canary=1"},
                    {"tuned_params": "$kernelopts"}):
            with self.assertRaises(ValueError):
                P.candidate_bls(original, env)

    def test_stock_image_inspection_rejects_any_early_nvidia_or_ada(self):
        for extra in ("usr/lib/modules/fixture/extra/nvidia/nvidia.ko.xz",
                      "usr/lib/modules/fixture/nvidia-modeset.ko.zst", "usr/lib/modules/fixture/gpu_unlock.ko.xz",
                      "usr/lib/firmware/gpu-unlock/asset.bin", "usr/lib/dracut/hooks/00-sysworkspace-ada.sh"):
            with patch.object(P.C, "command", return_value="cpio listing\n" + extra + "\n"):
                with self.subTest(extra=extra), self.assertRaisesRegex(ValueError, "early"):
                    P.inspect_image(Path("/boot/fixture.img"))
        with patch.object(P.C, "command", return_value="cpio listing\nusr/lib/modules/fixture/amdgpu.ko.xz\n"):
            self.assertEqual(len(P.inspect_image(Path("/boot/fixture.img"))), 64)

    def test_selection_rejects_changed_default_and_foreign_next(self):
        expected = P.boot_fields({"saved_entry": "normal", "tuned_params": "quiet"})
        with patch.object(P.Path, "glob", return_value=[]):
            P.check_selection({"saved_entry": "normal", "tuned_params": "quiet"}, expected)
            for env in ({"saved_entry": "other"}, {"saved_entry": "normal", "next_entry": "foreign"},
                        {"saved_entry": P.ENTRY}, {"saved_entry": "normal", "tuned_params": "changed"}):
                with self.assertRaises(ValueError):
                    P.check_selection(env, expected)
        with patch.object(P.Path, "glob", return_value=[Path("BootNext-fixture")]):
            with self.assertRaisesRegex(ValueError, "BootNext"):
                P.check_selection({"saved_entry": "normal"})

    def test_source_change_and_wrong_reviewed_digest_prevent_host_mutation(self):
        with patch.object(P, "native_checks") as native:
            with self.assertRaisesRegex(ValueError, "reviewed"):
                P.prepare("wrong")
        native.assert_not_called()
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            (base / "prepared.json").write_text(json.dumps({**plan(), "reviewed_sources_sha256": "changed"}))
            with patch.object(P.C, "STATE", base), patch.object(P.C, "secure_path"):
                with self.assertRaisesRegex(ValueError, "source changed"):
                    P.read_plan()

    def test_disarm_preserves_foreign_next_entry_and_retains_marker(self):
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder)
            (state / "loader-armed").write_text("evidence")
            env = {"saved_entry": "normal", "next_entry": "foreign"}
            with patch.object(P.C, "STATE", state), patch.object(P.C, "secure_path"), \
                    patch.object(P, "read_plan", return_value={"boot_fields": P.boot_fields(env)}), \
                    patch.object(P, "grubenv", return_value=env), \
                    patch.object(P.subprocess, "run") as run, contextlib.redirect_stdout(io.StringIO()):
                P.disarm()
            run.assert_not_called()
            retained = list(state.glob("disarmed-*.json"))
            self.assertEqual(len(retained), 1)
            self.assertEqual(retained[0].read_text(), "evidence")

    def test_retire_renames_only_own_bls_and_retains_data(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            entry = base / "own.conf"
            normal = base / "normal.conf"
            unit = base / "own.service"
            enabled = base / "own-enabled.service"
            entry.write_text("candidate")
            normal.write_text("normal unchanged")
            unit.write_text("reviewed unit")
            (base / "receipt-evidence").write_text("retain me")
            env = {"saved_entry": "normal", "next_entry": "foreign"}
            with patch.object(P.C, "secure_path"):
                artifacts = {str(path): P.C.fingerprint(path) for path in (entry, unit)}
            prepared = {"boot_fields": P.boot_fields(env), "artifact_hashes": artifacts}
            with patch.object(P.C, "STATE", base), patch.object(P.C, "secure_path"), \
                    patch.object(P, "BLS", entry), patch.object(P, "UNIT_PATH", unit), \
                    patch.object(P, "ENABLED", enabled), patch.object(P, "read_plan", return_value=prepared), \
                    patch.object(P, "grubenv", return_value=env), \
                    patch.object(P.subprocess, "run") as run, contextlib.redirect_stdout(io.StringIO()):
                P.retire()
            run.assert_not_called()
            self.assertFalse(entry.exists())
            self.assertEqual(entry.with_suffix(".conf.retired-sysworkspace").read_text(), "candidate")
            self.assertEqual(normal.read_text(), "normal unchanged")
            self.assertEqual((base / "receipt-evidence").read_text(), "retain me")
            self.assertTrue(unit.exists())

    def test_unit_is_exact_opt_in_and_does_not_require_stock_autoload(self):
        unit = (SOURCE / C.UNIT).read_text()
        for marker in C.OPT_INS:
            self.assertIn("ConditionKernelCommandLine=" + marker + "\n", unit)
        self.assertIn("Before=sysworkspace-nvidia-initfs-qualified.service", unit)
        self.assertIn("systemd-modules-load.service systemd-udev-trigger.service", unit)
        self.assertIn("After=systemd-remount-fs.service\n", unit)
        self.assertIn("WantedBy=sysinit.target\n", unit)
        self.assertNotIn("Requires=", unit)
        self.assertNotIn("ExecStop=", unit)

    def test_legacy_profile_has_explicit_final_coupled_options(self):
        C.configure_profile("legacy")
        self.assertEqual(C.LIB, Path("/usr/local/libexec/sysworkspace-nvidia-legacy"))
        self.assertEqual(C.STATE, Path("/var/lib/sysworkspace-nvidia-legacy"))
        self.assertEqual(C.UNIT, "sysworkspace-nvidia-legacy-canary.service")
        self.assertEqual(C.modprobe_args()[-3:], ["nvidia", "NVreg_UseKernelSuspendNotifiers=0",
                                                "NVreg_PreserveVideoMemoryAllocations=1"])
        self.assertEqual(C.modprobe_args(options=False)[-1], "nvidia")
        good = ("insmod " + str(C.CORE) + " NVreg_EnableS0ixPowerManagement=1 "
                "NVreg_PreserveVideoMemoryAllocations=2 NVreg_UseKernelSuspendNotifiers=1 "
                + " ".join(C.OPTIONS) + "\n")
        self.assertEqual(C.validate_preview(good), [str(C.CORE)])
        for invalid in (good.replace(" NVreg_PreserveVideoMemoryAllocations=1\n", "\n"),
                        good.rstrip() + " NVreg_UseKernelSuspendNotifiers=1\n",
                        good.replace(" ".join(C.OPTIONS), " ".join(reversed(C.OPTIONS)))):
            with self.assertRaisesRegex(ValueError, "final"):
                C.validate_preview(invalid)
        self.assertNotIn(C.OPTION, C.modprobe_args())

    def test_legacy_actual_policy_preserves_full_allocations_and_baseline_admission(self):
        C.configure_profile("legacy")
        actual = {"EnableS0ixPowerManagement": 1, "DynamicPowerManagement": 3,
                  "PreserveVideoMemoryAllocations": 1, "UseKernelSuspendNotifiers": 0}
        C.check_actual(actual)
        for field in actual:
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "policy"):
                C.check_actual({**actual, field: 99})
        with self.assertRaises(ValueError):
            C.check_actual({**actual, "PreserveVideoMemoryAllocations": 0})
        baseline = {**actual, "PreserveVideoMemoryAllocations": 2, "UseKernelSuspendNotifiers": 1}
        C.check_actual(baseline, s0ix=1)
        with self.assertRaises(ValueError):
            C.check_actual(actual, s0ix=1)

    def test_profiles_cannot_mix_opt_ins_or_prepared_plans(self):
        s0ix_opts = C.OPT_INS
        C.configure_profile("legacy")
        legacy_plan = {**plan(), "profile": "legacy", "experiment": "legacy-one-boot"}
        cmdline = " ".join(C.OPT_INS)
        C.validate_plan(legacy_plan, "new", C.KERNEL, cmdline, False)
        for invalid in (" ".join(s0ix_opts), cmdline + " " + s0ix_opts[1],
                        cmdline + " " + C.OPT_INS[1]):
            with self.assertRaises(ValueError):
                C.validate_plan(legacy_plan, "new", C.KERNEL, invalid, False)
        with self.assertRaises(ValueError):
            C.validate_plan(plan(), "new", C.KERNEL, cmdline, False)
        C.configure_profile("s0ix-zero")
        with self.assertRaises(ValueError):
            C.validate_plan(legacy_plan, "new", C.KERNEL, " ".join(s0ix_opts), False)

    def test_legacy_cli_identity_bls_and_unit_are_profile_specific(self):
        default = P.source_identity()
        output = io.StringIO()
        with patch("sys.argv", ["prepare.py", "--profile", "legacy", "--print-source-identity"]), \
                contextlib.redirect_stdout(output), patch.object(P, "native_checks") as native:
            P.main()
        native.assert_not_called()
        self.assertNotEqual(output.getvalue().strip(), default)
        self.assertEqual(output.getvalue().strip(), P.source_identity())
        self.assertEqual(P.ENTRY, "sysworkspace-nvidia-legacy-20261203")
        result = P.candidate_bls(bls(), {})
        self.assertIn("sysworkspace.nvidia_legacy_canary=1", result)
        self.assertNotIn("sysworkspace.nvidia_s0ix_canary=1", result)
        for old, new in zip(bls().splitlines(), result.splitlines(), strict=True):
            if not old.startswith(("title ", "options ")):
                self.assertEqual(old, new)
        unit = (SOURCE / P.C.UNIT).read_text()
        self.assertIn("/sysworkspace-nvidia-legacy/load-canary.py --profile legacy\n", unit)
        self.assertIn("ConditionKernelCommandLine=sysworkspace.nvidia_legacy_canary=1\n", unit)
        self.assertNotIn("sysworkspace.nvidia_s0ix_canary=1", unit)
        P.configure_profile("s0ix-zero")
        self.assertEqual(P.source_identity(), default)

    def test_native_units_require_effective_grep_commands_ordering_and_hooks(self):
        for unit in C.NATIVE_UNITS:
            good = native_unit(unit)
            C.validate_native_unit(unit, good)
            for bad in (good.replace("UseKernelSuspendNotifiers: 0", "UseKernelSuspendNotifiers: 1"),
                        good.replace("WantedBy=", "RequiredBy="),
                        good + "[Service]\nExecStart=\nExecStart=/unreviewed\n",
                        good + "[Service]\nExecCondition=\n",
                        good.replace("Type=oneshot", "Type=simple")):
                with self.subTest(unit=unit), self.assertRaises(ValueError):
                    C.validate_native_unit(unit, bad)
            ordering = "After" if unit == "nvidia-resume.service" else "Before"
            with self.assertRaisesRegex(ValueError, "ordering"):
                C.validate_native_unit(unit, good + "[Unit]\n" + ordering + "=\n")
        good = native_unit("nvidia-suspend.service")
        replaced = (good + "[Service]\nExecCondition=\n"
                    'ExecCondition=sh -c "/usr/bin/grep -qs \'Other: 0\' /proc/driver/nvidia/params"\n')
        with self.assertRaisesRegex(ValueError, "grep"):
            C.validate_native_unit("nvidia-suspend.service", replaced)

    def test_native_snapshot_pins_fragments_dropins_script_and_all_enabled_links(self):
        calls = []

        def command(args, timeout=30):
            calls.append(args)
            if args[1] == "is-enabled":
                return "enabled\n"
            self.assertEqual(args[1:3], ["--no-pager", "cat"])
            return native_unit(args[-1])

        def fingerprint(path, **kwargs):
            return {"sha256": "digest:" + str(path), "links": [], "resolved": str(path)}

        def resolve(path, **kwargs):
            return Path("/usr/lib/systemd/system") / path.name

        with patch.object(C, "command", side_effect=command), \
                patch.object(C, "fingerprint", side_effect=fingerprint), \
                patch.object(Path, "is_symlink", return_value=True), patch.object(Path, "resolve", resolve):
            snapshot = C.native_integration()
        self.assertEqual(snapshot["script"]["sha256"], "digest:/usr/bin/nvidia-sleep.sh")
        for unit in C.NATIVE_UNITS:
            data = snapshot["units"][unit]
            self.assertIn("/usr/lib/systemd/system/" + unit, data["inputs"])
            self.assertIn("/usr/lib/systemd/system/service.d/10-timeout-abort.conf", data["inputs"])
            for target in C.NATIVE_TARGETS[unit]:
                self.assertIn("/etc/systemd/system/" + target + ".wants/" + unit, data["inputs"])
        self.assertEqual(len(calls), 6)
        self.assertTrue(all(args[1] in ("is-enabled", "--no-pager") for args in calls))
        with patch.object(C, "native_integration", return_value=snapshot):
            C.verify_native_integration(snapshot)
            with self.assertRaisesRegex(ValueError, "changed"):
                C.verify_native_integration({**snapshot, "script": {"sha256": "changed"}})
        with patch.object(C, "native_integration") as current, self.assertRaises(ValueError):
            C.verify_native_integration(None)
        current.assert_not_called()

    def test_disabled_native_unit_and_missing_target_link_are_rejected(self):
        with patch.object(C, "fingerprint", return_value={}), \
                patch.object(C, "command", return_value="disabled\n"), \
                self.assertRaisesRegex(ValueError, "enabled"):
            C.native_integration()
        with tempfile.TemporaryDirectory() as name:
            fragment = Path(name) / "nvidia-suspend.service"
            text = native_unit(fragment.name).replace(
                "# /usr/lib/systemd/system/" + fragment.name, "# " + str(fragment), 1)
            fragment.write_text(text)
            real_resolve = Path.resolve

            def fixture_resolve(path, **kwargs):
                # This regression must also fail if it ever reaches a real
                # host unit, including on Fedora where that unit exists.
                self.assertEqual(path, fragment)
                return real_resolve(path, **kwargs)

            with patch.object(C, "fingerprint", return_value={}), \
                    patch.object(C, "command", side_effect=["enabled\n", text]), \
                    patch.object(Path, "is_symlink", return_value=False), \
                    patch.object(Path, "resolve", fixture_resolve), \
                    self.assertRaisesRegex(ValueError, "enablement"):
                C.native_integration()

    def test_legacy_runtime_verifies_native_units_before_load_and_procfs_after(self):
        C.configure_profile("legacy")
        preview = "insmod " + str(C.CORE) + " " + " ".join(C.OPTIONS) + "\n"
        prepared = {**plan(), "profile": "legacy", "experiment": "legacy-one-boot", "runtime_inputs": {},
                    "config_inventory": [], "native_integration": {"schema": 1}, "modprobe_preview": preview}
        raw = ("EnableS0ixPowerManagement: 1\nDynamicPowerManagement: 3\n"
               "PreserveVideoMemoryAllocations: 1\nUseKernelSuspendNotifiers: 0\n")

        def read_text(path):
            return raw if str(path) == "/proc/driver/nvidia/params" else " ".join(C.OPT_INS)

        events = []

        def verify_native(expected):
            self.assertEqual(expected, prepared["native_integration"])
            events.append("native_verified")

        def run(args, **kwargs):
            self.assertEqual(args, C.modprobe_args())
            self.assertEqual(events, ["native_verified"])
            events.append("loaded")
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        with patch.object(C.os, "uname", return_value=SimpleNamespace(release=C.KERNEL)), \
                patch.object(Path, "read_text", read_text), patch.object(Path, "exists", return_value=False), \
                patch.object(Path, "read_bytes", return_value=b"note"), patch.object(Path, "is_file", return_value=True), \
                patch.object(C, "command", return_value=C.KERNEL_ID), patch.object(C, "verify_inputs"), \
                patch.object(C, "config_inventory", return_value=[]), patch.object(C, "preview", return_value=preview), \
                patch.object(C, "note_build_id", return_value=C.CORE_ID), \
                patch.object(C, "verify_native_integration", side_effect=verify_native) as native, \
                patch.object(C.subprocess, "run", side_effect=run):
            record = {}
            C.attempt(prepared, "new", record)
            self.assertEqual(record["status"], "loaded_unqualified_legacy")
            self.assertTrue(record["procfs_suspend_interface"])
            native.assert_called_once()
            events.clear()
            with patch.object(Path, "is_file", return_value=False), self.assertRaisesRegex(ValueError, "interface"):
                C.attempt(prepared, "new", {})
            events.clear()
            with patch.object(C, "verify_native_integration", side_effect=ValueError("native changed")), \
                    patch.object(C.subprocess, "run") as forbidden_load, self.assertRaisesRegex(ValueError, "native changed"):
                C.attempt(prepared, "new", {})
            forbidden_load.assert_not_called()


if __name__ == "__main__":
    unittest.main()
