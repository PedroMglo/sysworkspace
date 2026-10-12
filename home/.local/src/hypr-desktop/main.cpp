// hypr-desktop: comportamento de "desktop" que falta ao Hyprland 0.56.
//
// 1. Minimizar: o Hyprland ignora o botão "minimizar" das apps (xdg_toplevel.set_minimized
//    e _NET_WM_STATE_HIDDEN / WM_CHANGE_STATE no XWayland). Estas janelas vão para
//    special:minimized (o mesmo que SUPER + H) e voltam ao workspace atual quando a app pede
//    foco (ícone do tray, notificação, launcher). Minimizar uma janela que já está na vista
//    dos minimizados esconde a vista (as janelas ficam lá).
// 2. Barras de título: o Hyprland força decorações do servidor e não as desenha; o hyprbars
//    desenha-as. Mas as apps que desenham a sua própria barra (GTK com headerbar, libadwaita,
//    Chromium/Electron...) ficariam com duas. Estas janelas recebem a tag "csd" e uma regra em
//    conf/plugins.lua esconde aí o hyprbars. Critério: janela Wayland sem objeto
//    xdg-decoration/KDE-decoration, ou que pediu explicitamente CLIENT_SIDE.
#define WLR_USE_UNSTABLE
#include <hyprland/src/plugins/PluginAPI.hpp>
#include <hyprland/src/desktop/view/Window.hpp>
#include <hyprland/src/desktop/Workspace.hpp>
#include <hyprland/src/desktop/state/FocusState.hpp>
#include <hyprland/src/desktop/state/WindowState.hpp>
#include <hyprland/src/desktop/rule/windowRule/WindowRuleApplicator.hpp>
#include <hyprland/src/output/Monitor.hpp>
#include <hyprland/src/protocols/XDGShell.hpp>
#include <hyprland/src/protocols/core/Compositor.hpp>
#include <hyprland/src/xwayland/XSurface.hpp>
#include <hyprland/src/event/EventBus.hpp>
#include <hyprland/src/managers/eventLoop/EventLoopManager.hpp>
// Os contentores de decorações são privados; só os lemos.
#define private public
#include <hyprland/src/protocols/XDGDecoration.hpp>
#include <hyprland/src/protocols/ServerDecorationKDE.hpp>
#undef private
#include <format>
#include <vector>

static HANDLE                PHANDLE   = nullptr;
static constexpr const char* MINIMIZED = "special:minimized";

struct SWatched {
    PHLWINDOWREF        window;
    CHyprSignalListener listener;
};
static std::vector<SWatched> g_watched;

// ---------------------------------------------------------------- minimizar

static bool isMinimized(PHLWINDOW w) {
    return w->m_workspace && w->m_workspace->m_name == MINIMIZED;
}

static void moveTo(PHLWINDOW w, const std::string& workspace) {
    HyprlandAPI::invokeHyprctlCommand(
        "dispatch", std::format(R"(hl.dsp.window.move({{ workspace = "{}", follow = false, window = "address:0x{:x}" }}))", workspace, rc<uintptr_t>(w.get())));
}

static void onStateChanged(PHLWINDOWREF ref) {
    const auto W = ref.lock();
    if (!W || !W->m_isMapped)
        return;

    bool wants = false;
    if (W->m_xdgSurface && W->m_xdgSurface->m_toplevel)
        wants = W->m_xdgSurface->m_toplevel->m_state.requestsMinimize.value_or(false);
    else if (W->m_xwaylandSurface) {
        wants = W->m_xwaylandSurface->m_state.requestsMinimize.value_or(false);
        // No X11 o pedido não é limpo pelo Hyprland; limpar para não repetir noutras mudanças de estado.
        W->m_xwaylandSurface->m_state.requestsMinimize.reset();
    }

    if (!wants)
        return;

    g_pEventLoopManager->doLater([ref] {
        const auto W = ref.lock();
        if (!W || !W->m_isMapped)
            return;
        if (!isMinimized(W)) {
            moveTo(W, MINIMIZED);
            return;
        }
        // Já está na vista dos minimizados: esconder a vista (como SUPER + H lá dentro).
        const auto MON = W->m_monitor.lock();
        if (MON && MON == Desktop::focusState()->monitor() && MON->m_activeSpecialWorkspace == W->m_workspace)
            HyprlandAPI::invokeHyprctlCommand("dispatch", R"(hl.dsp.workspace.toggle_special("minimized"))");
    });
}

