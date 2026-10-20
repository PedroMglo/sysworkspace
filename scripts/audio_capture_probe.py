#!/usr/bin/env python3
"""Opt-in Bluetooth capture check. Discard audio; report only aggregate metrics."""

import argparse
import array
import json
import math
import subprocess
import time


def command(*args):
    return subprocess.check_output(args, text=True, timeout=5).strip()


def probe(seconds):
    source = command("pactl", "get-default-source")
    if not source.startswith("bluez_input"):
        raise RuntimeError("Default microphone is not Bluetooth; test stopped")
    start = time.monotonic()
    proc = subprocess.Popen(
        ["pw-record", "--raw", "--rate", "16000", "--channels", "1",
         "--format", "f32", "--target", source,
         "--properties", "application.name=sysworkspace-bt-check", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    stopped_by_test = False
    try:
        data, error = proc.communicate(timeout=seconds)
    except subprocess.TimeoutExpired:
        stopped_by_test = True
        proc.terminate()
        try:
            data, error = proc.communicate(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            data, error = proc.communicate(timeout=3)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=3)
    samples = array.array("f")
    samples.frombytes(data[:len(data) // 4 * 4])
    finite = [value for value in samples if math.isfinite(value)]
    return {
        "wall_s": round(time.monotonic() - start, 3),
        "frames": len(samples),
        "peak": max(map(abs, finite), default=0),
        "rms": math.sqrt(sum(v * v for v in finite) / max(1, len(finite))),
        "nonzero": sum(v != 0 for v in finite),
        # pw-cat 1.6.9 returns 1 when stopped by SIGTERM without draining.
        # The scheduled end of a measurement is not a transport failure.
        "stopped_by_test": stopped_by_test,
        "exit_code": proc.returncode,
        "capture_error": bool(error) or (not stopped_by_test and proc.returncode != 0),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, choices=range(1, 11), default=3)
    parser.add_argument("--seconds", type=int, choices=range(2, 11), default=5)
    args = parser.parse_args()
    for cycle in range(args.rounds):
        result = {"round": cycle + 1, **probe(args.seconds)}
        time.sleep(3)  # WirePlumber's normal A2DP restoration delay.
        cards = json.loads(command("pactl", "-f", "json", "list", "cards"))
        result["profiles_after"] = [
            c["active_profile"] for c in cards if c["name"].startswith("bluez")
        ]
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
