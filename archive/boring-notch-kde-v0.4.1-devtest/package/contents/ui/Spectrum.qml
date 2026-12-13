import QtQuick

Item {
    id: meter
    property var bands: []
    property int count: 16
    property real maxBarWidth: 3.4
    property color barColor: "#a9d8b6"
    property bool active: false
    Row {
        anchors.fill: parent
        spacing: 0
        Repeater {
            model: meter.count
            delegate: Item {
                id: slot
                required property int index
                width: meter.width / Math.max(1, meter.count)
                height: meter.height
                readonly property int startBand: Math.floor(index * 16 / meter.count)
                readonly property int endBand: Math.floor((index + 1) * 16 / meter.count)
                readonly property real level: {
                    if (!meter.active || meter.bands.length !== 16) return 0
                    var v = 0
                    for (var i = startBand; i < endBand; i++) v = Math.max(v, Number(meter.bands[i]) || 0)
                    return Math.max(0, Math.min(1, v))
                }
                Rectangle {
                    width: Math.max(1, Math.min(meter.maxBarWidth, slot.width - 1.5))
                    height: Math.max(2, slot.level * (slot.height - 2))
                    anchors.centerIn: parent
                    radius: Math.min(1.5, width / 2)
                    color: meter.barColor
                    opacity: meter.active ? 0.45 + slot.level * 0.55 : 0.2
                    Behavior on height { NumberAnimation { duration: 75; easing.type: Easing.OutQuad } }
                }
            }
        }
    }
}
