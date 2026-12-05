#!/bin/zsh
# Renders the README gallery from the proof scripts in Tests/TraceScripts (and docs/title.txt), with the app built by
# bundle_app.sh: each picture is the last frame of a script run for the given number of frames.
set -euo pipefail
cd "$(dirname "$0")/.."
APP="${MANIC_MINER_BUILD_DIR:-$HOME/Developer/Builds/Manic-Miner}/Manic Miner.app/Contents/MacOS/ManicMinerApp"
shot() {   # name script frames [orig]
    local f="Tests/TraceScripts/$2.txt"; [[ -f $f ]] || f="docs/$2.txt"
    "$APP" --snapshot "$f" "$3" "docs/$1.png" ${4:-}
    sips -Z 1024 "docs/$1.png" >/dev/null
}
shot 00_spectrum_title      title 300 orig
shot 01_hires_title         ui1 800
shot 02_spectrum_central    ui2 300 orig
shot 03_hires_central       ui3 60
shot 04_hires_kong_demo     ui1 2900
shot 05_hires_final_barrier ui3 1985
shot 06_hires_skylab        ui3 4520
shot 07_hires_solar         ui3 4660
shot 08_hires_eugene        ui3 4780
shot 09_hires_game_over     ui3 7100
