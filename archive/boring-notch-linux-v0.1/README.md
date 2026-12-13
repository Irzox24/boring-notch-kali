# Boring Notch Linux - v0.1 experimental

Independent, clean-room proof of concept inspired by Boring Notch, for KDE Plasma / KWin on native Wayland. No code or graphics copied from the macOS project.

## Dependencies (Kali rolling)

```bash
sudo apt update
sudo apt install build-essential cmake qt6-base-dev qt6-declarative-dev qt6-wayland layer-shell-qt liblayershellqtinterface-dev qml6-module-qtquick qml6-module-qtqml qml6-module-qtqml-models qml6-module-qtqml-workerscript playerctl
```

Use packages from Kali only; do not add Debian repositories or force conflicting versions. If apt proposes removing KDE or cannot resolve versions, cancel and inspect apt output first.

## Build and run as your normal user

```bash
./build.sh
./build/boring-notch-linux
```

Do not use sudo to launch. Run from a graphical KDE Wayland terminal. Click the compact notch to expand, click the caret to collapse. Ctrl+C in the terminal stops it. Media control uses playerctl to access MPRIS-compatible players and picks the first playing player, or the first available media record. Browser playback requires browser MPRIS support. No active media is shown as an idle state.

## Debugging

```bash
plasmashell --version
printf '%s\n' "$XDG_SESSION_TYPE"
playerctl -l
playerctl -a metadata
QT_LOGGING_RULES='qt.qpa.wayland.*=true' ./build/boring-notch-linux
```

## Scope and limitations

- v0.1 tests top-center positioning via LayerShellQt, transparent rounded shape, compact/expanded UI, clock and MPRIS metadata/control.
- The window size changes on click, not animated resizing; expanded contents fade in. Real FFT visualizer, album art, global notifications, auto-start, multiscreen configuration, packaging and full-screen behavior tuning are not implemented.
- The surface is in the top layer with zero exclusive zone and no keyboard interactivity. It should not reserve desktop space, but placement relative to existing KDE panels and fullscreen windows depends on KWin.
- This source has not been compiled or executed on Kali; the authoring environment lacks Qt 6 Quick and LayerShellQt development libraries and a KWin session. Validate build and runtime on the target machine.
