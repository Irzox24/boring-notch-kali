#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
id=io.boringnotch.kde.paneltest
appdir="${XDG_DATA_HOME:-$HOME/.local/share}/plasma/plasmoids/$id"
config="${XDG_CONFIG_HOME:-$HOME/.config}/plasma-org.kde.plasma.desktop-appletsrc"
backupdir="$HOME/boring-notch-panel-backups"
command -v kpackagetool6 >/dev/null
if [[ -e "$appdir" ]]; then
    echo 'Panel test package already exists. Do not update while it may be loaded.' >&2
    exit 2
fi
if [[ ! -f "$config" ]]; then
    echo 'Plasma configuration not found; no changes made.' >&2
    exit 2
fi
mkdir -p "$backupdir"
backup="$backupdir/applets-$(date +%Y%m%d-%H%M%S)-$$.conf"
cp -a -- "$config" "$backup"
printf 'Saved Plasma layout: %s\n' "$backup"
date --iso-8601=seconds > panel-test-start.txt
kpackagetool6 -t Plasma/Applet -i "$PWD/panel-test.plasmoid"
printf '%s\n' 'Installed separate candidate only. No service restarted.' 'Add Boring Notch KDE - PANEL TEST manually, temporarily, next to the existing widget.' 'Never add TRACE (windowed only) to a live panel.'
