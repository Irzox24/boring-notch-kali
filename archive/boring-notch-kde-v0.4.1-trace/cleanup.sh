#!/usr/bin/env bash
set -euo pipefail
id=io.boringnotch.kde.trace
path="${XDG_DATA_HOME:-$HOME/.local/share}/plasma/plasmoids/$id"
if [[ -d "$path" ]]; then
    kpackagetool6 -t Plasma/Applet -r "$id"
fi
