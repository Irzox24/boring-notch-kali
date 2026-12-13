#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
for tool in kpackagetool6 python3 pactl parec busctl systemctl; do
    command -v "$tool" >/dev/null || { echo "Missing required command: $tool" >&2; exit 1; }
done
systemctl --user show-environment >/dev/null
appdir="${XDG_DATA_HOME:-$HOME/.local/share}/plasma/plasmoids/io.boringnotch.kde"
configdir="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
backupdir="${XDG_DATA_HOME:-$HOME/.local/share}/boring-notch-kde/backups"
if [[ -d "$appdir" ]]; then
    mkdir -p "$backupdir"
    backup="$backupdir/$(date +%Y%m%d-%H%M%S)-$$"
    cp -a -- "$appdir" "$backup"
    echo "Previous widget backed up to: $backup"
    kpackagetool6 -t Plasma/Applet -u ./boring-notch-kde-v0.3-beta.plasmoid
else
    kpackagetool6 -t Plasma/Applet -i ./boring-notch-kde-v0.3-beta.plasmoid
fi
mkdir -p "$configdir"
# Escape percent and backslash for systemd's ExecStart parser.
backend="$appdir/contents/backend/audio_bridge.py"
backend="${backend//%/%%}"
backend="${backend//\\/\\\\}"
backend="${backend//\"/\\\"}"
cat > "$configdir/boring-notch-audio.service" <<EOF
[Unit]
Description=Boring Notch KDE local audio spectrum bridge

[Service]
Type=simple
ExecStart=/usr/bin/python3 -u "$backend"
Restart=on-failure
RestartSec=2

[Install]
WantedBy=default.target
EOF
systemctl --user daemon-reload
if [[ "${1:-}" == "--autostart" ]]; then
    systemctl --user enable boring-notch-audio.service
fi
systemctl --user restart boring-notch-audio.service
sleep 1
systemctl --user --no-pager status boring-notch-audio.service
printf '\nInstalled. Save your work and restart Plasma if the previous widget is still visible.\n'
printf '  systemctl --user restart plasma-plasmashell.service\n'
