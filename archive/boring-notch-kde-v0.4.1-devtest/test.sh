#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
# Never restart plasmashell or change the production applet or audio service.
export QT_LOGGING_RULES="qml.debug=true"
log="$PWD/runtime-test.log"
if command -v plasmoidviewer >/dev/null; then
    echo 'Testing the isolated package as a horizontal panel widget.'
    plasmoidviewer -a "$PWD/package" -l topedge -f horizontal -s 246x36 2>&1 | tee "$log"
elif command -v plasmawindowed >/dev/null && command -v kpackagetool6 >/dev/null; then
    id=io.boringnotch.kde.devtest
    target="${XDG_DATA_HOME:-$HOME/.local/share}/plasma/plasmoids/$id"
    if [[ -d "$target" ]]; then
        kpackagetool6 -t Plasma/Applet -u "$PWD/windowed-test.plasmoid"
    else
        kpackagetool6 -t Plasma/Applet -i "$PWD/windowed-test.plasmoid"
    fi
    echo 'Testing as a separate window, not as a real panel. Shift-click fallback is not tested here.'
    plasmawindowed "$id" 2>&1 | tee "$log"
else
    echo 'Neither plasmoidviewer nor plasmawindowed with kpackagetool6 is available. Nothing installed or changed.' >&2
    exit 1
fi
