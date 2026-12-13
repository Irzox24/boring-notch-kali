# Boring Notch KDE 0.2.0 (experimental)

An original KDE Plasma 6 Plasmoid inspired by the notch interaction pattern. This release upgrades `io.boringnotch.kde` from v0.1. No apt installation, sudo, C++ compiler, CAVA, FFmpeg, or pip packages required. Tested prerequisites on the target's logs: Plasma 6.6.3, Wayland, Python 3.14, pactl, parec, busctl, Bluetooth output monitor. Desktop runtime is not available in the development container.

## Installation

Extract the bundle, then run `bash install.sh --autostart` to update the widget, back up the prior installed directory, and start a user-level audio bridge that also starts at login. Run `bash install.sh` instead if you do not want to enable autostart. Existing enabled status is preserved. No root privileges. Restart Plasma only after saving work if needed: `systemctl --user restart plasma-plasmashell.service`. If that unit is absent, log out and back in (if autostart was not enabled, manually start the service again). If the widget is absent, add Boring Notch KDE to the panel.

The bridge is bound only to 127.0.0.1:18742 and exposes JSON metadata and 16 spectral levels to the widget. It requires an application header (not authentication); other local programs may access it. No audio recording files are written; PCM is processed in memory and discarded. It captures only the selected output sink's verified `.monitor`, not the microphone. Other application sounds playing on that output also contribute. When media is paused or the widget stops requesting audio, capture stops after a short lease. It switches output monitor after a default-sink change. The FFT is a 2048-sample Hann-windowed radix-2 transform at 48 kHz. Bars are not randomly animated. Track artwork is fetched by Qt from the player-provided URL; an internet connection may be necessary. Position/duration depend on player MPRIS support. The standard KDE popup may still show a theme frame despite NoBackground on the applet; this is not a standalone layer-shell overlay. Controls continue to use the working v0.1 KDE MPRIS backend.

## Diagnostics

- `systemctl --user status boring-notch-audio.service --no-pager`
- `journalctl --user -u boring-notch-audio.service -n 30 --no-pager`
- `curl -H 'X-Boring-Notch: 0.2' 'http://127.0.0.1:18742/state?audio=1'` (audio lease for 3 seconds; run while music is playing; try again after one second)
- If curl is absent, use `python3 -c 'import urllib.request; r=urllib.request.Request("http://127.0.0.1:18742/state?audio=1",headers={"X-Boring-Notch":"0.2"}); print(urllib.request.urlopen(r,timeout=2).read().decode())'`.
- Stop and disable the backend: `systemctl --user disable --now boring-notch-audio.service`.
- To revert, stop the bridge, remove the v0.2 widget from the panel and uninstall the package with `kpackagetool6 -t Plasma/Applet -r io.boringnotch.kde`, then install the original v0.1 `.plasmoid` and add it again. The previous installed directory is also backed up by the installer. Do not upgrade APT to use this release.

## Validation

See TESTS.txt. The FFT and local bridge tests use synthetic samples and simulated PipeWire/MPRIS commands, not your actual desktop or sound device. Runtime QML and actual Spotify/Bluetooth need verification on your machine.
