"""Check 6 GiB across a system-PM control or a partial test of device callbacks.

Ordinary owner only; run in a reserved window. Signal/terminate only owned
children. Raw stays private. Root helper preserves foreign alarms/inhibitors.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

from workload_guard import external_workloads, processes

REPO = Path(__file__).resolve().parents[3]
BINARY = REPO / "local/rtd3-20261201/vram-resume"
SHA = "8e800530df67e9488cd6a1c4516aca019cc8f5238efbbf5f007acfb24239b14d"


def previous_platform_failure(directory):
    for path in directory.glob("*/receipt.json"):
        record = json.loads(path.read_text())
        result = record.get("suspend_result", {})
        if (result.get("platform_health", {}).get("passed") is False
                or (result.get("system_suspend_requested") and record.get("status") == "failed")):
            return path.parent.name
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label")
    controls = parser.add_mutually_exclusive_group()
    controls.add_argument("--normal-d3hot-control", action="store_true")
    controls.add_argument("--normal-s2idle-control", action="store_true")
    parser.add_argument("--trace-callbacks", action="store_true", help="private trace on a normal control")
    parser.add_argument("--pm-test-devices", action="store_true", help="partial callback test, not actual s2idle")
    args = parser.parse_args()
    if (args.pm_test_devices or args.trace_callbacks) and not (args.normal_d3hot_control or args.normal_s2idle_control):
        parser.error("callback diagnostics require a normal control without Ada")
    if os.getuid() == 0 or not re.fullmatch(r"[a-z0-9-]{1,60}", args.label):
        raise SystemExit("ordinary owner and fresh simple label required")
    options = Path("/proc/cmdline").read_text().split()
    if args.normal_d3hot_control or args.normal_s2idle_control:
        if (any(x.startswith(("sysworkspace.ada", "gpu_unlock.")) for x in options)
                or Path("/sys/module/gpu_unlock").exists()):
            raise SystemExit("normal control requires baseline without Ada helper")
    elif "sysworkspace.ada_d3hot=1" not in options:
        raise SystemExit("exact D3hot canary required")
    if hashlib.sha256(BINARY.read_bytes()).hexdigest() != SHA:
        raise SystemExit("VRAM fixture changed; explicit rebuild qualification required")
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    boot_directory = REPO / "local/px13-unlock-20261201" / ("boot-" + boot)
    failed = previous_platform_failure(boot_directory)
    if failed:
        raise SystemExit("prior platform failure in this boot; review/recovery required: " + failed)
    memory = Path("/proc/meminfo").read_text()
    available = int(re.search(r"^MemAvailable:\s*(\d+) kB$", memory, re.M).group(1)) * 1024
    if available < 12 * 2**30:
        raise SystemExit("preserve other memory users; at least 12 GiB available required for the copy/restore trial")
    owned = (os.getpid(), processes()[os.getpid()]["starttime"])
    busy = external_workloads(owned=owned)
    if busy:
        raise SystemExit("external work preserved: " + json.dumps(busy))
    os.umask(0o077)
    dest = boot_directory / args.label
    dest.parent.mkdir(mode=0o700, exist_ok=True)
    dest.mkdir(mode=0o700)
    record = {"boot_id": boot, "fixture_sha256": SHA, "normal_d3hot_control": args.normal_d3hot_control,
              "pm_test_devices": args.pm_test_devices, "trace_callbacks": args.trace_callbacks or args.pm_test_devices,
              "normal_s2idle_control": args.normal_s2idle_control,
              "initial_mem_available_bytes": available,
              "nvidia_params": dict(re.findall(
                  r"^(EnableS0ixPowerManagement|PreserveVideoMemoryAllocations|UseKernelSuspendNotifiers|DynamicPowerManagement):\s*(\S+)",
                  Path("/proc/driver/nvidia/params").read_text(), re.M)),
              "status": "started", "mono_start": time.monotonic()}
    output = dest / "vram.txt"
    with output.open("x") as out, (dest / "vram.err").open("x") as err:
        inhibitor = subprocess.Popen(["systemd-inhibit", "--what=sleep", "--mode=block",
                                      "--why=Sysworkspace-VRAM-setup", "/usr/bin/sleep", "180"], stderr=err)
        process = None
        pidfd = None
        try:
            process = subprocess.Popen([str(BINARY)], stdout=out, stderr=err)
            pidfd = os.pidfd_open(process.pid)
            for _ in range(100):
                if output.read_text().startswith("READY "):
                    break
                if process.poll() is not None or inhibitor.poll() is not None:
                    raise RuntimeError("fixture/setup inhibitor failed before READY")
                busy = external_workloads(owned=owned)
                if busy:
                    raise RuntimeError("external work preserved: " + json.dumps(busy))
                time.sleep(.1)
            else:
                raise RuntimeError("VRAM READY deadline exceeded")
            record.update(fixture_pid=process.pid, ready=output.read_text())
            with (dest / "progress.json").open("w") as progress:
                json.dump({**record, "phase": "fixture_ready_before_suspend"}, progress, indent=2)
                progress.flush()
                os.fsync(progress.fileno())
            print(json.dumps({"event": "fixture_ready", "own_pid": process.pid}), flush=True)
            # Release only our setup blocker. Native systemctl must still
            # respect every foreign inhibitor before attempting suspension.
            inhibitor.terminate()
            inhibitor.wait(timeout=5)
            command = ["pkexec", sys.executable, "-I", "-B", str(Path(__file__).with_name("suspend-system.py")),
                       "--controller", str(owned[0]), str(owned[1])]
            if args.normal_d3hot_control:
                command.append("--normal-d3hot-control")
            if args.normal_s2idle_control:
                command.append("--normal-s2idle-control")
            if args.trace_callbacks:
                command.append("--trace-callbacks")
            if args.pm_test_devices:
                command.append("--pm-test-devices")
            root = subprocess.run(command,
                                  capture_output=True, text=True, timeout=150)
            record.update(suspend_rc=root.returncode, suspend_stdout=root.stdout, suspend_stderr=root.stderr)
            if root.stdout.strip():
                record["suspend_result"] = json.loads(root.stdout)
            if root.returncode:
                raise RuntimeError("suspend/resume not confirmed; no further CUDA verification requested")
            signal.pidfd_send_signal(pidfd, signal.SIGUSR1)
            record["fixture_rc"] = process.wait(timeout=30)
            record["output"] = output.read_text()
            record["status"] = "passed" if root.returncode == 0 and process.returncode == 0 else "failed"
        except BaseException as error:
            record.update(status="failed", error=str(error))
            raise
        finally:
            cleanup_errors = []
            for child in (process, inhibitor):
                if child is not None and child.poll() is None:
                    try:
                        child.terminate()
                        try:
                            child.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            child.kill()  # only this unreaped direct child, never a foreign PID
                            child.wait(timeout=5)
                    except (OSError, subprocess.TimeoutExpired) as error:
                        cleanup_errors.append({"own_pid": child.pid, "error": str(error)})
            if pidfd is not None:
                os.close(pidfd)
            if cleanup_errors:
                record.update(status="failed", cleanup_errors=cleanup_errors)
            record["mono_end"] = time.monotonic()
            (dest / "receipt.json").write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps(record), flush=True)
    raise SystemExit(0 if record["status"] == "passed" else 2)


if __name__ == "__main__":
    main()
