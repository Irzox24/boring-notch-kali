import QtQuick
import org.kde.plasma.core as PlasmaCore

// PlasmaCore.Dialog is a legacy type still present in Plasma 6.6.3.
// The stock AppletPopup uses its own themed window and cannot be stripped
// merely by setting Plasmoid.backgroundHints.
PlasmaCore.Dialog {
    id: popup
    required property Item anchorItem
    required property int anchorLocation
    required property Component playerContent
    visualParent: anchorItem
    location: anchorLocation
    type: PlasmaCore.Dialog.AppletPopup
    backgroundHints: PlasmaCore.Dialog.NoBackground
    hideOnWindowDeactivate: true
    floating: 0
    visible: false
    mainItem: Loader {
        id: contentLoader
        width: 414
        height: 228
        sourceComponent: popup.playerContent
    }
    onVisibleChanged: {
        if (visible && contentLoader.item) contentLoader.item.animateOpen()
    }
}
