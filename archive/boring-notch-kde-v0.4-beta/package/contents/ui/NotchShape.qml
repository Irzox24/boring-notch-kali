import QtQuick

Canvas {
    id: shape
    property color fillColor: "#070709"
    property real shoulder: 8
    property real bottomRadius: 15
    onFillColorChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onShoulderChanged: requestPaint()
    onBottomRadiusChanged: requestPaint()
    onPaint: {
        var c = getContext("2d")
        c.clearRect(0, 0, width, height)
        if (width < 12 || height < 4) return
        var s = Math.min(shoulder, width / 5, height / 2)
        var r = Math.min(bottomRadius, (width - 2 * s) / 2, height - s)
        c.beginPath()
        c.moveTo(0, 0)
        c.lineTo(width, 0)
        c.quadraticCurveTo(width - s, 0, width - s, s)
        c.lineTo(width - s, height - r)
        c.quadraticCurveTo(width - s, height, width - s - r, height)
        c.lineTo(s + r, height)
        c.quadraticCurveTo(s, height, s, height - r)
        c.lineTo(s, s)
        c.quadraticCurveTo(s, 0, 0, 0)
        c.closePath()
        c.fillStyle = fillColor
        c.fill()
    }
}
