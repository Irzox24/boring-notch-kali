# Boring Notch KDE v0.4.1 TRACE

Diagnostic build only, not a production update. Derived from the v0.4.1 windowed test. The package uses a new separate ID `io.boringnotch.kde.trace`. Only the test widget is installed. No root, APT, Plasma restart or audio backend installation is performed. It can read the existing local audio bridge if available.

The prior log only shows `Loading default layout` and `qml: 0` followed by Ctrl+C; the custom dialog is created lazily and that log does not establish that it was exercised. TRACE adds lifecycle and interaction logging and selects the full (compact test surface) representation explicitly for the windowed host. The core interaction code and audio backend are unchanged. Windowed placement is not the real panel, and neither this test nor a normal test-process exit can prove that Plasma panel shutdown is safe.

1. Run `bash test.sh`.
2. In the separate test window (not the real panel), hover over the compact surface until the popup opens, move into it, then move away until it closes. Repeat three times. Click to pin and click again to dismiss (or use the popup's PIN/X controls). Do not Shift-click in this windowed test.
3. Close the popup, then close the test window normally using its titlebar X or Alt+F4 with the test window focused. If no window appears, capture that observation and the log; Ctrl+C only as a fallback.
4. Send `runtime-trace.log` and, if available, a screenshot of the test window. `grep 'BN-TRACE' runtime-trace.log` gives a concise summary but please retain the complete log.
5. Run `bash cleanup.sh` only after the separate process has exited.

Expected markers include ROOT_READY, COMPACT_READY, OPEN_REQUEST, DIALOG_READY, POPUP_CREATED, DIALOG_VISIBLE, MORPH_END, CLOSE_REQUEST and PROCESS_EXIT. A clean exit code is 0; absence of markers is inconclusive, not a pass. The trace package is not intended for the actual KDE panel. Qt/KDE runtime and qmllint are unavailable in the build environment. Only package integrity, source diff and Bash syntax were checked.
