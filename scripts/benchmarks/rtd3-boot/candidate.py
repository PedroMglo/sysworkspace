"""Validate and retitle a private BLS copy already updated by native grubby."""
import argparse
from pathlib import Path
import re

ARGUMENT = "nvidia.NVreg_DynamicPowerManagement=0x02"
ENTRY_ID = "sysworkspace-rtd3-20261201"


def retitle(text, kernel):
    if not re.fullmatch(r"[A-Za-z0-9._+-]{1,100}", kernel):
        raise ValueError("unsupported kernel identifier")
    rows = text.splitlines(keepends=True)
    fields = {}
    for line in rows:
        parts = line.strip().split(None, 1)
        if len(parts) == 2:
            fields.setdefault(parts[0], []).append(parts[1])
    for name in ("title", "linux", "initrd", "options"):
        if len(fields.get(name, [])) != 1:
            raise ValueError(f"ambiguous BLS field: {name}")
    if fields["linux"][0] not in (f"/vmlinuz-{kernel}", f"/boot/vmlinuz-{kernel}"):
        raise ValueError("candidate must use the existing stock kernel")
    initrd = fields["initrd"][0].split()
    if initrd not in ([f"/initramfs-{kernel}.img", "$tuned_initrd"], [f"/initramfs-{kernel}.img"],
                       [f"/boot/initramfs-{kernel}.img", "$tuned_initrd"], [f"/boot/initramfs-{kernel}.img"]):
        raise ValueError("candidate must use the existing stock initramfs")
    options = fields["options"][0].split()
    mode = [value for value in options if value.startswith("nvidia.NVreg_DynamicPowerManagement=")]
    if mode != [ARGUMENT] or "id" in fields:
        raise ValueError("missing/ambiguous RTD3 argument or embedded entry id")
    return "".join(f"title Sysworkspace RTD3 test ({kernel})\n" if line.startswith("title ") else line
                   for line in rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--kernel", required=True)
    args = parser.parse_args()
    result = retitle(args.source.read_text(), args.kernel)
    with args.output.open("x") as output:
        output.write(result)


if __name__ == "__main__":
    main()
