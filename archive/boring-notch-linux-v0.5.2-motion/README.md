# Boring Notch Linux v0.5.2 — Motion Engine

Standalone GTK 3/Cairo and Wayland Layer Shell. Builds on v0.5.1 Smooth Spectrum. Reference: user screen recording (22.4 seconds, 1920x1080), inspected as image sequences. This is an independent implementation, not a binary port of macOS Boring Notch.

## What changed
- Center/top anchored morph: 260x30 to 440x196 logical pixels; expand 360 ms, collapse 290 ms, smoothstep easing. The timings are implementation choices inspired by the recording, not exact measurements of the original.
- One continuously moving and resizing album image; staged content fade and slight translation. Spectrum transitions from 8 compact bands to 16 expanded bands, based on the existing real FFT bridge.
- Track changes briefly widen the compact notch to 352px and display track/artist for 2.6s before shrinking. Use `--always-title` for persistent compact title.
- Uses one fixed 440x196 transparent window, with dynamically updated input region following the visible notch body. This avoids compositor resize round-trips on each animation frame. Transparent corners and space outside the body are excluded from input. Must be verified on KWin Wayland.
- Cached static text/control layers; artwork decoded and downscaled once per track; original v0.5.1 FFT smoothing and media client retained.

## Update
Close ALL running standalone notch instances (right-click) first. No sudo, no APT, no Plasma restart. `bash update.sh` updates `~/Projects/boring-notch-linux-v0.5-alpha`, accepting original v0.5 or v0.5.1 source hashes and keeping run.sh/autostart path. It backs up the original files and refuses modified source. `bash update.sh /path/to/other/installation` supports another existing directory. For independent testing, use `bash run.sh --edge` in the new directory instead, after closing the old instance.

Launch after update:
```
cd ~/Projects/boring-notch-linux-v0.5-alpha
nohup bash run.sh --edge > ~/boring-notch.log 2>&1 < /dev/null &
disown
```
The previous autostart entry still points to the same directory. Existing audio bridge must remain running. Do not uninstall v0.3 KDE widget package, as it hosts that service's backend files. If the old panel widget is still visible, avoid overlapping the two surfaces while testing.

## Test on the laptop
Hover compact, enter expanded content, move outside, test pin and buttons, rapidly reopen during collapse, change Spotify track while collapsed, and check desktop clicks below/around the notch when collapsed. Close via right-click, verify normal exit. Use `tail -n 40 ~/boring-notch.log`. If the surface covers unexpected input areas or moves incorrectly on Wayland, close it and roll back immediately.

## Rollback
Close standalone notch first. From the v0.5.2 release directory run `bash rollback.sh`, then restart using the command above. The exact previous source files are restored. No changes to KDE panel config or audio service.

## Validation and limitations
- `python3 -m unittest -v test_media test_motion test_notch_motion`: 24 tests passed.
- GTK/Xvfb/X11: real window, intermediate input region, repeated hover, pin, close, normal exit and input-shape bounds verified. Simulated media render: 158 frames / 2.703s (58.5 FPS), 36 morph frames, 66 track-banner frames, 4 static cache renders. Not a real Wayland performance benchmark.
- Update and rollback tested against both original release ZIPs, verified exact hashes after rollback.
- KWin Layer Shell positioning, transparent compositing and input regions, GPU/CPU performance with live Bluetooth audio still require laptop testing. Existing Plasma shutdown crashes are outside this change and not proven fixed. Calendar, battery, file shelf and other dashboard components are intentionally not included in this motion-only release. No compositor blur is requested or implemented; the content fade approximates the reference.
