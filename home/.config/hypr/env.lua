-- Per-compositor children only; no global GPU, wlroots or Electron overrides.
-- GDM launches this session with /usr/local/bin:/usr/bin, not the zsh PATH.
-- Include user helpers for all compositor children, idempotently on reload.
local home = os.getenv("HOME")
local paths, seen = {}, {}
for path in (home .. "/.local/bin:" .. home .. "/bin:" .. (os.getenv("PATH") or "/usr/local/bin:/usr/bin")):gmatch("[^:]+") do
    if not seen[path] then
        paths[#paths + 1], seen[path] = path, true
    end
end
hl.env("PATH", table.concat(paths, ":"))
hl.env("XCURSOR_THEME", "Adwaita")
hl.env("XCURSOR_SIZE", "24")
hl.env("HYPRCURSOR_SIZE", "24")
hl.env("QT_QPA_PLATFORMTHEME", "gtk3")
-- GTK Vulkan probing wakes NVIDIA and blocked startup for ~2 s in strace.
-- GTK-only options preserve Vulkan for games and GPU compute.
hl.env("GSK_RENDERER", "gl")
hl.env("GDK_DISABLE", "vulkan")
-- GTK/libadwaita read existing GNOME settings (adw-gtk3-dark / Papirus-Dark).
