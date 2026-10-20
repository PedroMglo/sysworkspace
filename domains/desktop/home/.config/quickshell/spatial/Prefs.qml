import QtQuick
import QtQuick.Effects

// Preferências da vista (botão ⚙). Grava em ~/.config/quickshell/spatial.json; as outras
// vistas e o canto ativo seguem logo a alteração.
Item {
    id: prefs
    required property var view
    readonly property var theme: view.theme
    readonly property var controller: view.controller
    readonly property bool shown: view.prefsOpen

    anchors.fill: parent
    visible: panel.opacity > 0
    onShownChanged: {
        if (shown) Qt.callLater(() => hotCornerToggle.forceActiveFocus());
        else view.focusOverview();
    }
    Keys.onEscapePressed: event => { view.prefsOpen = false; event.accepted = true; }

    // Clique fora fecha.
    MouseArea {
        anchors.fill: parent
        enabled: prefs.shown
        acceptedButtons: Qt.AllButtons
        onClicked: prefs.view.prefsOpen = false
        onWheel: e => e.accepted = true
    }

    component Label: Text {
        color: prefs.theme.fg
        font.family: prefs.theme.font
        font.pixelSize: 13
    }
    component Hint: Text {
        color: prefs.theme.fgDim
        font.family: prefs.theme.font
        font.pixelSize: 11
        wrapMode: Text.WordWrap
    }
    component Toggle: Rectangle {
        id: tg
        property bool on: false
        property string label: ""
        signal toggled()
        width: 40; height: 22; radius: 11
        color: on ? prefs.theme.primary : Qt.alpha(prefs.theme.outline, 0.35)
        activeFocusOnTab: prefs.shown
        border.width: activeFocus ? 2 : 0
        border.color: prefs.theme.fg
        Accessible.role: Accessible.CheckBox
        Accessible.name: label
        Accessible.checkable: true
        Accessible.checked: on
        Accessible.onToggleAction: toggled()
        Keys.onSpacePressed: toggled()
        Keys.onReturnPressed: toggled()
        Keys.onEnterPressed: toggled()
        Behavior on color { ColorAnimation { duration: 120 } }
        Rectangle {
            width: 16; height: 16; radius: 8
            y: 3
            x: tg.on ? tg.width - width - 3 : 3
            color: tg.on ? prefs.theme.fgOnPrimary : prefs.theme.fg
            Behavior on x { enabled: !prefs.controller.reducedMotion; NumberAnimation { duration: 120 } }
        }
        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: { tg.forceActiveFocus(); tg.toggled(); } }
    }
    // options: [{ label, value }]; value comparado com ===.
    component Segmented: Row {
        id: seg
        property var options: []
        property var current
        property bool active: true
        signal picked(var value)
        spacing: 4
        opacity: active ? 1 : 0.45
        Repeater {
            model: seg.options
            delegate: Rectangle {
                id: option
                required property var modelData
                readonly property bool sel: seg.current === modelData.value
                enabled: seg.active
                activeFocusOnTab: prefs.shown && seg.active
                Accessible.role: Accessible.RadioButton
                Accessible.name: modelData.label
                Accessible.checkable: true
                Accessible.checked: sel
                Accessible.onPressAction: seg.picked(modelData.value)
                Keys.onSpacePressed: seg.picked(modelData.value)
                Keys.onReturnPressed: seg.picked(modelData.value)
                Keys.onEnterPressed: seg.picked(modelData.value)
                width: txt.implicitWidth + 22; height: 28; radius: 14
                color: sel ? Qt.alpha(prefs.theme.primary, 0.22)
                     : segArea.containsMouse ? Qt.alpha(prefs.theme.fg, 0.08) : "transparent"
                border.width: activeFocus ? 2 : 1
                border.color: activeFocus ? prefs.theme.fg : sel ? Qt.alpha(prefs.theme.primary, 0.6) : Qt.alpha(prefs.theme.outline, 0.35)
                Text {
                    id: txt
                    anchors.centerIn: parent
                    text: modelData.label
                    color: parent.sel ? prefs.theme.primary : prefs.theme.fg
                    font.family: prefs.theme.font
                    font.pixelSize: 12
                }
                MouseArea {
                    id: segArea
                    anchors.fill: parent
                    enabled: seg.active
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: { option.forceActiveFocus(); seg.picked(modelData.value); }
                }
            }
        }
    }

    RectangularShadow {
        anchors.fill: panel
        radius: panel.radius
        blur: 30; offset.y: 8
        color: Qt.rgba(0, 0, 0, 0.45)
        opacity: panel.opacity
    }
    Rectangle {
        id: panel
        anchors.right: parent.right
        anchors.rightMargin: 22
        y: 74
        width: 360
        height: col.implicitHeight + 32
        radius: 16
        color: Qt.alpha(prefs.theme.surfaceHigh, 0.97)
        border.width: 1
        border.color: Qt.alpha(prefs.theme.outline, 0.3)
        opacity: prefs.shown ? 1 : 0
        scale: prefs.shown || prefs.controller.reducedMotion ? 1 : 0.96
        transformOrigin: Item.TopRight
        Behavior on opacity { NumberAnimation { duration: 120 } }
        Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }

        // Não deixa o clique passar para o fundo (que fecharia o painel).
        MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; onWheel: e => e.accepted = true }

        Column {
            id: col
            x: 18; y: 16
            width: parent.width - 36
            spacing: 14

            Row {
                spacing: 10
                Icon { theme: prefs.theme; name: "tune"; size: 20; color: prefs.theme.primary; anchors.verticalCenter: parent.verticalCenter }
                Label { text: "Overview preferences"; font.pixelSize: 15; font.weight: Font.DemiBold }
            }

            Item {
                width: col.width; height: Math.max(cornerText.implicitHeight, 22)
                Column {
                    id: cornerText
                    width: parent.width - 52
                    spacing: 2
                    Label { text: "Hot corner" }
                    Hint { width: parent.width; text: "Move the pointer to the top left corner to open the overview." }
                }
                Toggle {
                    id: hotCornerToggle
                    label: "Hot corner"
                    anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                    on: prefs.controller.hotCorner
                    onToggled: prefs.controller.setPref("cantoAtivo", !on)
                }
            }
            Segmented {
                active: prefs.controller.hotCorner
                options: [{ label: "Instant", value: 0 }, { label: "0.2 s", value: 200 }, { label: "0.5 s", value: 500 }]
                current: prefs.controller.hotCornerDelay
                onPicked: v => prefs.controller.setPref("cantoAtraso", v)
            }

            Column {
                width: col.width
                spacing: 6
                Label { text: "Reduced motion" }
                Segmented {
                    options: [{ label: "Auto (DMS)", value: "auto" }, { label: "Yes", value: true }, { label: "No", value: false }]
                    current: prefs.controller.motionPref
                    onPicked: v => prefs.controller.setPref("movimentoReduzido", v)
                }
                Hint {
                    width: parent.width
                    text: (prefs.controller.reducedMotion ? "Now: zoom and slide animations disabled." : "Now: full animations.")
                          + (prefs.controller.motionPref === "auto" ? " Auto follows DMS Settings → Reduced motion." : "")
                }
            }

            Column {
                width: col.width
                spacing: 6
                Label { text: "Typing in the overview searches" }
                Segmented {
                    options: [{ label: "Windows and apps", value: "janelas" }, { label: "Apps only", value: "aplicacoes" }]
                    current: prefs.controller.typeSearch
                    onPicked: v => prefs.controller.setPref("procura", v)
                }
            }

            Item {
                width: col.width; height: 22
                Label { anchors.verticalCenter: parent.verticalCenter; text: "Show help at the bottom" }
                Toggle {
                    label: "Show help at the bottom"
                    anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                    on: prefs.controller.showHelp
                    onToggled: prefs.controller.setPref("ajuda", !on)
                }
            }

            Rectangle { width: col.width; height: 1; color: Qt.alpha(prefs.theme.outline, 0.25) }
            Hint {
                width: col.width
                text: prefs.controller.prefsPath.replace(/^.*\/\.config\//, "~/.config/") + "  ·  Esc closes"
            }
        }
    }
}
