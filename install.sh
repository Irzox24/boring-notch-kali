#!/usr/bin/env bash
# From a fresh clone, register the v1.0.0 tree with the current user's systemd instance.
set -euo pipefail
cd -- "$(dirname -- "$0")/app"
export PYTHONDONTWRITEBYTECODE=1
case "${1:-}" in
  ""|--dry-run) ;;
  *) echo "Usage: bash install.sh [--dry-run]" >&2; exit 2 ;;
esac
if (( EUID == 0 )) || [[ ${XDG_SESSION_TYPE:-} != wayland || -z ${WAYLAND_DISPLAY:-} ]]; then
  echo "Use a regular user terminal inside your Plasma Wayland session." >&2
  exit 1
fi
for tool in curl pactl parec systemctl busctl; do
  command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 1; }
done
/usr/bin/python3 - <<'PY'
import hashlib, json, sys
from pathlib import Path
if sys.version_info < (3, 10):
    raise SystemExit("Python 3.10+ required")
for name, expected in json.loads(Path("manifest.json").read_text())["files"].items():
    f = Path(name)
    if f.name != name or f.is_symlink() or not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest() != expected:
        raise SystemExit(f"v1.0.0 file mismatch: {name}")
print("v1.0.0 files verified")
PY
bash run.sh --check
pactl info >/dev/null
systemctl --user show-environment >/dev/null
/usr/bin/python3 - <<'PY'
import service_manager as sm
if sm.marker().exists():
    try:
        sm.read_mark(sm.HERE)
    except ValueError:
        raise SystemExit("A different Boring Notch installation is managed already. No files changed.")
    print("This copy is already managed.")
    raise SystemExit(0)
if any(p.exists() or p.is_symlink() for p in sm.paths().values()) or sm.active(sm.AUDIO) or sm.active(sm.UI):
    raise SystemExit("Existing Boring Notch integration detected. Keep the existing installation or remove it with its own manager first.")
PY
if [[ ${1:-} == --dry-run ]]; then echo "Preflight passed. No services changed."; exit 0; fi
bash manage.sh install
bash manage.sh start
sleep 2
systemctl --user is-active --quiet boring-notch-standalone.service
bash manage.sh doctor
