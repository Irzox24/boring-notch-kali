import QtQuick

Item {
    id: meter
    property var bands: []
    property int count: 16
    property color barColor: "#a9d8b6"
    property bool active: false
    Row {
        anchors.fill: parent
        spacing: 3
        Repeater {
            model: meter.count
            delegate: Rectangle {
                required property int index
                readonly property int startBand: Math.floor(index * 16 / meter.count)
                readonly property int endBand: Math.floor((index + 1) * 16 / meter.count)
                readonly property real level: {
                    if (!meter.active || meter.bands.length !== 16) return 0
                    var v = 0
                    for (var i = startBand; i < endBand; i++) v = Math.max(v, Number(meter.bands[i]) || 0)
                    return Math.max(0, Math.min(1, v))
                }
                width: Math.max(1, (meter.width - 3 * (meter.count - 1)) / meter.count)
                height: Math.max(2, level * meter.height)
                anchors.verticalCenter: parent.verticalCenter
                radius: width / 2
                color: meter.barColor
                opacity: meter.active ? 0.45 + level * 0.55 : 0.2
                Behavior on height { NumberAnimation { duration: 85; easing.type: Easing.OutQuad } }
            }
        }
    }
}
