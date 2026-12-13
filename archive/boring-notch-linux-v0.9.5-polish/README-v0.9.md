# Boring Notch Linux v0.9 - Settings & Services

Standalone GTK3/Cairo / Wayland layer-shell. Based on the exact v0.8 release; preserves the v0.7.1 media synchronization, measured FFT, motion engine, artwork, calendar, audio controls, battery, Shelf and Activity. No sudo, apt, new Python packages or Plasma restart.

## 1. Update the existing installation

Close every standalone notch (right-click). If necessary:

```bash
pkill -TERM -u "$(id -u)" -f '^/usr/bin/python3 -u notch\.py( |$)' || true
```

From this extracted release:

```bash
bash update.sh
```

It accepts exact v0.7, v0.7.1 or v0.8 release source, backs up verified source files, and refuses a modified/unknown installation. The default destination remains `~/Projects/boring-notch-linux-v0.5-alpha`, so previous settings and path references are not lost. An optional absolute destination can be passed to `update.sh` and `rollback.sh`.

Wait for `UPDATE_OK: v0.9 Settings & Services` (or `v0.9 already installed`). Then:

```bash
cd ~/Projects/boring-notch-linux-v0.5-alpha
bash run.sh --version
bash run.sh --check
```

Expected: version `v0.9 Settings & Services` and `PREFLIGHT_OK` in a real KDE Wayland session. Do not proceed if preflight fails.

## 2. Migrate user services (optional, recommended)

From the existing installation directory, while notch is closed:

```bash
bash manage.sh install
bash manage.sh start
bash manage.sh status
```

The first command saves the recognized legacy audio unit and autostart entry (including original bytes/modes) in `~/.config/boring-notch/service-install.json` (or XDG_CONFIG_HOME). It then stops the previous audio unit, changes its ExecStart to the independent copy of `audio_bridge.py` in the standalone installation, writes a dedicated standalone UI unit and a KDE application-menu launcher, replaces the old autostart entry, reloads user units, and checks the local bridge response. On failure it attempts automatic restoration. Unknown existing files or symlinks are refused, not overwritten. Existing audio-unit enablement is not changed. There is no system-wide installation.

Expected `SERVICE_INSTALL_OK: independent audio bridge ready`. `manage.sh start` requests startup (not a proof of successful GUI initialization). `manage.sh status` and `manage.sh logs` verify the running services. Close the terminal freely; systemd supervises the GUI. Right-click closes normally without restart. Crash restart is limited; login launcher is separate from the service. The application can also be opened from KDE's application menu (Boring Notch Linux). Its settings determine whether the autostart launcher starts the UI at login. Do not enable a second independent autostart entry.

```bash
bash manage.sh stop
bash manage.sh start
bash manage.sh logs
```

`stop` stops only the UI. The audio bridge remains available, but it stops capturing when audio requests expire. The previous KDE widget may also continue requesting data if it is still active. It no longer owns the backend after successful migration. The service remains on loopback TCP 18742 and uses only the default playback sink's `.monitor` source, never a microphone fallback. No audio is written to disk or uploaded by the bridge. Same version 0.2.0 HTTP contract as earlier releases.

If you skip service migration, the old bridge and previous nohup/autostart setup still work. The managed Start at login setting will be disabled until migration. Do not remove the legacy package until the independent backend is verified. You may remove just the legacy panel widget using KDE Edit Mode once the standalone version is working; a Plasma restart is not part of this procedure. Avoid the older KDE installer/rollback scripts once service migration is active because those scripts can replace the shared service unit.

## 3. Settings

Open the notch, then click the sliders icon (fifth tab). Settings are saved atomically at `$XDG_CONFIG_HOME/boring-notch/settings.json` (default `~/.config/boring-notch/settings.json`, mode 0600).

- Hover to expand: toggle auto-open. Click to pin/open when disabled. Drag-to-Shelf still works.
- Show compact title: show track title all the time instead of only on track changes.
- Reduce motion: shorten open/close and banner transitions to about 100 ms (normal: 360/290 ms).
- Spectrum sensitivity: Low / Normal / High (0.70 / 1.00 / 1.35 display gain, clamped to 1.0). No synthetic audio or alteration to playback volume.
- Desktop alerts: own Activity events only (not other apps' notifications). The explicit `--desktop-notifications` CLI flag overrides the saved off setting.
- Start at login: controls the managed XDG autostart launcher, not the old manual launcher. Applies next login, not immediate stop. Reset defaults restores all six values, including login on.

Preferences apply immediately and persist. Windowed test mode uses in-memory preferences, not real settings. Existing shelf and agenda files remain untouched. Preview PNGs use fixture data, not live KDE data.

## 4. Rollback

If migration succeeded, first from the installed directory:

```bash
bash manage.sh stop
bash manage.sh restore
```

Wait for `SERVICE_RESTORE_OK`. This restores the old audio unit, original autostart entry and previous running/stopped audio state; removes the newly added UI unit and menu entry. It does not delete settings, shelf, agenda or user files. If restore detects unexpected manual changes it refuses and retains the backup. If migration itself fails and automatic restore is incomplete, keep the backup and inspect `SERVICE_ERROR` before trying anything else.

If you also wish to revert application code, close any running standalone UI and return to this extracted release:

```bash
bash rollback.sh
```

`ROLLBACK_OK: v0.x` confirms restoration to the exact earlier code. Rollback refuses while the service migration marker exists for the same installation. If the old code is restored, start it using your previous `nohup bash run.sh --edge` launcher.

## 5. Test results and boundaries

- 88 unit tests passed, including actual earlier release archive update/rollback checks and settings validation/persistence. The service migration/restore tests use a fake systemctl and isolated temporary files.
- 14 bridge checks passed (real HTTP and FFT, simulated PCM and system commands; default sink switch, no microphone fallback, graceful shutdown).
- `systemd-analyze verify` returned 0 for generated units. This validates unit syntax; no live KDE user session migration was performed here.
- GTK/Xvfb tests passed for rendered settings, actual clicks, media/audio dispatch with fixtures, morph/pin/click-through, and real cross-process drag/drop using XTest. The render test recorded 58.1 FPS (157 frames / 2.702 s), with synthetic measured-spectrum input. Test logs included.
- Native KDE Wayland user service startup, logout/login, actual Spotify, Bluetooth, and Dolphin DnD still require verification on the user's machine. Existing Plasma shutdown crash has not been proven fixed. Calendar recurrence and playback-stream migration limitations from v0.7 remain. Activity does not intercept third-party desktop notifications. This is not yet the stable v1.0 release.

Rerun in a separate test environment with Xvfb and the previous release ZIPs available, with XDG_CONFIG_HOME, XDG_STATE_HOME and XDG_DATA_HOME set to temporary locations:

```bash
BN_PREVIOUS_ZIPS="$HOME/Downloads" /usr/bin/python3 -m unittest test_dashboard test_media test_motion test_notch_motion test_sync test_system test_shelf test_update test_settings test_services -v
/usr/bin/python3 test_bridge.py  # fixture binds port 18742; only run if no real bridge is listening
xvfb-run -a /usr/bin/python3 test_ui_system.py
xvfb-run -a /usr/bin/python3 test_render.py
xvfb-run -a /usr/bin/python3 test_runtime.py
xvfb-run -a /usr/bin/python3 test_dnd_runtime.py
```

Next milestone: v0.9.5 Visual Polish & Performance, then v1.0 only after native Wayland regression testing.
