// Stateless interaction policy. The QML timers and dialog provide live inputs.
function canHoverOpen(s) {
    return s.overCompact && !s.suppressed && !s.fallbackOpen && !s.unavailable && !s.visible
}
function canAutoClose(s) {
    return s.visible && !s.closing && !s.pinned && !s.overCompact && !s.overPopup
}
function canReenter(s) {
    return s.visible && s.closing && !s.manualClosing && !s.suppressed
}
function clickAction(s, shift) {
    if (shift) return "fallback-toggle"
    if (s.fallbackOpen) return "close-fallback"
    if (s.unavailable) return "open-fallback"
    if (!s.visible || s.closing) return "open-pinned"
    return s.pinned ? "dismiss" : "pin"
}
