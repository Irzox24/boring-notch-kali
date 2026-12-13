#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd -P)
target=$(cd -- "${1:-$HOME/Projects/boring-notch-linux-v0.5-alpha}" && pwd -P)
[[ "$target" != "$here" && -f "$target/run.sh" && -f "$target/notch.py" && -f "$target/media.py" ]] || { echo 'Invalid target.'; exit 1; }
for p in /proc/[0-9]*; do
    [[ $(readlink "$p/cwd" 2>/dev/null || true) == "$target" ]] || continue
    cmd=$(tr '\0' ' ' < "$p/cmdline" 2>/dev/null || true)
    if [[ "$cmd" == *'notch.py'* && "$cmd" == *'python'* ]]; then
        echo 'Close the running notch (right-click), then retry.'; exit 1
    fi
done
if cmp -s "$here/notch.py" "$target/notch.py" && cmp -s "$here/media.py" "$target/media.py" && cmp -s "$here/motion.py" "$target/motion.py"; then
    echo 'UPDATE_OK: v0.5.2 already installed'; exit 0
fi
if [[ -e "$target/.v0.5.2-backup-path" ]]; then echo 'Previous v0.5.2 backup marker exists; do not overwrite.'; exit 1; fi
if [[ -f "$target/motion.py" ]] && (cd "$target" && sha256sum -c --status <<'SUM'
be734ed61379960d4a836fc05d406344374bff0f1c0b199f48b56d4afbf05819  notch.py
7ca3171b9af63bdee36d9904c27e8158aa463416501829cfd44083b18f8fc21f  motion.py
a8dce80a57f15301c43f68828534bab9c5b2a5b837e6d40f9e359b4ab630197e  media.py
SUM
); then version=0.5.1
elif [[ ! -e "$target/motion.py" ]] && (cd "$target" && sha256sum -c --status <<'SUM'
b5f8c5c64878733f2c6916114ca4015c2c0d1253f285ea5fa40e71c4a5311b35  notch.py
7f1027610be86506ad0f33c11d2140c13d08d283d830cfbbd4018a57f939bffd  media.py
SUM
); then version=0.5
else echo 'Target source differs from known releases. No files changed; use run.sh in this new directory independently.'; exit 1; fi
backup=$(mktemp -d "$target/.v0.5.2-backup.XXXXXXXX")
cp -p "$target/notch.py" "$target/media.py" "$backup/"
if [[ -f "$target/motion.py" ]]; then cp -p "$target/motion.py" "$backup/"; fi
printf '%s\n' "$version" > "$backup/version"
restore_on_error() {
    cp -p "$backup/notch.py" "$backup/media.py" "$target/"
    if [[ -f "$backup/motion.py" ]]; then cp -p "$backup/motion.py" "$target/"; else rm -f -- "$target/motion.py"; fi
    rm -f -- "$target/.v0.5.2-backup-path"
    echo "Update failed; prior files restored. Backup: $backup" >&2
}
trap restore_on_error ERR
cp -p "$here/notch.py" "$here/media.py" "$here/motion.py" "$target/"
(cd "$target" && /usr/bin/python3 -m py_compile notch.py media.py motion.py)
printf '%s\n' "$backup" > "$target/.v0.5.2-backup-path"
trap - ERR
echo 'UPDATE_OK: v0.5.2 Motion Engine'
echo "Previous version: $version; backup: $backup"
echo 'Existing run.sh and autostart path preserved; no Plasma or audio service changes.'
