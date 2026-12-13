import QtQuick
import QtQuick.Layouts
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import "Interaction.js" as Interaction

PlasmoidItem {
    id: root
    width: 246
    height: 36
    preferredRepresentation: fullRepresentation
    Component.onCompleted: console.log("[BN-TRACE] ROOT_READY")
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    toolTipMainText: ""
    toolTipSubText: ""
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
        console.log("[BN-TRACE] ROOT_DESTROY")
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
        property bool suppressHover: false
        Component.onCompleted: console.log("[BN-TRACE] COMPACT_READY", width, height)
        Component.onDestruction: console.log("[BN-TRACE] COMPACT_DESTROY")
        function snapshot() {
            var p = customPopup
            return {overCompact: hover.containsMouse, overPopup: !!p && p.pointerInside,
                    visible: !!p && p.visible, closing: !!p && p.closing,
                    pinned: !!p && p.pinned, manualClosing: !!p && p.manualClosing,
                    fallbackOpen: root.expanded, unavailable: customUnavailable,
                    suppressed: suppressHover}
        }
        function ensurePopup() {
            console.log("[BN-TRACE] ENSURE_POPUP")
            if (customUnavailable) return false
            if (customPopup) return true
            try {
                var component = Qt.createComponent(Qt.resolvedUrl("FramelessPopup.qml"), Component.PreferSynchronous)
                if (component.status !== Component.Ready) throw new Error(component.errorString())
                customPopup = component.createObject(compact, {
                    anchorItem: compact, anchorLocation: root.panelLocation,
                    playerContent: popupContent
                })
                if (!customPopup) throw new Error("Custom dialog could not be created")
                console.log("[BN-TRACE] POPUP_CREATED")
                return true
            } catch (error) {
                console.warn("[BN-TRACE] POPUP_ERROR " + error)
                customUnavailable = true
                return false
            }
        }
        function openCustom(pin) {
            console.log("[BN-TRACE] OPEN_REQUEST", pin)
            openDelay.stop()
            closeDelay.stop()
            if (!ensurePopup()) {
                if (pin) root.expanded = true
                return
            }
            root.expanded = false
            customPopup.pinned = pin
            customPopup.openPopup()
        }
        function scheduleClose() {
            if (Interaction.canAutoClose(snapshot())) closeDelay.restart()
            else closeDelay.stop()
        }
        function dismissCustom() {
            openDelay.stop()
            closeDelay.stop()
            suppressHover = hover.containsMouse
            if (customPopup) customPopup.closePopup(true)
        }
        function compactHoverChanged() {
            console.log("[BN-TRACE] COMPACT_HOVER", hover.containsMouse)
            if (hover.containsMouse) {
                closeDelay.stop()
                if (Interaction.canReenter(snapshot())) customPopup.openPopup()
                else if (Interaction.canHoverOpen(snapshot())) openDelay.restart()
            } else {
                suppressHover = false
                openDelay.stop()
                scheduleClose()
            }
        }
        function popupHoverChanged() {
            console.log("[BN-TRACE] POPUP_HOVER", customPopup ? customPopup.pointerInside : false)
            if (!customPopup || !customPopup.visible) return
            if (customPopup.pointerInside) {
                closeDelay.stop()
                if (Interaction.canReenter(snapshot())) customPopup.openPopup()
            } else scheduleClose()
        }
        function click(shift) {
            openDelay.stop()
            var action = Interaction.clickAction(snapshot(), shift)
            console.log("[BN-TRACE] CLICK", action)
            if (action === "fallback-toggle") {
                closeDelay.stop()
                suppressHover = true
                if (customPopup) customPopup.hideImmediately()
                root.expanded = !root.expanded
            } else if (action === "close-fallback") {
                suppressHover = true
                root.expanded = false
            } else if (action === "open-fallback") root.expanded = true
            else if (action === "open-pinned") { suppressHover = false; openCustom(true) }
            else if (action === "dismiss") dismissCustom()
            else if (action === "pin") { closeDelay.stop(); customPopup.pinned = true }
        }
        Timer {
            id: openDelay
            interval: 220
            repeat: false
            onTriggered: if (Interaction.canHoverOpen(compact.snapshot())) compact.openCustom(false)
        }
        Timer {
            id: closeDelay
            interval: 500
            repeat: false
            onTriggered: if (Interaction.canAutoClose(compact.snapshot())) compact.customPopup.closePopup(false)
        }
        Connections {
            target: compact.customPopup
            function onPointerInsideChanged() { compact.popupHoverChanged() }
            function onVisibleChanged() {
                if (compact.customPopup && compact.customPopup.visible) compact.scheduleClose()
                else closeDelay.stop()
            }
            function onDismissRequested() { compact.dismissCustom() }
            function onPinToggleRequested() {
                if (!compact.customPopup || compact.customPopup.closing) return
                compact.customPopup.pinned = !compact.customPopup.pinned
                console.log("[BN-TRACE] PIN_BUTTON", compact.customPopup.pinned)
                compact.scheduleClose()
            }
        }
        // If the compositor cannot show the custom dialog, Shift+click keeps
        // the known working standard KDE popup available.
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
            onContainsMouseChanged: compact.compactHoverChanged()
            onClicked: function(mouse) { compact.click(!!(mouse.modifiers & Qt.ShiftModifier)) }
        }
    }

    // Windowed test only: show compact surface to exercise hover and custom popup.
    fullRepresentation: root.compactRepresentation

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
            property bool customMode: false
            property bool pinned: false
            property real collapsedWidth: 246
            property real openness: 1
            signal collapseFinished()
            signal dismissRequested()
            signal pinRequested()
            function animateOpen(reset) {
                morph.stop()
                if (reset) openness = 0
                morph.from = openness
                morph.to = 1
                morph.duration = Math.max(80, Math.round(260 * (1 - openness)))
                morph.start()
            }
            function animateClose() {
                morph.stop()
                morph.from = openness
                morph.to = 0
                morph.duration = Math.max(80, Math.round(200 * openness))
                morph.start()
            }
            function resetClosed() { morph.stop(); openness = 0 }
            readonly property real startWidth: Math.min(width, Math.max(100, collapsedWidth))
            readonly property real startHeight: Math.min(height, 15)
            Item {
                id: face
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.top: parent.top
                width: panel.startWidth + (panel.width - panel.startWidth) * panel.openness
                height: panel.startHeight + (panel.height - panel.startHeight) * panel.openness
                clip: true
                NotchShape {
                    anchors.fill: parent
                    shoulder: 8 + 5 * panel.openness
                    bottomRadius: 9 + 15 * panel.openness
                    fillColor: "#080809"
                }
                Item {
                    id: controls
                    width: panel.width
                    height: panel.height
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.top: parent.top
                    opacity: Math.max(0, Math.min(1, (panel.openness - 0.30) / 0.70))
                    visible: opacity > 0.001
                    enabled: panel.openness > 0.85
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
                            Rectangle {
                                visible: panel.customMode
                                Layout.preferredWidth: 42
                                Layout.preferredHeight: 20
                                radius: 5
                                color: pinMouse.containsMouse ? "#39393d" : panel.pinned ? "#30483a" : "#1b1b1d"
                                Text { anchors.centerIn: parent; text: panel.pinned ? "PINNED" : "PIN"; font.pixelSize: 8; color: panel.pinned ? "#b5e1bf" : "#dedee2" }
                                MouseArea { id: pinMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: panel.pinRequested() }
                            }
                            Rectangle {
                                visible: panel.customMode
                                Layout.preferredWidth: 20
                                Layout.preferredHeight: 20
                                radius: 5
                                color: closeMouse.containsMouse ? "#39393d" : "#1b1b1d"
                                Text { anchors.centerIn: parent; text: "\u00d7"; font.pixelSize: 15; color: "#dedee2" }
                                MouseArea { id: closeMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: panel.dismissRequested() }
                            }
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
            }
            NumberAnimation {
                id: morph
                target: panel
                property: "openness"
                easing.type: Easing.OutCubic
                onFinished: {
                    if (panel.customMode) console.log("[BN-TRACE] MORPH_END", panel.openness)
                    if (panel.openness <= 0.001) panel.collapseFinished()
                }
            }
            Component.onCompleted: if (root.expanded && !panel.customMode) panel.animateOpen(true)
            Connections {
                target: root
                function onExpandedChanged() {
                    if (root.expanded && !panel.customMode) panel.animateOpen(true)
                }
            }
        }
    }
}
