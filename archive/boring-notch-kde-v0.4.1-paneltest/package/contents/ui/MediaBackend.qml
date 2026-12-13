import QtQuick
import org.kde.plasma.private.mpris as Mpris

Item {
    id: backend
    visible: false
    Mpris.Mpris2Model { id: model }
    readonly property var player: model.currentPlayer
    readonly property bool playing: !!player && player.playbackStatus === Mpris.PlaybackStatus.Playing
    function toggle() { if (player) player.PlayPause() }
    function previous() { if (player) player.Previous() }
    function next() { if (player) player.Next() }
}
