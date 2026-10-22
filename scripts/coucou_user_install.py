#!/usr/bin/env python3
"""Install the pinned Coucou RPM in a versioned user prefix, without root.

No RPM scripts, hooks, launchers or services are executed. HOME integration uses
manage.py separately, with its normal exact-target plan and backup transaction.
"""

import argparse
import ctypes
import errno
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
MAX_RPM = 100 * 1024 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_regular(path, limit):
    for part in (path, *path.parents):
        if part.is_symlink():
            raise ValueError("Installation input path contains a symlink")
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise ValueError("Installation input must be a bounded regular file")
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Installation input exceeds size bound")
    return data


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


def sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def publish_directory(stage, prefix):
    """Linux no-replace publication also preserves a concurrent empty directory."""
    library = ctypes.CDLL(None, use_errno=True)
    try:
        rename = library.renameat2
    except AttributeError as error:
        raise ValueError("Atomic no-replace directory publication is unavailable") from error
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(-100, os.fsencode(stage), -100, os.fsencode(prefix), 1):
        code = ctypes.get_errno()
        if code in (errno.EEXIST, errno.ENOTEMPTY):
            raise FileExistsError("Version destination appeared; preserved without replacement")
        raise OSError(code, "No-replace directory publication failed")


def verify_tree(prefix, files):
    """Reject an unexpected child before entering it; never scan private subtrees."""
    children = {}
    for name in set(files) | {"receipt.json"}:
        parts = PurePosixPath(name).parts
        for index, child in enumerate(parts):
            parent = "/".join(parts[:index])
            children.setdefault(parent, set()).add(child)
    for relative, expected in children.items():
        directory = prefix / relative
        check_parents(directory)
        if {p.name for p in directory.iterdir()} != expected:
            raise ValueError("Existing version differs; unexpected installation entries preserved")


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
        verify_tree(prefix, files)
        receipt_path = prefix / "receipt.json"
        if json.loads(read_regular(receipt_path, 64 * 1024)) != receipt:
            raise ValueError("Existing version differs; no overwrite allowed")
        for name, (data, mode) in files.items():
            path = prefix / name
            try:
                current = read_regular(path, len(data))
                current_mode = stat.S_IMODE(path.lstat().st_mode)
            except (ValueError, OSError) as error:
                raise ValueError("Existing file differs or cannot be verified: " + name) from error
            if digest(current) != digest(data) or current_mode != mode:
                raise ValueError("Existing file differs: " + name)
        return "already verified"
    if not apply:
        return "prepared (no writes)"
    prefix.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".coucou-", dir=prefix.parent))
    try:
        for name, (data, mode) in files.items():
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(data)
                stream.flush()
                target.chmod(mode)
                os.fsync(stream.fileno())
        receipt_path = stage / "receipt.json"
        with receipt_path.open("x") as stream:
            stream.write(json.dumps(receipt, indent=2) + "\n")
            stream.flush()
            receipt_path.chmod(0o644)
            os.fsync(stream.fileno())
        for directory in sorted((p for p in stage.rglob("*") if p.is_dir()),
                                key=lambda p: len(p.parts), reverse=True):
            sync_directory(directory)
        sync_directory(stage)
        publish_directory(stage, prefix)
        sync_directory(prefix.parent)
    finally:
        if stage.exists():
            shutil.rmtree(stage)
    return "installed"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rpm", type=Path, required=True)
    parser.add_argument("--target-home", type=Path, default=Path.home())
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    if os.geteuid() == 0:
        parser.error("Run as the target account, without sudo")
    metadata = json.loads((ROOT / "domains/desktop/recipes/coucou-fork.json").read_text())
    version = metadata["version"]
    if not isinstance(version, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.+_-]{0,127}", version):
        raise ValueError("Invalid version")
    if not args.target_home.is_absolute():
        raise ValueError("Target HOME must be absolute")
    expected_prefix = ".local/opt/coucou/" + version
    spec = metadata.get("install", {})
    if spec.get("mode") != "versioned-user-prefix" or spec.get("prefix") != expected_prefix:
        raise ValueError("Recipe must declare this exact versioned Coucou prefix")
    artifact = args.rpm.absolute()
    raw = read_regular(artifact, MAX_RPM)
    if len(raw) > MAX_RPM or digest(raw) != metadata["artifact"]["sha256"]:
        raise ValueError("Pinned RPM hash mismatch")
    # Decode the exact bytes hashed above, never reopen a concurrently replaced path.
    payload = subprocess.run(["/usr/bin/rpm2cpio"], input=raw, check=True,
                             capture_output=True, timeout=30).stdout
    prefix = args.target_home / ".local/opt/coucou" / version
    result = install(unpack(payload), prefix, metadata, args.apply)
    print(json.dumps({"status": result, "prefix": str(prefix), "version": version,
        "source_commit": metadata.get("source", {}).get("commit"),
        "scope": "Application files only; source registration/build provenance are separate; no launcher, hooks or service activation"}))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        raise SystemExit(str(error)) from error
