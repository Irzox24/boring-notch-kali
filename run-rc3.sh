#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/rc3"
umask 022
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:../tests3 HOME="$tmp" XDG_CONFIG_HOME="$tmp/config" XDG_DATA_HOME="$tmp/data" XDG_STATE_HOME="$tmp/state" XDG_CACHE_HOME="$tmp/cache"
export BN_PORT=19764 GDK_BACKEND=x11
python3 -m unittest test_dashboard test_doctor test_media test_motion test_notch_motion test_polish test_services test_settings test_shelf test_sync test_system test_native test_switch test_rc3
dbus-run-session -- env BN_PRIVATE_BUS=yes python3 ../tests3/test_mpris_session.py
python3 ../tests3/test_bridge.py
for test in test_idle test_ui_system test_version_ui test_focus_ui test_strip_ui test_runtime; do
    xvfb-run -a python3 "../tests3/$test.py"
done
