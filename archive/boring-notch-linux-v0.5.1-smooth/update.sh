#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd -P)
target=${1:-$HOME/Projects/boring-notch-linux-v0.5-alpha}
target=$(cd -- "$target" && pwd -P)
if [[ "$target" == "$here" ]]; then echo 'Refusing to overwrite the update source.'; exit 1; fi
if [[ ! -f "$target/run.sh" || ! -f "$target/notch.py" || ! -f "$target/media.py" ]]; then
    echo 'Original v0.5 Alpha directory not found.'; exit 1
fi
for p in /proc/[0-9]*; do
    [[ $(readlink "$p/cwd" 2>/dev/null || true) == "$target" ]] || continue
    cmd=$(tr '\0' ' ' < "$p/cmdline" 2>/dev/null || true)
    if [[ "$cmd" == *'python3 -u notch.py '* ]]; then
        echo 'Close the running standalone notch (right-click), then run update.sh again.'; exit 1
    fi
done
if cmp -s "$here/notch.py" "$target/notch.py" && cmp -s "$here/media.py" "$target/media.py" && cmp -s "$here/motion.py" "$target/motion.py"; then
    echo 'v0.5.1 is already installed.'; exit 0
fi
if [[ -e "$target/motion.py" ]] || ! (cd "$target" && sha256sum -c --status <<'SUM'
b5f8c5c64878733f2c6916114ca4015c2c0d1253f285ea5fa40e71c4a5311b35  notch.py
7f1027610be86506ad0f33c11d2140c13d08d283d830cfbbd4018a57f939bffd  media.py
SUM
); then
    echo 'Original source differs from v0.5 Alpha. No files changed. Run this package independently instead.'; exit 1
fi
backup=$(mktemp -d "$target/.v0.5-alpha-backup.XXXXXXXX")
cp -p "$target/notch.py" "$target/media.py" "$backup/"
restore_on_error() {
    cp -p "$backup/notch.py" "$backup/media.py" "$target/"
    rm -f -- "$target/motion.py"
    echo "Update failed; original files restored. Backup: $backup" >&2
}
trap restore_on_error ERR
cp -p "$here/motion.py" "$here/media.py" "$here/notch.py" "$target/"
(cd "$target" && /usr/bin/python3 -m py_compile notch.py media.py motion.py)
trap - ERR
printf '%s\n' "$backup" > "$target/.v0.5.1-backup-path"
echo 'UPDATE_OK: v0.5.1 Smooth Spectrum'
echo "Backup: $backup"
echo 'Existing run.sh and autostart path preserved. No Plasma or audio service changes.'
