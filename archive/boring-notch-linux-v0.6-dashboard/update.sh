#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd -P)
target=$(cd -- "${1:-$HOME/Projects/boring-notch-linux-v0.5-alpha}" && pwd -P)
[[ "$target" != "$here" && -f "$target/run.sh" && -f "$target/notch.py" && -f "$target/media.py" ]] || { echo 'Invalid target.'; exit 1; }
files=(notch.py media.py motion.py dashboard.py)
for p in /proc/[0-9]*; do
    [[ $(readlink "$p/cwd" 2>/dev/null || true) == "$target" ]] || continue
    cmd=$(tr '\0' ' ' < "$p/cmdline" 2>/dev/null || true)
    if [[ "$cmd" == *'notch.py'* && "$cmd" == *'python'* ]]; then echo 'Close the running notch first.'; exit 1; fi
done
same=true
for f in "${files[@]}"; do cmp -s "$here/$f" "$target/$f" || same=false; done
if $same; then echo 'UPDATE_OK: v0.6 already installed'; exit 0; fi
[[ ! -e "$target/.v0.6-backup-path" && ! -e "$target/dashboard.py" ]] || { echo 'Existing dashboard or backup marker; no files changed.'; exit 1; }
if [[ -f "$target/motion.py" ]] && (cd "$target" && sha256sum -c --status <<'SUM'
158a3fe41c721e94c0fadcc3263dc2191d93bd349cdf6c3b6bb3f5c785a63e20  notch.py
f3214cbdc9e93bc9aa7a61b6b15eb2dc542567c4d421fbc7edbaa5bbab0a5177  motion.py
a8dce80a57f15301c43f68828534bab9c5b2a5b837e6d40f9e359b4ab630197e  media.py
SUM
); then version=0.5.2
elif [[ -f "$target/motion.py" ]] && (cd "$target" && sha256sum -c --status <<'SUM'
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
else echo 'Unknown or modified source. No files changed; run new package independently instead.'; exit 1; fi
backup=$(mktemp -d "$target/.v0.6-backup.XXXXXXXX")
for f in "${files[@]}"; do if [[ -f "$target/$f" ]]; then cp -p -- "$target/$f" "$backup/"; fi; done
printf '%s\n' "$version" > "$backup/version"
(cd "$backup" && sha256sum -- *.py > SHA256SUMS)
restore_on_error() {
    trap - ERR
    for f in "${files[@]}"; do if [[ -f "$backup/$f" ]]; then cp -p -- "$backup/$f" "$target/"; else rm -f -- "$target/$f"; fi; done
    rm -f -- "$target/.v0.6-backup-path"
    echo "Update failed; previous source restored. Backup: $backup" >&2
}
trap restore_on_error ERR
for f in "${files[@]}"; do cp -p -- "$here/$f" "$target/"; done
(cd "$target" && /usr/bin/python3 -m py_compile "${files[@]}")
printf '%s\n' "$backup" > "$target/.v0.6-backup-path"
trap - ERR
echo 'UPDATE_OK: v0.6 Dashboard'
echo "Previous version: $version; backup: $backup"
echo 'Existing run.sh and autostart path preserved. No Plasma or audio service changes.'
