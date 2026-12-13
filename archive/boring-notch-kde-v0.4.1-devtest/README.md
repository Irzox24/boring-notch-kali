# Boring Notch KDE 0.4.1 - isolated development test

This is NOT a production upgrade. The existing io.boringnotch.kde applet, panel configuration, and audio service are not modified by test.sh. No sudo, APT, Plasma restart or new dependencies are required. The optional test package uses a distinct plugin id, io.boringnotch.kde.devtest. Do not add it to the real panel.

## Findings
The supplied journal records the earlier Plasma process crashing on shutdown (20:28:20), and the next process reporting FramelessPopup.qml:82: Connections cannot be assigned to QQuickItem*. The later process stopped cleanly. These are distinct observations; the root cause of the native segmentation fault is unproven.

The patch moves Connections under mainItem's Loader (a QQuickItem with a data list), instead of placing it in the Dialog whose default property is a single QQuickItem*. A null anchor guard was also added in onVisibleChanged. The media and audio backend files are unchanged. This targets the diagnosed QML component-load failure only.

## Test
From the extracted folder: `bash test.sh`. If available, plasmoidviewer runs the package as a simulated panel. Otherwise plasmawindowed installs only the separate DEV TEST id and opens it in a separate process. The windowed-only package exposes the compact representation as the full representation to exercise the dialog; it cannot validate the production panel geometry or Shift-click fallback. Do not use Shift-click in this mode. If neither test program is installed, the script stops without modifying the production widget; do not install plasma-sdk through APT just for this test.

With music playing and the existing audio backend running, hover over the test notch, move into the popup, leave both, and click to pin/dismiss. Repeat 10 times, then close the test window. Check runtime-test.log for errors, including any segmentation fault during exit. A separate test window is not an exact replica of a real panel, and passing it does not prove that the shell's teardown crash has been resolved. Close the test before `bash cleanup.sh` (which removes only the DEV TEST applet, if installed).

No production installer is included. Wait for runtime evidence before replacing the production applet. If there is no test window or the test fails, retain v0.3 or disable the notch until diagnosed. Qt/KDE runtime is not available in the development container; these are static checks and automated backend/JS tests, not a KDE runtime pass.
