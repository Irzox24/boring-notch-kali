import QtQuick
import org.kde.plasma.core as PlasmaCore

// Preserve the v0.3 dialog mechanism that ran on Plasma 6.6.3.
// Fixed window bounds preserve Wayland placement; the drawn face morphs inside.
PlasmaCore.Dialog {
    id: popup
    required property Item anchorItem
    required property int anchorLocation
    required property Component playerContent
    property bool pinned: false
    property bool closing: false
    property bool manualClosing: false
    readonly property bool pointerInside: visible && contentHover.hovered
    visualParent: anchorItem
    location: anchorLocation
    type: PlasmaCore.Dialog.AppletPopup
    backgroundHints: PlasmaCore.Dialog.NoBackground
    hideOnWindowDeactivate: false
    floating: 0
    visible: false
    Component.onCompleted: console.warn("[BN-PANEL] DIALOG_READY")
    Component.onDestruction: console.warn("[BN-PANEL] DIALOG_DESTROY")
    function openPopup() {
        if (visible) {
            closing = false
            manualClosing = false
            if (contentLoader.item) contentLoader.item.animateOpen(false)
        } else {
            visible = true
        }
    }
    function closePopup(manual) {
        console.warn("[BN-PANEL] CLOSE_REQUEST", manual)
        if (!visible) return
        if (closing) {
            if (manual) manualClosing = true
            return
        }
        closing = true
        manualClosing = !!manual
        if (contentLoader.item) contentLoader.item.animateClose()
        else visible = false
    }
    function hideImmediately() {
        visible = false
    }
    mainItem: Loader {
        id: contentLoader
        width: 414
        height: 228
        sourceComponent: popup.playerContent
        HoverHandler {
            id: contentHover
            blocking: false
        }
        Connections {
            target: contentLoader.item
            function onCollapseFinished() {
                if (popup.closing) popup.visible = false
            }
            function onDismissRequested() { popup.dismissRequested() }
            function onPinRequested() { popup.pinToggleRequested() }
        }
        onLoaded: {
            item.customMode = true
            item.pinned = popup.pinned
            item.collapsedWidth = popup.anchorItem.width
            item.openness = 0
            if (popup.visible) item.animateOpen(true)
        }
    }
    onPinnedChanged: {
        console.warn("[BN-PANEL] PIN_STATE", pinned)
        if (contentLoader.item) contentLoader.item.pinned = pinned
    }
    onVisibleChanged: {
        console.warn("[BN-PANEL] DIALOG_VISIBLE", visible)
        if (visible) {
            closing = false
            manualClosing = false
            if (contentLoader.item && anchorItem) {
                contentLoader.item.collapsedWidth = anchorItem.width
                contentLoader.item.animateOpen(true)
            }
        } else {
            closing = false
            manualClosing = false
            pinned = false
            if (contentLoader.item) contentLoader.item.resetClosed()
        }
    }
    signal dismissRequested()
    signal pinToggleRequested()
}
