#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd -P)
archives=${1:-$HOME/Downloads}
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
for name in v0.5-alpha v0.5.1-smooth v0.5.2-motion v0.6-dashboard; do
    orig="boring-notch-linux-$name"
    unzip -q "$archives/$orig.zip" -d "$work"
    # v0.5.1 and v0.5.2 packages have the updated source at the root.
    target="$work/$orig"
    if [[ ! -f "$target/run.sh" ]]; then cp "$here/run.sh" "$target/run.sh"; fi
    before=$(cd "$target" && sha256sum notch.py media.py run.sh; for f in motion.py dashboard.py; do if [[ -f "$f" ]]; then sha256sum "$f"; fi; done)
    bash "$here/update.sh" "$target"
    bash "$here/update.sh" "$target"
    bash "$here/rollback.sh" "$target"
    after=$(cd "$target" && sha256sum notch.py media.py run.sh; for f in motion.py dashboard.py; do if [[ -f "$f" ]]; then sha256sum "$f"; fi; done)
    [[ "$before" == "$after" && ! -e "$target/agenda.py" && ! -e "$target/system_state.py" ]]
    echo "PASS: $name exact restoration"
done
