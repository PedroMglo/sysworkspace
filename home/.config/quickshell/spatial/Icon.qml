import QtQuick

// Ícone Material Symbols (a mesma fonte que o DMS usa).
Text {
    required property var theme
    property string name: ""
    property real size: 20
    property bool filled: false

    text: name
    color: theme.fg
    font.family: theme.iconFont
    font.pixelSize: size
    font.variableAxes: ({ "FILL": filled ? 1 : 0, "wght": 450, "opsz": 24 })
    horizontalAlignment: Text.AlignHCenter
    verticalAlignment: Text.AlignVCenter
}
