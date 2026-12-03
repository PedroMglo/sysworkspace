#!/bin/sh
# Sourced by dracut pre-udev, before any rootfs NVIDIA loader.
[ "$(getarg sysworkspace.ada_canary)" = 1 ] || return 0
[ "$(getarg gpu_unlock.targets)" = 0000:c4:00.0 ] || return 0
[ "$(getarg gpu_unlock.ad107_experimental)" = 1 ] || return 0
[ "$(uname -r)" = 7.3.6-200.fc44.x86_64 ] || return 0
[ "$(cat /sys/class/dmi/id/product_name)" = 'ProArt PX13 HN7306WV_HN7306WV' ] || return 0
PCI_DIR=/sys/bus/pci/devices/0000:c4:00.0
[ "$(cat "$PCI_DIR/vendor")" = 0x10de ] || return 0
[ "$(cat "$PCI_DIR/device")" = 0x28a0 ] || return 0
[ ! -e "$PCI_DIR/driver" ] || return 0

(
LOG_DIR=/run/initramfs
mkdir -p "$LOG_DIR" || exit 1
if [ -e "$LOG_DIR/sysworkspace-ada-status" ]; then
    warn 'Sysworkspace Ada: existing attempt status; no second firmware attempt'
    exit 1
fi
umask 077
if [ "$(getarg sysworkspace.ada_hold)" = 1 ] && [ "$(getarg sysworkspace.ada_d3hot)" = 1 ]; then
    warn 'Sysworkspace Ada: conflicting power-state experiments; no transaction'
    exit 1
fi
if [ "$(getarg sysworkspace.ada_d3hot)" = 1 ] && [ "$(cat "$PCI_DIR/d3cold_allowed")" != 1 ]; then
    warn 'Sysworkspace Ada: unexpected initial D3cold policy; preserved'
    exit 1
fi
# Kernel PCI matching is the gate. An install rule in modprobe.d is insufficient:
# existing softdeps take precedence, including NVIDIA's native softdeps.
override="$PCI_DIR/driver_override"
case "$(cat "$override")" in
    ''|'(null)') ;;
    *) warn 'Sysworkspace Ada: foreign driver override; preserved'; exit 1 ;;
esac
printf '%s\n' sysworkspace_ada_hold > "$override" || exit 1
[ "$(cat "$override")" = sysworkspace_ada_hold ] || exit 1
printf '%s\n' 'transaction_starting; PCI binding held' > "$LOG_DIR/sysworkspace-ada-status"

info 'Sysworkspace Ada: exact-target transaction starting before udev'
modprobe gpu_unlock targets=0000:c4:00.0 ad107_experimental=1
result=$?
dmesg --color=never > "$LOG_DIR/sysworkspace-ada-kernel.log"
# Upstream module_init returns 0 even after an individual GPU failure.
if [ "$result" = 0 ] && grep -Eq '(^| )0000:c4:00.0: gpu_unlock: unlocked$' \
        "$LOG_DIR/sysworkspace-ada-kernel.log"; then
    # Optional second canary: prevent the first runtime suspend while testing
    # whether live hardware state diverges from RM's cached static information.
    if [ "$(getarg sysworkspace.ada_hold)" = 1 ]; then
        modprobe sw_ada_hold || exit 1
    fi
    # Separate one-boot candidate: permit runtime suspension while vetoing only
    # D3cold. The first bounded trial preserved selectors across D3hot/resume.
    # Never write an active GPU or re-run the firmware transaction after resume.
    if [ "$(getarg sysworkspace.ada_d3hot)" = 1 ]; then
        printf '0\n' > "$PCI_DIR/d3cold_allowed" || exit 1
        [ "$(cat "$PCI_DIR/d3cold_allowed")" = 0 ] || exit 1
    fi
    # Clear only our override. Do not bind/unbind/reprobe the active desktop.
    [ "$(cat "$override")" = sysworkspace_ada_hold ] || exit 1
    printf '\n' > "$override" || exit 1
    case "$(cat "$override")" in
        ''|'(null)') ;;
        *) warn 'Sysworkspace Ada: handoff gate did not clear'; exit 1 ;;
    esac
    printf '%s\n' 'transaction_reported_success; NVIDIA handoff permitted' \
        > "$LOG_DIR/sysworkspace-ada-status"
    info 'Sysworkspace Ada: transaction succeeded; NVIDIA handoff permitted'
else
    printf '%s\n' 'transaction_not_confirmed; PCI binding held for this boot' \
        > "$LOG_DIR/sysworkspace-ada-status"
    warn 'Sysworkspace Ada: transaction not confirmed; PCI binding held; do not unload/reset'
fi
)
