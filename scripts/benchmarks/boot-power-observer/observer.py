#!/usr/bin/python3
"""One-shot observer. Install in a root-owned directory; no GPU device opens."""
import argparse
import collections
import json
import os
from pathlib import Path
import pwd
import re
import signal
import socket
import stat
import subprocess
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
from trace_capture import Capture, CPUS, GROUP, HOST_CPUS, PROBES, TRACE  # noqa: E402

STATE = Path("/var/lib/sysworkspace-boot-power-observer")
BDFS = ("0000:c4:00.0","0000:c4:00.1","0000:00:03.1")
OBSERVER_UNIT = "sysworkspace-boot-power-observer.service"
UNITS = (OBSERVER_UNIT, "nvidia-powerd.service", "nvidia-persistenced.service", "asusd.service",
         "power-profiles-daemon.service", "greetd.service", "user@1000.service")
UID = 1000
MAX_BYTES = 8*1024*1024
MAX_SECONDS = 480


def read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return None


def ready(status):
    address = os.environ["NOTIFY_SOCKET"]
    if address.startswith("@"):
        address = "\0" + address[1:]
    packet = f"READY=1\nSTATUS=Captura pronta ({status})".encode()
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
        sock.settimeout(0.2)
        sock.sendto(packet, address)


def devnodes():
    nodes={}
    for path in Path("/sys/class/drm").glob("*"):
        if re.fullmatch(r"card\d+|renderD\d+",path.name) and (path/"device").resolve().name==BDFS[0]:
            text=read(path/"dev")
            if text:
                nodes[os.makedev(*map(int,text.split(":")))]=path.name
    for path in map(Path,("/dev/nvidia0","/dev/nvidiactl","/dev/nvidia-modeset","/dev/nvidia-uvm")):
        try:
            info=path.stat()
            if stat.S_ISCHR(info.st_mode):
                nodes[info.st_rdev]=path.name
        except OSError:
            pass
    return nodes


def client(pid, role, nodes):
    proc=Path("/proc")/str(pid)
    counts=collections.Counter()
    row={"pid":pid,"role":role}
    try:
        for fd in (proc/"fd").iterdir():
            try:
                info=fd.stat()
                if stat.S_ISCHR(info.st_mode) and info.st_rdev in nodes:
                    counts[nodes[info.st_rdev]]+=1
            except FileNotFoundError:
                continue
        row["nodes"]=dict(counts)
    except OSError as error:
        row["fd_status"]=type(error).__name__
    return row


def session_clients():
    """Invoked after dropping to the selected session UID, never follow locks as root."""
    uid = os.getuid()
    if uid != UID and pwd.getpwuid(uid).pw_name != "greeter":
        raise RuntimeError("wrong client-sampler UID")
    records=[]
    nodes=devnodes()
    root=Path(f"/run/user/{uid}/hypr")
    for lock in sorted(root.glob("*/hyprland.lock"))[:16]:
        try:
            fd=os.open(lock,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            with os.fdopen(fd,"rb") as source:
                if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                    continue
                first=source.readline(32).strip()
            if not first.isdigit():
                continue
            pid=int(first)
            proc=Path("/proc")/str(pid)
            executable=Path(os.readlink(proc/"exe")).name.lower()
            if executable!="hyprland" or proc.stat().st_uid!=uid:
                continue
            # proc(5) stat field 22 uses boot time including suspend, in clock ticks.
            info = client(pid, "Hyprland", nodes)
            raw = read(proc/"stat")
            if raw:
                info["pid_start_boottime_ticks"] = int(raw.rsplit(")", 1)[1].split()[19])
                info["ticks_per_s"] = os.sysconf("SC_CLK_TCK")
            records.append(info)
            children=read(proc/f"task/{pid}/children") or ""
            for candidate in children.split()[:256]:
                child=Path("/proc")/candidate
                if read(child/"comm")=="Xwayland" and Path(os.readlink(child/"exe")).name=="Xwayland":
                    records.append(client(int(candidate),"Xwayland",nodes))
        except (OSError,ValueError):
            continue
    return records


def service_states():
    props = "Id,LoadState,ActiveState,MainPID,InactiveExitTimestampMonotonic,ExecMainStartTimestampMonotonic,ActiveEnterTimestampMonotonic,ExecMainExitTimestampMonotonic"
    args = ["/usr/bin/systemctl", "show", "--no-pager", "--property=" + props, *UNITS]
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=2)
    except (OSError, subprocess.SubprocessError):
        return {}
    services = {}
    for block in result.stdout.strip().split("\n\n"):
        fields = dict(line.split("=", 1) for line in block.splitlines() if "=" in line)
        if fields.get("Id") in UNITS and fields.get("LoadState") == "loaded":
            services[fields["Id"]] = fields
    return services


