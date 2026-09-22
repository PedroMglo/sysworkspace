-- Reject accidental duplicate shortcuts before they can run two actions.
local registered = {}
local function bind(keys, action, opts)
    local parts = {}
    for part in keys:gmatch("[^+]+") do
        local normalized = part:gsub("%s+", ""):upper()
        if normalized == "CONTROL" then normalized = "CTRL" end
        parts[#parts + 1] = normalized
    end
    table.sort(parts)
    local signature = table.concat(parts, "+") .. ((opts and opts.release) and ":release" or ":press")
    assert(not registered[signature], "Atalho duplicado: " .. keys)
    registered[signature] = true
    hl.bind(keys, action, opts)
end

local function run(keys, cmd, opts)
    -- Helpers must not depend on a login shell or a terminal's environment.
    if cmd:match("^hypr%-desktop ") or cmd:match("^hypr%-ux ") or cmd:match("^hyprshell ") or cmd:match("^hypr%-feedback ") or cmd:match("^hypr%-window%-state ") or cmd == "hypr-overview" then
        cmd = os.getenv("HOME") .. "/bin/" .. cmd
    end
    bind(keys, hl.dsp.exec_cmd(cmd), opts)
end
run("SUPER + Return", "@HOME@/bin/hypr-launch wezterm start --always-new-process")
run("SUPER + SHIFT + Return", "@HOME@/bin/hypr-launch wezterm start --always-new-process")
run("SUPER + Space", "dms ipc call spotlight toggle")
run("SUPER + SHIFT + Space", "hyprctl switchxkblayout all next")
run("SUPER + R", "dms ipc call spotlight toggle")
run("SUPER + E", "@HOME@/bin/hypr-launch nautilus --new-window")
run("SUPER + SHIFT + E", "@HOME@/bin/hypr-launch wezterm start --always-new-process -- yazi")
run("SUPER + B", "@HOME@/bin/hypr-launch brave-browser")
run("SUPER + C", "dms ipc call clipboard toggle")
run("SUPER + SHIFT + C", "dms clipboard clear")
run("SUPER + N", "dms ipc call notifications toggle")
run("SUPER + P", "dms ipc call settings focusOrToggleWith displays")
run("SUPER + SHIFT + N", "dms ipc call notifications toggleDoNotDisturb")
run("SUPER + L", "dms ipc call lock lockAndOutputsOff")
run("SUPER + Escape", "dms ipc call powermenu toggle")
run("SUPER + F1", "dms ipc call keybinds toggle hyprland-local")
-- PT '?' is Shift on the physical apostrophe/question key (AE11).
run("SUPER + SHIFT + code:20", "dms ipc call keybinds toggle hyprland-local")
run("SUPER + SHIFT + R", "hypr-desktop reload")
run("SUPER + S", "hypr-desktop scratch")
bind("SUPER + SHIFT + S", hl.dsp.window.move({ workspace = "special:terminal", follow = false }))
bind("SUPER + Q", hl.dsp.window.close())
bind("ALT + F4", hl.dsp.window.close())
-- Keep conventional window switching discoverable through the preview overview.
run("ALT + Tab", "hypr-overview")
run("ALT + SHIFT + Tab", "hypr-overview")
run("SUPER + W", "hypr-ux window")
run("SUPER + H", "hypr-window-state minimize")
run("SUPER + SHIFT + H", "hypr-window-state restore-last")
-- Release-only: isolated Super toggles the real-preview overview, not chords.
run("SUPER + Super_L", "hypr-overview", { release = true })
run("SUPER + Super_R", "hypr-overview", { release = true })
bind("SUPER + F", hl.dsp.window.fullscreen({ mode = "fullscreen", action = "toggle" }))
bind("SUPER + SHIFT + F", hl.dsp.window.fullscreen({ mode = "maximized", action = "toggle" }))
bind("SUPER + V", hl.dsp.window.float({ action = "toggle" }))
bind("SUPER + SHIFT + P", hl.dsp.window.pseudo())
bind("SUPER + G", hl.dsp.group.toggle())
run("SUPER + Tab", "hypr-overview")
bind("SUPER + SHIFT + Tab", hl.dsp.group.prev())
run("SUPER + M", "hypr-ux layout")
require("@HOME@/.config/hypr/tiling").binds(bind)
for i = 1, 10 do
    -- Physical number-row codes keep Shift+number reliable on the PT layout.
    local code = "code:" .. (i + 9)
    bind("SUPER + " .. code, hl.dsp.focus({ workspace = i }))
    bind("SUPER + SHIFT + " .. code, hl.dsp.window.move({ workspace = i, follow = false }))
end
bind("SUPER + mouse:272", hl.dsp.window.drag(), { mouse = true })
bind("SUPER + mouse:273", hl.dsp.window.resize(), { mouse = true })
run("Print", "dms screenshot full")
run("SUPER + CTRL + S", "hypr-ux screenshot")
run("SUPER + CTRL + R", "@HOME@/bin/hypr-record toggle")
run("SUPER + CTRL + SHIFT + R", "hypr-ux recording")
run("SHIFT + Print", "dms screenshot region")
run("ALT + Print", "dms screenshot window")
run("CTRL + Print", "dms screenshot all")
run("SUPER + Print", "hypr-desktop screenshot region annotate")
run("SUPER + SHIFT + Print", "hypr-desktop screenshot region save")
local repeatLocked = { locked = true, repeating = true }
run("XF86AudioRaiseVolume", "dms ipc call audio increment 5", repeatLocked)
run("XF86AudioLowerVolume", "dms ipc call audio decrement 5", repeatLocked)
run("XF86AudioMute", "dms ipc call audio mute", { locked = true })
run("XF86AudioMicMute", "dms ipc call mic mute", { locked = true })
run("XF86Calculator", "@HOME@/bin/hypr-launch gnome-calculator")
run("XF86ScreenSaver", "dms ipc call lock lockAndOutputsOff")
run("XF86MonBrightnessUp", "dms ipc call brightness increment 5", repeatLocked)
run("XF86MonBrightnessDown", "dms ipc call brightness decrement 5", repeatLocked)
for key, cmd in pairs({ XF86AudioNext = "next", XF86AudioPrev = "previous", XF86AudioPlay = "play-pause", XF86AudioPause = "play-pause" }) do
    run(key, "playerctl " .. cmd, { locked = true })
end
