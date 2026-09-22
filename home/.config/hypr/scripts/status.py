#!/usr/bin/python3
"""Bounded, read-only bar probes. Never wake a suspended NVIDIA GPU."""
import json
from pathlib import Path
import subprocess as sp
import sys

def out(args):
    return sp.check_output(args, text=True, stderr=sp.DEVNULL, timeout=3).strip()

def result(text, tooltip, cls="normal"):
    print(json.dumps({"text": text, "tooltip": tooltip, "class": cls}))

try:
    if sys.argv[1] == "gpu":
        dev = Path("/sys/bus/pci/devices/0000:c4:00.0")
        if (dev / "power/runtime_status").read_text().strip() != "active":
            result("", "NVIDIA suspensa · AMD gere o desktop")
        else:
            data = out(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,temperature.gpu", "--format=csv,noheader,nounits"]).split(", ")
            result(f"GPU {data[0]}%", f"RTX 4060 · {data[1]} MiB VRAM · {data[2]} °C\nAMD: compositor e ambos os monitores")
    elif sys.argv[1] == "tailscale":
        state = json.loads(out(["tailscale", "status", "--json"]))
        ts = state.get("BackendState") == "Running" and state.get("Self", {}).get("Online", False)
        result("󰒍 Tailscale " + ("●" if ts else "○"),
               "Tailscale " + ("online" if ts else "offline") + " · clique para ver estado\nO estado online não implica que seja a VPN de saída.", "connected" if ts else "disconnected")
    elif sys.argv[1] == "proton":
        devices = out(["nmcli", "-t", "-f", "DEVICE,TYPE,STATE", "device"]).splitlines()
        proton = any((line.startswith("proton") or line.startswith("pvpn")) and ":tun:connected" in line for line in devices)
        settings = json.loads((Path.home() / ".config/Proton/VPN/settings.json").read_text())
        ks = settings.get("killswitch")
        routes = json.loads(out(["ip", "-j", "-4", "route", "show", "table", "main"]))
        protected = any(r.get("dst") == "default" and r.get("dev", "").startswith("pvpnks") for r in routes)
        mode = {0: "OFF", 1: "Standard", 2: "Advanced"}.get(ks, "?")
        tag = {0: "KS OFF", 1: "KS-S", 2: "KS-A"}.get(ks, "KS ?")
        if ks and not protected:
            tag += " !"
        result("󰦝 ProtonVPN " + ("● " if proton else "○ ") + tag,
               "ProtonVPN: " + ("interface do túnel ativa" if proton else "túnel não detetado")
               + f"\nKill Switch configurado: {mode}\nRota de bloqueio IPv4: " + ("presente" if protected else "não detetada")
               + "\nA interface ativa não é um teste de Internet. Clique para abrir ProtonVPN.",
               "connected" if proton and ks == 2 and protected else "warning")
    elif sys.argv[1] == "temperature":
        for sensor in Path("/sys/class/hwmon").glob("*/name"):
            if sensor.read_text().strip() == "k10temp":
                temp = int((sensor.parent / "temp1_input").read_text()) / 1000
                result(f"{temp:.0f}°", "Ryzen AI 9 HX 370 · Tctl", "warning" if temp >= 90 else "normal")
                break
except (OSError, ValueError, sp.SubprocessError):
    result("?", "Estado indisponível; consultar os gestores.", "warning")
