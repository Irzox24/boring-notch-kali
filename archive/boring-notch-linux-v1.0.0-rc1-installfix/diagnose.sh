#!/usr/bin/env bash
set -u
service=${1:-org.mpris.MediaPlayer2.spotify}
while true; do
    printf '%s ' "$(date +%T.%3N)"
    for prop in PlaybackStatus Shuffle LoopStatus; do
        printf '%s=' "$prop"
        busctl --user --timeout=2s get-property "$service" /org/mpris/MediaPlayer2 org.mpris.MediaPlayer2.Player "$prop" 2>/dev/null | tr '\n' ' '
        printf ' '
    done
    printf '\n'
    sleep 1
done
