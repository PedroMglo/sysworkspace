#!/usr/bin/env python3
"""Install only the reviewed Bluetooth plugin; default is a read-only plan."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def install(library, home, spa_root, spec, apply=False):
    relative = Path(spec["install_dir"])
    if relative.is_absolute() or '..' in relative.parts or not relative.parts:
        raise ValueError("Installation directory must stay within HOME")
    if library.is_symlink() or not library.is_file():
        raise ValueError("Build artifact must be a regular file")
    if digest(library) != spec["build_sha256"]:
        raise ValueError("Build artifact differs from the reviewed SHA-256")
    destination = home / relative
    for path in (destination, *destination.parents):
        if path.is_symlink():
            raise ValueError("Installation path has a symlink; review the destination")
    if destination.exists():
        installed = destination / "spa/bluez5/libspa-bluez5.so"
        if not installed.is_file() or digest(installed) != spec["build_sha256"]:
            raise ValueError("Existing installation differs; preserve and review it")
        print("Unchanged:", destination)
        return
    print("Create:", destination)
    if not apply:
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".stage-", dir=destination.parent) as tmp:
        stage = Path(tmp) / "installation"
        (stage / "spa/bluez5").mkdir(parents=True)
        for source in spa_root.iterdir():
            if source.name != "bluez5":
                (stage / "spa" / source.name).symlink_to(source)
        for source in (spa_root / "bluez5").iterdir():
            if source.name != "libspa-bluez5.so":
                (stage / "spa/bluez5" / source.name).symlink_to(source)
        target = stage / "spa/bluez5/libspa-bluez5.so"
        shutil.copyfile(library, target)
        target.chmod(0o755)
        if digest(target) != spec["build_sha256"]:
            raise ValueError("Copied artifact failed verification")
        shutil.copyfile(HERE / "source.json", stage / "source.json")
        shutil.copyfile(HERE / "LICENSE", stage / "LICENSE")
        stage.rename(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    spec = json.loads((HERE / "source.json").read_text())
    for package, expected in spec["required_nevra"].items():
        observed = subprocess.check_output(
            ["rpm", "-q", "--qf", "%{VERSION}-%{RELEASE}.%{ARCH}", package],
            text=True, timeout=5,
        )
        if observed != expected:
            raise SystemExit(f"{package}: version mismatch; do not install this backport")
    install(args.library, Path.home(), Path("/usr/lib64/spa-0.2"), spec, args.apply)


if __name__ == "__main__":
    main()
