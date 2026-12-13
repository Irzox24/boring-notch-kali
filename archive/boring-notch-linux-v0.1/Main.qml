import QtQuick

Item {
    id: root
    property bool expanded: false
    property string clockText: Qt.formatTime(new Date(), "HH:mm")
    width: expanded ? 440 : 236
    height: expanded ? 172 : 36

    Timer {
        interval: 1000
        running: true
        repeat: true
        onTriggered: root.clockText = Qt.formatTime(new Date(), "HH:mm")
    }

    Rectangle {
        anchors.fill: parent
        radius: root.expanded ? 22 : 16
        color: "#09090b"
        Rectangle {
            anchors.top: parent.top
            width: parent.width
            height: parent.radius
            color: parent.color
        }
    }

    component MediaButton: Rectangle {
        id: button
        property string glyph: ""
        property bool usable: true
        signal triggered()
        width: 42; height: 36; radius: 12
        color: pointer.containsMouse && usable ? "#36363d" : "#202026"
        opacity: usable ? 1 : 0.4
        Text {
            anchors.centerIn: parent
            color: "#f4f4f5"
            text: button.glyph
            font.pixelSize: 16
            font.bold: true
        }
        MouseArea {
            id: pointer
            anchors.fill: parent
            hoverEnabled: true
            enabled: button.usable
            cursorShape: Qt.PointingHandCursor
            onClicked: button.triggered()
        }
    }

    Item {
        anchors.fill: parent
        visible: !root.expanded
        Row {
            anchors.left: parent.left
            anchors.leftMargin: 13
            anchors.right: statusDot.left
            anchors.rightMargin: 9
            anchors.verticalCenter: parent.verticalCenter
            spacing: 8
            Text { text: media.available ? "\u266a" : "\u25cf"; color: media.playing ? "#66e0a0" : "#a1a1aa"; font.pixelSize: 13 }
            Text {
                text: media.available ? media.title : "Notch Linux"
                color: "#f4f4f5"
                font.pixelSize: 12
                font.weight: Font.DemiBold
                width: parent.width - 20
                elide: Text.ElideRight
            }
        }
        Text {
            id: statusDot
            anchors.right: parent.right
            anchors.rightMargin: 13
            anchors.verticalCenter: parent.verticalCenter
            text: root.clockText
            color: "#a1a1aa"
            font.pixelSize: 12
        }
        MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: root.expanded = true
        }
    }

    Item {
        anchors.fill: parent
        visible: root.expanded
        opacity: root.expanded ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 160 } }

        Text {
            anchors.left: parent.left; anchors.leftMargin: 18
            anchors.top: parent.top; anchors.topMargin: 13
            color: "#a1a1aa"
            text: "NOW PLAYING"
            font.pixelSize: 10
            font.weight: Font.DemiBold
        }
        Text {
            anchors.top: parent.top; anchors.topMargin: 12
            anchors.horizontalCenter: parent.horizontalCenter
            text: root.clockText
            color: "#b6b6bf"
            font.pixelSize: 12
        }
        Rectangle {
            anchors.right: parent.right; anchors.rightMargin: 14
            anchors.top: parent.top; anchors.topMargin: 8
            width: 28; height: 25; radius: 8
            color: closeArea.containsMouse ? "#333339" : "#1b1b20"
            Text { anchors.centerIn: parent; text: "\u2303"; color: "white"; font.pixelSize: 18 }
            MouseArea {
                id: closeArea
                anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                onClicked: root.expanded = false
            }
        }
        Rectangle {
            id: tile
            x: 18; y: 43; width: 104; height: 104; radius: 16
            color: "#232329"
            Text { anchors.centerIn: parent; text: "\u266b"; font.pixelSize: 42; color: media.playing ? "#66e0a0" : "#71717a" }
        }
        Column {
            x: 139; y: 47; width: 280; spacing: 7
            Text {
                text: media.available ? media.title : "Tidak ada media aktif"
                width: parent.width; elide: Text.ElideRight
                color: "#f4f4f5"; font.pixelSize: 16; font.weight: Font.DemiBold
            }
            Text {
                text: media.available ? (media.artist || media.player) : "Putar musik atau video terlebih dahulu"
                width: parent.width; elide: Text.ElideRight
                color: "#a1a1aa"; font.pixelSize: 11
            }
            Row {
                spacing: 8
                MediaButton { glyph: "\u23ee"; usable: media.available; onTriggered: media.previous() }
                MediaButton { glyph: media.playing ? "\u23f8" : "\u25b6"; usable: media.available; onTriggered: media.toggle() }
                MediaButton { glyph: "\u23ed"; usable: media.available; onTriggered: media.next() }
            }
            Text { text: media.playing ? "PLAYING" : (media.available ? "NOT PLAYING" : "MPRIS / D-BUS"); color: media.playing ? "#66e0a0" : "#71717a"; font.pixelSize: 10 }
        }
    }
}
