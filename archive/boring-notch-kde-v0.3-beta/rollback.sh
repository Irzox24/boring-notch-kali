#!/usr/bin/env bash
set -euo pipefail
appdir="${XDG_DATA_HOME:-$HOME/.local/share}/plasma/plasmoids/io.boringnotch.kde"
backupdir="${XDG_DATA_HOME:-$HOME/.local/share}/boring-notch-kde/backups"
backup="$(python3 - "$backupdir" <<'PY'
import json, sys
from pathlib import Path
base=Path(sys.argv[1])
if base.is_dir():
    for p in sorted(base.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            m=json.loads((p/'metadata.json').read_text())
            if m['KPlugin']['Id']=='io.boringnotch.kde' and m['KPlugin']['Version']=='0.2.0' and (p/'contents/ui/main.qml').is_file():
                print(p)
                break
        except (OSError, KeyError, ValueError, TypeError):
            continue
PY
)"
if [[ -z "$backup" || ! -d "$appdir" ]]; then
    echo "No usable v0.2 backup or installed widget found. Nothing changed." >&2
    exit 1
fi
stage="$(mktemp -d "${appdir}.restore.XXXXXX")"
trap 'rm -rf -- "$stage"' EXIT
cp -a -- "$backup/." "$stage/"
saved="$backupdir/rollback-$(date +%Y%m%d-%H%M%S)-$$"
mv -- "$appdir" "$saved"
if ! mv -- "$stage" "$appdir"; then
    mv -- "$saved" "$appdir"
    exit 1
fi
systemctl --user restart boring-notch-audio.service
printf 'Restored v0.2. Current version saved to %s\n' "$saved"
printf 'Save work and reload Plasma: systemctl --user restart plasma-plasmashell.service\n'
