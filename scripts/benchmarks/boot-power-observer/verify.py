"""Unprivileged checks for this prepared experiment. No live event registration."""
from contextlib import ExitStack, redirect_stdout
import errno
import hashlib
import io
import json
import os
from pathlib import Path
import re
import runpy
import socket
import subprocess
import sys
import tempfile
from unittest import TestCase
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import observer  # noqa: E402
from timeline import summarize  # noqa: E402
import trace_capture  # noqa: E402
from observer import parse_driver_power  # noqa: E402
from trace_capture import BUILD_ID, PROBES, SUPPORTED_BUILD_IDS, classify  # noqa: E402


def execute(args):
    return subprocess.check_output(args,text=True,timeout=10)


def member(struct, field):
    layout=execute(["pahole","-C",struct,"/sys/kernel/btf/vmlinux"])
    m=re.search(r"\b"+field+r";\s*/\*\s+(\d+)\s+\d+\s*\*/",layout)
    if not m:
        raise ValueError(f"cannot read BTF member {struct}.{field}")
    return int(m[1])


def offline_unit(path):
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        units=root/"etc/systemd/system"
        units.mkdir(parents=True)
        (units/path.name).write_bytes(path.read_bytes())
        for name in ["local-fs.target","sysinit.target","shutdown.target","sys-kernel-tracing.mount"]:
            content="[Unit]\nDescription=offline placeholder\nDefaultDependencies=no\n"
            if name.endswith(".mount"):
                content+="[Mount]\nWhere=/sys/kernel/tracing\nWhat=tracefs\nType=tracefs\n"
            (units/name).write_text(content)
        dummy=root/"usr/bin/python3"
        dummy.parent.mkdir(parents=True)
        dummy.write_text("#!/bin/sh\nexit 1\n")
        dummy.chmod(0o755)
        result=subprocess.run(["systemd-analyze","--root",str(root),"--man=no","verify",path.name],
                              text=True,capture_output=True,timeout=10)
        if result.returncode:
            raise RuntimeError(result.stderr)
        return "passed (offline root)"


