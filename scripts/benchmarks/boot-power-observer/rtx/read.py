#!/usr/bin/env python3
"""Reduce an allowlisted PX13 boot trace on stdin without retaining raw kernel text."""

from collections import Counter
import json
import re
import sys

NAMES = ("pci_probe", "pm_init", "battery", "pr3", "available", "allow", "pm_end")
BOOLEANS = {"battery", "pr3", "available"}
ROW = re.compile(
    r"-(?P<tid>\d+)\s+(?:\([^)]*\)\s+)?\[\d+\].*?\s"
    r"(?P<time>\d+\.\d+):\s+(?P<name>initcall_level|module_load|px13_\w+):\s+(?P<data>.*)"
)
PROFILE = re.compile(r"\s*px13_(\w+)\s+(\d+)\s+(\d+)\s*")
LOSS = re.compile(r"\s*(overrun|commit overrun|dropped events):\s*(\d+)\s*")


def reduce_trace(lines):
    events = []
    profiles = {}
    stats = Counter()
    loss = Counter()
    rejected = []
    unparsed = 0
    for line in lines:
        row = ROW.search(line)
        if row:
            name = row["name"].removeprefix("px13_")
            data = row["data"]
            if name == "initcall_level" and data.strip() == "level=postcore":
                name = "capture_ready_postcore"
            elif name == "module_load" and data.split()[:1] == ["nvidia"]:
                name = "nvidia_load"
            elif name not in NAMES:
                continue
            event = {"event": name, "mono_s": float(row["time"]), "tid": int(row["tid"])}
            if name in BOOLEANS:
                value = re.search(r"\bok=(0x[0-9a-fA-F]+|\d+)\b", data)
                if not value or int(value[1], 0) not in (0, 1):
                    unparsed += 1
                    continue
                event["ok"] = bool(int(value[1], 0))
            events.append(event)
        elif m := PROFILE.fullmatch(line):
            if m[1] in NAMES:
                profiles[m[1]] = {"hits": int(m[2]), "missed": int(m[3])}
        elif m := LOSS.fullmatch(line):
            stats[m[1]] += 1
            loss[m[1]] += int(m[2])
        elif m := re.search(r"Failed to re-register probe px13_(\w+) on nvidia:\s*(-?\d+)", line):
            if m[1] in NAMES:
                rejected.append({"event": m[1], "errno": int(m[2])})
        elif re.search(r":\s+px13_(?:" + "|".join(NAMES) + r"):", line):
            unparsed += 1

    counts = Counter(e["event"] for e in events)
    problems = []
    window = []
    if counts["capture_ready_postcore"] != 1 or counts["nvidia_load"] != 1:
        problems.append("require exactly one postcore marker and one NVIDIA module load")
    elif [e["event"] for e in events[:2]] != ["capture_ready_postcore", "nvidia_load"]:
        problems.append("expected readiness before module load and all driver calls")
    if set(profiles) != set(NAMES) or any(v["missed"] for v in profiles.values()):
        problems.append("probe counters incomplete or missed hits")
    if any(v["hits"] != counts[k] for k, v in profiles.items()):
        problems.append("global probe hit count differs from instance records")
    if not stats["overrun"] or len(set(stats.values())) != 1 or len(stats) != 3 or any(loss.values()):
        problems.append("per-CPU ring buffer counters incomplete or nonzero")
    if rejected or unparsed:
        problems.append("probe registration or parsing failed")
    if counts["pci_probe"] != 1 or counts["pm_init"] != 1 or counts["pm_end"] != 1:
        problems.append("one physical GPU probe and one complete PM initialization required")
    else:
        start = next(i for i, e in enumerate(events) if e["event"] == "pm_init")
        end = next(i for i, e in enumerate(events) if e["event"] == "pm_end")
        pci = next(i for i, e in enumerate(events) if e["event"] == "pci_probe")
        tid = events[start]["tid"]
        window = [e for e in events[start + 1:end] if e["tid"] == tid]
        if not pci < start < end or events[pci]["tid"] != tid or events[end]["tid"] != tid:
            problems.append("PM initialization call boundaries ambiguous")
        if any(sum(e["event"] == k for e in window) != 1 for k in ("pr3", "available")):
            problems.append("PR3 and PM availability results missing or ambiguous inside PM initialization")
    if counts["battery"] != 1:
        problems.append("battery classification missing or ambiguous")
    return {
        "events": events, "profile": profiles, "per_cpu_stats_sets": dict(stats),
        "buffer_loss": dict(loss), "registration_errors": rejected, "unparsed": unparsed,
        "allow_during_pm_init": None if problems else any(e["event"] == "allow" for e in window),
        "coverage_problems": problems, "complete": not problems,
    }


if __name__ == "__main__":
    report = reduce_trace(sys.stdin)
    print(json.dumps(report, indent=2))
    sys.exit(0 if report["complete"] else 2)
