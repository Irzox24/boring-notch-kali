# Boring Notch Linux v0.6 — Dashboard Edition

Standalone GTK 3/Cairo, native Wayland Layer Shell. Continuation of v0.5.2 Motion Engine; no Plasma applet or Qt development package required. Reference: the supplied macOS screenshots and recording. This is an independent implementation, not the original macOS binary.

## New layout

- Compact: 260 x 30 logical pixels, cover at left, small measured spectrum at right. Track-change banner: 352 px for 2.6 seconds. Optional `--always-title`.
- Expanded: 600 x 190, rounded black shape. Left: 102 px album cover; middle: track, artist, narrow live FFT bars, clickable progress bar and previous/play-pause/next; right: local week strip and calendar connection status. Top: power percentage, charging indicator, close button. Date changes automatically; a missing battery is shown as unknown, not 100%.
- Battery is read from the Linux power_supply sysfs interface every 5 seconds. On machines with multiple batteries, the first valid system battery is displayed. No system settings are changed.
- Calendar uses local system date, Monday to Sunday. No agenda service is connected yet, so it explicitly says Calendar not connected. Home glyph is a selected-view indicator, not a new menu; file shelf and event integration are not part of this release.
- Seek calls MPRIS SetPosition only for a matching player and current track ID when CanSeek is true. Unsupported players may not seek. Shuffle, repeat, and output-device controls are not yet implemented.
- Maintains 360/290 ms expand/collapse, frame-clock animation, interpolated real FFT, artwork transform, track banner, hover delay, pin and input-region morph. No synthetic audio in production. No compositor blur.

## Update

Close all running standalone notch instances (right-click) first. `bash update.sh` updates `~/Projects/boring-notch-linux-v0.5-alpha` if source hashes match v0.5, v0.5.1 or v0.5.2. It saves exact old source and preserves the previous run.sh and autostart path. Custom path: `bash update.sh /path/to/installation`. Modified sources are refused without changing them. To test independently, close the previous standalone and run `bash run.sh --edge` in this release directory instead. Do not run two instances simultaneously.

```
cd ~/Projects/boring-notch-linux-v0.5-alpha
bash run.sh --check
nohup bash run.sh --edge > ~/boring-notch.log 2>&1 < /dev/null &
disown
```

No sudo, APT, KDE restart, or audio service changes. `boring-notch-audio.service` from the installed v0.3 KDE package remains necessary; do not uninstall that package. If the original widget is still visible, avoid overlap during standalone tests. `--edge` may cover part of the top panel; `--margin N` adds an offset.

## Test on Kali

Check compact, hover, moving into calendar or media, collapse, quick reversal, clicking previous/play/next and progress, track change, battery unplug/plug, click-through below and outside the collapsed shape, closing terminal, and normal right-click exit. See `tail -n 40 ~/boring-notch.log`. Check battery status in `/sys/class/power_supply/` if missing. Actual battery, seek, frame timing and Wayland input routing remain unverified on the user's laptop.

## Rollback

Close the standalone notch, then from this release directory run `bash rollback.sh` and launch the existing installation again. It verifies the backup checksum and only replaces matching v0.6 source. Older backup markers remain intact.

## Validation

- 32 unit tests: media, smoothing, notch motion, dashboard hit testing, calendar across year boundary, battery reading and mocked MPRIS seek.
- Real GTK/Xvfb window test: morph, hover, pin, normal exit, and input region bounds including transparent envelope. This is X11 virtual testing, not KWin Wayland.
- Simulated media rendering: 161 frames / 2.701 s = 59.6 FPS, 39 morph frames, 66 banner frames, 4 static cache renders.
- Update/rollback tested against copies of the three original ZIP releases, exact source hash restoration verified.
- `dashboard-preview.png` is rendered by actual v0.6 Cairo code using synthetic artwork, spectrum, date and battery fixtures (not a live screenshot). `preview.py` is a test-only tool. The earlier Plasma teardown crash has not been diagnosed conclusively; standalone isolates the new UI process but does not fix KDE itself.
