import QtQuick
import QtQuick.Controls
Button {
    id: button
    required property var theme
    property bool primary: false
    property bool danger: false
    property string hint: ""
    implicitHeight: 38
    implicitWidth: Math.max(38, label.implicitWidth + 28)
    opacity: enabled ? 1 : 0.35
    hoverEnabled: true
    ToolTip.visible: hovered && hint.length > 0
    ToolTip.text: hint
    ToolTip.delay: 450
    contentItem: Text {
        id: label
        text: button.text
        color: button.primary ? button.theme.onAccent : button.danger ? button.theme.error : button.theme.foreground
        font { family:button.theme.font || "Noto Sans";pixelSize:13;weight:Font.Medium }
        horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter
    }
    background: Rectangle {
        radius: button.theme.radius || 10
        color: button.primary ? (button.hovered ? Qt.lighter(button.theme.accent,1.08) : button.theme.accent) : button.down ? button.theme.border : button.hovered ? button.theme.surface_alt : button.theme.surface
        border.color:button.activeFocus ? button.theme.accent : button.primary ? "transparent" : button.theme.border
        Behavior on color { ColorAnimation { duration:100 } }
    }
}
