#!/usr/bin/env python3
"""Exercise positive and ambiguous NVIDIA initialization paths with synthetic trace rows."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from preflight import empty_tuned_settings  # noqa: E402
from read import NAMES, reduce_trace  # noqa: E402


def sample(calls):
    rows = []
    hits = dict.fromkeys(NAMES, 0)
    for i, (name, tid, data) in enumerate(calls):
        if name in hits:
            hits[name] += 1
            name = "px13_" + name
        rows.append(f"init-{tid} [000] ..... 0.{i:06d}: {name}: {data}\n")
    rows.extend(f"px13_{name} {count} 0\n" for name, count in hits.items())
    return rows + ["overrun: 0\n", "commit overrun: 0\n", "dropped events: 0\n"]


def verify():
    marker = b"# GRUB Environment Block\n"
    assert empty_tuned_settings("", marker)
    assert empty_tuned_settings('set tuned_initrd=""\nexport tuned_initrd', marker + b"tuned_initrd=\n")
    assert not empty_tuned_settings("set tuned_initrd=/second.img", marker)
    assert not empty_tuned_settings("", marker + b"tuned_initrd=/second.img\n")
    assert not empty_tuned_settings("", b"invalid header")
    calls = [
        ("initcall_level", 1, "level=postcore"), ("module_load", 2, "nvidia OE"),
        ("battery", 2, "ok=1"), ("pci_probe", 3, ""), ("pm_init", 3, ""),
        ("pr3", 3, "ok=1"), ("available", 3, "ok=1"), ("allow", 3, ""), ("pm_end", 3, ""),
    ]
    positive = reduce_trace(sample(calls))
    assert positive["complete"] and positive["allow_during_pm_init"] is True
    without_allow = [call for call in calls if call[0] != "allow"]
    later_allow = reduce_trace(sample(without_allow + [("allow", 3, "")]))
    assert later_allow["complete"] and later_allow["allow_during_pm_init"] is False
    different_thread = reduce_trace(sample(without_allow[:-1] + [("allow", 4, ""), without_allow[-1]]))
    assert different_thread["complete"] and different_thread["allow_during_pm_init"] is False
    for name in ("initcall_level", "battery", "pr3", "available", "pm_end"):
        partial = reduce_trace(sample([call for call in calls if call[0] != name]))
        assert not partial["complete"] and partial["allow_during_pm_init"] is None
    wrong_pci_thread = [(n, 4 if n == "pci_probe" else tid, data) for n, tid, data in calls]
    assert not reduce_trace(sample(wrong_pci_thread))["complete"]
    assert not reduce_trace(sample(calls) + ["overrun: 1\n"])["complete"]
    assert not reduce_trace(sample(calls) + ["Failed to re-register probe px13_battery on nvidia: -22\n"])["complete"]


if __name__ == "__main__":
    verify()
    print("PASS: GRUB initrd variable, initialization witness, attribution, incomplete capture and loss")
