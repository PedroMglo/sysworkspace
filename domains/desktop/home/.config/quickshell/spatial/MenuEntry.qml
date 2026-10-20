import QtQuick

Rectangle {
    id: entry
    required property var theme
    property string icon: ""
    property string label: ""
    property bool danger: false
    property bool current: false
    signal activated()

    width: parent ? parent.width : 240
    height: 38
    radius: 10
    color: area.containsMouse || current ? Qt.alpha(danger ? theme.error : theme.primary, 0.16) : "transparent"
    Behavior on color { ColorAnimation { duration: 100 } }

    Row {
        anchors.verticalCenter: parent.verticalCenter
        x: 12
        spacing: 12
        Icon {
            anchors.verticalCenter: parent.verticalCenter
            theme: entry.theme
            name: entry.icon
            size: 19
            color: entry.danger ? entry.theme.error : entry.theme.fgDim
        }
        Text {
            anchors.verticalCenter: parent.verticalCenter
            text: entry.label
            color: entry.danger ? entry.theme.error : entry.theme.fg
            font.family: entry.theme.font
            font.pixelSize: 13
        }
    }
    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: entry.activated()
    }
}
