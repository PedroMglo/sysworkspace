"""Summarize one ssd-tail.py capture. Input and output are private JSON."""
from collections import Counter
import json
import math
import statistics
import sys


def percentile(values, fraction):
    return sorted(values)[max(0, math.ceil(len(values) * fraction) - 1)] if values else None


def summary(values):
    return {"n": len(values), "p50_us": percentile(values, .5), "p95_us": percentile(values, .95),
            "p99_us": percentile(values, .99), "max_us": max(values, default=None),
            "above_ms": {str(t): sum(v > t*1000 for v in values) for t in (1, 5, 10, 50)}}


def split(row):
    result = {"op": row["n"], "phase": row["phase"], "user_us": (row["user_end"] - row["user_start"]) / 1000}
    issue, done, wake, run = (row[f] for f in ("issue", "complete", "wake", "run"))
    start, stop = row["enter"], row["leave"]
    if not row["user_start"] <= start <= stop <= row["user_end"] or row["error"]:
        result["coverage"] = "syscall_interval_or_error"
        return result
    result["syscall_us"] = (stop-start) / 1000
    if (row["issued"], row["completed"]) != (1, 1) or not start <= issue <= done <= stop:
        result["coverage"] = "unmatched_or_ambiguous_request"
        return result
    result.update(coverage="one_request", enter_to_issue_us=(issue-start)/1000,
                  issue_to_complete_us=(done-issue)/1000, complete_to_exit_us=(stop-done)/1000)
    if row["wakes"] == row["switches"] == 1 and done <= wake <= run <= stop:
        result.update(coverage="one_request_and_wakeup", complete_to_wakeup_us=(wake-done)/1000,
                      wakeup_to_run_us=(run-wake)/1000, run_to_exit_us=(stop-run)/1000)
    return result


def report(data):
    rows = [split(row) for row in data["rows"]]
    measured = [row for row in rows if row["phase"]]
    passes = []
    phases = sorted(set(row["phase"] for row in measured))
    for phase in phases:
        selected = [r for r in measured if r["phase"] == phase]
        biggest = max(selected, key=lambda row: row["user_us"])
        passes.append({"phase": phase, **summary([r["user_us"] for r in selected]),
                       "worst": biggest, "worst_position": biggest["op"]-selected[0]["op"]+1})
    metrics = ("user_us", "syscall_us", "enter_to_issue_us", "issue_to_complete_us", "complete_to_exit_us",
               "complete_to_wakeup_us", "wakeup_to_run_us", "run_to_exit_us")
    return {"kernel": data["kernel"], "bcc": data["bcc"], "written_bytes": data["written_bytes"],
            "read_bytes": data["read_bytes"], "file_removed": data["file_removed"], "aborted": data["aborted"],
            "pending_block_entries": data["pending_block_entries"], "warmup_count": len(rows)-len(measured),
            "measured_count": len(measured), "coverage": dict(Counter(r["coverage"] for r in measured)),
            "microseconds": {field: summary([r[field] for r in measured if field in r]) for field in metrics},
            "median_pass_max_us": statistics.median(r["max_us"] for r in passes) if passes else None,
            "passes": passes, "largest_10": sorted(measured, key=lambda r: r["user_us"], reverse=True)[:10],
            "before_health": data["before_health"], "after_health": data["after_health"]}


if __name__ == "__main__":
    print(json.dumps(report(json.load(sys.stdin)), indent=2))
