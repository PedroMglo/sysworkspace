#!/usr/bin/env python3
"""Install the pinned Coucou RPM in a versioned user prefix, without root.

No RPM scripts, hooks, launchers or services are executed. HOME integration uses
manage.py separately, with its normal exact-target plan and backup transaction.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
REQUIRED = {"usr/bin/coucou", "usr/lib/Coucou/coucou-hook"}
COPILOT_FILES = {"usr/lib/Coucou/copilot/extension.mjs", "usr/lib/Coucou/copilot/package.json"} | {
    "usr/lib/Coucou/copilot/dist/" + name + ".js"
    for name in ["extension", "bridge", "runtime", "public-history", "protocol"]
}
ALLOWED = REQUIRED | COPILOT_FILES | {
    "usr/share/applications/Coucou.desktop",
    "usr/share/icons/hicolor/128x128/apps/coucou.png",
    "usr/share/icons/hicolor/256x256@2/apps/coucou.png",
    "usr/share/icons/hicolor/32x32/apps/coucou.png",
}
MAX_PAYLOAD = 100 * 1024 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unpack(payload):
    """Parse bounded newc; accept only this app's regular files and directory."""
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("RPM payload too large")
    files = {}
    seen = set()
    offset = 0
    while offset + 110 <= len(payload):
        header = payload[offset:offset + 110]
        if header[:6] not in (b"070701", b"070702"):
            raise ValueError("Unsupported CPIO format")
        fields = [int(header[6 + i * 8:14 + i * 8], 16) for i in range(13)]
        mode, links, size, name_size = fields[1], fields[4], fields[6], fields[11]
        offset += 110
        if not 1 <= name_size <= 4096 or offset + name_size > len(payload):
            raise ValueError("Invalid CPIO name")
        name_data = payload[offset:offset + name_size]
        if name_data[-1:] != b"\0" or b"\0" in name_data[:-1]:
            raise ValueError("Invalid CPIO name terminator")
        name = name_data[:-1].decode("utf-8")
        offset = (offset + name_size + 3) & ~3
        if offset + size > len(payload):
            raise ValueError("Truncated CPIO file")
        data = payload[offset:offset + size]
        offset = (offset + size + 3) & ~3
        if name == "TRAILER!!!":
            if size or not REQUIRED <= files.keys():
                raise ValueError("Missing Coucou payload")
            if COPILOT_FILES & files.keys() and not COPILOT_FILES <= files.keys():
                raise ValueError("Incomplete Copilot bridge payload")
            return files
        if name.startswith("./"):
            name = name[2:]
        path = PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts or str(path) != name:
            raise ValueError("Unsafe CPIO path")
        if name in seen or mode & 0o7000 or links != 1:
            raise ValueError("Duplicate, linked or privileged CPIO entry")
        seen.add(name)
        if stat.S_ISDIR(mode) and name in {
            "usr/lib/Coucou", "usr/lib/Coucou/copilot", "usr/lib/Coucou/copilot/dist"
        } and not size:
            continue
        if not stat.S_ISREG(mode) or name not in ALLOWED:
            raise ValueError("Unexpected CPIO entry: " + name)
        files[name] = (data, 0o755 if name in REQUIRED else 0o644)
    raise ValueError("Missing CPIO trailer")


def check_parents(path):
    for parent in [*reversed(path.parents), path]:
        if parent.is_symlink():
            raise ValueError("Refusing symlink: " + str(parent))
        if parent.exists() and not parent.is_dir():
            raise ValueError("Not a directory: " + str(parent))


def install(files, prefix, metadata, apply=False):
    check_parents(prefix)
    receipt = {
        "version": metadata["version"],
        "rpm_sha256": metadata["artifact"]["sha256"],
        "files": {name: {"sha256": digest(data), "mode": oct(mode)}
                  for name, (data, mode) in sorted(files.items())},
    }
    if digest(files["usr/lib/Coucou/coucou-hook"][0]) != metadata["trusted_relay_sha256"]:
        raise ValueError("Trusted hook relay hash mismatch")
    if prefix.exists():
        expected = set(files) | {"receipt.json"}
        actual = set()
        for path in prefix.rglob("*"):
            if path.is_symlink():
                raise ValueError("Symlink inside existing prefix")
            if path.is_file():
                actual.add(str(path.relative_to(prefix)))
        receipt_path = prefix / "receipt.json"
        if actual != expected or json.loads(receipt_path.read_text()) != receipt:
            raise ValueError("Existing version differs; no overwrite allowed")
        for name, (data, mode) in files.items():
            path = prefix / name
            if digest(path.read_bytes()) != digest(data) or stat.S_IMODE(path.stat().st_mode) != mode:
                raise ValueError("Existing file differs: " + name)
        return "already verified"
    if not apply:
        return "prepared (no writes)"
    prefix.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".coucou-", dir=prefix.parent))
    try:
        os.chmod(stage, 0o755)
        for name, (data, mode) in files.items():
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            target.chmod(mode)
        (stage / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        (stage / "receipt.json").chmod(0o644)
        # rename refuses an already populated destination from a concurrent run.
        stage.rename(prefix)
    finally:
        if stage.exists():
            shutil.rmtree(stage)
    return "installed"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rpm", type=Path, required=True)
    parser.add_argument("--target-home", type=Path, default=Path.home())
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    metadata = json.loads((ROOT / "packages/coucou-fork.json").read_text())
    version = metadata["version"]
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.+_-]*", version):
        raise ValueError("Invalid version")
    if not args.target_home.is_absolute():
        raise ValueError("Target HOME must be absolute")
    if digest(args.rpm.read_bytes()) != metadata["artifact"]["sha256"]:
        raise ValueError("Pinned RPM hash mismatch")
    payload = subprocess.run(["rpm2cpio", str(args.rpm)], check=True, capture_output=True).stdout
    prefix = args.target_home / ".local/opt/coucou" / version
    result = install(unpack(payload), prefix, metadata, args.apply)
    print(json.dumps({"status": result, "prefix": str(prefix), "version": version}))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        raise SystemExit(str(error)) from error
