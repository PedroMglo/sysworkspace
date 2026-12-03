"""Detect external CUDA work and native TESY processes without reading argv.

No signals, process control, model access or workload launch. Tooling processes
are excluded by exact executable/name pairs; a CUDA context always wins over
that exclusion. Unknown/inaccessible GPU ownership remains external work.
"""
import os
from pathlib import Path
import subprocess

TESY_ROOTS = ("/home/pmglo/Projects/Tesy", "/mnt/sdisk-ssd-ext/Tesy", "/home/pmglo/_projects/Tesy")
TOOLING = {
    "node": {"node", "MainThread", "npm exec chrome", "chrome-devtools"},
    "node_repl": {"node_repl"},
    "codex": {"codex"},
    "zsh": {"zsh"}, "bash": {"bash"}, "sh": {"sh"},
}


def processes():
    result = {}
    for path in Path("/proc").iterdir():
        if not path.name.isdigit():
            continue
        try:
            stat = (path / "stat").read_text()
            fields = stat[stat.rfind(")") + 2:].split()
            row = {"pid": int(path.name), "ppid": int(fields[1]), "starttime": int(fields[19]),
                   "uid": path.stat().st_uid, "comm": stat[stat.find("(") + 1:stat.rfind(")")]}
            for name in ("cwd", "exe"):
                try:
                    row[name] = os.readlink(path / name)
                except OSError:
                    row[name] = ""
            result[row["pid"]] = row
        except (OSError, ValueError, IndexError):
            continue
    return result


def owned_descendant(pid, rows, owned):
    if owned is None:
        return False
    seen = set()
    while pid in rows and pid not in seen:
        seen.add(pid)
        row = rows[pid]
        if pid == owned[0]:
            return row["starttime"] == owned[1]
        pid = row["ppid"]
    return False


def classify(rows, gpu_pids, owned=None, uid=None):
    uid = os.getuid() if uid is None else uid
    blocked = {}
    for pid in gpu_pids:
        if not owned_descendant(pid, rows, owned):
            blocked[pid] = {"pid": pid, "kind": "external_gpu_context"}
    for pid, row in rows.items():
        if (uid >= 0 and row["uid"] != uid) or owned_descendant(pid, rows, owned):
            continue
        scope = any(value == root or value.startswith(root + "/") for value in (row["cwd"], row["exe"])
                    for root in TESY_ROOTS)
        # An idle Ollama listener may exist throughout the desktop session.
        # Its runner child (including CPU-side loading) is actual work.
        parent = rows.get(row["ppid"], {})
        ollama_runner = row["comm"].startswith("ollama") and (
            row["comm"] != "ollama" or parent.get("comm") == "ollama")
        native_name = row["comm"].startswith(("tesy", "llama-", "vllm")) or ollama_runner
        tooling = row["comm"] in TOOLING.get(Path(row["exe"]).name, set())
        if (scope and not tooling) or native_name:
            blocked.setdefault(pid, {"pid": pid, "kind": "tesy_native_process", "comm": row["comm"]})
    return sorted(blocked.values(), key=lambda row: row["pid"])


def external_workloads(owned=None, uid=-1):
    value = subprocess.check_output(
        ["nvidia-smi", "--query-compute-apps=pid", "--format=csv,noheader,nounits"], text=True, timeout=5)
    pids = {int(line.strip()) for line in value.splitlines() if line.strip().isdigit()}
    return classify(processes(), pids, owned, uid)
