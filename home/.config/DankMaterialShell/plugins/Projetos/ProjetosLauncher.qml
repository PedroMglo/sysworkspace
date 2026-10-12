import QtQuick
import Quickshell
import Quickshell.Io
import qs.Services

// Lançador de projetos: lê "projeto lista --json" e executa "projeto <ação>".
// Sem texto: um item por projeto (abrir editor + sessão). Com texto: também as
// sessões, editores, docs, serviços, estado/logs e ações que contenham todas as palavras.
Item {
    id: root

    property var pluginService: null
    property string trigger: "pj"
    signal itemsChanged

    readonly property string pluginId: "projetos"
    readonly property var categoria: ["Projetos"]
    property var dados: null
    property double lidoEm: 0

    Component.onCompleted: {
        if (pluginService)
            trigger = pluginService.loadPluginData(pluginId, "trigger", "pj");
        reler();
    }

    function reler() {
        if (!lista.running)
            lista.running = true;
    }

    Process {
        id: lista
        command: ["projeto", "lista", "--json"]
        stdout: StdioCollector {
            onStreamFinished: {
                let d;
                try {
                    d = JSON.parse(text);
                } catch (e) {
                    d = {
                        "erro": "O comando \"projeto\" não respondeu (está em ~/.local/bin?)",
                        "projetos": []
                    };
                }
                const mudou = JSON.stringify(d) !== JSON.stringify(root.dados);
                root.dados = d;
                root.lidoEm = Date.now();
                if (mudou && root.pluginService)
                    root.pluginService.requestLauncherUpdate(root.pluginId);
            }
        }
    }

    function agoHa(ts) {
        const d = Date.now() / 1000 - ts;
        if (d < 60)
            return "agora";
        if (d < 3600)
            return "há " + Math.floor(d / 60) + " min";
        if (d < 86400)
            return "há " + Math.floor(d / 3600) + " h";
        return "há " + Math.floor(d / 86400) + " d";
    }

    function resumoProjeto(p) {
        const partes = [];
        if (p.descricao)
            partes.push(p.descricao);
        partes.push(p.dir.replace(/^\/home\/[^/]+/, "~") + (p.existe ? "" : " (não existe)"));
        if (p.sessao)
            partes.push("sessão aberta");
        if (p.unidades.length) {
            const ativas = p.unidades.filter(u => u.ativo === "active").length;
            partes.push(ativas + "/" + p.unidades.length + " unidades ativas");
        }
        const falhas = p.acoes.filter(a => a.ultima && a.ultima.rc !== 0).map(a => a.nome);
        if (falhas.length)
            partes.push("✗ " + falhas.join(", "));
        return partes.join(" · ");
    }

    function item(nome, icone, comentario, acao, extra) {
        return {
            "name": nome,
            "icon": "material:" + icone,
            "comment": comentario,
            "action": JSON.stringify(acao),
            "keywords": extra || [],
            "categories": root.categoria
        };
    }

    function itensDe(p) {
        const n = p.nome;
        const out = [];
        out.push(item(n + " › Sessão WezTerm", p.sessao ? "select_window" : "terminal",
                      (p.sessao ? "Focar a janela aberta" : "Nova janela") + " · workspace WezTerm \"" + n + "\" (não é um workspace do Hyprland)",
                      ["terminal", n]));
        if (p.editor)
            out.push(item(n + " › Editor", "code", p.editor + " " + p.dir.replace(/^\/home\/[^/]+/, "~"), ["editor", n]));
        for (const a of p.alvos) {
            const url = a.alvo.indexOf("://") > 0;
            out.push(item(n + " › " + a.rotulo, url ? "public" : "description", url ? "Abrir no browser" : a.alvo.replace(/^\/home\/[^/]+/, "~"), ["docs", n, a.rotulo]));
        }
        const est = p.unidades.map(u => (u.ativo === "active" ? "● " : "○ ") + u.nome + (u.escopo === "sistema" ? " (sistema)" : "")).join("  ");
        out.push(item(n + " › Estado" + (p.unidades.length ? " e logs" : ""), "monitor_heart", est || "git, sessão e últimas ações", ["estado", n, "--janela"]));
        for (const a of p.acoes) {
            const u = a.ultima;
            const res = u ? ((u.rc === 0 ? "✓ " : "✗ " + u.rc + " ") + agoHa(u.fim)) : "nunca correu";
            out.push(item(n + " › " + a.nome, a.terminal ? "terminal" : "play_arrow", res + " · " + a.cmd, ["acao", n, a.nome], ["ação", "acao"]));
        }
        return out;
    }

    function getItems(query) {
        if (Date.now() - lidoEm > 3000)
            reler();
        if (!dados)
            return [item("A carregar projetos…", "hourglass_empty", "", ["nada"])];
        const config = dados.config || "~/.config/projetos.toml";
        const editar = item("Editar " + config.replace(/^\/home\/[^/]+/, "~"), "edit_note", "Projetos, docs, unidades e ações (projeto verificar valida)", ["config"]);
        if (dados.erro) {
            const falta = dados.erro.indexOf("não existe") >= 0;
            return [falta ? item("Criar a lista de projetos", "add", "projeto init: copia o exemplo e junta as pastas de ~/_projects", ["init"])
                          : item("Erro na lista de projetos", "error", dados.erro, ["config"]), editar];
        }
        const palavras = (query || "").toLowerCase().split(/\s+/).filter(w => w.length);
        let itens = [];
        for (const p of dados.projetos) {
            itens.push(item(p.nome, p.sessao ? "folder_special" : "folder_open", resumoProjeto(p), ["abrir", p.nome]));
            if (palavras.length)
                itens = itens.concat(itensDe(p));
        }
        itens.push(editar);
        if (palavras.length)
            itens = itens.filter(i => {
                const texto = (i.name + " " + i.comment + " " + i.keywords.join(" ")).toLowerCase();
                return palavras.every(w => texto.indexOf(w) >= 0);
            });
        // Ordem própria (projeto antes dos seus itens); o scorer do DMS só conhece uma palavra.
        for (let i = 0; i < itens.length; i++)
            itens[i]._preScored = 1000 - i;
        return itens;
    }

    function executeItem(it) {
        if (!it || !it.action)
            return;
        const acao = JSON.parse(it.action);
        if (acao[0] === "nada")
            return;
        if (acao[0] === "config" || acao[0] === "init") {
            const cmd = acao[0] === "init" ? "projeto init >/dev/null; " : "";
            Quickshell.execDetached(["sh", "-c", cmd + "exec uwsm app -- xdg-open \"${XDG_CONFIG_HOME:-$HOME/.config}/projetos.toml\""]);
        } else {
            Quickshell.execDetached(["projeto"].concat(acao));
        }
        lidoEm = 0;
    }
}
