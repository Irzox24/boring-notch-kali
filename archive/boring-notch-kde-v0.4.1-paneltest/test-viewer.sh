#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if ! command -v plasmoidviewer >/dev/null 2>&1; then
    printf '%s\n' 'plasmoidviewer not available. Do not install plasma-sdk with the current APT conflicts.' 'No package or desktop setting was changed.' >&2
    exit 2
fi
set +e
QT_LOGGING_RULES='qml.debug=true' plasmoidviewer -a "$PWD/package" -l topedge -f horizontal 2>&1 | tee viewer-test.log
rc=${PIPESTATUS[0]}
set -e
printf '[BN-PANEL] PROCESS_EXIT %s\n' "$rc" | tee -a viewer-test.log
exit "$rc"
