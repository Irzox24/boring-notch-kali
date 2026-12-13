#!/usr/bin/env bash
set -euo pipefail
id=io.boringnotch.kde.devtest
target="${XDG_DATA_HOME:-$HOME/.local/share}/plasma/plasmoids/$id"
if [[ -d "$target" ]]; then
    kpackagetool6 -t Plasma/Applet -r "$id"
fi
