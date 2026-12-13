#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd -P)
target=$(cd -- "${1:-$HOME/Projects/boring-notch-linux-v0.5-alpha}" && pwd -P)
[[ -f "$target/.v0.5.2-backup-path" ]] || { echo 'No update backup found.'; exit 1; }
backup=$(cat "$target/.v0.5.2-backup-path")
case "$backup" in "$target"/.v0.5.2-backup.*) ;; *) echo 'Invalid backup path.'; exit 1;; esac
[[ -f "$backup/notch.py" && -f "$backup/media.py" && -f "$backup/version" ]] || { echo 'Incomplete backup.'; exit 1; }
if ! cmp -s "$here/notch.py" "$target/notch.py" || ! cmp -s "$here/media.py" "$target/media.py" || ! cmp -s "$here/motion.py" "$target/motion.py"; then
    echo 'Current files differ from v0.5.2; no changes.'; exit 1
fi
for p in /proc/[0-9]*; do
    [[ $(readlink "$p/cwd" 2>/dev/null || true) == "$target" ]] || continue
    cmd=$(tr '\0' ' ' < "$p/cmdline" 2>/dev/null || true)
    if [[ "$cmd" == *'notch.py'* && "$cmd" == *'python'* ]]; then echo 'Close notch before rollback.'; exit 1; fi
done
cp -p "$backup/notch.py" "$backup/media.py" "$target/"
if [[ -f "$backup/motion.py" ]]; then cp -p "$backup/motion.py" "$target/"; else rm -f -- "$target/motion.py"; fi
rm -f -- "$target/.v0.5.2-backup-path"
echo "ROLLBACK_OK: restored v$(cat "$backup/version")"
