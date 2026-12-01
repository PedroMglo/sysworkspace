#!/usr/bin/env python3
"""Read one boot's observations from stdin. Preserve unknowns and the readiness boundary."""
import json
import sys
from collections import Counter

OBSERVER = "sysworkspace-boot-power-observer.service"
WATCHED = ("nvidia-powerd.service", "asusd.service", "power-profiles-daemon.service",
           "greetd.service", "user@1000.service")
SNAPSHOTS = ("initial_cpu_pci", "before_daemon_release", "sample")
REQUESTS = {"max_write", "boost_write", "global_boost", "qadd", "qadd_result",
            "qupdate", "qupdate_result", "qremove"}
APPLICATION = {"policy_online", "apply_result", "cpu_frequency_limits"}


def summarize(rows):
    marker = next((r for r in rows if r["event"] == "capture_ready"), {})
    ready_us = marker.get("mono_ns", 0) // 1000
    snapshots = [r["services"] for r in rows if "services" in r]
    first = {}
    samples = [r for r in rows if r["event"] in SNAPSHOTS]
    for row in samples:
        for cpu, khz in row.get("first_visible_max_khz", {}).items():
            end_s = row["sample_end_mono_ns"] / 1e9 if "sample_end_mono_ns" in row else row["mono_s"]
            first.setdefault(cpu, {"khz": khz, "sample_end_s": end_s,
                                   "sample_begin_ns": row.get("sample_begin_mono_ns")})
    for cpu, sample in first.items():
        # Requests after this instant cannot identify the writer of the initial value.
        prior = [r for r in rows if r["event"] in ("max_write", "qadd", "qupdate")
                 and r.get("cpu") == int(cpu) and r.get("value") == sample["khz"]
                 and r["mono_s"] <= sample["sample_end_s"] and r.get("result", 1) > 0]
        sample["matching_requests_by_first_sample"] = len(prior)
        if sample["khz"] == 2000000 and not prior:
            sample["origin"] = "Teto de 2 GHz já presente na primeira leitura. Origem anterior por identificar."
        elif prior:
            sample["origin"] = "Pedido compatível na janela. Correlacionar requisitante, retorno e aplicação."
        else:
            sample["origin"] = "Primeiro valor observado. A leitura isolada não identifica o requisitante."

    def first_time(unit, field):
        values = [int(value) for s in snapshots if (value := s.get(unit, {}).get(field, "")).isdigit()]
        return min((v for v in values if v > 0), default=None)

    accepted = first_time(OBSERVER, "ActiveEnterTimestampMonotonic")
    confirmed = bool(ready_us and accepted and accepted >= ready_us)
    journal = next((r for r in rows if r["event"] == "first_journal_evidence"), {})
    units = {}
    for name in WATCHED:
        main = first_time(name, "ExecMainStartTimestampMonotonic")
        activating = first_time(name, "InactiveExitTimestampMonotonic")
        event = (journal.get("system_units", {}).get(name) or {}).get("mono_us")
        observed = [v for v in (activating, main, event) if v]
        if ready_us and any(v < ready_us for v in observed):
            order = "atividade anterior ao marcador"
        elif confirmed and activating and main and min(activating, main) > accepted:
            order = "invocação observada após a aceitação por PID 1"
        else:
            order = "ordem por confirmar"
        units[name] = {"order": order, "activation_us": activating, "exec_start_us": main,
                       "first_manager_log_us": event}
    first_rtd3 = next((r for r in rows if r["event"] == "driver_rtd3" and
                       r["phase"] in ("before_ordered_units_release", "before_first_observed_compositor")), {})
    compositors = {}
    for role in ("greeter", "session"):
        detection = next((r for r in rows if r["event"] == "compositor_first_seen"
                          and r["role"] == role), {})
        clients = [c for c in detection.get("clients", []) if c["role"] == "Hyprland"
                   and c.get("ticks_per_s") and c.get("pid_start_boottime_ticks") is not None]
        starts = [c["pid_start_boottime_ticks"] * 10**9 // c["ticks_per_s"] for c in clients]
        log_us = (journal.get("compositors", {}).get(role) or {}).get("mono_us")
        predates = None
        if first_rtd3.get("read_status") == "ok" and first_rtd3.get("driver", {}).get("Runtime D3 status") and starts:
            # Earliest tick is a lower bound on creation of the observed PID(s).
            if first_rtd3["boottime_end_ns"] < min(starts):
                predates = True
        if (log_us and first_rtd3 and log_us <= first_rtd3["mono_before_s"] * 1e6):
            predates = False
        data = {"first_detection_s": detection.get("mono_s"), "first_authenticated_log_us": log_us,
                "rtd3_before_observed_pid_creation": predates}
        # A poll that spans PID creation is unsuitable for either side.
        before = [r for r in samples if starts and r.get("sample_end_boottime_ns", float("inf")) < min(starts)
                  and (not log_us or r["mono_s"] * 1e6 < log_us)]
        after = [r for r in samples if detection and r.get("sample_begin_mono_ns", 0) > detection["mono_s"] * 1e9]
        for key, sample in (("last_passive_before_observed_pid", before[-1] if before else None),
                            ("first_passive_after_detection", after[0] if after else None)):
            data[key] = {"mono_s": sample["mono_s"], "pci": sample["pci"]} if sample else None
        compositors[role] = data
    end = next((r for r in reversed(rows) if r["event"] == "end"), {})
    cpu_events = sorted((r for r in rows if r["event"] in REQUESTS | APPLICATION),
                        key=lambda r: r["mono_s"])
    return {"boot_id": next((r["boot_id"] for r in rows if r["event"] == "start"), None),
            "capture_ready_us": ready_us or None, "coverage_at_ready": marker.get("mode"),
            "admitted_at_ready": {k: marker.get(k) for k in ("tracepoints", "kprobes", "qos_ready")},
            "systemd_active_enter_us": accepted, "manager_acceptance_observed": confirmed,
            "first_visible_cpu": first, "system_units": units, "compositors": compositors,
            "cpu_event_counts": dict(Counter(r["event"] for r in cpu_events)),
            "first_40_cpu_events": cpu_events[:40], "cpu_events_omitted_from_preview": max(0, len(cpu_events)-40),
            "rtx_driver_samples": [{"phase": r["phase"], "status": r["read_status"],
                                    "rtd3": r.get("driver", {}).get("Runtime D3 status")}
                                   for r in rows if r["event"] == "driver_rtd3"],
            "capture_ended": bool(end), "size_cap": end.get("size_cap"),
            "trace_counters": [{k: r.get(k) for k in ("overruns", "unparsed")}
                               for r in rows if r["event"] == "trace_end"]}


if __name__ == "__main__":
    print(json.dumps(summarize([json.loads(line) for line in sys.stdin if line.strip()]),
                     indent=2, ensure_ascii=False))
