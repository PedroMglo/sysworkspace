import QtQuick
import Quickshell
import Quickshell.Io
import qs.Common
import qs.Services
import qs.Widgets
import qs.Modules.Plugins

// Gravação de ecrã (~/.local/bin/screenrec). Barra: ponto vermelho e tempo, só enquanto
// grava; clicar para. Centro de Controlo: o mosaico grava o ecrã focado ou para; a seta
// escolhe ecrã/área, som e abre a última gravação. O estado validado vem sempre de
// `screenrec status --json`; o state.json só serve para saber quando reler.
PluginComponent {
    id: root

    readonly property string cmd: Quickshell.env("HOME") + "/.local/bin/screenrec"
    readonly property string estadoFicheiro: (Quickshell.env("XDG_RUNTIME_DIR") || "/run/user/1000") + "/screenrec/state.json"
    property var estado: ({ "gravando": false })
    property bool pronto: false
    property bool reler: false
    property bool som: false
    property var codec: null
    property real agora: Date.now() / 1000

    readonly property bool gravando: !!estado.gravando
    readonly property var ultima: estado.ultima || null
    readonly property int decorrido: gravando && estado.inicio ? Math.max(0, Math.floor(agora - estado.inicio)) : 0

    function dur(s) {
        const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), ss = s % 60;
        const p = n => (n < 10 ? "0" : "") + n;
        return h ? h + ":" + p(m) + ":" + p(ss) : m + ":" + p(ss);
    }

    function nome(path) {
        return (path || "").split("/").pop();
    }

    function atualizar() {
        if (ler.running)
            reler = true;
        else
            ler.running = true;
    }

    // O slurp e a própria gravação não devem apanhar o painel aberto.
    function gravar(ecra) {
        PopoutService.closeControlCenter();
        arrancar.args = [root.cmd, "start"].concat(ecra ? ["--ecra"] : []).concat(root.som ? ["--som"] : []);
        arrancar.restart();
    }

    function correr(args) {
        Quickshell.execDetached([root.cmd].concat(args));
    }

    onGravandoChanged: setVisibilityOverride(gravando)
    Component.onCompleted: setVisibilityOverride(gravando)

    pillClickAction: () => root.correr(["stop"])
    pillRightClickAction: () => root.correr(["abrir", "--pasta"])

    ccWidgetIcon: gravando ? "stop_circle" : "screen_record"
    ccWidgetPrimaryText: "Gravação"
    ccWidgetSecondaryText: gravando ? "A gravar · " + dur(decorrido) : (estado.a_parar ? "A guardar…" : "Ecrã focado")
    ccWidgetIsActive: gravando
    ccDetailHeight: 380

    onCcWidgetToggled: gravando ? correr(["stop"]) : gravar(true)
    onCcWidgetExpanded: {
        atualizar();
        if (!codec)
            lerCodec.running = true;
    }

    Timer {
        id: arrancar
        property var args: []
        interval: 350
        onTriggered: Quickshell.execDetached(args)
    }

    Timer {
        interval: 1000
        repeat: true
        running: root.gravando
        triggeredOnStart: true
        property int n: 0
        onTriggered: {
            root.agora = Date.now() / 1000;
            // Rede de segurança se a unidade morrer sem ExecStopPost.
            if (++n % 15 === 0)
                root.atualizar();
        }
    }

    Process {
        id: ler
        command: [root.cmd, "status", "--json"]
        running: true
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    root.estado = JSON.parse(text);
                    root.pronto = true;
                } catch (e) {}
            }
        }
        onExited: {
            if (root.reler) {
                root.reler = false;
                running = true;
            }
        }
    }

    Process {
        id: lerCodec
        command: [root.cmd, "codec"]
        stdout: StdioCollector {
            onStreamFinished: {
                const linha = text.split("\n")[0] || "";
                const i = linha.indexOf(" — ");
                root.codec = i > 0 ? linha.slice(i + 3) : linha;
            }
        }
    }

    // Só depois do primeiro status: é ele que cria o ficheiro.
    FileView {
        path: root.pronto ? root.estadoFicheiro : ""
        watchChanges: true
        printErrors: false
        onFileChanged: root.atualizar()
    }

    horizontalBarPill: Component {
        Row {
            spacing: Theme.spacingXS

            Rectangle {
                anchors.verticalCenter: parent.verticalCenter
                width: Math.round(root.iconSize * 0.55)
                height: width
                radius: width / 2
                color: Theme.error

                SequentialAnimation on opacity {
                    running: root.gravando
                    loops: Animation.Infinite
                    NumberAnimation { to: 0.35; duration: 900; easing.type: Easing.InOutQuad }
                    NumberAnimation { to: 1; duration: 900; easing.type: Easing.InOutQuad }
                }
            }

            StyledText {
                anchors.verticalCenter: parent.verticalCenter
                text: root.dur(root.decorrido)
                font.pixelSize: Theme.barTextSize(root.barThickness, root.barConfig?.fontScale, root.barConfig?.maximizeWidgetText)
                font.features: { "tnum": 1 }
                color: Theme.widgetTextColor
            }
        }
    }

    verticalBarPill: Component {
        Column {
            spacing: 2

            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                width: Math.round(root.iconSize * 0.55)
                height: width
                radius: width / 2
                color: Theme.error
            }

            StyledText {
                anchors.horizontalCenter: parent.horizontalCenter
                text: Math.floor(root.decorrido / 60) + "m"
                font.pixelSize: Theme.barTextSize(root.barThickness, root.barConfig?.fontScale, root.barConfig?.maximizeWidgetText) * 0.85
                color: Theme.widgetTextColor
            }
        }
    }

    ccDetailContent: Component {
        Rectangle {
            radius: Theme.cornerRadius
            color: Theme.surfaceContainerHigh

            Column {
                id: col
                anchors.fill: parent
                anchors.margins: Theme.spacingM
                spacing: Theme.spacingS

                StyledText {
                    text: root.gravando ? "A gravar · " + root.dur(root.decorrido) : "Gravação de ecrã"
                    font.pixelSize: Theme.fontSizeLarge
                    font.weight: Font.Medium
                    color: root.gravando ? Theme.error : Theme.surfaceText
                }

                StyledText {
                    width: col.width
                    visible: root.gravando
                    text: (root.estado.alvo || "") + (root.estado.som ? " · com som" : "") + "\n" + root.nome(root.estado.ficheiro)
                    wrapMode: Text.WordWrap
                    font.pixelSize: Theme.fontSizeSmall
                    color: Theme.surfaceVariantText
                }

                DankButton {
                    visible: root.gravando
                    width: col.width
                    text: "Parar e guardar"
                    iconName: "stop_circle"
                    onClicked: root.correr(["stop"])
                }

                Row {
                    visible: !root.gravando
                    width: col.width
                    spacing: Theme.spacingS

                    DankButton {
                        width: (col.width - Theme.spacingS) / 2
                        text: "Ecrã"
                        iconName: "desktop_windows"
                        onClicked: root.gravar(true)
                    }

                    DankButton {
                        width: (col.width - Theme.spacingS) / 2
                        text: "Área ou ecrã…"
                        iconName: "crop_free"
                        onClicked: root.gravar(false)
                    }
                }

                DankToggle {
                    visible: !root.gravando
                    width: col.width
                    text: "Som do sistema"
                    description: "Grava o que está a tocar (não o microfone)"
                    checked: root.som
                    onToggled: value => root.som = value
                }

                StyledText {
                    width: col.width
                    visible: !root.gravando
                    text: "Super+Shift+R: escolher área ou clicar num ecrã · Esc cancela"
                    wrapMode: Text.WordWrap
                    font.pixelSize: Theme.fontSizeSmall
                    color: Theme.surfaceVariantText
                }

                Rectangle {
                    width: col.width
                    height: 1
                    color: Theme.outlineVariant
                }

                StyledText {
                    width: col.width
                    text: root.ultima ? "Última: " + root.nome(root.ultima.ficheiro) + " · " + root.dur(Math.round(root.ultima.fim - root.ultima.inicio)) + " · " + (root.ultima.bytes / 1e6).toFixed(1) + " MB" : "Ainda não há gravações."
                    elide: Text.ElideMiddle
                    font.pixelSize: Theme.fontSizeSmall
                    color: Theme.surfaceText
                }

                Row {
                    width: col.width
                    spacing: Theme.spacingS

                    DankButton {
                        width: (col.width - Theme.spacingS) / 2
                        enabled: !!root.ultima
                        opacity: enabled ? 1 : 0.5
                        text: "Abrir"
                        iconName: "play_circle"
                        onClicked: {
                            PopoutService.closeControlCenter();
                            root.correr(["abrir"]);
                        }
                    }

                    DankButton {
                        width: (col.width - Theme.spacingS) / 2
                        text: "Pasta"
                        iconName: "folder_open"
                        onClicked: {
                            PopoutService.closeControlCenter();
                            root.correr(["abrir", "--pasta"]);
                        }
                    }
                }

                StyledText {
                    width: col.width
                    visible: !!root.codec
                    text: "Codificador: " + (root.codec || "")
                    wrapMode: Text.WordWrap
                    font.pixelSize: Theme.fontSizeSmall
                    color: Theme.surfaceVariantText
                }
            }
        }
    }
}
