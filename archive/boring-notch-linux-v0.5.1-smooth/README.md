# Boring Notch Linux v0.5.1 - Smooth Spectrum

Updates the existing v0.5 Alpha UI. The local FFT bridge and KDE Plasma configuration remain unchanged. Poll interval while playing is 33 ms plus request duration (previously 80 ms); actual spectrum measurement frequency is approximately 23.4 frames/s from the existing 2048-sample FFT at 48 kHz. The GTK display frame clock drives interpolated attack/release envelopes between measured frames. No random bars. Artwork, text, controls and backdrop are cached in a scale-aware Cairo surface and only regenerated when static state or geometry changes. UI draws are requested only when state or bar amplitudes change.

## Update in place (preserve autostart)

1. Close all standalone v0.5 Alpha instances by right-clicking their notches. Do not remove the original Plasmoid/audio service.
2. Run `bash update.sh`. The updater verifies original v0.5 source hashes, saves copies and changes only notch.py, media.py and motion.py. Existing run.sh and autostart paths remain unchanged.
3. `cd ~/Projects/boring-notch-linux-v0.5-alpha` and `nohup bash run.sh --edge > ~/boring-notch.log 2>&1 < /dev/null &`; then `disown` in an interactive shell. No root, no APT, no Plasma restart.
4. If needed, close the standalone process and run `bash rollback.sh` from this update package. Restart as above.

The package can also be run independently via `bash run.sh --edge` after closing the prior standalone instance. It still requires the existing audio bridge on localhost port 18742. Do not uninstall the original widget package until the bridge is migrated.

## Verification

- 11 media tests and 6 interpolation tests pass.
- Real GTK3/Xvfb window interaction test passes.
- Real GTK3/Xvfb simulated-spectrum render test: 116 live draws over approximately 2.01 seconds, one static cache render. These are simulated input values, not music capture or a benchmark on the user's machine.
- Update, repeated update and rollback tested on a temporary copy of the original source.
- Native KDE Wayland, real Bluetooth monitor latency and subjective smoothness still need user testing. No change to actual FFT sampling rate or existing PipeWire capture latency. Higher polling frequency may increase CPU usage; actual CPU/GPU performance is not measured here.
