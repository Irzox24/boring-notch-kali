# Boring Notch KDE 0.4.0 beta

Experimental interaction update of the v0.3 frameless popup confirmed visible on Kali Linux KDE Plasma 6.6.3 Wayland. Native Plasmoid, not a separate LayerShell window. No apt, sudo, compiler, or new Python packages required. The v0.2 audio bridge, MPRIS backend and local API remain unchanged.

## Install

Extract the ZIP, then `bash install.sh --autostart`. The installer updates the same `io.boringnotch.kde` applet, backs up the installed package, and restarts the user audio service. Save work, then run `systemctl --user restart plasma-plasmashell.service` to reload the updated QML. If that service is unavailable, log out and back in instead. Your existing panel placement should remain intact.

## Interaction

- Hover over the compact notch for 220 ms to open it.
- Move into the expanded player: it should stay open as long as either surface is hovered. Leaving both surfaces for 500 ms starts collapse; reentering during an automatic collapse reverses the animation.
- Click the compact notch when closed to open and pin it. Click an already hover-open popup's compact notch to pin; click again to dismiss. The PIN/PINNED button in the popup can also toggle pinning. The X button closes it explicitly.
- Shift+click the compact notch to use the original standard KDE popup as a fallback. If custom dialog creation fails, normal click also falls back. Hover does not open the fallback.
- Manual close suppresses automatic reopening until leaving the compact notch. A pinned popup stays open until dismissed, unpinned, or hidden by Plasma; it is not intended to remain over lock screen/fullscreen content.

The custom window retains the v0.3 size and placement mechanism. Only the painted notch silhouette animates from compact width to the expanded 414 x 228 logical-pixel face, with a nominal 260 ms open and 200 ms close animation. Media contents fade in/out without being scaled. This is a visual morph inside a fixed-size popup, not a continuously resized Wayland surface. Transparent areas may still intercept pointer input during animation. Actual panel height, window placement, focus behavior and movement between two Wayland surfaces depend on Plasma. The default hover timings and pin behavior are design choices for this beta.

## Restore v0.3

Run `bash rollback.sh` from this directory. It restores the most recent usable 0.3.0 backup and preserves the current package in a separate backup. It stops without changing the applet if no valid backup exists. Save work and restart Plasma again after rollback.

## Troubleshoot

- `journalctl --user -u plasma-plasmashell.service -n 80 --no-pager`
- `systemctl --user status boring-notch-audio.service --no-pager`
- `journalctl --user -u boring-notch-audio.service -n 30 --no-pager`
- If hover fails, try click or Shift+click. If the compact widget is missing or unusable, run rollback.
- Audio FFT comes from the default output monitor, not the microphone; it includes other audio playing on that output. No audio files are saved. The local HTTP API is not authenticated; it listens on loopback and checks an application header.

## Validation and limitations

`python3 test_bridge.py`: 14 backend checks, synthetic PCM and simulated device/metadata commands. `node test_interaction.js`: 21 checks on the exact stateless JS interaction policy imported by QML. Node is only used for development tests and is not a runtime dependency. Basic QML delimiter checking is not a QML compiler. No KDE/Qt runtime is available in the development container, so actual hover event delivery, timing, animation, private API behavior and installation/rollback are untested here. See TESTS.txt.
