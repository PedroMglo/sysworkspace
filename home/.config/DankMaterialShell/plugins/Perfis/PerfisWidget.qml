import QtQuick
import Quickshell
import Quickshell.Io
import qs.Common
import qs.Widgets
import qs.Modules.Plugins

// Centro de Controlo → Perfis. O estado vem dos comandos perfil e ecras (~/.local/bin);
// clicar no mosaico alterna Equilibrado ↔ Autonomia, a seta abre os perfis e os ecrãs.
PluginComponent {
    id: root

    readonly property string bin: Quickshell.env("HOME") + "/.local/bin/"
    property var estado: ({})
    property var ecras: ({})

    readonly property var perfis: estado.perfis || []
    readonly property string atual: estado.perfil || "equilibrado"
    readonly property var info: perfis.find(p => p.id === atual) || ({ "nome": "Equilibrado", "icone": "balance" })
    readonly property var energias: ({ "balanced": "Equilibrada", "power-saver": "Poupança", "performance": "Desempenho" })
    readonly property var modos: [
        { "id": "auto", "nome": "Automático" },
        { "id": "externo", "nome": "Só externo" },
        { "id": "interno", "nome": "Só portátil" },
        { "id": "espelho", "nome": "Espelho" }
    ]
    readonly property var externo: (ecras.monitores || []).find(m => m.papel === "externo") || null

    ccWidgetIcon: info.icone || "balance"
    ccWidgetPrimaryText: "Perfil"
    ccWidgetSecondaryText: info.nome || ""
    ccWidgetIsActive: atual !== "equilibrado"
    ccDetailHeight: 440

    onCcWidgetToggled: correr(["perfil", "alternar"])
    onCcWidgetExpanded: lerEcras.running = true

    function correr(args) {
        Quickshell.execDetached([bin + args[0]].concat(args.slice(1)));
        depois.restart();
    }

    Timer {
        id: depois
        interval: 1500
        onTriggered: {
            lerPerfil.running = true;
            lerEcras.running = true;
        }
    }

    Process {
        id: lerPerfil
        command: [root.bin + "perfil", "--json"]
        running: true
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    root.estado = JSON.parse(text);
                } catch (e) {}
            }
        }
    }

    Process {
        id: lerEcras
        command: [root.bin + "ecras", "--json"]
        running: true
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    root.ecras = JSON.parse(text);
                } catch (e) {}
            }
        }
    }

    FileView {
        path: (Quickshell.env("XDG_STATE_HOME") || Quickshell.env("HOME") + "/.local/state") + "/hypr/perfil"
        watchChanges: true
        printErrors: false
        onFileChanged: lerPerfil.running = true
    }

    ccDetailContent: Component {
        Rectangle {
            radius: Theme.cornerRadius
            color: Theme.surfaceContainerHigh

            Component.onCompleted: lerEcras.running = true

            DankFlickable {
                anchors.fill: parent
                anchors.margins: Theme.spacingM
                contentHeight: col.implicitHeight
                clip: true

                Column {
                    id: col
                    width: parent.width
                    spacing: Theme.spacingS

                    StyledText {
                        text: "Perfil"
                        font.pixelSize: Theme.fontSizeLarge
                        font.weight: Font.Medium
                        color: Theme.surfaceText
                    }

                    Repeater {
                        model: root.perfis

                        Rectangle {
                            readonly property bool sel: modelData.id === root.atual
                            width: col.width
                            height: 48
                            radius: Theme.cornerRadius
                            color: area.containsMouse ? Theme.surfaceContainerHighest : Theme.withAlpha(Theme.surfaceContainerHighest, 0)
                            border.color: sel ? Theme.primary : Theme.withAlpha(Theme.primary, 0)
                            border.width: sel ? 2 : 0

                            Row {
                                anchors.fill: parent
                                anchors.leftMargin: Theme.spacingM
                                anchors.rightMargin: Theme.spacingM
                                spacing: Theme.spacingM

                                DankIcon {
                                    name: modelData.icone
                                    size: Theme.iconSize
                                    color: sel ? Theme.primary : Theme.surfaceText
                                    anchors.verticalCenter: parent.verticalCenter
                                }

                                Column {
                                    anchors.verticalCenter: parent.verticalCenter
                                    width: parent.width - Theme.iconSize - Theme.spacingM

                                    StyledText {
                                        text: modelData.nome
                                        color: sel ? Theme.primary : Theme.surfaceText
                                        font.pixelSize: Theme.fontSizeMedium
                                    }
                                    StyledText {
                                        width: parent.width
                                        text: modelData.descricao
                                        color: Theme.surfaceVariantText
                                        font.pixelSize: Theme.fontSizeSmall
                                        elide: Text.ElideRight
                                    }
                                }
                            }

                            MouseArea {
                                id: area
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: root.correr(["perfil", modelData.id])
                            }
                        }
                    }

                    StyledText {
                        width: col.width
                        visible: !!root.estado.energia
                        wrapMode: Text.WordWrap
                        font.pixelSize: Theme.fontSizeSmall
                        color: root.estado.energia === root.estado.energia_esperada ? Theme.surfaceVariantText : Theme.warning
                        text: {
                            const e = root.energias[root.estado.energia] || root.estado.energia;
                            if (root.estado.energia === root.estado.energia_esperada)
                                return "Energia: " + e;
                            return "Energia: " + e + " (alterada fora do perfil; o perfil pede " + (root.energias[root.estado.energia_esperada] || root.estado.energia_esperada) + ")";
                        }
                    }

                    StyledText {
                        visible: !!root.ecras.interno
                        topPadding: Theme.spacingS
                        text: "Ecrãs"
                        font.pixelSize: Theme.fontSizeLarge
                        font.weight: Font.Medium
                        color: Theme.surfaceText
                    }

                    DankButtonGroup {
                        visible: !!root.ecras.interno
                        anchors.horizontalCenter: parent.horizontalCenter
                        size: "small"
                        selectionMode: "single"
                        model: root.modos.map(m => m.nome)
                        currentIndex: root.modos.findIndex(m => m.id === root.ecras.modo)
                        onSelectionChanged: (index, selected) => {
                            if (selected && root.modos[index].id !== root.ecras.modo)
                                root.correr(["ecras", root.modos[index].id]);
                        }
                    }

                    StyledText {
                        width: col.width
                        visible: !!root.ecras.modo && root.ecras.efetivo !== root.ecras.modo
                        wrapMode: Text.WordWrap
                        font.pixelSize: Theme.fontSizeSmall
                        color: Theme.surfaceVariantText
                        text: "A usar Automático (sem ecrã externo ou com a tampa fechada)."
                    }

                    StyledText {
                        visible: !!root.externo && root.externo.refresh_disponiveis.length > 1
                        text: "Taxa de atualização — " + (root.externo ? root.externo.rotulo : "")
                        font.pixelSize: Theme.fontSizeSmall
                        color: Theme.surfaceVariantText
                    }

                    DankButtonGroup {
                        readonly property var taxas: root.externo ? root.externo.refresh_disponiveis.filter(r => r >= 60) : []
                        visible: taxas.length > 1
                        anchors.horizontalCenter: parent.horizontalCenter
                        size: "small"
                        selectionMode: "single"
                        model: taxas.map(r => r + " Hz")
                        currentIndex: root.externo ? taxas.indexOf(root.externo.refresh) : -1
                        onSelectionChanged: (index, selected) => {
                            if (selected && root.externo && taxas[index] !== root.externo.refresh)
                                root.correr(["ecras", "refresh", String(taxas[index]), root.externo.nome]);
                        }
                    }

                    Rectangle {
                        width: col.width
                        visible: (root.ecras.indisponiveis || []).length > 0
                        height: aviso.implicitHeight + Theme.spacingM * 2
                        radius: Theme.cornerRadius
                        color: Theme.withAlpha(Theme.warning, 0.12)

                        StyledText {
                            id: aviso
                            anchors.fill: parent
                            anchors.margins: Theme.spacingM
                            wrapMode: Text.WordWrap
                            font.pixelSize: Theme.fontSizeSmall
                            color: Theme.surfaceText
                            text: "Ecrã ligado em " + (root.ecras.indisponiveis || []).join(", ") + ", que pertence à placa NVIDIA (não usada pelo Hyprland). Liga-o por USB-C/DisplayPort."
                        }
                    }
                }
            }
        }
    }
}