static void onUrgent(PHLWINDOW w) {
    if (!w || !w->m_isMapped || !isMinimized(w))
        return;
    const auto MON = Desktop::focusState()->monitor();
    if (!MON || !MON->m_activeWorkspace)
        return;
    moveTo(w, std::to_string(MON->m_activeWorkspace->m_id));
}

// ---------------------------------------------------------------- barras (csd)

static bool drawsOwnTitlebar(PHLWINDOW w) {
    if (w->m_isX11 || !w->m_xdgSurface || !w->m_xdgSurface->m_toplevel)
        return false; // X11: o hyprbars já decide (m_X11DoesntWantBorders)

    if (PROTO::xdgDecoration) {
        const auto TOPLEVEL = w->m_xdgSurface->m_toplevel.lock();
        for (const auto& [res, deco] : PROTO::xdgDecoration->m_decorations)
            if (deco && CXDGToplevelResource::fromResource(res) == TOPLEVEL)
                return deco->mostRecentlyRequested == ZXDG_TOPLEVEL_DECORATION_V1_MODE_CLIENT_SIDE;
    }

    if (PROTO::serverDecorationKDE) {
        const auto SURF = w->m_xdgSurface->m_surface.lock();
        for (const auto& d : PROTO::serverDecorationKDE->m_decos)
            if (d && SURF && d->m_surf == SURF)
                return d->m_mostRecentlyRequested == ORG_KDE_KWIN_SERVER_DECORATION_MODE_CLIENT;
    }

    return true; // sem protocolo de decoração: a app desenha a sua (GTK4/libadwaita, Firefox...)
}

static void refreshCsdTag(PHLWINDOW w) {
    if (!w || !w->m_isMapped || !w->m_ruleApplicator)
        return;
    if (w->m_ruleApplicator->m_tagKeeper.applyTag(drawsOwnTitlebar(w) ? "+csd" : "-csd")) {
        w->m_ruleApplicator->propertiesChanged(Desktop::Rule::RULE_PROP_TAG);
        w->updateDecorationValues();
    }
}

// ---------------------------------------------------------------- registo

static void watch(PHLWINDOW w) {
    refreshCsdTag(w);
    // Algumas apps só definem o modo de decoração depois do primeiro frame.
    g_pEventLoopManager->doLater([ref = PHLWINDOWREF{w}] { refreshCsdTag(ref.lock()); });

    std::erase_if(g_watched, [](const auto& e) { return e.window.expired(); });
    if (std::ranges::any_of(g_watched, [&](const auto& e) { return e.window.lock() == w; }))
        return;

    PHLWINDOWREF        ref = w;
    CHyprSignalListener l;
    if (w->m_xdgSurface && w->m_xdgSurface->m_toplevel)
        l = w->m_xdgSurface->m_toplevel->m_events.stateChanged.listen([ref] { onStateChanged(ref); });
    else if (w->m_xwaylandSurface)
        l = w->m_xwaylandSurface->m_events.stateChanged.listen([ref] { onStateChanged(ref); });
    else
        return;

    g_watched.push_back({ref, l});
}

APICALL EXPORT std::string PLUGIN_API_VERSION() {
    return HYPRLAND_API_VERSION;
}

APICALL EXPORT PLUGIN_DESCRIPTION_INFO PLUGIN_INIT(HANDLE handle) {
    PHANDLE = handle;

    if (std::string{__hyprland_api_get_hash()} != std::string{__hyprland_api_get_client_hash()}) {
        HyprlandAPI::addNotification(PHANDLE, "[hypr-desktop] versão do Hyprland diferente da compilada; correr hypr-plugins-build",
                                     CHyprColor{1.0, 0.2, 0.2, 1.0}, 8000);
        throw std::runtime_error("[hypr-desktop] version mismatch");
    }

    static auto P1 = Event::bus()->m_events.window.open.listen([](PHLWINDOW w) { watch(w); });
    static auto P2 = Event::bus()->m_events.window.urgent.listen([](PHLWINDOW w) { onUrgent(w); });

    for (const auto& w : Desktop::windowState()->windows())
        if (w->m_isMapped)
            watch(w);

    return {"hypr-desktop", "Minimizar pelo botão das apps e tag csd para o hyprbars", "pmglo", "1.1"};
}

APICALL EXPORT void PLUGIN_EXIT() {
    g_watched.clear();
}
