#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/app"
umask 022
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:../tests HOME="$tmp" XDG_CONFIG_HOME="$tmp/config" XDG_DATA_HOME="$tmp/data" XDG_STATE_HOME="$tmp/state" XDG_CACHE_HOME="$tmp/cache"
export BN_PORT=19764 GDK_BACKEND=x11
python3 -m unittest test_dashboard test_doctor test_media test_artwork test_motion test_notch_motion test_polish test_services test_settings test_shelf test_sync test_system test_native test_release test_rc3 test_activity test_inbox test_song_alerts test_hud test_idle_logo test_playback test_render_motion test_backend_efficiency test_lyrics_text test_lyrics test_lyrics_online
dbus-run-session -- env BN_PRIVATE_BUS=yes python3 ../tests/test_mpris_session.py
python3 ../tests/test_bridge.py
for test in test_idle test_ui_system test_version_ui test_focus_ui test_strip_ui test_media_ui test_activity_ui test_inbox_ui test_hud_ui test_idle_logo_ui test_playback_ui check_idle_pixels test_smooth_ui test_lyrics_auto_ui test_runtime; do
    xvfb-run -a python3 "../tests/$test.py"
done
