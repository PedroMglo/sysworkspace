import QtQuick
import QtQuick.Effects

// Pequena dica que aparece ao passar o rato num MouseArea.
Rectangle {
    id: tip
    required property var target
    required property var theme
    property string text: ""

    anchors.horizontalCenter: parent.horizontalCenter
    anchors.bottom: parent.top
    anchors.bottomMargin: 8
    width: Math.min(320, label.implicitWidth + 20)
    height: 28
    radius: 14
    z: 100
    color: Qt.alpha(theme.surfaceHighest, 0.96)
    opacity: target.containsMouse && text ? 1 : 0
    visible: opacity > 0
    Behavior on opacity { NumberAnimation { duration: 120 } }

    Text {
        id: label
        anchors.centerIn: parent
        width: Math.min(implicitWidth, 300)
        elide: Text.ElideRight
        text: tip.text
        color: tip.theme.fg
        font.family: tip.theme.font
        font.pixelSize: 12
    }
}
