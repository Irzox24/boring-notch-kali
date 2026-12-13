# Boring Notch Linux v0.8 — File Shelf & Activity

Standalone GTK 3/Cairo + Wayland layer-shell. Continues the exact v0.7 and v0.7.1 releases. Preserves existing media synchronization, measured FFT, motion engine, artwork, calendar, volume/output controls, battery and previous autostart path. No apt, sudo, KDE restart, or new Python packages. The audio bridge from the existing v0.3 KDE package remains required.

## Update (Kali KDE Wayland)
1. Exit standalone notch by right-clicking. If needed, run `pkill -TERM -u "$(id -u)" -f '^/usr/bin/python3 -u notch\.py( |$)'` and verify `pgrep -af '^/usr/bin/python3 -u notch\.py( |$)'` returns nothing.
2. In this extracted directory, run `bash update.sh`. Wait for `UPDATE_OK: v0.8 File Shelf & Activity`. This accepts exact v0.7 or v0.7.1 source; if files differ, it refuses without overwriting them. Optional target: `bash update.sh /absolute/path/to/install`.
3. `cd ~/Projects/boring-notch-linux-v0.5-alpha`; `bash run.sh --version`; `nohup bash run.sh --edge > ~/boring-notch.log 2>&1 < /dev/null &`; `disown`.
4. Do not start multiple instances. The native standalone now holds a single-instance lock in XDG_RUNTIME_DIR; windowed tests bypass it. Existing XDG autostart still points to the original installation directory.

Rollback: close notch and run `bash rollback.sh` from the v0.8 extracted release (same optional target as updater). Source hashes are verified. Returns to the exact previous release, leaving shelf references and previous backups intact. Never uninstall the existing audio bridge until a future standalone audio service is supplied.

## Shelf
- Click folder icon (third tab). Drag local files/folders from Dolphin to notch, even when compact; it opens the Shelf. Drag a row back out to an application supporting file URI drops (copy semantics only). Destination app controls what it does with the URI.
- `Folder` opens the containing directory via xdg-open; does not execute the stored file. X removes only the saved reference. Use arrows for more pages (three rows each, up to 64 references).
- Local file URIs only, no remote URLs, no upload, no copying/moving/deleting originals by Boring Notch. Original files must remain at their recorded paths. References persist locally in `$XDG_STATE_HOME/boring-notch/shelf.json` (default `~/.local/state/boring-notch/shelf.json`, mode 0600 for the JSON file). Stored paths may become stale when files are moved or deleted; remove and re-add as needed.
- GTK3 DnD uses `text/uri-list` and COPY; Wayland cross-toolkit transfer from Dolphin to the layer surface must still be verified on real KDE. Drag-and-drop was tested with two separate GTK processes under Xvfb/X11.

## Activity and notifications
- Bell icon (fourth tab): history of up to 30 local events during the current process, including power connection/disconnection, low battery crossing 15%, default audio output changes, shelf updates. Initial observation does not emit an alert. Clear only clears local history; next/previous pages browse it. Compact notch shows a short banner for events occurring while closed.
- Optional desktop notifications for these own events: start with `bash run.sh --edge --desktop-notifications` (stop any existing instance first). Sends via notify-send if installed or freedesktop Notifications D-Bus otherwise. Default is local history only, to avoid duplicate system alerts. This does not intercept, replace, or display other applications' notifications. Native KDE notification delivery has not been tested here.
- External tasks run on a background worker, not the render loop. No new data capture beyond the existing audio bridge.

## Tests and limitations
74 unit tests (55 previous + 16 shelf/activity + 3 installer tests). Installer test verifies both actual older archives and rollback. Four GTK/Xvfb integration scripts: test_ui_system.py, test_runtime.py, test_render.py, test_dnd_runtime.py. Drag test uses actual XTest mouse events and verifies URI transfer both ways plus reference removal while preserving original bytes. Render test uses simulated spectrum; achieved ~59.6 FPS in this environment. Logs included. PNG previews are rendered from source with synthetic fixture data. Native KWin/Wayland, actual Dolphin transfer, live Spotify, and desktop notification delivery are not yet tested. Existing KDE shutdown crashes are not proven fixed. Calendar .ics recurrence limitations and current playback stream migration limitations remain unchanged from v0.7.

To rerun unit tests (without touching real shelf data):
```
BN_PREVIOUS_ZIPS="$HOME/Downloads" /usr/bin/python3 -m unittest test_dashboard test_media test_motion test_notch_motion test_sync test_system test_shelf test_update -v
```
The archive-based test is skipped if previous release archives are unavailable. GTK tests require a separate Xvfb test environment, not additional packages on the user's Kali. `test_drag_peer.py` is a fixture, not an application to launch manually. For media diagnostic use the preserved `diagnose.sh` from v0.7.1.

## Next milestone
v0.9: independent audio backend, managed user service, native settings and installation. This release keeps the previous launcher path and does not make system service changes.
