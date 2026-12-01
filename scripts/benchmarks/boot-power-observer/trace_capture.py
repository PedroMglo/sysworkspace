"""Private tracefs instance for this verified x86-64 Fedora build only."""
import errno
import os
from pathlib import Path
import re
import subprocess


BUILD_ID = "755522f487bc2fe0f77c9a645cd812af8533ed78"
SUPPORTED_BUILD_IDS = frozenset((BUILD_ID, "5e01708db7500dec84d4fd9ba3d1be168095c012"))
TRACE = Path("/sys/kernel/tracing")
GROUP = "sw_boot_power"
CPUS = (0, 4)
HOST_CPUS = range(24)
CPU_FILTER = "cpu == 0 || cpu == 4"
# pahole offsets verified offline against the vmlinux BTF of BUILD_ID.
CPU = "cpu=+28($arg1):u32"
FIELDS = ("user_req=+368($arg1):s32 boost_req=+424($arg1):s32 "
          "aggregate=+240($arg1):s32 effective=+56($arg1):u32")
QOS = "qos=+48($arg1):x64 kind=+0($arg1):u32 req=$arg1:x64"
PROBES = {
    "observe": f"p show_scaling_max_freq {CPU} ptr=$arg1:x64 {FIELDS}",
    "policy_online": f"r cpufreq_policy_online {CPU} result=$retval:s32 new_policy=$arg3:u8 {FIELDS}",
    "apply_result": f"r cpufreq_set_policy {CPU} result=$retval:s32 {FIELDS}",
    "max_write": f"r store_scaling_max_freq {CPU} value=+0($arg2):string result=$retval:s64 {FIELDS}",
    "boost_write": f"r store_local_boost {CPU} value=+0($arg2):string result=$retval:s64 {FIELDS}",
    "global_boost": "r store_boost value=+0($arg3):string result=$retval:s64",
    "qadd": "p freq_qos_add_request qos=$arg1:x64 req=$arg2:x64 kind=$arg3:u32 value=$arg4:s32 caller=$stack0:symstr",
    "qadd_result": "r freq_qos_add_request qos=$arg1:x64 req=$arg2:x64 kind=$arg3:u32 result=$retval:s32",
    "qupdate": f"p freq_qos_update_request {QOS} value=$arg2:s32 caller=$stack0:symstr",
    "qupdate_result": f"r freq_qos_update_request {QOS} result=$retval:s32",
    "qremove": f"p freq_qos_remove_request {QOS} caller=$stack0:symstr",
}
LINE = re.compile(r"^\s*(.+)-(\d+)\s+(?:\([^)]*\)\s+)?\[\d+\].*?\s(\d+\.\d+):\s+(\w+):\s*(.*)$")
SCALARS = re.compile(r'\b(cpu|cpu_id|new_policy|effective|user_req|boost_req|aggregate|kind|value|result|min|max)=(?:"?)(-?\d+)')
ALLOWED_TASK = {"asusd", "nvidia-powerd", "power-profiles-", "power-profiles-d", "systemd",
                "cpupower", "tuned", "thermald", "Hyprland", "Xwayland"}


def append_control(path, command):
    # Text-mode append seeks to EOF on open. tracefs dynamic_events uses
    # seq_lseek, which rejects SEEK_END before any command reaches the parser.
    data = (command + "\n").encode("ascii")
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CLOEXEC)
    try:
        if os.write(fd, data) != len(data):
            # Each write is a command. Never submit the remainder as another.
            raise OSError(errno.EIO, "incomplete tracefs command")
    finally:
        os.close(fd)


def classify(line, policies):
    """Never export raw trace strings or kernel addresses."""
    m = LINE.match(line)
    if not m:
        return None
    task, pid, stamp, event, data = m.groups()
    if event not in (*PROBES, "cpu_frequency_limits", "rpm_status"):
        return None
    row = {"event":event, "mono_s":float(stamp)}
    if event != "observe":
        task = task.strip()
        if task in ALLOWED_TASK:
            row.update(task=task, pid=int(pid))
        elif task.startswith("kworker/"):
            row["task"] = "kernel-worker"
        else:
            row["task"] = "other"
            if event != "rpm_status":
                row["pid"] = int(pid)
    row.update((k, int(v)) for k,v in SCALARS.findall(data))
    if "result" in row:
        result=row["result"]
        if result<0:
            row["outcome"]="errno"
        elif event in ("qadd_result","qupdate_result"):
            row["outcome"]="aggregate_changed" if result==1 else "aggregate_unchanged"
        elif event in ("max_write","boost_write","global_boost"):
            row["outcome"]="accepted_bytes"
        elif event in ("policy_online","apply_result"):
            row["outcome"]="completed" if result==0 else "unexpected_positive"
    if event.startswith("q"):
        addresses = dict(re.findall(r"\b(qos|req)=(0x[0-9a-f]+)", data))
        if len(addresses) != 2:
            return None
        qos, req = (int(addresses[k], 16) for k in ("qos", "req"))
        for cpu, base in policies.items():
            if qos == base + 144:
                row.update(cpu=cpu, owner={base+360:"scaling_max_freq",
                                           base+416:"boost"}.get(req,"other_qos_request"))
                break
        else:
            return None
        caller = re.search(r'caller="?(\w+)', data)
        if caller and not re.fullmatch(r"(?:0x)?[a-fA-F0-9]{8,}",caller[1]):
            row["caller"] = caller[1]
    if event == "rpm_status":
        match = re.search(r"(0000:[0-9a-f]{2}:[0-9a-f]{2}\.\d) status=(RPM_\w+)", data)
        if not match:
            return None
        row.update(bdf=match[1], status=match[2])
    return row


