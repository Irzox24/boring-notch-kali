#!/usr/bin/env bash
set -euo pipefail
id=io.boringnotch.kde.paneltest
config="${XDG_CONFIG_HOME:-$HOME/.config}/plasma-org.kde.plasma.desktop-appletsrc"
appdir="${XDG_DATA_HOME:-$HOME/.local/share}/plasma/plasmoids/$id"
if [[ ! -d "$appdir" ]]; then echo 'Panel test package not installed.'; exit 0; fi
if [[ -f "$config" ]] && grep -Fqx "plugin=$id" "$config"; then
    echo 'Panel test widget still referenced by Plasma layout. Remove it via Edit Mode before uninstalling.' >&2
    exit 2
fi
printf '%s' 'Confirm test widget removed from every panel/desktop and no popup open? Type YES: '
read -r answer
[[ "$answer" == YES ]] || exit 2
kpackagetool6 -t Plasma/Applet -r "$id"