def service_clients():
    services = service_states()
    clients = []
    for name, fields in services.items():
        if name in ("nvidia-powerd.service","nvidia-persistenced.service"):
            pid=int(fields.get("MainPID") or 0)
            if pid:
                try:
                    exe=Path(os.readlink(f"/proc/{pid}/exe")).name
                except OSError:
                    continue
                if exe==name.removesuffix(".service"):
                    clients.append(client(pid,name,devnodes()))
    return {"services":services, "service_clients":clients}


def session_snapshot(account, key):
    uid = account.pw_uid
    child=subprocess.run(
        [sys.executable,"-I","-B",str(Path(__file__).resolve()),"user-clients"],
        user=uid,group=account.pw_gid,extra_groups=[],cwd="/",capture_output=True,text=True,timeout=2,
        env={"PATH":"/usr/bin","LANG":"C"})
    if child.returncode:
        return {key+"_status": "unavailable"}
    return {key: json.loads(child.stdout)}


def graphical_clients():
    states = {}
    for key, lookup in (("user_clients", lambda: pwd.getpwuid(UID)),
                        ("greeter_clients", lambda: pwd.getpwnam("greeter"))):
        try:
            states.update(session_snapshot(lookup(), key))
        except (KeyError, OSError, subprocess.SubprocessError) as error:
            states[key + "_status"] = type(error).__name__
    return states


def first_journal_event(*fields):
    args = ["/usr/bin/journalctl", "-b", "-n", "+1", "--quiet", "--no-pager",
            "-o", "json", "--output-fields=_PID,MESSAGE_ID", *fields]
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=2, check=True)
        if result.stdout.strip():
            row = json.loads(result.stdout)
            return {"mono_us": int(row["__MONOTONIC_TIMESTAMP"]), "pid": int(row["_PID"]),
                    "message_id": row.get("MESSAGE_ID")}
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        pass
    return None


def journal_anchors():
    # The first trusted compositor log bounds exec from above, even if its PID has exited.
    actors = {}
    for role, uid in (("session", UID), ("greeter", None)):
        try:
            if uid is None:
                uid = pwd.getpwnam("greeter").pw_uid
        except KeyError:
            continue
        actors[role] = first_journal_event("_EXE=/usr/bin/Hyprland", f"_UID={uid}")
    messages = ("MESSAGE_ID=7d4958e842da4a758f6c1cdc7b36dcc5", "MESSAGE_ID=39f53479d3a045ac8e11786248231fbf")
    units = {name: first_journal_event("_PID=1", f"UNIT={name}", *messages) for name in UNITS}
    return {"event": "first_journal_evidence", "compositors": actors, "system_units": units}


def pci_snapshot():
    return {b:{k:read(f"/sys/bus/pci/devices/{b}/"+k) for k in
               ("power_state","power/control","power/runtime_status","power/runtime_active_time",
                "power/runtime_suspended_time")} for b in BDFS}


def parse_driver_power(text):
    allowed={"Runtime D3 status","Video Memory","Video Memory Self Refresh",
             "Video Memory Off","Notebook Dynamic Boost"}
    fields={}
    for line in text.splitlines():
        key, sep, value=line.strip().partition(":")
        if sep and key in allowed:
            fields[key]=value.strip()[:80]
    return fields


def driver_rtd3(phase):
    path=f"/proc/driver/nvidia/gpus/{BDFS[0]}/power"
    row={"event":"driver_rtd3","phase":phase,"source":"nvidia_procfs",
         "mono_before_s":time.monotonic(),"boottime_begin_ns":time.clock_gettime_ns(time.CLOCK_BOOTTIME),"pci_before":pci_snapshot()}
    try:
        proc=subprocess.run(["/usr/bin/cat",path],capture_output=True,text=True,timeout=2)
        row["read_status"]="ok" if proc.returncode==0 else "unavailable"
        row["driver"]=parse_driver_power(proc.stdout[:4096])
    except (OSError,subprocess.SubprocessError) as exc:
        row["read_status"]=type(exc).__name__
    row["pci_after"]=pci_snapshot()
    row["mono_after_s"]=time.monotonic()
    row["boottime_end_ns"]=time.clock_gettime_ns(time.CLOCK_BOOTTIME)
    return row


