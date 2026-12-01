"""Exercise the notification barrier in two short-lived units of the user manager."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import uuid

SCRIPT = Path(__file__).resolve()
sys.path.insert(0, str(SCRIPT.parent))
from observer import ready  # noqa: E402


def wait_for(path):
    deadline = time.monotonic() + 7
    while not path.exists():
        if time.monotonic() >= deadline:
            raise TimeoutError(path.name)
        time.sleep(.015)


def show(unit):
    keys = "ActiveState,ActiveEnterTimestampMonotonic,ExecMainStartTimestampMonotonic"
    text = subprocess.check_output(["systemctl", "--user", "show", unit, "-p", keys],
                                   text=True, timeout=3)
    return dict(line.split("=", 1) for line in text.splitlines())


def child(role, folder):
    stamp = folder / role
    stamp.write_text(str(time.monotonic_ns() // 1000))
    if role == "leader":
        wait_for(folder / "release")
        (folder / "capture_ready").write_text(str(time.monotonic_ns() // 1000))
        ready("samples_only")
    wait_for(folder / "finish")
    (folder / (role + "_done")).touch()


def main():
    if not __debug__:
        raise SystemExit("verification requires assertions enabled")
    token = uuid.uuid4().hex[:12]
    leader = f"sw-notify-proof-{token}.service"
    follower = f"sw-after-proof-{token}.service"
    with tempfile.TemporaryDirectory(prefix="notify-proof-") as tmp:
        folder = Path(tmp)
        def launch(unit, role, *properties):
            subprocess.run(["systemd-run", "--user", "--no-block", "--collect", "--quiet",
                            "--unit=" + unit, "--property=RuntimeMaxSec=15s", "--property=TimeoutStartSec=12s",
                            *properties, sys.executable, "-I", "-B", str(SCRIPT), role, tmp],
                           check=True, timeout=4)
        try:
            launch(leader, "leader", "--service-type=notify", "--property=NotifyAccess=main")
            wait_for(folder / "leader")
            launch(follower, "follower", "--service-type=exec", "--property=After=" + leader)
            time.sleep(.65)
            jobs = subprocess.check_output(["systemctl", "--user", "list-jobs", "--plain", "--no-legend", follower],
                                          text=True, timeout=3)
            assert "waiting" in jobs and show(leader)["ActiveState"] == "activating"
            assert not (folder / "follower").exists()
            (folder / "release").touch()
            wait_for(folder / "follower")
            marker = int((folder / "capture_ready").read_text())
            accepted = int(show(leader)["ActiveEnterTimestampMonotonic"])
            started = int(show(follower)["ExecMainStartTimestampMonotonic"])
            assert marker <= accepted <= started
            evidence = {"manager": "systemd --user", "fixture_only": True, "waiting_confirmed": True,
                        "leader_start_us": int((folder / "leader").read_text()), "capture_ready_us": marker,
                        "manager_active_enter_us": accepted, "follower_exec_start_us": started,
                        "follower_first_code_us": int((folder / "follower").read_text())}
        finally:
            (folder / "release").touch(exist_ok=True)
            (folder / "finish").touch()
        for role in ("leader", "follower"):
            wait_for(folder / (role + "_done"))
        print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] in ("leader", "follower"):
        child(sys.argv[1], Path(sys.argv[2]))
    else:
        main()
