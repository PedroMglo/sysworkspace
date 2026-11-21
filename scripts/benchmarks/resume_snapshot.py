#!/usr/bin/env python3
"""Observe a normal manual suspend/resume in this foreground process (Linux)."""

import argparse
import collections
import ipaddress
import json
import multiprocessing
from pathlib import Path
import re
import socket
import subprocess
import time


def read(path):
    try:
        return path.read_text().strip()
    except OSError:
        return None


def command(*args):
    try:
        return subprocess.check_output(
            args, text=True, stderr=subprocess.DEVNULL, timeout=2
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def power():
    batteries = []
    ac = []
    for supply in sorted(Path("/sys/class/power_supply").iterdir()):
        kind = read(supply / "type")
        if kind == "Mains":
            ac.append(read(supply / "online"))
        if kind != "Battery" or read(supply / "scope") == "Device":
            continue
        values = {}
        for field in ("capacity", "energy_now", "energy_full", "charge_now", "power_now"):
            value = read(supply / field)
            if value is not None:
                values[field] = int(value)
        values["status"] = read(supply / "status")
        batteries.append(values)
    return {"ac_online": ac, "batteries": batteries}


def clocks():
    return {
        "mono_ns": time.monotonic_ns(),
        "boottime_ns": time.clock_gettime_ns(time.CLOCK_BOOTTIME),
    }


def link_configuration(name):
    """Query exactly this link and retain state and counts, never addresses."""
    state = command("nmcli", "-g", "GENERAL.STATE", "device", "show", name)
    addresses = command("ip", "-j", "address", "show", "dev", name)
    dns = command("resolvectl", "dns", name)
    default = command("resolvectl", "default-route", name)
    families = None
    if addresses is not None:
        families = {"inet": 0, "inet6": 0}
        for link in json.loads(addresses):
            for ip in link.get("addr_info", []):
                family = ip.get("family")
                if ip.get("scope") == "global" and family in families:
                    families[family] += 1
    servers = None
    if dns is not None:
        servers = 0
        for token in dns.partition(":")[2].split():
            try:
                ipaddress.ip_address(token.split("#")[0].split("%")[0])
            except ValueError:
                continue
            servers += 1
    default_route = default.rsplit(":", 1)[-1].strip() if default else None
    return {
        "nm_state_code": int(state.split()[0]) if state and state.split()[0].isdigit() else None,
        "global_address_counts": families,
        "resolved_server_count": servers,
        "resolved_default_route": default_route if default_route in ("yes", "no") else None,
    }


TRACKED_LINKS = ("wlp195s0", "proton0", "pvpnksintrf1", "tailscale0")


def snapshot():
    row = {**clocks(), **power()}
    row["interfaces"] = {}
    for name in TRACKED_LINKS:
        directory = Path("/sys/class/net") / name
        row["interfaces"][name] = {
            key: read(directory / key) for key in ("operstate", "carrier", "mtu")
        }
        if directory.is_dir():
            row["interfaces"][name].update(link_configuration(name))
    volume = command("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@")
    row["default_sink_reachable"] = volume is not None
    row["default_sink_muted"] = "[MUTED]" in volume if volume else None
    # Only consume index and state. Avoid introspecting audio client metadata.
    sinks = command("pactl", "list", "short", "sinks")
    row["audio_sink_states"] = (
        dict(collections.Counter(s.split()[-1] for s in sinks.splitlines()
                                 if re.search(r"\b(RUNNING|SUSPENDED|IDLE)$", s)))
        if sinks is not None else None
    )
    return row


def resolve_connect(host, port, sender):
    started = time.monotonic_ns()
    status = {"dns_ok": False, "tcp_ok": False}
    try:
        results = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        dns_done = time.monotonic_ns()
        status.update(dns_ok=True, dns_ms=(dns_done - started) / 1e6, dns_done_mono_ns=dns_done)
        sender.send(status.copy())
        tcp_start = time.monotonic_ns()
        for family, socktype, proto, _, addr in results:
            try:
                with socket.socket(family, socktype, proto) as connection:
                    connection.settimeout(1)
                    connection.connect(addr)
                tcp_done = time.monotonic_ns()
                status.update(tcp_ok=True, tcp_ms=(tcp_done - tcp_start) / 1e6,
                              tcp_done_mono_ns=tcp_done)
                break
            except OSError:
                continue
    except OSError:
        pass
    sender.send(status)
    sender.close()


def probe(host, port):
    # A separate process bounds blocking getaddrinfo as well as address retries.
    recv, send = multiprocessing.Pipe(duplex=False)
    process = multiprocessing.Process(target=resolve_connect, args=(host, port, send))
    start = clocks()
    process.start()
    send.close()
    process.join(4)
    timed_out = process.is_alive()
    if timed_out:
        process.terminate()
        process.join()
    data = {"dns_ok": None, "tcp_ok": None}
    while recv.poll():
        try:
            data = recv.recv()
        except EOFError:
            break
    recv.close()
    return {**start, **data, "deadline_exceeded": timed_out}


def elapsed(pre, post):
    wall = (post["boottime_ns"] - pre["boottime_ns"]) / 1e9
    awake = (post["mono_ns"] - pre["mono_ns"]) / 1e9
    data = {"boottime_s": wall, "awake_s": awake, "suspend_s": wall - awake}
    if len(pre["batteries"]) == len(post["batteries"]) == 1:
        first, last = pre["batteries"][0], post["batteries"][0]
        if "energy_now" in first and "energy_now" in last:
            data["interval_battery_Wh"] = (first["energy_now"] - last["energy_now"]) / 1e6
    return data


def emit(stage, row):
    print(json.dumps({"stage": stage, **row}, ensure_ascii=False), flush=True)


JOURNAL_EVENTS = (
    ("kernel", r"wlp195s0: associated", "wifi_associated"),
    ("kernel", r"wlp195s0: association with .* timed out", "wifi_assoc_timeout"),
    ("wpa_supplicant", r"wlp195s0: CTRL-EVENT-CONNECTED", "wifi_wpa_connected"),
    ("NetworkManager", r"dhcp4 \(wlp195s0\).*state changed new lease", "wifi_ipv4_lease"),
    ("NetworkManager", r"device \(wlp195s0\): Activation: successful", "wifi_nm_activated"),
    ("NetworkManager", r"device \(proton0\): Activation: successful", "proton_activated"),
    ("NetworkManager", r"SetLinkDNS@.*Invalid DNS server address", "setlinkdns_invalid"),
    ("systemd-resolved", r"proton0:.*DNS server list", "proton_dns_configured"),
    ("tailscaled", r"derp.*\bconnected\b", "tailscale_derp_connected"),
)


def phase_events(start_ns, end_ns):
    # Limit by source and message at query time. Emit reviewed labels only.
    sources = sorted({source for source, _, _ in JOURNAL_EVENTS})
    fields = [f"SYSLOG_IDENTIFIER={source}" for source in sources]
    pattern = "|".join(regex for _, regex, _ in JOURNAL_EVENTS)
    raw = command("journalctl", "-b", "--no-pager", "--quiet", "-o", "json",
                  "--output-fields=SYSLOG_IDENTIFIER,MESSAGE", "--grep", pattern, *fields)
    if raw is None:
        return None
    link_indices = {read(Path("/sys/class/net") / name / "ifindex"): name
                    for name in TRACKED_LINKS}
    events = []
    for line in raw.splitlines():
        record = json.loads(line)
        timestamp = int(record["__MONOTONIC_TIMESTAMP"]) * 1000
        if not start_ns <= timestamp <= end_ns:
            continue
        for source, regex, label in JOURNAL_EVENTS:
            if source != record.get("SYSLOG_IDENTIFIER") or not re.search(regex, record["MESSAGE"]):
                continue
            event = {"mono_ns": timestamp, "event": label}
            if label == "setlinkdns_invalid":
                match = re.search(r"SetLinkDNS@(\d+)", record["MESSAGE"])
                event["observed_link"] = link_indices.get(match[1]) if match else None
            events.append(event)
            break
    return sorted(events, key=lambda event: event["mono_ns"])


def post_offsets(end):
    """Schedule the requested final instant even when it is between regular samples."""
    early = (0, 2, 5, 10, 20, 40)
    yield from (s for s in early if s < end)
    yield from range(60, end, 10)
    yield end


def observe_post(wake, previous, seconds, host, port):
    anchor = wake["mono_ns"]
    attempts = []
    for offset in post_offsets(seconds):
        remaining = (anchor / 1e9 + offset) - time.monotonic()
        # Avoid issuing catch-up bursts if a probe used up a subsequent slot.
        if offset not in (0, seconds) and remaining < -0.25:
            continue
        time.sleep(max(0, remaining))
        emit("post", {"scheduled_s": offset, **snapshot()})
        if host:
            attempt = probe(host, port)
            attempts.append(attempt)
            emit("network_post", attempt)
    events = phase_events(previous["mono_ns"], time.monotonic_ns())
    first_tcp = next((a["tcp_done_mono_ns"] for a in attempts if a.get("tcp_ok")), None)
    emit("post_summary", {
        "wake_detected_mono_ns": anchor,
        "first_successful_tcp_after_wake_s": (first_tcp - anchor) / 1e9 if first_tcp else None,
        "journal_events": events,
        "setlinkdns_followup": correlate_dns(events or [], attempts),
    })


def correlate_dns(events, attempts):
    """Match a rejection to the first subsequent application probe, when one exists."""
    results = []
    for event in events:
        if event["event"] != "setlinkdns_invalid":
            continue
        later = next((a for a in attempts if a["mono_ns"] >= event["mono_ns"]), None)
        results.append({
            "rejection_mono_ns": event["mono_ns"],
            "observed_link": event.get("observed_link"),
            "next_probe_mono_ns": later["mono_ns"] if later else None,
            "dns_ok": later["dns_ok"] if later else None,
            "tcp_ok": later["tcp_ok"] if later else None,
        })
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", action="store_true", help="print one observation and exit")
    parser.add_argument("--wait-minutes", type=int, choices=range(1, 241), metavar="1..240",
                        default=30, help="awake-time budget to detect a normal suspension")
    parser.add_argument("--post-seconds", type=int, default=180, metavar="SECONDS",
                        help="post-resume observation window (default 180 seconds)")
    parser.add_argument("--host", help="optional authorized DNS name for a DNS and TCP probe")
    parser.add_argument("--port", type=int, default=443)
    args = parser.parse_args()
    if args.post_seconds < 1:
        parser.error("--post-seconds must be positive")
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    first = snapshot()
    emit("before", first)
    if args.host:
        emit("network_before", probe(args.host, args.port))
    if args.snapshot:
        return
    # Keep the two snapshots adjacent to suspend to reduce active-period power bias.
    limit = time.monotonic() + args.wait_minutes * 60
    previous = {**clocks(), **power()}
    while time.monotonic() < limit:
        time.sleep(1)
        current = {**clocks(), **power()}
        result = elapsed(previous, current)
        if result["suspend_s"] >= 1:
            emit("pre_suspend", previous)
            emit("wake", current)
            emit("interval", result)
            observe_post(current, previous, args.post_seconds, args.host, args.port)
            return
        previous = current
    emit("timeout", clocks())


if __name__ == "__main__":
    main()
