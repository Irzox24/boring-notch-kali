#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd -P)
target=$(cd -- "${1:-$HOME/Projects/boring-notch-linux-v0.5-alpha}" && pwd -P)
[[ -f "$target/.v0.7-backup-path" ]] || { echo 'No v0.7 update backup found.'; exit 1; }
backup=$(cat "$target/.v0.7-backup-path")
case "$backup" in "$target"/.v0.7-backup.*) ;; *) echo 'Invalid backup path.'; exit 1;; esac
[[ -f "$backup/notch.py" && -f "$backup/media.py" && -f "$backup/version" && -f "$backup/SHA256SUMS" ]] || { echo 'Incomplete backup.'; exit 1; }
(cd "$backup" && sha256sum -c --status SHA256SUMS) || { echo 'Backup integrity check failed.'; exit 1; }
files=(notch.py media.py motion.py dashboard.py agenda.py system_state.py)
for f in "${files[@]}"; do cmp -s "$here/$f" "$target/$f" || { echo 'Current source differs from v0.7; no changes.'; exit 1; }; done
for p in /proc/[0-9]*; do
    [[ $(readlink "$p/cwd" 2>/dev/null || true) == "$target" ]] || continue
    cmd=$(tr '\0' ' ' < "$p/cmdline" 2>/dev/null || true)
    if [[ "$cmd" == *'notch.py'* && "$cmd" == *'python'* ]]; then echo 'Close the running notch first.'; exit 1; fi
done
for f in "${files[@]}"; do if [[ -f "$backup/$f" ]]; then cp -p -- "$backup/$f" "$target/"; else rm -f -- "$target/$f"; fi; done
rm -f -- "$target/.v0.7-backup-path"
echo "ROLLBACK_OK: restored v$(cat "$backup/version")"