class Capture:
    def __init__(self, record):
        self.record = record
        self.instance = TRACE / "instances" / GROUP
        self.probes = []
        self.static = set()
        self.enabled = set()
        self.qos_attempted = False
        self.qos_ready = False
        self.policies = {}
        self.fd = None
        self.tail = ""
        self.owns_instance = False
        self.unparsed = 0

    def event(self, group, name, condition=None):
        base = self.instance / "events" / group / name
        if condition:
            (base/"filter").write_text(condition)
        (base/"enable").write_text("1")

    def probe(self, name, condition=None):
        kind, body = PROBES[name].split(" ",1)
        append_control(TRACE/"dynamic_events", f"{kind}:{GROUP}/{name} {body}")
        self.probes.append(name)
        self.event(GROUP,name,condition)

    def optional_probe(self, name, condition):
        try:
            self.probe(name,condition)
        except OSError as error:
            # A rejected filter never enables the event. Keep all admitted events.
            self.record({"event":"probe_unavailable","probe":name,"errno":error.errno,
                         "stage":"configure_event" if name in self.probes else "register_event"})
        else:
            self.enabled.add(name)

    def start(self, bdfs):
        if (TRACE/"events"/GROUP).exists():
            raise RuntimeError("reserved probe group already in use")
        self.instance.mkdir()
        self.owns_instance = True
        (self.instance/"tracing_on").write_text("0")
        (self.instance/"trace_clock").write_text("mono")
        (self.instance/"buffer_size_kb").write_text("64")
        events = [("power", "cpu_frequency_limits", f"cpu_id <= {HOST_CPUS[-1]}")]
        if bdfs:
            events.append(("rpm", "rpm_status", " || ".join(f'name == "{b}"' for b in bdfs)))
        for group,name,condition in events:
            try:
                self.event(group,name,condition)
            except OSError as error:
                self.record({"event":"static_unavailable","tracepoint":name,"errno":error.errno})
            else:
                self.static.add(name)
        self.fd = os.open(self.instance/"trace_pipe", os.O_RDONLY|os.O_NONBLOCK)
        (self.instance/"tracing_on").write_text("1")
        self.record({"event":"tracing_ready","static":sorted(self.static),"qos_filters":"not_bound"})
        try:
            identity=subprocess.check_output(["/usr/bin/perf","buildid-list","--kernel"],
                                             text=True,timeout=3).strip()
        except (OSError,subprocess.SubprocessError) as error:
            self.record({"event":"dynamic_unavailable","reason":type(error).__name__})
            return
        if identity not in SUPPORTED_BUILD_IDS:
            self.record({"event":"dynamic_unavailable","reason":"unsupported_kernel_build_id"})
            return
        self.optional_probe("observe",f"({CPU_FILTER}) && common_pid == {os.getpid()}")
        for name in ("policy_online","apply_result","max_write","boost_write","global_boost"):
            self.optional_probe(name,None if name=="global_boost" else f"cpu <= {HOST_CPUS[-1]}")

    def bind_qos(self):
        if sorted(self.policies) != list(CPUS) or self.qos_attempted:
            return
        filter_qos = "kind == 2 && (" + " || ".join(
            f"qos == {base+144:#x}" for base in self.policies.values()) + ")"
        self.qos_attempted=True
        names={name for name in PROBES if name.startswith("q")}
        for name in sorted(names):
            self.optional_probe(name,filter_qos)
        self.qos_ready=names<=self.enabled
        self.record({"event":"qos_filters_ready" if self.qos_ready else "qos_filters_partial",
                     "cpus":sorted(self.policies),"missing":sorted(names-self.enabled)})

    def drain(self):
        if self.fd is None:
            return
        # Bounded work per iteration; kernel overruns reported during teardown.
        for _ in range(8):
            try:
                block=os.read(self.fd,65536)
            except BlockingIOError:
                break
            if not block:
                break
            lines=(self.tail+block.decode(errors="replace")).split("\n")
            self.tail=lines.pop()
            for line in lines:
                if ": observe:" in line:
                    m=re.search(r"cpu=(\d+) ptr=(0x[0-9a-f]+)",line)
                    if m and int(m[1]) in CPUS and int(m[2],16):
                        cpu, base=int(m[1]), int(m[2],16)
                        if cpu in self.policies and self.policies[cpu]!=base:
                            raise RuntimeError("policy allocation changed; trace coverage ended")
                        self.policies[cpu]=base
                item=classify(line,self.policies)
                if item:
                    self.record(item)
                else:
                    self.unparsed += 1

    def close(self):
        if not self.owns_instance:
            return
        (self.instance/"tracing_on").write_text("0")
        try:
            try:
                self.drain()
            except RuntimeError:
                self.unparsed += 1
            lost=0
            for stats in (self.instance/"per_cpu").glob("cpu*/stats"):
                match=re.search(r"^overrun:\s+(\d+)",stats.read_text(),re.M)
                if match:
                    lost+=int(match[1])
            self.record({"event":"trace_end","overruns":lost,"unparsed":self.unparsed})
        finally:
            if self.fd is not None:
                os.close(self.fd)
                self.fd=None
            self.instance.rmdir()
            self.owns_instance=False
            for name in reversed(self.probes):
                append_control(TRACE/"dynamic_events",f"-:{GROUP}/{name}")
            self.probes.clear()
