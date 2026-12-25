# Boring Notch for Kali Linux

**v1.0.0** · KDE Plasma 6 · Wayland · Python / GTK 3

Hover over the notch to open the dashboard. Click to pin it. When you move the pointer away during playback, the dashboard folds into a music strip and then returns to its compact size.

[Download v1.0.0](https://github.com/Irzox24/boring-notch-kali/releases/tag/v1.0.0) · [Install](#install-on-a-fresh-desktop) · [Bahasa Indonesia](docs/ID.md) · [Version history](HISTORY.md)

## Synchronized lyrics

Play a track in Spotify Desktop and select **Lyrics** under the artwork. The active line follows the player position. Long lines wrap and can span multiple pages. Select **Calendar** to stop new lookups.

![Lyrics panel showing the active line and transitions with sample text](docs/lyrics.gif)

## What's new since RC3

- A centered idle clock, animated icon, smoother artwork transitions, scrolling titles and adjustable size, position and motion.
- English and Indonesian settings. Choose your player, configure alerts or enable fullscreen hiding in KWin.
- A notification inbox with per-app muting, message privacy and filtering for duplicate Spotify track changes.
- Indicators for volume, microphone, mute, screen and keyboard brightness, and airplane mode. Hardware support varies. The installer leaves Plasma's own indicators unchanged.
- Pomodoro sessions, CPU, RAM and network monitoring, plus battery and Bluetooth events.

## Music playback

These RC3 screenshots illustrate the three playback states retained in v1.0.0.

**Expanded dashboard** · Control playback and see the live spectrum, album art, battery level and calendar.

![Expanded dashboard playing VOID by hbrp with a live audio spectrum and weekly calendar](docs/dashboard.png)

**Music strip** · The title and artist stay visible for 1.2 seconds at full width.

![Full-width music strip showing VOID and hbrp on one line](docs/playback-strip.png)

**Compact notch** · Both sides slide inward while the artwork and spectrum stay the same size.

![Compact notch with album art, song title and audio spectrum](docs/compact.png)

<details>
<summary>More screenshots · Focus timer and motion settings</summary>

![Focus timer with a five-minute session](docs/focus.png)
![Motion settings including speed and hover delay](docs/motion.png)

*These two GTK test windows use sample data.*

</details>

## Install on a fresh desktop

Use a normal user terminal in **Plasma Wayland**. The default XFCE session is outside this build's target. Check the session with `echo "$XDG_SESSION_TYPE / $XDG_CURRENT_DESKTOP"`. Keep the clone in place because the user services reference its absolute path.

1. Check missing packages. Review the proposed changes before installing anything on Kali Rolling.

```bash
apt-get -s install git curl librsvg2-common python3 python3-gi gir1.2-glib-2.0 libgtk-3-0t64 libgtk-layer-shell0 libcairo2 libpangocairo-1.0-0 libgdk-pixbuf-2.0-0 libgstreamer-plugins-base1.0-0 pulseaudio-utils libnotify-bin
```

If packages are missing, install just those with `sudo apt install`. The desktop needs a working systemd user session, D-Bus, and PipeWire with pipewire-pulse or a PulseAudio server. Use Python 3.10 or later.

2. Extract a release archive into a permanent directory or clone the tagged repository and run the **top-level** installer. The dry run checks hashes, Wayland, audio, systemd and existing installations.

```bash
git clone --branch v1.0.0 --depth 1 https://github.com/Irzox24/boring-notch-kali.git
cd boring-notch-kali
```

From the extracted or cloned directory run

```bash
bash install.sh --dry-run && bash install.sh
```

The installer registers two user services, an application launcher and a login entry. It runs without sudo. Keep the directory in place while installed.

### Upgrading from RC3

The installer refuses to overwrite another installation. Before switching, run `bash rc3/manage.sh uninstall` from the **old RC3 directory**, then follow the steps above in a separate folder. For other builds use their own uninstall procedure. Keep your old copy for rollback. The historical scripts under `rc3/` and `archive/` are for earlier builds only.

## Use and remove

- Open **Settings → Motion** for animation speed, hover and collapse delays. **Reduce motion** skips the strip. **Appearance** controls size and position. **Media** contains playback preferences.
- Choose the stopwatch icon for a 5–60 minute focus session. Closing the application ends the timer. The shelf stores file references. Removing a reference leaves the original file intact.
- Right-click closes the UI. Use the launcher or `bash app/manage.sh start` to reopen it. Disable **Start at login** in General if desired.
- Run `bash app/manage.sh doctor` to check the installation. Use `bash app/manage.sh logs` to inspect local logs. Review logs before sharing them.
- To remove the integration run `bash app/manage.sh uninstall` from the installation directory before moving or deleting it. User settings and shelf data are retained.

## Audio and privacy

The visualizer uses the selected output monitor via `parec`. It does not fall back to the microphone. A 48 kHz FFT feeds 16 bands. GStreamer FFT and Gio have Python and command-line fallbacks. The app processes audio in memory. The bridge listens on loopback port 18742. Other local processes can access playback data. The app may fetch remote cover art over HTTPS from player metadata.

Lyrics are off by default. While Lyrics is selected, even in compact mode, the app can send Spotify track title, artist and duration to [LRCLIB](https://lrclib.net/) over HTTPS. Results are cached in memory. Some tracks have plain text or no match. No Spotify account credentials are needed by the notch.

App notifications are enabled by default. To hide message text or disable the inbox, open **Settings → Notifications → Apps**. The inbox depends on the desktop notification service. The manual update check contacts GitHub.

## Development

Current source lives in [app](app/). Run `bash test.sh` from the repository root for unit, private D-Bus, simulated audio and Xvfb tests. Additional test tools include `xvfb xauth x11-utils libxtst6 dbus-daemon`. The fresh-install flow has been checked with a dry run and simulated service tests. Full fresh-desktop testing and long-duration performance testing are still pending.

## Acknowledgments

An independent Linux project inspired by [Boring Notch](https://github.com/TheBoredTeam/boring.notch). Technical references included [diekinari's KDE port](https://github.com/diekinari/boring-notch-kde/tree/482440787bc617436b682668fbcbfdbfde4f6ec3) and [Aatman09's GNOME extension](https://github.com/Aatman09/boring-notch-linux/tree/1c004ebe13bd82a7ab89d75badaeb3a4e9036946). Their repositories are not bundled. This project is independent of Kali Linux and KDE.

The recolored Kali dragon in `app/idle-kali.svg` comes from kali-themes-common, © 2015–2019 Offensive Security, [GPL-3.0-or-later](docs/GPL-3-Kali-icon.txt). ROG artwork and fonts are optional and are not bundled. The idle icon uses a waveform unless a local `icons/hicolor/scalable/apps/rog-fearless-eye.svg` is available under your XDG data directory. The clock falls back to Sans.
