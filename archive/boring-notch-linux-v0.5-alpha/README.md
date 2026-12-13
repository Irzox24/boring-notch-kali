# Boring Notch Linux v0.5 Alpha - Standalone Engine

Independent process for KDE Wayland; no Plasmoid installation, no root, no APT, no Qt development dependencies. GTK3 and GTK Layer Shell stable C API are called using Python ctypes, so Gtk introspection typelibs and PyGObject are not needed. The experimental application is separate from plasmashell. A compositor/driver crash is still possible; this is not a guarantee of desktop stability.

## Try it

From Konsole in the extracted directory:

```bash
bash run.sh --check
bash run.sh 2>&1 | tee standalone-runtime.log
```

Default: top-centered, with the compositor allowed to place the notch below the existing top panel. It requests no exclusive space or keyboard focus. Existing Boring Notch KDE v0.3 and its service are left untouched. If the two notches appear simultaneously, that is expected. Do not remove the existing widget during this test: the audio service currently runs its backend from the main widget's installed path.

To stop the new application, right-click its notch, or use Ctrl+C in its terminal. No restart of Plasma is necessary. After the basic test passes, the optional `bash run.sh --edge` requests positioning at the actual top screen edge, ignoring the reserved panel zone; it can cover the center of the existing panel and is intentionally opt-in. Stop with right-click or Ctrl+C. If the native layer check fails, `bash run.sh --windowed` is an ordinary GTK diagnostic window (not equivalent to Wayland layer mode). `--no-hover` disables automatic hover expansion; left click still works. `--margin N` adds a top margin (logical pixels). `--smoke N` closes automatically after N seconds for testing.

## Interaction

Hover for 220 ms to expand. Move away for 500 ms to collapse unless pinned. Left-click the main notch to pin; click again or the expanded X to collapse. Use previous/play-pause/next buttons in expanded mode. Right-click exits the standalone process. This alpha uses actual GTK window resizing rather than a second custom popup. It does not yet implement interpolated window morphing or input clipping at transparent corners. Position/size are subject to the compositor. No startup service is created.

## Existing audio and media

The existing `boring-notch-audio.service` provides the local HTTP state API on 127.0.0.1:18742. The standalone client requests FFT only while its selected track is playing, reuses existing spectrum and metadata, and does not start a second capture service. It uses the matching MPRIS player for controls and refuses ambiguous matches. Artwork is loaded from HTTPS or local file URLs (2 MiB encoded size limit). If the bridge is offline, the standalone UI still opens, but media, artwork and FFT may not appear. Check `systemctl --user status boring-notch-audio.service --no-pager` if needed. Never remove the old widget's package until the service is migrated independently.

## Validation

`test_media.py`: 11 automated unit/integration tests, including mocked HTTP bridge and MPRIS player matching. `test_window.py`: Xvfb/X11 actual GTK runtime test checks compact/expanded/collapsed window geometry, hover, pin, and normal shutdown. `media-tests.log` and `window-tests.log` contain output. Wayland/KWin layer positioning, real music/cover/FFT, Bluetooth output changes, and actual player controls still require testing on the user's laptop. No runtime tests against KWin were possible in the development environment (GTK Layer Shell library not installed here). Existing KDE crash is not proven resolved.

References: https://wmww.github.io/gtk-layer-shell/ and https://wayland.app/protocols/wlr-layer-shell-unstable-v1 .
