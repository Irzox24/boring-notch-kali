# Boring Notch Linux v1.0.0 RC1 — Daily Driver Release Candidate

Standalone GTK 3 / Cairo application using Wayland Layer Shell. This release consolidates the v0.9.5 dashboard, motion, media, FFT, calendar, Shelf, Activity and Settings features and adds a transactional per-user installer, health diagnostics and a safe uninstaller.

**Release status:** RC1. The package and automated tests are validated in the development environment. Native KDE Wayland, live Spotify, Bluetooth, Dolphin drag-and-drop, login persistence and long-running behavior must still be confirmed on the target ROG laptop before calling this a stable final release.

## What is included

- Standalone Wayland layer surface; no Plasma Plasmoid is required by the new application.
- GTK 3 / Cairo rendering, adaptive album palette, morphing transitions and measured FFT spectrum.
- MPRIS media controls, shuffle/repeat readback, progress seek and album artwork.
- Battery/charging state, audio output and volume controls, local iCalendar reader, File Shelf and Activity history.
- Local audio bridge on `127.0.0.1:18742`; no audio is saved to disk or uploaded.
- User-only systemd services, KDE application-menu entry, XDG autostart, settings persistence and `doctor` diagnostics.
- Transactional code update/rollback and uninstaller. Settings, calendar and Shelf data are preserved by default.

## Requirements

- Kali Linux Rolling or another Linux desktop with a Wayland session.
- KDE Plasma / KWin with `zwlr_layer_shell_v1` support.
- GTK 3, Cairo and `gtk-layer-shell` runtime libraries.
- `/usr/bin/python3`, systemd user manager, PipeWire/PulseAudio compatibility (`pactl`, `parec`) and MPRIS D-Bus.
- No compiler, Qt development libraries, `sudo`, APT operation or Plasma restart is required by this installer.

## Install / upgrade

1. Close the running notch with right-click. Do not stop `plasmashell`.
2. Extract the release ZIP and run:

```bash
unzip ~/Downloads/boring-notch-linux-v1.0.0-rc1-installfix.zip -d ~/Projects
cd ~/Projects/boring-notch-linux-v1.0.0-rc1-installfix
bash install.sh
```

The installer uses `~/Projects/boring-notch-linux-v0.5-alpha` when that existing installation is present, preserving the path referenced by earlier service files. On a fresh system it uses `~/.local/opt/boring-notch-linux`. An explicit target can be supplied with `bash install.sh --target /absolute/path`.

Installer revision 1 verifies all 15 runtime file hashes from the actual v0.9.5 updater. The seven distribution-only helpers may be missing or from earlier releases. Any existing files replaced or retired are backed up with their actual hashes, and rollback restores their original contents. The installer installs the RC1 code, configures the independent audio bridge and user services, then starts the UI when run from a KDE Wayland session. It refuses unknown installations, changed runtime files and non-regular files in the affected paths. No user settings, calendar or Shelf data are overwritten.

For a code-only staging install without changing services or starting the UI:

```bash
bash install.sh --no-services --no-start
```

## Verify the installation

From the installed application directory (normally `~/Projects/boring-notch-linux-v0.5-alpha`):

```bash
bash run.sh --version
bash run.sh --check
bash manage.sh doctor
bash manage.sh status
```

`doctor` is read-only. It reports Wayland, GTK/Cairo/Layer Shell, systemd user manager, managed integration, bridge HTTP health and UI process status. `DOCTOR_RESULT: PASS` confirms the independent audio bridge and required runtime checks; a stopped UI is reported separately.

Useful commands:

```bash
bash manage.sh start
bash manage.sh stop
bash manage.sh status
bash manage.sh logs
bash manage.sh doctor
```

The systemd user manager owns the standalone audio bridge and UI service. Close the terminal after installation; the application does not depend on the shell remaining open. Right-click exits the UI normally. Start-at-login is controlled by the Settings page.

## Rollback

Close the UI first, then from the extracted RC1 release directory:

```bash
bash rollback.sh --target ~/Projects/boring-notch-linux-v0.5-alpha
```

Rollback restores the exact files present before this installation, including legacy distribution helpers when present. It does not remove or rewrite user settings, Shelf, calendar, service units or autostart. Continue using the existing `manage.sh` after rollback.

## Uninstall

Default uninstaller removes the standalone service integration and application code while preserving user settings, calendar and Shelf data:

```bash
bash uninstall.sh --target ~/Projects/boring-notch-linux-v0.5-alpha
```

If you only want to remove system integration but keep the application source files:

```bash
bash uninstall.sh --keep-code --target ~/Projects/boring-notch-linux-v0.5-alpha
```

To also delete Boring Notch settings, local calendar and Shelf data, explicitly request a purge. Interactive use asks you to type `DELETE`:

```bash
bash uninstall.sh --purge-data --target ~/Projects/boring-notch-linux-v0.5-alpha
```

For scripted use, `--yes` confirms the destructive data purge. The uninstaller restores pre-install service/autostart snapshots. It removes a restored legacy launcher or audio unit only when its content points into the application directory being removed. A legacy KDE Plasmoid backend located elsewhere is not removed automatically.

## Data locations

- Settings and calendar: `${XDG_CONFIG_HOME:-~/.config}/boring-notch/`
- Shelf: `${XDG_STATE_HOME:-~/.local/state}/boring-notch/shelf.json`
- User systemd units: `${XDG_CONFIG_HOME:-~/.config}/systemd/user/`
- Activity is held in memory; no third-party notification interception is performed.

Uninstall preserves these data locations unless `--purge-data` is explicitly requested.

## Automated verification

- 109 unit tests passed: v0.9.5 feature regressions, transactional install/rollback/uninstall, data-preservation and health-diagnostics tests. One exact-v0.9.5 migration test uses `BN_BASELINE_DIR` pointing to an extracted v0.9.5 source tree.
- 14 independent audio-bridge checks passed, including FFT localization, Bluetooth monitor simulation, MPRIS metadata, default-sink recovery, no microphone fallback and graceful shutdown.
- Service doctor tests use isolated systemd/Wayland fixtures; service migration/restore tests use a fake systemctl and temporary user paths. Generated user service units passed `systemd-analyze verify`, and a fresh install/version/uninstall smoke test passed.
- GTK/Xvfb rendering, idle scheduling, real input-region, hover/pin/collapse and cross-process DnD tests. The virtual GTK render measured 160 frames in 2.702 s (59.2 FPS); this is not a measurement on the target Wayland laptop.
- Bridge tests use synthetic PCM and simulated MPRIS/output devices with a real local HTTP handler.

The automated GTK/Xvfb tests do not substitute for testing the real KWin Wayland compositor, live Spotify session, Bluetooth output or login/logout on the target laptop. The old KDE Plasmoid should not be removed until `manage.sh doctor` passes and the standalone audio bridge has been observed working after a fresh login.

## Known boundaries

- No compositor blur API is forced; the surface uses GTK/Cairo transparency and KWin layer-shell behavior.
- Desktop Activity covers Boring Notch's own power/audio events, not notifications from WhatsApp, LINE or arbitrary apps.
- Calendar supports the bounded local `.ics` subset described by the parser; recurring events are surfaced as unsupported.
- Changing the default audio sink does not guarantee that every player migrates an already-open playback stream immediately.
- Existing unrelated Plasma shutdown crashes are not claimed to be fixed by this application release.