def poll_sysfs():
    fields=("boost","cpuinfo_max_freq","scaling_max_freq","energy_performance_preference")
    return {
        "sample_begin_mono_ns": time.monotonic_ns(),
        "sample_begin_boottime_ns": time.clock_gettime_ns(time.CLOCK_BOOTTIME),
        "cpu":{str(c):{k:read(f"/sys/devices/system/cpu/cpufreq/policy{c}/{k}")
                       for k in (fields if c in CPUS else ("scaling_max_freq",))}
               for c in HOST_CPUS},
        "pci":pci_snapshot(),
        "ac_online":read("/sys/class/power_supply/AC0/online"),
        "platform":read("/sys/firmware/acpi/platform_profile"),
        "sample_end_boottime_ns": time.clock_gettime_ns(time.CLOCK_BOOTTIME),
        "sample_end_mono_ns": time.monotonic_ns(),
    }


def cleanup_owned(folder):
    """Idempotent recovery after SIGKILL; only the reserved, recorded instance."""
    if not (folder/"owned").is_file():
        return
    instance=TRACE/"instances"/GROUP
    if instance.exists():
        (instance/"tracing_on").write_text("0")
        instance.rmdir()
    for name in reversed(PROBES):
        if (TRACE/"events"/GROUP/name).exists():
            with (TRACE/"dynamic_events").open("a") as ctrl:
                ctrl.write(f"-:{GROUP}/{name}\n")
    (folder/"owned").unlink()


