#!/usr/bin/env bash
set -euo pipefail
target=${1:-$HOME/Projects/boring-notch-linux-v0.5-alpha}
target=$(cd -- "$target" && pwd -P)
if [[ ! -f "$target/.v0.5.1-backup-path" ]]; then echo 'No update backup found.'; exit 1; fi
backup=$(cat "$target/.v0.5.1-backup-path")
case "$backup" in "$target"/.v0.5-alpha-backup.*) ;; *) echo 'Invalid backup path'; exit 1 ;; esac
for p in /proc/[0-9]*; do
    [[ $(readlink "$p/cwd" 2>/dev/null || true) == "$target" ]] || continue
    cmd=$(tr '\0' ' ' < "$p/cmdline" 2>/dev/null || true)
    if [[ "$cmd" == *'python3 -u notch.py '* ]]; then echo 'Close the running notch before rollback.'; exit 1; fi
done
cp -p "$backup/notch.py" "$backup/media.py" "$target/"
rm -f -- "$target/motion.py" "$target/.v0.5.1-backup-path"
echo 'ROLLBACK_OK: restored v0.5 Alpha'
