# Boring Notch for Kali Linux

**v1.0.0 RC3** · KDE Plasma 6 · Wayland · Python / GTK 3

Hover over the notch to open the dashboard. Click to pin it. When you move the pointer away during playback, the dashboard folds into a music strip and then returns to its compact size.

[Download RC3](https://github.com/Irzox24/boring-notch-kali/releases/tag/v1.0.0-rc3) · [Install](#install-on-a-fresh-desktop) · [Bahasa Indonesia](docs/ID.md) · [Version history](HISTORY.md)

## Music playback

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

RC3 was tested on Kali Rolling with Plasma 6.6.3, KWin 6.6.4, Python 3.14 and PipeWire Pulse compatibility.

## Install on a fresh desktop

Use a normal user terminal in **Plasma Wayland**. The default XFCE session is outside this build's target. Check the session with `echo "$XDG_SESSION_TYPE / $XDG_CURRENT_DESKTOP"`. Keep the clone in place because the user services reference its absolute path.

1. Check missing packages. Review the proposed changes before installing anything on Kali Rolling.

```bash
apt-get -s install git python3 python3-gi gir1.2-glib-2.0 libgtk-3-0t64 libgtk-layer-shell0 libcairo2 libpangocairo-1.0-0 libgdk-pixbuf-2.0-0 libgstreamer-plugins-base1.0-0 pulseaudio-utils libnotify-bin
```

If packages are missing, install just those with `sudo apt install`. The desktop needs a working systemd user session, D-Bus, and PipeWire with pipewire-pulse or a PulseAudio server. RC3 does not need a Qt development toolchain.

2. Clone the repository and run the **top-level** installer. The dry run checks hashes, Wayland, audio, systemd and existing installations.

```bash
git clone https://github.com/Irzox24/boring-notch-kali.git
cd boring-notch-kali
bash install.sh --dry-run && bash install.sh
```

The installer registers two user services, an application launcher and a login entry. It runs without sudo. If a different managed copy exists, stop here and use that installation's manager. The scripts inside `rc3/install.sh` and `rc3/rollback.sh` are historical migration tools that depend on a previous local RC2-A setup.

## Use and remove

- Open **Settings → Motion** for animation speed, hover and collapse delays. **Reduce motion** skips the strip. **Style** controls artwork colors, bar thickness and compact mode.
- Choose the stopwatch icon for a 5–60 minute focus session. Closing the application ends the timer. The shelf stores file references. Removing a reference leaves the original file intact.
- Right-click closes the UI. Use the launcher or `bash rc3/manage.sh start` to reopen it. Disable **Start at login** in General if desired.
- Run `bash rc3/manage.sh doctor` to check the installation. Use `bash rc3/manage.sh logs` to inspect local logs. Review logs before sharing them.
- To remove the integration run `bash rc3/manage.sh uninstall` from this clone before moving or deleting it. User settings and shelf data are retained.

## Audio and privacy

The visualizer uses the selected output monitor via `parec`. It does not fall back to the microphone. A 48 kHz FFT feeds 16 bands. GStreamer FFT and Gio have Python and command-line fallbacks. The app processes audio in memory. The bridge listens on loopback port 18742. Other local processes can access playback data. The app may fetch remote cover art over HTTPS from player metadata.

## Development

Current source lives in [rc3](rc3/). Run `bash run-rc3.sh` from the repository root for unit, private D-Bus, simulated audio and Xvfb tests. Additional test tools include `xvfb xauth x11-utils libxtst6 dbus-daemon`. The fresh-install flow has been checked with a dry run and simulated service tests. Full fresh-desktop testing and long-duration performance testing are still pending.

## Acknowledgments

An independent Linux project inspired by [Boring Notch](https://github.com/TheBoredTeam/boring.notch). Technical references included [diekinari's KDE port](https://github.com/diekinari/boring-notch-kde/tree/482440787bc617436b682668fbcbfdbfde4f6ec3) and [Aatman09's GNOME extension](https://github.com/Aatman09/boring-notch-linux/tree/1c004ebe13bd82a7ab89d75badaeb3a4e9036946). Their repositories are not bundled. This project is independent of Kali Linux and KDE.
