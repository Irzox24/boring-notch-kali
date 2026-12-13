#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
id=io.boringnotch.kde.trace
path="${XDG_DATA_HOME:-$HOME/.local/share}/plasma/plasmoids/$id"
for bin in plasmawindowed kpackagetool6; do
    command -v "$bin" >/dev/null || { echo "Missing $bin; no changes made." >&2; exit 1; }
done
if [[ -d "$path" ]]; then
    kpackagetool6 -t Plasma/Applet -u "$PWD/trace-test.plasmoid"
else
    kpackagetool6 -t Plasma/Applet -i "$PWD/trace-test.plasmoid"
fi
printf '%s\n' 'TRACE only. Hover/click the separate test window, not the desktop panel.' 'Close the popup, then close the test window with its titlebar X (or Alt+F4).' 'Do not use Ctrl+C unless the test is stuck.'
export QT_LOGGING_RULES='qml.debug=true'
set +e
plasmawindowed "$id" 2>&1 | tee runtime-trace.log
rc=${PIPESTATUS[0]}
set -e
printf '[BN-TRACE] PROCESS_EXIT %s\n' "$rc" | tee -a runtime-trace.log
exit "$rc"
