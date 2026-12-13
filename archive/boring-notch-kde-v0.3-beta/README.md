# Boring Notch KDE 0.3.0 beta

Experimental UI update of the working 0.2 release. Intended for KDE Plasma 6.6.3 Wayland. No apt, sudo, compiler, or new Python packages required. The v0.2 audio bridge, MPRIS backend and local API are unchanged. This is a Plasmoid, not an independent layer-shell overlay.

## Install

Extract the ZIP, then `bash install.sh --autostart`. It updates the existing `io.boringnotch.kde` package, backs up its installed directory, and restarts the user-level audio bridge. After saving your work, run `systemctl --user restart plasma-plasmashell.service` if the previous widget is still visible. If this service is unavailable, log out and back in. The existing widget should remain on the panel.

Normal click tries the new experimental frameless PlasmaCore.Dialog. Shift+click opens the original KDE popup as a fallback. If custom QML construction fails, normal click automatically falls back to the original. The legacy Dialog type is present in the KDE libplasma 6.6.3 sources, but is a private implementation detail and the compositor may still affect its placement or visibility. Compact widget height remains constrained by the KDE panel. Neither perfect connection between the panel and the popup nor a fully continuous resize animation is guaranteed.

This version makes the compact representation wider, adjusts its artwork and text sizing, uses slender FFT bars in both modes, and changes the reveal animation. The original audio levels are preserved: the bars are not synthetic animation. Controls, artwork, and progress use the existing v0.2 implementation. Audio is captured in memory from the verified default output sink monitor (not the microphone), and can include other apps playing to that output. No audio files are saved. The local API is accessible to other local processes with the expected header; it is not authentication.

## Restore v0.2

Run `bash rollback.sh` from this directory. It finds the most recent backup with metadata version 0.2.0, restores the applet directory while saving the current directory in a new backup, then restarts the user audio bridge. Save work and reload Plasma afterwards. If no v0.2 backup exists, the script stops without changing the widget.

## Troubleshoot

- `journalctl --user -u plasma-plasmashell.service -n 60 --no-pager`
- `systemctl --user status boring-notch-audio.service --no-pager`
- `journalctl --user -u boring-notch-audio.service -n 30 --no-pager`
- If normal click does not show the custom popup, try Shift+click.
- If the popup still shows a theme frame, check the Plasma log for "Boring Notch custom popup".

## Verification

The complete v0.2 backend regression suite passed using synthetic PCM and simulated device/metadata commands. The UI changes were reviewed against the KDE 6.6.3 Dialog source and statically checked for balanced delimiters. No Qt/KDE runtime is available in the development container, so QML parsing, custom dialog placement, popup focus behavior and actual animation remain unverified on the target. See TESTS.txt.