def readiness_fixture(mode):
    with tempfile.TemporaryDirectory() as folder, ExitStack() as scope:
        tmp = Path(folder)
        (tmp/"instances").mkdir()
        (tmp/"armed").touch()
        scope.enter_context(patch.object(observer, "STATE", tmp))
        scope.enter_context(patch.object(observer, "TRACE", tmp))
        scope.enter_context(patch.object(observer, "BDFS", ("absent-test-device",)))
        scope.enter_context(patch.object(observer, "read", return_value="mock-boot"))
        scope.enter_context(patch.object(observer, "poll_sysfs", return_value={
            "cpu": {"0": {"scaling_max_freq": "2000000"}, "4": {"scaling_max_freq": None}}, "pci": {}}))
        scope.enter_context(patch.object(observer, "service_states", return_value={}))
        scope.enter_context(patch.object(observer, "journal_anchors", return_value={"event": "first_journal_evidence"}))
        scope.enter_context(patch.object(observer, "MAX_SECONDS", 0))
        scope.enter_context(patch.object(observer.signal, "signal"))
        scope.enter_context(patch.object(observer.os, "umask"))
        capture = Mock()
        capture.policies = {0: 1, 4: 2}
        capture.enabled = set(PROBES) if mode == "complete" else set()
        capture.static = {"cpu_frequency_limits", "rpm_status"}
        capture.qos_ready = mode == "complete"
        if mode == "samples_only":
            capture.start.side_effect = PermissionError(13, "denied")
        scope.enter_context(patch.object(observer, "Capture", return_value=capture))
        receiver = scope.enter_context(socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM))
        address = str(tmp/"notify")
        receiver.bind(address)
        receiver.settimeout(1)
        scope.enter_context(patch.dict(os.environ, {"NOTIFY_SOCKET": address}))
        deliver = observer.ready
        def check_ready(actual_mode):
            rows = [json.loads(line) for line in (tmp/"mock-boot/observations.jsonl").read_text().splitlines()]
            events = [r["event"] for r in rows]
            assert events.index("initial_cpu_pci") < events.index("before_daemon_release") < events.index("capture_ready")
            assert rows[-1]["event"] == "capture_ready" and rows[-1]["mode"] == mode == actual_mode
            assert rows[-1]["first_visible_max_khz"] == {"0": 2000000}
            assert rows[-1]["qos_ready"] == (mode == "complete")
            if mode == "samples_only":
                assert "trace_unavailable" in events and not rows[-1]["tracepoints"]
            if mode == "partial":
                assert rows[-1]["tracepoints"] and not rows[-1]["kprobes"]
            assert "ready_notification_sent" not in events
            deliver(actual_mode)
            assert receiver.recv(256).decode() == f"READY=1\nSTATUS=Captura pronta ({mode})"
        called = scope.enter_context(patch.object(observer, "ready", side_effect=check_ready))
        observer.run()
        called.assert_called_once()
        rows = [json.loads(line) for line in (tmp/"mock-boot/observations.jsonl").read_text().splitlines()]
        assert [r["event"] for r in rows].count("capture_ready") == 1
        assert rows[-1]["event"] == "end"
        marker = next(r["mono_ns"]//1000 for r in rows if r["event"] == "capture_ready")
        rows += [{"event": "max_write", "cpu": 0, "result": 7, "value": 2000000, "mono_s": marker/1e6+1},
                 {"event": "clients", "services": {
                    observer.OBSERVER_UNIT: {"ActiveEnterTimestampMonotonic": str(marker+1)},
                    "asusd.service": {"InactiveExitTimestampMonotonic": str(marker+2),
                                      "ExecMainStartTimestampMonotonic": str(marker+3)},
                    "nvidia-powerd.service": {"ExecMainStartTimestampMonotonic": str(marker-10)}}}]
        report = summarize(rows)
        assert report["first_visible_cpu"]["0"]["matching_requests_by_first_sample"] == 0
        assert report["manager_acceptance_observed"]
        assert report["system_units"]["asusd.service"]["order"].startswith("invocação observada após")
        assert report["system_units"]["nvidia-powerd.service"]["order"] == "atividade anterior ao marcador"
        assert report["system_units"]["greetd.service"]["order"] == "ordem por confirmar"


def failure_fixtures():
    for mode in ("samples_only", "partial", "complete"):
        readiness_fixture(mode)

    with tempfile.TemporaryDirectory() as tmp, ExitStack() as scope:
        tmp=Path(tmp)
        (tmp/"instances").mkdir()
        scope.enter_context(patch.object(trace_capture,"TRACE",tmp))
        scope.enter_context(patch.object(trace_capture.subprocess,"check_output",return_value=BUILD_ID))
        records=[]
        capture=trace_capture.Capture(records.append)
        def install_static(group,name,condition):
            # trace_pipe is a regular fixture file in this private fake instance.
            (capture.instance/"trace_pipe").touch()
        installed=scope.enter_context(patch.object(capture,"event",side_effect=install_static))
        scope.enter_context(patch.object(capture,"probe",side_effect=PermissionError(13,"denied")))
        capture.start(("0000:c4:00.0",))
        installed.assert_any_call("power","cpu_frequency_limits","cpu_id <= 23")
        assert capture.fd is not None and not capture.enabled
        assert any(r["event"]=="probe_unavailable" for r in records)
        assert any(r.get("static")==["cpu_frequency_limits","rpm_status"] for r in records)
        os.close(capture.fd)

    # CPU-only live validation must never enable an unfiltered rpm_status.
    with tempfile.TemporaryDirectory() as folder, ExitStack() as scope:
        root = Path(folder)
        (root / "instances").mkdir()
        scope.enter_context(patch.object(trace_capture, "TRACE", root))
        scope.enter_context(patch.object(trace_capture.subprocess, "check_output", return_value="other-build"))
        capture = trace_capture.Capture(lambda row: None)
        def expose_pipe(*_):
            (capture.instance / "trace_pipe").touch()
        enabled = scope.enter_context(patch.object(capture, "event", side_effect=expose_pipe))
        capture.start(())
        try:
            enabled.assert_called_once_with("power", "cpu_frequency_limits", "cpu_id <= 23")
        finally:
            os.close(capture.fd)


def control_write_fixture():
    # proc_pid_comm(5), like dynamic_events on this kernel, rejects SEEK_END.
    # Opening and closing without a write leaves the thread name untouched.
    check = TestCase()
    with check.assertRaises(OSError) as old:
        with Path("/proc/self/comm").open("a"):
            pass
    assert old.exception.errno == errno.EINVAL
    path = Path("/proc/self/comm")
    flags = os.O_WRONLY | os.O_APPEND | os.O_CLOEXEC
    payload = b"fixture-command\n"
    with patch.object(os, "open", wraps=os.open) as opening, patch.object(os, "write", return_value=len(payload)) as write:
        trace_capture.append_control(path, "fixture-command")
        opening.assert_called_once_with(path, flags)
        assert write.call_count == 1
        fd, data = write.call_args.args
        assert data == payload
    with check.assertRaises(OSError) as closed:
        os.fstat(fd)
    assert closed.exception.errno == errno.EBADF
    with patch.object(os, "write", return_value=1) as short, check.assertRaises(OSError) as incomplete:
        trace_capture.append_control(path, "fixture-command")
    assert incomplete.exception.errno == errno.EIO and short.call_count == 1
    with check.assertRaises(OSError) as closed:
        os.fstat(short.call_args.args[0])
    assert closed.exception.errno == errno.EBADF
    # Test actual appends and interrupted-cleanup routing on a private file.
    with tempfile.TemporaryDirectory() as tmp, patch.object(observer, "TRACE", Path(tmp)):
        root = Path(tmp)
        control = root / "dynamic_events"
        control.write_bytes(b"preexisting\n")
        (root / "events" / observer.GROUP / "observe").mkdir(parents=True)
        (root / "owned").touch()
        trace_capture.append_control(control, "fixture-create")
        observer.cleanup_owned(root)
        assert control.read_bytes() == b"preexisting\nfixture-create\n-:sw_boot_power/observe\n"
        assert not (root / "owned").exists()


def compositor_fixture():
    def sample(second):
        return {"event": "sample", "mono_s": second, "sample_begin_mono_ns": int(second*1e9)-100,
                "sample_end_boottime_ns": int(second*1e9), "pci": {"video": "active"}}

    evidence = {"event": "first_journal_evidence", "compositors": {}}
    rows = [sample(1), {"event": "driver_rtd3", "phase": "before_ordered_units_release",
                        "read_status": "ok", "driver": {"Runtime D3 status": "Disabled"},
                        "mono_before_s": 2, "boottime_end_ns": 2_010_000_000},
            sample(2.1), {"event": "compositor_first_seen", "role": "greeter", "mono_s": 3.2,
                          "clients": [{"role": "Hyprland", "pid_start_boottime_ticks": 300,
                                       "ticks_per_s": 100}]}, sample(4), evidence]
    result = summarize(rows)["compositors"]
    assert result["greeter"]["rtd3_before_observed_pid_creation"] is True
    assert result["greeter"]["last_passive_before_observed_pid"]["mono_s"] == 2.1
    assert result["greeter"]["first_passive_after_detection"]["mono_s"] == 4
    assert result["session"]["rtd3_before_observed_pid_creation"] is None
    # A previous greeter could have exited before the surviving PID was observed.
    evidence["compositors"]["greeter"] = {"mono_us": 1_500_000}
    result = summarize(rows)["compositors"]["greeter"]
    assert result["rtd3_before_observed_pid_creation"] is False
    assert result["last_passive_before_observed_pid"]["mono_s"] == 1


def session_budget_fixture(root):
    budget_type = runpy.run_path(str(root / "observe-session.py"))["RecordBudget"]
    budget = budget_type(limit=1)
    output = io.StringIO()
    with redirect_stdout(output):
        budget({"event": "observe", "cpu": 0})
        budget({"event": "observe", "cpu": 1})
        assert not budget.truncated
        budget({"event": "observe", "cpu": 4})
        budget({"event": "trace_end", "overruns": 0})
        budget({"event": "end", "cleaned": True})
    assert budget.truncated and budget.dropped == 1
    assert [json.loads(line)["event"] for line in output.getvalue().splitlines()] == [
        "observe", "trace_end", "end"]


def main():
    if not __debug__:
        raise SystemExit("verification requires assertions enabled")
    root=Path(__file__).resolve().parent
    running=execute(["perf","buildid-list","--kernel"]).strip()
    assert running in SUPPORTED_BUILD_IDS, "Unsupported kernel; review the probe ABI"
    offsets={n:member("cpufreq_policy",n) for n in
             ("cpu","max","constraints","max_freq_req","boost_freq_req")}
    assert list(offsets.values())==[28,56,144,360,416]
    relative=member("freq_qos_request","pnode")+member("plist_node","prio")
    assert relative==8
    assert member("freq_qos_request","type")==0 and member("freq_qos_request","qos")==48
    assert 144+member("freq_constraints","max_freq")+member("pm_qos_constraints","target_value")==240
    symbols={line.split()[2] for line in Path("/proc/kallsyms").read_text().splitlines() if len(line.split())>=3}
    expected={v.split()[1] for v in PROBES.values()}
    assert expected <= symbols, sorted(expected-symbols)
    base=0xffff0000
    line=f'nvidia-powerd-812 [004] ...1. 31.250000: qupdate: (symbol) qos={base+144:#x} kind=2 req={base+360:#x} value=2000000 caller="store_scaling_max_freq+0x10/0x70"'
    observed=classify(line,{0:base})
    assert observed["owner"]=="scaling_max_freq" and observed["cpu"]==0 and observed["value"]==2000000
    assert hex(base)[2:6] not in str(observed) and not classify(line,{0:base+1024})
    unknown=classify(line.replace("nvidia-powerd","other-client"),{0:base})
    assert unknown["task"]=="other" and unknown["pid"]==812 and "other-client" not in str(unknown)
    rpm=classify("kworker/0:3-12 [000] ..... 0.500000: rpm_status: 0000:c4:00.0 status=RPM_SUSPENDED",{})
    assert rpm["bdf"]=="0000:c4:00.0" and rpm["task"]=="kernel-worker"
    limits=classify("<idle>-0 [000] ..... 0.100000: cpu_frequency_limits: min=605264 max=2000000 cpu_id=4",{})
    assert limits["max"]==2000000
    last=classify('asusd-321 [002] ..... 0.200000: max_write: (sym) cpu=23 value="2000000" result=7',{})
    assert last["cpu"]==23 and last["value"]==2000000 and last["result"]==7
    failed=classify("asusd-321 [000] ..... 1.250000: apply_result: (sym) cpu=0 result=-22 effective=2000000",{})
    assert failed["outcome"]=="errno" and failed["effective"]==2000000
    assert parse_driver_power("Runtime D3 status: Enabled (fine-grained)\nVideo Memory: Active\nOther: xyz") == {
        "Runtime D3 status":"Enabled (fine-grained)","Video Memory":"Active"}
    header=Path("/usr/src/kernels")/os.uname().release/"include/trace/events"
    assert "TRACE_EVENT(cpu_frequency_limits," in (header/"power.h").read_text()
    assert "TRACE_EVENT(rpm_status," in (header/"rpm.h").read_text()
    failure_fixtures()
    control_write_fixture()
    compositor_fixture()
    session_budget_fixture(root)
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.glob("*.py"))}
    unit=root/"sysworkspace-boot-power-observer.service"
    hashes[unit.name]=hashlib.sha256(unit.read_bytes()).hexdigest()
    print(json.dumps({"kernel":os.uname().release,"kernel_build_id":running,
        "btf_offsets":offsets,"probed_symbols":sorted(expected),"static_events":["power:cpu_frequency_limits","rpm:rpm_status"],
        "unit":offline_unit(unit),"parse_fixtures":"passed","trace_failure_before_ready":"passed",
        "capture_ready_before_notify_modes":["complete","partial","samples_only"],
        "unix_notify_socket_and_order_comparison":"passed",
        "pci_before_after_and_previous_greeter":"passed",
        "tracefs_command_no_seek_single_write_and_cleanup":"passed",
        "session_budget_preserves_terminal_records":"passed",
        "static_trace_survives_denied_kprobes":"passed","sha256":hashes,
        "live_trace_registration":"separate privileged session test in verify-live-cpu.py"},indent=2))


if __name__=="__main__":
    main()
