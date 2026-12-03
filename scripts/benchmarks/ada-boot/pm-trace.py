"""Bounded, private tracefs capture of three static system-PM tracepoints.

Usage by the root controller::

    with Capture() as capture:
        if not capture.report["setup_complete"]:
            abort_before_any_pm_test_or_policy_change()
        # The controller alone performs/authorizes the sleep operation.
        report = capture.snapshot()  # after resume; stops this instance
    # report is the SAME dict, now including cleanup and final coverage.

No suspend, pm_test, GPU access, debug flags, inhibitor, dynamic event, unit or
global tracing control is used here. The standalone ``admit`` action only checks
the exact platform, captures for 100 ms and cleans up. JSON/raw output is private.

Userspace freezes during system sleep. Data is held in RAM and is lost after a
forced power-off; this helper cannot diagnose a failed resume that never returns
control. Complete coverage describes this bounded capture, not a passing resume.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import time

TRACE_ROOT = Path("/sys/kernel/tracing")
PREFIX = "sysworkspace-ada-pm-"
EVENTS = ("device_pm_callback_start", "device_pm_callback_end", "suspend_resume")
CPU_COUNT = 24
BUFFER_KB = 1024
# ftrace rounds buffer requests by pages and accounts for ring-buffer metadata.
# Historical admission on the exact pinned Build ID observed request64 -> "67";
# that capacity subsequently dropped events during TEST_DEVICES. The larger
# request1024 -> "1027" contract is a candidate: native admission must confirm it
# before any PM operation. Keep the exact Build ID and readback guards, not an
# interval. The attribute does not measure physically allocated KiB.
BUFFER_READBACK_KB = 1027
# TEST_DEVICES already produced ~639 kB. Real sleep adds late/noirq phases;
# retain a bounded 4 MiB text budget rather than assume the 1 MiB partial budget.
RAW_LIMIT = 4 * 1024 * 1024
CONTROL_LIMIT = 64 * 1024
STATS_LIMIT = 4096
KERNEL = "7.3.6-200.fc44.x86_64"
KERNEL_BUILD_ID = "5e01708db7500dec84d4fd9ba3d1be168095c012"
SKU = "ProArt PX13 HN7306WV_HN7306WV"
LOSS_FIELDS = {"overrun": "overrun", "commit overrun": "commit_overrun", "dropped events": "dropped_events"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def clocks():
    result = {"monotonic_s": time.monotonic(), "boottime_s": None}
    clock = getattr(time, "CLOCK_BOOTTIME", None)
    if clock is not None:
        result["boottime_s"] = time.clock_gettime(clock)
    return result


def identity():
    return {"kernel": os.uname().release, "pid": os.getpid(),
            "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
            "source_sha256": sha(Path(__file__).read_bytes())}


def parse_stats(text):
    values = {}
    for row in text.splitlines():
        if not row.strip():
            continue
        if ":" not in row:
            raise ValueError("unrecognized per-CPU stats row")
        key, value = (part.strip() for part in row.split(":", 1))
        if not key or key in values:
            raise ValueError("empty/duplicate per-CPU stats field")
        values[key] = value
    counters = {}
    for key in ("entries", *LOSS_FIELDS):
        if key not in values or not re.fullmatch(r"\d+", values[key]):
            raise ValueError("missing/invalid per-CPU counter: " + key)
        counters[key] = int(values[key])
    return {"raw": text, "counters": counters, "fields": values}


class Capture:
    """Single-use context manager; setup/IO failures become partial reports.

    ``trace_root``/``name`` support isolated fixture tests and explicit naming.
    Existing names are always refused, including our own prefix. No file or
    directory is created outside the newly owned instance. Body exceptions are
    propagated; observation/cleanup errors never replace them.
    """

    def __init__(self, trace_root=TRACE_ROOT, name=None):
        self.root = Path(trace_root)
        self.name = name if name is not None else PREFIX + str(os.getpid()) + "-" + secrets.token_hex(6)
        self.instance = self.root / "instances" / self.name
        self.report = {
            "schema": 1, "setup_complete": False, "coverage_complete": False,
            "raw_trace": "", "raw_trace_bytes": 0, "stats": {}, "stats_before": {},
            "loss": {"overrun": 0, "commit_overrun": 0, "dropped_events": 0, "trace_lost_events": 0},
            "truncated": False, "errors": [], "events": {}, "instance_removed": False,
            "identity": {"instance": str(self.instance), "name": self.name,
                         "expected_cpus": CPU_COUNT, "buffer_size_kb_requested": BUFFER_KB,
                         "buffer_size_kb_readback": None, "buffer_size_kb_readback_raw": None,
                         "buffer_readback_contract_build_id": KERNEL_BUILD_ID,
                         "raw_limit_bytes": RAW_LIMIT},
            "observations": {}, "snapshot_taken": False, "tracing_stopped": False,
            "limitations": ["userspace freezes during system sleep",
                            "RAM trace is lost on forced power-off",
                            "buffer_size_kb readback is not a physical allocation measurement",
                            "coverage does not establish a successful suspend/resume"],
        }
        self._entered = False
        self._created = False
        self._cleanup_attempted = False
        self._inode = None
        self._fd = None
        self._attempted_events = []

    def _error(self, phase, error):
        self.report["errors"].append({"phase": phase, "type": type(error).__name__, "error": str(error)})
        self.report["coverage_complete"] = False

    def _observe(self, phase):
        try:
            self.report["observations"][phase] = clocks()
        except Exception as error:
            self._error("clock:" + phase, error)

    def _validate_root(self):
        if not self.root.is_absolute() or self.root.resolve(strict=True) != self.root:
            raise ValueError("canonical tracefs root required")
        for path in (self.root, self.root / "instances"):
            info = path.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid or info.st_mode & 0o022:
                raise ValueError("root-owned, non-writable tracefs directory required: " + str(path))

    def _mkdir_instance(self):
        self.instance.mkdir(mode=0o700)
        self._created = True
        info = self.instance.lstat()
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError("new instance is not a directory")
        self._inode = (info.st_dev, info.st_ino)
        self.report["identity"].update(device=info.st_dev, inode=info.st_ino)
        self._fd = os.open(self.instance, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        opened = os.fstat(self._fd)
        if (opened.st_dev, opened.st_ino) != self._inode:
            raise ValueError("new instance changed while opening")

    def _assert_instance(self):
        if not self._created or self._inode is None:
            raise ValueError("no owned instance")
        info = self.instance.lstat()
        if not stat.S_ISDIR(info.st_mode) or (info.st_dev, info.st_ino) != self._inode:
            raise ValueError("instance identity changed; preserve replacement")

    def _open(self, relative, flags):
        self._assert_instance()
        parts = Path(relative).parts
        if not parts or Path(relative).is_absolute() or any(part in (".", "..") for part in parts):
            raise ValueError("fixed instance-relative control required")
        parent = os.dup(self._fd)
        try:
            for part in parts[:-1]:
                child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
                os.close(parent)
                parent = child
            return os.open(parts[-1], flags | os.O_NOFOLLOW, dir_fd=parent)
        finally:
            os.close(parent)

    def _read_bytes(self, relative, limit):
        fd = self._open(relative, os.O_RDONLY)
        with os.fdopen(fd, "rb") as stream:
            raw = stream.read(limit + 1)
        return raw[:limit], len(raw) > limit

    def _read(self, relative, limit=CONTROL_LIMIT):
        raw, truncated = self._read_bytes(relative, limit)
        if truncated:
            raise ValueError("instance input exceeds its bound: " + relative)
        return raw.decode("utf-8")

    def _write(self, relative, value):
        fd = self._open(relative, os.O_WRONLY | os.O_TRUNC)
        with os.fdopen(fd, "w") as stream:
            stream.write(value + "\n")

    def _set(self, relative, value):
        self._write(relative, value)
        if self._read(relative).strip() != value:
            raise ValueError("instance control did not retain value: " + relative)

    def _event_identity(self, event):
        base = "events/power/" + event
        raw, truncated = self._read_bytes(base + "/format", CONTROL_LIMIT)
        if truncated:
            raise ValueError("event format exceeds bound: " + event)
        text = raw.decode("utf-8")
        event_id = self._read(base + "/id").strip()
        names = re.findall(r"^name:\s*(\S+)\s*$", text, re.M)
        ids = re.findall(r"^ID:\s*(\d+)\s*$", text, re.M)
        if names != [event] or not event_id.isdecimal() or ids != [event_id]:
            raise ValueError("static tracepoint identity mismatch: " + event)
        return {"system": "power", "name": event, "id": int(event_id), "format_sha256": sha(raw)}

    def _stats(self, phase):
        fd = self._open("per_cpu", os.O_RDONLY | os.O_DIRECTORY)
        try:
            present = sorted(name for name in os.listdir(fd) if re.fullmatch(r"cpu\d+", name))
        finally:
            os.close(fd)
        expected = ["cpu" + str(cpu) for cpu in range(CPU_COUNT)]
        if set(present) != set(expected):
            self._error(phase, ValueError("requires all 24 CPU stats; present=" + ",".join(present)))
        result = {}
        for cpu in expected:
            try:
                result[cpu] = parse_stats(self._read("per_cpu/" + cpu + "/stats", STATS_LIMIT))
            except Exception as error:
                self._error(phase + ":" + cpu, error)
                result[cpu] = {"error": str(error)}
        return result

    def __enter__(self):
        if self._entered:
            raise RuntimeError("Capture is single-use")
        self._entered = True
        try:
            if not re.fullmatch(re.escape(PREFIX) + r"[A-Za-z0-9_-]{1,80}", self.name):
                raise ValueError("own instance prefix and a simple unique suffix required")
            self.report["identity"].update(identity())
            self._validate_root()
            self._mkdir_instance()
            # FIRST write: this newly owned instance must be off during setup.
            self._set("tracing_on", "0")
            self._set("current_tracer", "nop")
            self._set("events/enable", "0")
            self._write("buffer_size_kb", str(BUFFER_KB))
            readback = self._read("buffer_size_kb").strip()
            self.report["identity"]["buffer_size_kb_readback_raw"] = readback
            self.report["identity"]["buffer_size_kb_readback"] = int(readback) if readback.isdecimal() else None
            if readback != str(BUFFER_READBACK_KB):
                raise ValueError("buffer_size_kb request " + str(BUFFER_KB) + " must read exactly "
                                 + str(BUFFER_READBACK_KB) + " on pinned kernel; readback=" + readback)
            self._set("options/overwrite", "0")
            available = self._read("trace_clock").split()
            self.report["identity"]["available_trace_clocks"] = available
            if "boot" not in [value.strip("[]") for value in available]:
                raise ValueError("boot trace clock unavailable; no fallback clock")
            self._write("trace_clock", "boot")
            selected = self._read("trace_clock").split()
            if "[boot]" not in selected and selected != ["boot"]:
                raise ValueError("boot trace clock not selected")
            self.report["identity"]["trace_clock"] = "boot"
            for event in EVENTS:
                self.report["events"]["power:" + event] = self._event_identity(event)
                self._attempted_events.append(event)
                self._set("events/power/" + event + "/enable", "1")
            self.report["stats_before"] = self._stats("setup_stats")
            if self.report["errors"]:
                raise ValueError("incomplete initial per-CPU coverage")
            for data in self.report["stats_before"].values():
                if any(data["counters"][field] for field in LOSS_FIELDS):
                    raise ValueError("new private instance already reports lost events")
            self._observe("start")
            if self.report["errors"]:
                raise ValueError("capture clock observation failed")
            self._set("tracing_on", "1")
            self.report["setup_complete"] = True
        except Exception as error:
            self._error("setup", error)
            self._cleanup()
        return self

    def snapshot(self):
        """Stop and read the private capture, returning the persistent report dict.

        Call after userspace has resumed. Repeated calls return the first result;
        coverage remains false until __exit__ confirms complete cleanup.
        """
        if self.report["snapshot_taken"] or not self.report["setup_complete"]:
            return self.report
        self.report["snapshot_taken"] = True
        try:
            self._set("tracing_on", "0")
            self.report["tracing_stopped"] = True
        except Exception as error:
            self._error("stop", error)
        self._observe("snapshot")
        try:
            self.report["stats"] = self._stats("snapshot_stats")
            for data in self.report["stats"].values():
                for field, summary in LOSS_FIELDS.items():
                    self.report["loss"][summary] += data.get("counters", {}).get(field, 0)
        except Exception as error:
            self._error("snapshot_stats", error)
        try:
            raw, truncated = self._read_bytes("trace", RAW_LIMIT)
            self.report["truncated"] = truncated
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError as error:
                self._error("raw_decode", error)
                text = raw.decode("utf-8", errors="replace")
            encoded = text.encode("utf-8")
            if len(encoded) > RAW_LIMIT:
                text = encoded[:RAW_LIMIT].decode("utf-8", errors="ignore")
                self.report["truncated"] = True
            if raw and not raw.endswith(b"\n"):
                self.report["truncated"] = True
            self.report["raw_trace"] = text
            self.report["raw_trace_bytes"] = len(text.encode("utf-8"))
            lost = re.findall(r"(?mi)^\s*(?:CPU:\s*\d+\s+)?\[\s*LOST\s+(\d+)\s+EVENTS\s*\]", text)
            self.report["loss"]["trace_lost_events"] = sum(map(int, lost))
            markers = re.findall(r"(?mi)^\s*(?:CPU:\s*\d+\s+)?\[[^\n]*LOST[^\n]*EVENTS[^\n]*\]", text)
            if len(markers) != len(lost):
                self._error("raw_loss", ValueError("unparsed trace lost-events marker"))
            for event in EVENTS:
                key = "power:" + event
                if self._event_identity(event) != self.report["events"][key]:
                    raise ValueError("static tracepoint changed: " + event)
                self.report["events"][key]["records_observed"] = len(re.findall(r"\b" + event + ":", text))
        except Exception as error:
            self._error("raw_trace", error)
        return self.report

    def _rmdir(self):
        # tracefs itself removes virtual contents; never recurse or unlink files.
        self.instance.rmdir()

    def _cleanup(self):
        if self._cleanup_attempted:
            return
        self._cleanup_attempted = True
        if not self._created:
            return
        try:
            if self._fd is not None:
                for relative in ("tracing_on", *("events/power/" + event + "/enable"
                                                  for event in self._attempted_events)):
                    try:
                        self._set(relative, "0")
                    except Exception as error:
                        self._error("cleanup:" + relative, error)
        finally:
            if self._fd is not None:
                try:
                    os.close(self._fd)
                except Exception as error:
                    self._error("cleanup:close", error)
                self._fd = None
        try:
            self._assert_instance()
            self._rmdir()
            self.report["instance_removed"] = True
        except Exception as error:
            self._error("cleanup:rmdir", error)
        self._observe("cleanup")

    def __exit__(self, exc_type, exc_value, traceback):
        if exc_type is not None:
            self._error("context_body", exc_value)
        if self.report["setup_complete"] and not self.report["snapshot_taken"]:
            self._error("snapshot", ValueError("snapshot not requested after operation"))
        self._cleanup()
        self.report["coverage_complete"] = bool(
            self.report["setup_complete"] and self.report["snapshot_taken"]
            and self.report["tracing_stopped"] and self.report["instance_removed"]
            and len(self.report["stats"]) == CPU_COUNT and not self.report["errors"]
            and not self.report["truncated"] and not any(self.report["loss"].values()))
        return False


def admit_platform():
    if os.getuid() != 0:
        raise ValueError("native root required")
    if os.uname().release != KERNEL:
        raise ValueError("exact reviewed kernel required")
    if Path("/sys/class/dmi/id/product_name").read_text().strip() != SKU:
        raise ValueError("exact reviewed PX13 SKU required")
    output = subprocess.check_output(["/usr/bin/perf", "buildid-list", "--kernel"], text=True, timeout=5)
    if not output.split() or output.split()[0] != KERNEL_BUILD_ID:
        raise ValueError("running kernel Build ID differs")
    return {"sku": SKU, "kernel_build_id": KERNEL_BUILD_ID, "capture_seconds": 0.1}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("admit",))
    parser.parse_args(argv)
    capture = Capture()
    try:
        admission = admit_platform()
    except Exception as error:
        capture._error("admission", error)
        report = capture.report
    else:
        with capture:
            capture.report["identity"]["admission"] = admission
            if capture.report["setup_complete"]:
                time.sleep(0.1)
                capture.snapshot()
        report = capture.report
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["coverage_complete"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
