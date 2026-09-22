#!/usr/bin/python3
"""Interactive local portal smoke test: no image or selected path is saved."""
import os
import json
import subprocess
import sys
import time
import gi
gi.require_version("Gst", "1.0")
from gi.repository import Gio, GLib, Gst

bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
name = "org.freedesktop.portal.Desktop"
path = "/org/freedesktop/portal/desktop"
sequence = 0

def request(interface, method, signature, args):
    global sequence
    sequence += 1
    token = f"hyprcheck{os.getpid()}_{sequence}"
    args[-1]["handle_token"] = GLib.Variant("s", token)
    loop = GLib.MainLoop()
    response = {}
    expected = "/org/freedesktop/portal/desktop/request/" + bus.get_unique_name()[1:].replace(".", "_") + "/" + token
    def signal(_connection, _sender, request_path, _interface, _signal, parameters):
        if request_path == expected:
            response["value"] = parameters.unpack()
            loop.quit()
    subscription = bus.signal_subscribe(name, "org.freedesktop.portal.Request", "Response", expected, None, Gio.DBusSignalFlags.NONE, signal)
    bus.call_sync(name, path, interface, method, GLib.Variant(signature, tuple(args)), GLib.VariantType.new("(o)"), Gio.DBusCallFlags.NONE, 5000, None)
    timer = GLib.timeout_add_seconds(180, lambda: (loop.quit(), False)[1])
    loop.run()
    if "value" in response:
        GLib.source_remove(timer)
    bus.signal_unsubscribe(subscription)
    if "value" not in response:
        bus.call_sync(name, expected, "org.freedesktop.portal.Request", "Close", None, None, Gio.DBusCallFlags.NONE, 3000, None)
        raise RuntimeError("Tempo esgotado à espera de interação no diálogo")
    code, values = response["value"]
    print(f"{method}: response={code}", flush=True)
    if code != 0:
        raise RuntimeError("Diálogo cancelado ou operação recusada")
    return values

session = None
pipeline = None
fd = None
try:
    if len(sys.argv) > 1 and sys.argv[1] == "file":
        request("org.freedesktop.portal.FileChooser", "OpenFile", "(ssa{sv})", ["", "Teste local Hyprland · escolhe um ficheiro qualquer", {"modal": GLib.Variant("b", False)}])
        print("File picker: seleção recebida, caminho não registado.")
    else:
        interface = "org.freedesktop.portal.ScreenCast"
        created = request(interface, "CreateSession", "(a{sv})", [{"session_handle_token": GLib.Variant("s", "hyprvalidation" + str(os.getpid()))}])
        session = created["session_handle"]
        request(interface, "SelectSources", "(oa{sv})", [session, {"types": GLib.Variant("u", 1), "multiple": GLib.Variant("b", False), "cursor_mode": GLib.Variant("u", 2)}])
        started = request(interface, "Start", "(osa{sv})", [session, "", {}])
        node = started["streams"][0][0]
        # PipeWire 1.6 prefers object.serial; GStreamer's path is deprecated.
        # Inspect metadata only (never audio/video or application titles).
        target = None
        for _ in range(20):
            objects = json.loads(subprocess.check_output(["pw-dump"], timeout=3))
            match = next((o for o in objects if o.get("id") == node), None)
            if match:
                target = str(match.get("info", {}).get("props", {}).get("object.serial", ""))
                if target:
                    break
            time.sleep(0.1)
        print(f"ScreenCast node={node}, serial={target or 'not found'}", flush=True)
        reply, fds = bus.call_with_unix_fd_list_sync(name, path, interface, "OpenPipeWireRemote", GLib.Variant("(oa{sv})", (session, {})), GLib.VariantType.new("(h)"), Gio.DBusCallFlags.NONE, 5000, None, None)
        fd = fds.get(reply.unpack()[0])
        Gst.init(None)
        pipeline = Gst.parse_launch("pipewiresrc name=source num-buffers=3 ! fakesink")
        source = pipeline.get_by_name("source")
        source.set_property("fd", fd)
        if target:
            source.set_property("target-object", target)
        else:
            source.set_property("path", str(node))
        pipeline.set_state(Gst.State.PLAYING)
        message = pipeline.get_bus().timed_pop_filtered(15 * Gst.SECOND, Gst.MessageType.EOS | Gst.MessageType.ERROR)
        if message is None:
            raise RuntimeError("PipeWire aberto mas não chegaram frames em 15 s")
        if message.type == Gst.MessageType.ERROR:
            error, _ = message.parse_error()
            raise RuntimeError(str(error))
        print("Screen sharing: 3 frames recebidos via portal/PipeWire e descartados; zero gravações.")
finally:
    if pipeline:
        pipeline.set_state(Gst.State.NULL)
    if fd is not None:
        os.close(fd)
    if session:
        bus.call_sync(name, session, "org.freedesktop.portal.Session", "Close", None, None, Gio.DBusCallFlags.NONE, 3000, None)
