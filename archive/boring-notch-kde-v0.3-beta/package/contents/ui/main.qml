import QtQuick
import QtQuick.Layouts
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid

PlasmoidItem {
    id: root
    width: 246
    height: 36
    preferredRepresentation: compactRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    toolTipMainText: "Boring Notch KDE"
    toolTipSubText: root.track
    Loader {
        id: media
        source: "MediaBackend.qml"
        active: true
        visible: false
    }
    readonly property var backend: media.status === Loader.Ready ? media.item : null
    readonly property var player: backend ? backend.player : null
    readonly property bool playing: backend ? backend.playing : false
    readonly property string track: player && player.track ? String(player.track) : "No media playing"
    readonly property string artist: player && player.artist ? String(player.artist) : "Boring Notch KDE"
    property var bridgeMedia: []
    property var bands: []
    property string audioState: "offline"
    property bool bridgeOnline: false
    property var request: null
    property double requestStarted: 0
    property date currentTime: new Date()
    readonly property var matchedMedia: {
        var fallback = null
        for (var i = 0; i < bridgeMedia.length; i++) {
            var m = bridgeMedia[i]
            if (m.title !== root.track) continue
            if (m.artist === root.artist) return m
            if (!fallback) fallback = m
        }
        return fallback
    }
    readonly property string artwork: {
        if (!root.player) return ""
        if (root.matchedMedia && root.matchedMedia.art) return String(root.matchedMedia.art)
        if (root.player.albumArtUrl) return String(root.player.albumArtUrl)
        if (root.player.artUrl) return String(root.player.artUrl)
        return ""
    }
    readonly property bool validPosition: !!matchedMedia && matchedMedia.position !== null && matchedMedia.length > 0
    readonly property real progress: validPosition ? Math.max(0, Math.min(1, matchedMedia.position / matchedMedia.length)) : 0
    readonly property bool liveAudio: playing && bridgeOnline && audioState === "live"
    function stamp(us) {
        if (us === null || us === undefined || !isFinite(us)) return "--:--"
        var secs = Math.floor(Math.max(0, us) / 1000000)
        var rem = secs % 60
        return Math.floor(secs / 60) + ":" + (rem < 10 ? "0" : "") + rem
    }
    function offline() {
        root.bridgeOnline = false
        root.audioState = "offline"
        root.bridgeMedia = []
        root.bands = []
    }
    function pollBridge() {
        if (root.request) {
            if (Date.now() - root.requestStarted < 2200) return
            var old = root.request
            root.request = null
            old.abort()
            root.offline()
        }
        var xhr = new XMLHttpRequest()
        root.request = xhr
        root.requestStarted = Date.now()
        try {
            xhr.open("GET", "http://127.0.0.1:18742/state?audio=" + (root.playing ? "1" : "0") + "&t=" + Date.now(), true)
            xhr.setRequestHeader("X-Boring-Notch", "0.2")
            xhr.onreadystatechange = function() {
                if (xhr.readyState !== XMLHttpRequest.DONE || root.request !== xhr) return
                root.request = null
                if (xhr.status !== 200) { root.offline(); return }
                try {
                    var data = JSON.parse(xhr.responseText)
                    if (data.version !== "0.2.0" || !Array.isArray(data.bands) || !Array.isArray(data.media)) {
                        root.offline(); return
                    }
                    root.bridgeOnline = true
                    root.bands = data.bands
                    root.bridgeMedia = data.media
                    root.audioState = data.audioState || "waiting"
                } catch (e) { root.offline() }
            }
            xhr.send()
        } catch (e) { root.request = null; root.offline() }
    }
    Timer {
        interval: root.playing && root.bridgeOnline ? 65 : 950
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: root.pollBridge()
    }
    Timer {
        interval: 1000
        running: true
        repeat: true
        onTriggered: root.currentTime = new Date()
    }
    Component.onDestruction: {
        if (root.request) {
            var old = root.request
            root.request = null
            old.abort()
        }
    }

    component Cover: Item {
        id: cover
        property real corner: 9
        property string imageUrl: ""
        Rectangle {
            anchors.fill: parent
            radius: cover.corner
            color: "#222225"
            Text {
                anchors.centerIn: parent
                text: "\u266b"
                color: "#a0a0a5"
                font.pixelSize: Math.max(12, cover.height * 0.40)
            }
            Image {
                anchors.fill: parent
                anchors.margins: 1
                source: cover.imageUrl
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
                cache: true
                visible: status === Image.Ready
            }
        }
        clip: true
    }

    // Use a custom dialog when available, with the previously working native
    // Plasma popup as fallback. Load it lazily so an unsupported private API
    // cannot prevent the compact widget from loading.
    readonly property int panelLocation: Plasmoid.location

    compactRepresentation: Item {
        id: compact
        Layout.preferredWidth: 246
        Layout.preferredHeight: 36
        Layout.minimumWidth: 146
        implicitWidth: 246
        implicitHeight: 36
        property var customPopup: null
        property bool customUnavailable: false
        function togglePopup() {
            if (customUnavailable) {
                root.expanded = !root.expanded
                return
            }
            if (!customPopup) {
                try {
                    var component = Qt.createComponent(Qt.resolvedUrl("FramelessPopup.qml"), Component.PreferSynchronous)
                    if (component.status !== Component.Ready) {
                        console.warn("Boring Notch custom popup unavailable: " + component.errorString())
                        customUnavailable = true
                        root.expanded = !root.expanded
                        return
                    }
                    customPopup = component.createObject(compact, {
                        anchorItem: compact,
                        anchorLocation: root.panelLocation,
                        playerContent: popupContent
                    })
                    if (!customPopup) throw new Error("Custom dialog could not be created")
                } catch (error) {
                    console.warn("Boring Notch custom popup fallback: " + error)
                    customUnavailable = true
                    root.expanded = !root.expanded
                    return
                }
            }
            customPopup.visible = !customPopup.visible
        }
        // Keep the original popup available by holding Shift while clicking.
        // This also provides a recovery path if the compositor cannot show
        // the custom dialog despite successful QML construction.
        NotchShape {
            anchors.fill: parent
            shoulder: 8
            bottomRadius: 9
            fillColor: hover.containsMouse ? "#111113" : "#050506"
        }
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 14
            anchors.rightMargin: 14
            spacing: 7
            Cover {
                imageUrl: root.artwork
                Layout.preferredWidth: Math.max(10, Math.min(26, parent.height - 4))
                Layout.preferredHeight: Math.max(10, Math.min(26, parent.height - 4))
                corner: 5
            }
            Text {
                Layout.fillWidth: true
                color: "#f5f5f5"
                text: root.player ? root.track : Qt.formatDateTime(root.currentTime, "HH:mm")
                elide: Text.ElideRight
                font.pixelSize: 12
                font.weight: Font.DemiBold
            }
            Spectrum {
                Layout.preferredWidth: 45
                Layout.preferredHeight: Math.max(8, Math.min(18, parent.height - 6))
                count: 7
                bands: root.bands
                active: root.liveAudio
                visible: root.playing && root.bridgeOnline
            }
            Rectangle {
                visible: !root.playing || !root.bridgeOnline
                Layout.preferredWidth: 6
                Layout.preferredHeight: 6
                radius: 3
                color: root.playing ? "#77cc98" : "#55555b"
            }
        }
        MouseArea {
            id: hover
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: function(mouse) {
                if (mouse.modifiers & Qt.ShiftModifier) {
                    if (compact.customPopup) compact.customPopup.visible = false
                    root.expanded = !root.expanded
                } else if (root.expanded) {
                    root.expanded = false
                } else {
                    compact.togglePopup()
                }
            }
        }
    }

    fullRepresentation: popupContent

    Component {
        id: popupContent
        Item {
            id: panel
            Layout.minimumWidth: 330
            Layout.minimumHeight: 218
            Layout.preferredWidth: 414
            Layout.preferredHeight: 228
            implicitWidth: 414
            implicitHeight: 228
            function animateOpen() { reveal.restart() }
            Item {
                id: face
                anchors.fill: parent
                transformOrigin: Item.Top
                opacity: 1
                scale: 1
                NotchShape {
                    anchors.fill: parent
                    shoulder: 13
                    bottomRadius: 24
                    fillColor: "#080809"
                }
                ColumnLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 26
                    anchors.rightMargin: 26
                    anchors.topMargin: 14
                    anchors.bottomMargin: 17
                    spacing: 9
                    RowLayout {
                        Layout.fillWidth: true
                        Text {
                            text: "NOW PLAYING"
                            color: "#b1b1b7"
                            font.pixelSize: 10
                            font.weight: Font.DemiBold
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            text: root.liveAudio ? "LIVE FFT" : !root.bridgeOnline ? "AUDIO BRIDGE OFFLINE" : root.playing ? "WAITING FOR AUDIO" : "PAUSED"
                            color: root.liveAudio ? "#9bd5ae" : "#88888e"
                            font.pixelSize: 9
                            font.weight: Font.Medium
                        }
                        Text { text: Qt.formatDateTime(root.currentTime, "HH:mm"); color: "#e5e5e5"; font.pixelSize: 11 }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 14
                        Cover {
                            imageUrl: root.artwork
                            Layout.preferredWidth: 78
                            Layout.preferredHeight: 78
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 4
                            Text {
                                Layout.fillWidth: true
                                text: root.track
                                elide: Text.ElideRight
                                color: "#f9f9fa"
                                font.pixelSize: 16
                                font.weight: Font.DemiBold
                            }
                            Text {
                                Layout.fillWidth: true
                                text: root.artist
                                elide: Text.ElideRight
                                color: "#a8a8b0"
                                font.pixelSize: 12
                            }
                            Spectrum {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 30
                                maxBarWidth: 4
                                bands: root.bands
                                active: root.liveAudio
                            }
                        }
                    }
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 4
                        radius: 2
                        color: "#2e2e32"
                        Rectangle {
                            width: parent.width * root.progress
                            height: parent.height
                            radius: 2
                            color: "#e6e6e9"
                            Behavior on width { NumberAnimation { duration: 180; easing.type: Easing.OutQuad } }
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: root.validPosition ? root.stamp(root.matchedMedia.position) : "--:--"; color: "#98989f"; font.pixelSize: 10 }
                        Item { Layout.fillWidth: true }
                        Text { text: root.matchedMedia ? root.stamp(root.matchedMedia.length) : "--:--"; color: "#98989f"; font.pixelSize: 10 }
                    }
                    RowLayout {
                        Layout.alignment: Qt.AlignHCenter
                        spacing: 18
                        Repeater {
                            model: [{ label: "\u23ee", action: "previous" }, { label: root.playing ? "\u23f8" : "\u25b6", action: "toggle" }, { label: "\u23ed", action: "next" }]
                            delegate: Rectangle {
                                required property var modelData
                                Layout.preferredWidth: modelData.action === "toggle" ? 46 : 39
                                Layout.preferredHeight: 33
                                radius: 12
                                color: controlMouse.containsMouse ? "#3e3e42" : modelData.action === "toggle" ? "#29292c" : "#141416"
                                opacity: root.player ? 1 : 0.35
                                Text { anchors.centerIn: parent; text: modelData.label; color: "white"; font.pixelSize: 17 }
                                MouseArea {
                                    id: controlMouse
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
            ParallelAnimation {
                id: reveal
                NumberAnimation { target: face; property: "scale"; from: 0.90; to: 1; duration: 220; easing.type: Easing.OutCubic }
                NumberAnimation { target: face; property: "opacity"; from: 0.45; to: 1; duration: 160 }
            }
            Component.onCompleted: reveal.start()
            Connections {
                target: root
                function onExpandedChanged() { if (root.expanded) reveal.restart() }
            }
        }
    }
}
