"""Sample GDK presentation feedback on a small, input-transparent Wayland layer."""

import math
import statistics

import cairo
import gi

gi.require_version("Gtk4LayerShell", "1.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Graphene", "1.0")
gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, GLib, Graphene, Gtk, Gtk4LayerShell  # noqa: E402


class Patch(Gtk.Widget):
    def do_snapshot(self, snapshot):
        bounds = Graphene.Rect()
        bounds.init(0, 0, self.get_width(), self.get_height())
        color = Gdk.RGBA()
        frame = self.get_frame_clock().get_frame_counter()
        color.parse("#465049" if frame % 2 else "#434946")
        snapshot.append_color(color, bounds)


def measure():
    Gtk.init()
    if not Gtk4LayerShell.is_supported():
        raise SystemExit("A Wayland session with layer-shell is required")
    loop = GLib.MainLoop()
    window = Gtk.Window()
    Gtk4LayerShell.init_for_window(window)
    Gtk4LayerShell.set_namespace(window, "sysworkspace-presentation-probe")
    Gtk4LayerShell.set_layer(window, Gtk4LayerShell.Layer.OVERLAY)
    Gtk4LayerShell.set_keyboard_mode(window, Gtk4LayerShell.KeyboardMode.NONE)
    for edge in (Gtk4LayerShell.Edge.TOP, Gtk4LayerShell.Edge.RIGHT):
        Gtk4LayerShell.set_anchor(window, edge, True)
    window.set_decorated(False)
    window.set_default_size(16, 16)
    window.set_focusable(False)
    patch = Patch()
    window.set_child(patch)
    feedback = {}
    requested = set()

    def tick(widget, clock):
        current = clock.get_frame_counter()
        requested.add(current)
        for frame in range(max(clock.get_history_start(), current - 12), current):
            timings = clock.get_timings(frame)
            if timings and timings.get_complete() and timings.get_presentation_time() > 0:
                feedback[frame] = timings.get_presentation_time()
        widget.queue_draw()
        if len(requested) >= 130:
            loop.quit()
            return False
        return True

    patch.add_tick_callback(tick)
    window.present()
    window.get_surface().set_input_region(cairo.Region())

    def stop():
        loop.quit()
        return False

    GLib.timeout_add_seconds(6, stop)
    loop.run()
    window.destroy()
    frames = sorted(requested)[12:-4]
    intervals = [(feedback[i] - feedback[i - 1]) / 1000 for i in frames
                 if i in feedback and i - 1 in feedback and feedback[i] > feedback[i - 1]]
    print(f"ticks={len(requested)} eligible={len(frames)} measured_intervals={len(intervals)}")
    if len(intervals) < 25:
        raise SystemExit("Insufficient consecutive GDK presentation feedback")
    values = sorted(intervals)
    print(f"median_ms={statistics.median(values):.3f} "
          f"p95_ms={values[math.ceil(.95 * len(values)) - 1]:.3f} "
          f"max_ms={max(values):.3f}")


if __name__ == "__main__":
    measure()
