#!/bin/sh
# Runs the Swift tests (release build, outside iCloud): the game data check and the three trace
# scripts that must match the Rust v1.0 logs.
cd "$(dirname "$0")" || exit 1
exec swift test -c release --scratch-path "$HOME/Developer/Builds/Manic-Miner/.build" "$@"
