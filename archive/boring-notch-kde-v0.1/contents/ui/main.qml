import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid

PlasmoidItem {
    id: root
    width: 210
    height: 38
    preferredRepresentation: compactRepresentation
    toolTipMainText: "Boring Notch KDE"
    toolTipSubText: root.track

    Loader {
        id: media
        active: true
        source: "MediaBackend.qml"
        visible: false
    }
    readonly property var backend: media.status === Loader.Ready ? media.item : null
    readonly property var player: backend ? backend.player : null
    readonly property bool playing: backend ? backend.playing : false
    readonly property string track: player && player.track ? String(player.track) : "No media playing"
    readonly property string artist: player && player.artist ? String(player.artist) : "Boring Notch KDE"
    readonly property string artwork: player && player.artUrl ? String(player.artUrl) : ""
    property date currentTime: new Date()
    Timer {
        interval: 1000
        running: true
        repeat: true
        onTriggered: root.currentTime = new Date()
    }

    compactRepresentation: Item {
        Layout.preferredWidth: 210
        Layout.preferredHeight: 38
        Layout.minimumWidth: 110
        implicitWidth: 210
        implicitHeight: 38
        Rectangle {
            id: pill
            anchors.fill: parent
            anchors.margins: 2
            radius: Math.min(height / 2, 16)
            color: hover.containsMouse ? "#171719" : "#080809"
            Behavior on color { ColorAnimation { duration: 150 } }
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 10
                anchors.rightMargin: 10
                spacing: 8
                Rectangle {
                    Layout.preferredWidth: Math.min(26, Math.max(12, pill.height - 8))
                    Layout.preferredHeight: width
                    radius: 6
                    color: "#29292d"
                    clip: true
                    Text { anchors.centerIn: parent; text: "\u266b"; color: "white"; font.pixelSize: 14 }
                    Image {
                        anchors.fill: parent
                        source: root.artwork
                        fillMode: Image.PreserveAspectCrop
                        visible: status === Image.Ready
                        asynchronous: true
                    }
                }
                Text {
                    Layout.fillWidth: true
                    text: root.player ? root.track : Qt.formatDateTime(root.currentTime, "HH:mm")
                    color: "#f5f5f5"
                    elide: Text.ElideRight
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                }
                Rectangle {
                    Layout.preferredWidth: 7
                    Layout.preferredHeight: 7
                    radius: 4
                    color: root.playing ? "#57d99a" : "#66666d"
                    Behavior on color { ColorAnimation { duration: 180 } }
                }
            }
            MouseArea {
                id: hover
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: root.expanded = !root.expanded
            }
        }
    }

    fullRepresentation: Item {
        Layout.minimumWidth: 280
        Layout.minimumHeight: 170
        Layout.preferredWidth: 360
        Layout.preferredHeight: 210
        implicitWidth: 360
        implicitHeight: 210
        Rectangle {
            anchors.fill: parent
            anchors.margins: 2
            color: "#09090b"
            radius: 22
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 16
                spacing: 12
                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        Layout.fillWidth: true
                        color: "#9d9da4"
                        text: "NOW PLAYING"
                        font.pixelSize: 11
                        font.bold: true
                    }
                    Text {
                        text: Qt.formatDateTime(root.currentTime, "HH:mm")
                        color: "#e4e4e7"
                        font.pixelSize: 12
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 14
                    Rectangle {
                        Layout.preferredWidth: 76
                        Layout.preferredHeight: 76
                        radius: 12
                        clip: true
                        color: "#252528"
                        Text { anchors.centerIn: parent; text: "\u266b"; color: "#9d9da4"; font.pixelSize: 32 }
                        Image {
                            anchors.fill: parent
                            source: root.artwork
                            fillMode: Image.PreserveAspectCrop
                            asynchronous: true
                            visible: status === Image.Ready
                        }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 5
                        Text {
                            Layout.fillWidth: true
                            text: root.track
                            elide: Text.ElideRight
                            color: "#ffffff"
                            font.pixelSize: 16
                            font.bold: true
                        }
                        Text {
                            Layout.fillWidth: true
                            text: root.artist
                            elide: Text.ElideRight
                            color: "#a1a1aa"
                            font.pixelSize: 12
                        }
                        Text {
                            Layout.fillWidth: true
                            text: !root.backend ? "MPRIS module unavailable" : !root.player ? "Open a media player" : root.playing ? "Playing" : "Paused / stopped"
                            color: root.playing ? "#57d99a" : "#99999f"
                            font.pixelSize: 11
                            elide: Text.ElideRight
                        }
                    }
                }
                RowLayout {
                    Layout.alignment: Qt.AlignHCenter
                    spacing: 14
                    Repeater {
                        model: [
                            {label: "\u23ee", action: "previous"},
                            {label: root.playing ? "\u23f8" : "\u25b6", action: "toggle"},
                            {label: "\u23ed", action: "next"}
                        ]
                        delegate: Rectangle {
                            required property var modelData
                            Layout.preferredWidth: 46
                            Layout.preferredHeight: 36
                            radius: 12
                            color: controlsMouse.containsMouse ? "#3c3c41" : "#222225"
                            opacity: root.player ? 1 : 0.35
                            Text {
                                anchors.centerIn: parent
                                text: modelData.label
                                color: "white"
                                font.pixelSize: 18
                            }
                            MouseArea {
                                id: controlsMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                enabled: !!root.player && !!root.backend
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    if (modelData.action === "previous") root.backend.previous()
                                    else if (modelData.action === "next") root.backend.next()
                                    else root.backend.toggle()
                                }
                            }
                        }
                    }
                }
                Item { Layout.fillHeight: true; Layout.minimumHeight: 0 }
            }
        }
    }
}