def run():
    boot=read("/proc/sys/kernel/random/boot_id")
    folder=STATE/boot
    folder.mkdir(mode=0o700)
    (STATE/"armed").rename(folder/"claimed")
    stopping=False
    def stop(*_):
        nonlocal stopping
        stopping=True
    signal.signal(signal.SIGTERM,stop)
    signal.signal(signal.SIGINT,stop)
    limit_hit=False
    first_max = {}
    with (folder/"observations.jsonl").open("x",buffering=1) as stream:
        def record(row):
            nonlocal limit_hit
            if row["event"] in ("initial_cpu_pci", "before_daemon_release", "sample"):
                newly_seen = {}
                for cpu, policy in row["cpu"].items():
                    maximum = policy.get("scaling_max_freq")
                    if cpu not in first_max and maximum is not None:
                        newly_seen[cpu] = int(maximum)
                if newly_seen:
                    row["first_visible_max_khz"] = newly_seen
                    first_max.update(newly_seen)
            row.setdefault("mono_s",time.monotonic())
            encoded=json.dumps(row,sort_keys=True,separators=(",",":"))+"\n"
            if stream.tell()+len(encoded)>MAX_BYTES-512:
                limit_hit=True
                return
            stream.write(encoded)
        start=time.monotonic()
        record({"event":"start","boot_id":boot,"kernel":os.uname().release,"duration_max_s":MAX_SECONDS})
        # Always persist this sample, including on setup timeout or permission failure.
        record({"event":"initial_cpu_pci",**poll_sysfs()})
        trace=Capture(record)
        try:
            if (TRACE/"instances"/GROUP).exists() or (TRACE/"events"/GROUP).exists():
                raise RuntimeError("reserved trace name in use; no ownership")
            # Only the private root-operated namespace is managed by this experiment.
            (folder/"owned").touch(exist_ok=False)
            trace.start(BDFS)
            # Read after the show probe is armed, before releasing the ordered units.
            record({"event":"before_daemon_release",**poll_sysfs()})
            deadline=time.monotonic()+0.3
            while "observe" in trace.enabled and sorted(trace.policies)!=[0,4] and time.monotonic()<deadline:
                trace.drain()
                time.sleep(.01)
            trace.bind_qos()
            record({"event":"ready_coverage","qos_ready":trace.qos_ready,
                    "enabled_kprobes":sorted(trace.enabled)})
        except (OSError,RuntimeError,subprocess.SubprocessError) as error:
            record({"event":"trace_unavailable","reason":str(error)[:180]})
            try:
                trace.close()
            except OSError as cleanup_error:
                record({"event":"cleanup_deferred","errno":cleanup_error.errno})
            trace=None
            record({"event":"before_daemon_release","mode":"sysfs_only",**poll_sysfs()})
            record({"event":"ready_coverage","qos_ready":False,"enabled_kprobes":[]})
        # Do not keep the boot transaction waiting for sampling or for the compositor.
        driver_path=Path(f"/proc/driver/nvidia/gpus/{BDFS[0]}/power")
        pre_attempted=False
        post_attempted=False
        if driver_path.is_file():
            record(driver_rtd3("before_ordered_units_release"))
            pre_attempted=True
        # Persist the coverage boundary before PID 1 can release ordered jobs.
        # ActiveEnterTimestampMonotonic subsequently witnesses manager acceptance.
        record({"event": "units_before_ready", "services": service_states()})
        static = sorted(trace.static) if trace else []
        probes = sorted(trace.enabled) if trace else []
        if set(probes) == set(PROBES) and len(static) == 2:
            mode = "complete"
        elif probes or static:
            mode = "partial"
        else:
            mode = "samples_only"
        stamp = time.monotonic_ns()
        record({"event": "capture_ready", "mono_s": stamp / 1e9, "mono_ns": stamp,
                "boottime_ns": time.clock_gettime_ns(time.CLOCK_BOOTTIME),
                "mode": mode, "tracepoints": static, "kprobes": probes,
                "qos_ready": bool(trace and trace.qos_ready), "first_visible_max_khz": dict(first_max),
                "pre_rtd3_attempted": pre_attempted})
        if limit_hit:
            raise RuntimeError("capture_ready could not be recorded within the size limit")
        stream.flush()
        ready(mode)
        record({"event": "ready_notification_sent"})
        next_sample=start
        next_clients=start
        first_hypr=None
        greeter_seen=False
        last_clients={}
        try:
            while not stopping and time.monotonic()-start<MAX_SECONDS and not limit_hit:
                now=time.monotonic()
                if now>=next_sample:
                    record({"event":"sample",**poll_sysfs()})
                    next_sample=now+1
                if trace:
                    try:
                        trace.drain()
                        trace.bind_qos()
                    except (OSError,RuntimeError) as error:
                        record({"event":"trace_interrupted","reason":str(error)[:180]})
                        trace.close()
                        trace=None
                if now>=next_clients:
                    try:
                        states={**service_clients(),**graphical_clients()}
                    except (OSError,KeyError,subprocess.SubprocessError) as error:
                        states={"sample_status":type(error).__name__}
                    if states!=last_clients:
                        record({"event":"clients",**states})
                        last_clients=states
                    graphics=states.get("user_clients")
                    greeter = states.get("greeter_clients")
                    if graphics == [] and greeter == [] and not greeter_seen and first_hypr is None and not pre_attempted and driver_path.is_file():
                        record(driver_rtd3("before_first_observed_compositor"))
                        pre_attempted=True
                    if greeter and not greeter_seen:
                        greeter_seen = True
                        record({"event": "compositor_first_seen", "role": "greeter", "clients": greeter})
                        if graphics == [] and first_hypr is None:
                            record(driver_rtd3("greeter_detected_before_personal_session"))
                    if graphics and first_hypr is None:
                        first_hypr=time.monotonic()
                        record({"event": "compositor_first_seen", "role": "session", "clients": graphics})
                    if graphics and first_hypr and not post_attempted and time.monotonic()-first_hypr>=30:
                        record(driver_rtd3("30s_after_first_observed_hyprland"))
                        post_attempted=True
                    if first_hypr and time.monotonic()-first_hypr>=60:
                        break
                    next_clients=now+(3 if first_hypr is not None else 1)
                time.sleep(.1)
        finally:
            if trace:
                trace.close()
            cleanup_owned(folder)
            if not stopping:
                record(journal_anchors())
            stream.write(json.dumps({"event":"end","mono_s":time.monotonic(),"size_cap":limit_hit,
                                     "signal":stopping,"greeter_seen":greeter_seen,"hyprland_seen":first_hypr is not None,
                                     "pre_rtd3_attempted":pre_attempted,"post_rtd3_attempted":post_attempted})+"\n")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("run","cleanup","user-clients"))
    args=parser.parse_args()
    if args.action=="user-clients":
        print(json.dumps(session_clients()))
        return
    if os.geteuid()!=0:
        parser.error("system service requires root")
    os.umask(0o077)
    if args.action=="cleanup":
        cleanup_owned(STATE/read("/proc/sys/kernel/random/boot_id"))
    else:
        run()


if __name__=="__main__":
    main()
