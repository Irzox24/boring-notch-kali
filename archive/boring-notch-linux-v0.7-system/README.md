# Boring Notch Linux v0.7 - System Integration

Continuation of v0.6 Dashboard; independent GTK 3/Cairo Wayland layer surface. Keeps compact/expanded layout (260x30 / 600x190 logical px), animation engine, interpolated live FFT, artwork, progress seek, track-change banner, hover and pin. No additional packages or KDE restart required.

## New in this release

- Home tab: select days in the current week; event dots and up to two agenda items appear from a local iCalendar file. Date and battery still come from the system. No fabricated agenda: missing, invalid or partially supported calendar is explicitly indicated.
- Audio tab: click speaker icon next to Home. Shows real default output, Bluetooth label when it is a Bluetooth sink, volume/mute and named next output. Click Switch to change the default sink. Does not explicitly move existing audio streams; the audio server/player decides whether active streams follow. Volume +/- changes 5 percentage points and never boosts above 100%. Controls operate on output only, not microphone.
- Shuffle and repeat icons: use MPRIS Shuffle and LoopStatus only when the matched media player reports support and CanControl. Repeat cycles off, playlist, track. Dim icons mean unavailable. Property changes can take a few seconds to appear.
- System data and subprocess commands run on a background worker, not the drawing thread. Existing FFT backend unchanged. Progress text/layer cache invalidation is quantized to 250 ms.

## Update

Close the standalone notch first (right-click it). Then from this extracted folder:

```
bash update.sh
cd ~/Projects/boring-notch-linux-v0.5-alpha
bash run.sh --check
nohup bash run.sh --edge > ~/boring-notch.log 2>&1 < /dev/null &
disown
```

Default installation path is preserved so the previously created KDE autostart entry remains valid. The updater accepts exact known v0.5, v0.5.1, v0.5.2 or v0.6 source hashes and backs up existing files. Custom source is refused without changing it. To use v0.7 without updating, close the old standalone and run `bash run.sh --edge` in this release directory. Avoid running two instances. The existing boring-notch-audio.service from the v0.3 widget must remain available; do not uninstall that package. No sudo, APT or Plasma restart.

## Import your real calendar (optional)

Export an iCalendar `.ics` file from your calendar app. In a terminal:

```
mkdir -p "${XDG_CONFIG_HOME:-$HOME/.config}/boring-notch"
cp ~/Downloads/calendar.ics "${XDG_CONFIG_HOME:-$HOME/.config}/boring-notch/calendar.ics"
```

Replace `calendar.ics` in Downloads with the actual exported filename. The file is read locally; no network login, live synchronization, uploading or writing to calendar events. The reader supports ordinary timed events, all-day events, UTC, known IANA TZIDs, folded text and non-inclusive DTEND. Recurring events, overrides, duration-only events, custom timezone definitions not found in the system tz database, and malformed events may be skipped; a partial-calendar warning is shown. Maximum file size 2 MiB. The export must be refreshed manually to reflect changes. Without an export the panel says Calendar not connected. Event names are not written to logs.

## Test on Kali

1. Verify smooth hover/expand/collapse, track change, click-through outside the notch and previous/play/next/seek.
2. Test shuffle and repeat in Spotify if supported; confirm state in Spotify itself.
3. On Audio tab, verify headphone/speaker name, +/- and mute; select the alternative output. If the active song does not move, select the output in KDE's audio settings. Confirm FFT follows the output when playback moves.
4. Plug/unplug charger. Check the real battery percent and charging icon.
5. Optional: import the calendar file and select different dates. A missing or partial import should not appear as a verified empty agenda.

## Rollback

Close the notch, run `bash rollback.sh` in this release directory, then relaunch from the existing installation folder. Rollback checks backup SHA256 and current version before restoring exact old sources. Existing v0.6 backup markers are retained.

## Verification and limitations

- 50 unit tests passed (media, motion, dashboard, agenda, audio parsing/actions and mocked MPRIS flags).
- Real GTK/Xvfb runtime checks passed for morphing, input region, hover, pin and normal exit.
- New UI system click-dispatch test passed using fixture data; no real sink changed during the test.
- GTK render test: 160 frames / 2.703 s = 59.2 FPS with simulated spectrum, 38 morph frames, 66 banner frames, 6 static cache renders.
- Update, idempotence, and exact source rollback tested on copies of all four supported prior releases.
- Preview images are actual Cairo output with explicitly synthetic agenda, power, artwork and audio state, not the user's live data.
- Real KWin Wayland, real PipeWire audio switching, Bluetooth, physical battery, and Spotify capabilities must still be tested on target laptop. There is no live calendar sync, brightness control, file shelf, notification capture or compositor blur in this release. Prior KDE shutdown crash remains unproven; standalone does not repair KDE itself.
