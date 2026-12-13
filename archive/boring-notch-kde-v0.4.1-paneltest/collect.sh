#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if [[ ! -s panel-test-start.txt ]]; then
    echo 'Panel test start time not found.' >&2
    exit 2
fi
{
    systemctl --user show plasma-plasmashell.service -p ActiveState -p MainPID -p NRestarts -p ExecMainStartTimestamp
    journalctl --user -u plasma-plasmashell.service --since "$(cat panel-test-start.txt)" --no-pager -o short-iso | grep -Ei 'BN-PANEL|paneltest|segmentation|core-dump|SEGV|KCrash|crash|Stopped plasma-plasmashell|Starting plasma-plasmashell' || true
} | tee panel-test.log
