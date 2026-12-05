// hypr-desktop: comportamento de "desktop" que falta ao Hyprland (API 0.57).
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
#include <hyprland/src/desktop/view/window/Window.hpp>
#include <hyprland/src/desktop/view/window/WindowBackend.hpp>
#include <hyprland/src/desktop/view/window/WindowPresentation.hpp>
#include <hyprland/src/workspace/HLWorkspace.hpp>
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
#include <linux/input-event-codes.h>

static HANDLE                PHANDLE   = nullptr;
static constexpr const char* MINIMIZED = "special:minimized";

struct SWatched {
    PHLWINDOWREF        window;
    CHyprSignalListener listener;
};
static std::vector<SWatched> g_watched;
static bool g_outsideClick = false;

// ---------------------------------------------------------------- minimizar

static bool isMinimizedWorkspace(const PHLWORKSPACE& ws) {
    if (!ws || ws->type() != Workspace::eWorkspaceType::SPECIAL)
        return false;
    const auto& name = ws->addressableName();
    return name == MINIMIZED || name == MINIMIZED + 8;
}

static bool isMinimized(PHLWINDOW w) {
    return isMinimizedWorkspace(w->m_workspace);
}

static void minimizedAction(PHLWINDOW w, const char* action) {
    HyprlandAPI::invokeHyprctlCommand("eval", std::format(R"(minimized.{}("0x{:x}"))", action, rc<uintptr_t>(w.get())));
}

// A API 0.57 entrega os pedidos Wayland e X11 pelo mesmo sinal do backend.
static void onStateRequest(PHLWINDOWREF ref, const Desktop::View::SBackendStateRequest& request) {
    if (!request.minimized.value_or(false))
        return;

    g_pEventLoopManager->doLater([ref] {
        const auto W = ref.lock();
        if (!W || !W->mapped())
            return;
        minimizedAction(W, "send");
    });
}

static void onUrgent(PHLWINDOW w) {
    if (!w || !w->mapped() || !isMinimized(w))
        return;
    const auto MON = Desktop::focusState()->monitor();
    if (!MON || !MON->m_activeWorkspace)
        return;
    minimizedAction(w, "restore");
}

// ---------------------------------------------------------------- barras (csd)

static bool drawsOwnTitlebar(PHLWINDOW w) {
    if (w->backend().isX11())
        return false; // X11: o hyprbars já decide pelos traits do backend

    const auto SURF = w->backend().surface();
    if (!SURF)
        return false;

    if (PROTO::xdgDecoration) {
        for (const auto& [res, deco] : PROTO::xdgDecoration->m_decorations) {
            const auto TOPLEVEL = deco ? CXDGToplevelResource::fromResource(res) : nullptr;
            const auto OWNER    = TOPLEVEL ? TOPLEVEL->m_owner.lock() : nullptr;
            if (OWNER && OWNER->m_surface.lock() == SURF)
                return deco->mostRecentlyRequested == ZXDG_TOPLEVEL_DECORATION_V1_MODE_CLIENT_SIDE;
        }
    }

    if (PROTO::serverDecorationKDE) {
        for (const auto& d : PROTO::serverDecorationKDE->m_decos)
            if (d && SURF && d->m_surf == SURF)
                return d->m_mostRecentlyRequested == ORG_KDE_KWIN_SERVER_DECORATION_MODE_CLIENT;
    }

    return true; // sem protocolo de decoração: a app desenha a sua (GTK4/libadwaita, Firefox...)
}

static void refreshCsdTag(PHLWINDOW w) {
    if (!w || !w->mapped() || !w->m_ruleApplicator)
        return;
    // Tag dinâmica: na 0.57 a reavaliação das regras no map limpa as tags estáticas.
    if (w->m_ruleApplicator->m_tagKeeper.applyTag(drawsOwnTitlebar(w) ? "+csd" : "-csd", true)) {
        w->m_ruleApplicator->propertiesChanged(Desktop::Rule::RULE_PROP_TAG);
        w->presentation().updateDecorations();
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

    PHLWINDOWREF ref = w;
    auto         l   = w->backend().m_events.stateRequest.listen([ref](const Desktop::View::SBackendStateRequest& r) { onStateRequest(ref, r); });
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
    static auto P5 = Event::bus()->m_events.window.openLate.listen([](PHLWINDOW w) { refreshCsdTag(w); });
    static auto P2 = Event::bus()->m_events.window.urgent.listen([](PHLWINDOW w) { onUrgent(w); });
    // Consumir o clique de saída: não o reenviar à janela que estava por baixo,
    // pois a ativação dessa janela pode recuperá-la imediatamente da área.
    static auto P3 = Event::bus()->m_events.input.mouse.button.listen([](const IPointer::SButtonEvent& e, Event::SCallbackInfo& info) {
        if (e.button != BTN_LEFT)
            return;
        if (e.state == WL_POINTER_BUTTON_STATE_RELEASED) {
            if (g_outsideClick) info.cancelled = true;
            g_outsideClick = false;
            return;
        }
        const auto MON = Desktop::focusState()->monitor();
        if (!MON || !isMinimizedWorkspace(MON->m_activeSpecialWorkspace))
            return;
        const auto result = HyprlandAPI::invokeHyprctlCommand("repl", "return minimized.hide_outside()");
        if (result.starts_with("true")) {
            g_outsideClick = true;
            info.cancelled = true;
        }
    });
    // Num workspace vazio, sair da área podia deixar a janela escondida com
    // foco. O pedido de ativação do dock era então descartado como redundante.
    static auto P4 = Event::bus()->m_events.workspace.specialActive.listen([](PHLWORKSPACE, PHLMONITOR) {
        g_pEventLoopManager->doLater([] {
            const auto W = Desktop::focusState()->window();
            const auto MON = Desktop::focusState()->monitor();
            if (W && isMinimized(W) && MON && MON->m_activeSpecialWorkspace != W->m_workspace)
                Desktop::focusState()->resetWindowFocus();
        });
    });

    for (const auto& w : Desktop::windowState()->windows())
        if (w->mapped())
            watch(w);

    return {"hypr-desktop", "Minimizar pelo botão das apps e tag csd para o hyprbars", "pmglo", "1.3"};
}

APICALL EXPORT void PLUGIN_EXIT() {
    g_watched.clear();
}
