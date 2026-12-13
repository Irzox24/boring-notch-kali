# Boring Notch KDE 0.4.1 — Panel Test

Derived from TRACE which ran to exit 0 on the target KDE Plasma 6.6.3. Restores the normal compactRepresentation and fullRepresentation for panel usage. No audio bridge, media or interaction logic changes; diagnostic log tags use warnings so the live journal can show them. This is not a release or a proof of crash-free panel lifecycle.

## Preferred: isolated panel simulation

`bash test-viewer.sh`

If plasmoidviewer is missing, do not install plasma-sdk while APT dependencies are broken. The script makes no changes. If viewer is available, test hover, auto-close, crossing between notch and popup, pin/unpin, Shift-click fallback, media controls, and normal window close. See viewer-test.log.

## Optional live panel test (higher risk)

Save work. This test can still crash plasmashell. No restart or system package modification is needed. Run `bash install-panel-test.sh`. It saves the current on-disk panel config, installs ONLY io.boringnotch.kde.paneltest, and records a starting time. It does not overwrite the production widget or touch the audio service. The existing service, if running, supplies media artwork and FFT; no second audio bridge is started.

Add "Boring Notch KDE - PANEL TEST" via KDE Edit Mode -> Add Widgets to the top panel, without removing the original widget. Test 3 hover cycles, moving into popup and out, pin/unpin, Shift-click fallback, playback buttons. Close all test popups and remove only this test widget via Edit Mode. Run `bash collect.sh` before and after removal to check logs and shell PID. Only then run `bash cleanup.sh` if the widget is no longer on any panel. No restart required. If the test freezes/crashes, do not repeatedly start it. Move the test package directory outside the plasmoids directory to disable it, and start the shell only if it is not running. Do not reset the entire desktop layout.

## Validation limits

The actual target uses KDE Wayland. No KDE runtime exists in the build container. Backend and interaction tests are independent of QML rendering; synthetic data do not prove actual Bluetooth capture or panel stability. Windowed test did not exercise the actual panel or Shift-click fallback. The cause of the earlier shutdown segfault is not yet proven.
