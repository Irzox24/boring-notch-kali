# Boring Notch Linux v0.9.5 - Visual Polish & Performance

Continuation of the exact v0.9 GTK3/Cairo standalone Wayland release. No sudo, new packages, KDE restart or driver changes. Existing media, audio, calendar, Shelf, Activity and Settings interfaces and the v0.9 managed service configuration remain compatible.

## What changed

- Adaptive pastel accent extracted from a bounded RGB(A) sample of the actual decoded album artwork. Used by the real FFT spectrum and progress bar, with a neutral fallback for missing or grayscale artwork. Existing Spotify shuffle/repeat and battery state colors remain semantic.
- Quintic easing for open, close and announcement transitions, preserving existing 360/290 ms timings, interruption continuity and reduced-motion settings.
- Slimmer centered bars and adjusted release smoothing (73 ms versus 55 ms); still driven by measured FFT, not simulated animation in normal use.
- Static Cairo layers are keyed separately. Media progress is painted dynamically, and static time text updates at second resolution. Compact mode no longer invalidates its text cache merely because the track position changed.
- Idle GUI processing switches from the GTK frame clock to a 100 ms GLib timer when no visible motion is needed. Frame clock resumes for pending hover/close, motion transitions or live visible audio. The backend's existing audio polling and capture behavior is unchanged.
- Charging, power and audio-output Activity banners include detail text and event-specific glyphs; charging animation is triggered by a real detected transition, not by a fake battery percentage. Existing Activity history and desktop notification preference retained.

## Update

Close any running standalone notch first. If v0.9 managed services are configured:

```bash
cd ~/Projects/boring-notch-linux-v0.5-alpha
bash manage.sh stop
```

For previous manual/nohup launches, close with right-click, or use the exact prior command-line pattern:

```bash
pkill -TERM -u "$(id -u)" -f '^/usr/bin/python3 -u notch\.py( |$)' || true
```

If the updater still reports an active UI, inspect `pgrep -af 'notch\.py'` rather than terminating unrelated Python processes. Do not stop plasmashell.

From the extracted v0.9.5 release:

```bash
bash update.sh
```

The updater verifies known source hashes (v0.7, v0.7.1, v0.8 or v0.9), backs up the existing source and refuses unknown, modified or running installations. The original destination remains `~/Projects/boring-notch-linux-v0.5-alpha`. Optional destination argument accepted by update.sh and rollback.sh. It does not overwrite settings, shelf references, local calendar, systemd units or login entries. The managed service marker is preserved. The previous v0.9 backup is separate from this release's backup.

Expected: `UPDATE_OK: v0.9.5 Visual Polish & Performance`.

```bash
cd ~/Projects/boring-notch-linux-v0.5-alpha
bash run.sh --version
bash run.sh --check
```

If preflight succeeds, start using existing managed services:

```bash
bash manage.sh start
bash manage.sh status
```

If v0.9 service migration has never been performed, `bash manage.sh install` is the optional first step before `start`. This migration verifies its recognized legacy files and backs up previous unit and login configuration; see README-v0.9.md for background. Alternatively retain the old manual `nohup bash run.sh --edge` launch without migration. Do not run both managed and manual launchers. Do not uninstall the legacy KDE applet until the independent audio bridge is verified. Remove only the visible panel widget via KDE Edit Mode if desired; avoid old installers after successful service migration.

## Rollback

Stop the UI, then execute `bash rollback.sh` from the extracted v0.9.5 directory. A rollback to v0.9 preserves installed managed service files and the migration marker; simply start using `manage.sh start` afterward. If returning to a pre-v0.9 base after a new service migration, the updater first requires `manage.sh restore` from the installed directory. Keep backups if any verification fails. Settings and user data are not removed.

## Tests and known boundaries

- 94 unit tests passed, including all previous archive update/rollback checks, managed v0.9 rollback, palette extraction, easing and earlier features. The system service tests use fake systemctl and temporary configuration.
- 14 independent bridge checks passed, using synthetic PCM and simulated media/output devices, with a real local HTTP handler.
- Real GTK/Xvfb: 161 rendered frames in 2.702 s (59.6 FPS), 39 intermediate morph frames, 67 announcement frames, 3 static layer builds. Synthetic media and spectrum input.
- Idle GTK fixture: 9 processing ticks and 1 draw during initial 850 ms; frame clock resumed on changing live input, charging banner animated and expired, frame clock detached afterward. This is not a measurement of actual battery life or total CPU consumption.
- Real X11 GTK input region, hover, pin, collapse, normal exit, cross-process drag/drop, and fixture controls/settings tests passed. Preview PNGs are direct Cairo renders using synthetic track/calendar/system data and fixture album art.
- Actual KDE Wayland FPS, real Spotify/Bluetooth behavior, Dolphin DnD, live service migration, login persistence and actual charging events require testing on the user's machine. No claim that prior unrelated Plasma crashes are fixed. No compositor blur, external notification interception, or full recurring calendar support added in this release.

To repeat tests in an isolated development environment with previous ZIPs and Xvfb, set XDG_CONFIG_HOME, XDG_STATE_HOME, XDG_DATA_HOME to temporary directories and BN_PREVIOUS_ZIPS to the archive folder. Run:

```bash
/usr/bin/python3 -m unittest test_dashboard test_media test_motion test_notch_motion test_sync test_system test_shelf test_update test_settings test_services test_polish -v
xvfb-run -a /usr/bin/python3 test_render.py
xvfb-run -a /usr/bin/python3 test_idle.py
xvfb-run -a /usr/bin/python3 test_runtime.py
xvfb-run -a /usr/bin/python3 test_ui_system.py
xvfb-run -a /usr/bin/python3 test_dnd_runtime.py
```

Run `test_bridge.py` only when no production bridge is using 127.0.0.1:18742. Test logs and actual fixture renders are included.
