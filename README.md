# Manic Miner (for macOS and the web) — v2.6

A remake of **Matthew Smith's *Manic Miner***, the 1983 ZX Spectrum game, written in Swift. There are two versions, made from the same source:

- **macOS:** a native Mac app, ready to [download](https://github.com/Redbreva/Manic-Miner/releases/latest). It is built with **AppKit** and **AVFoundation**, uses no third-party code and downloads nothing.
- **Web:** the same game in a browser, on a Mac, Windows or Linux computer. You build it yourself: see [Web/README.md](Web/README.md).

Guide Miner Willy through 20 caverns. In each one, collect the flashing items before the air runs out, then get to the portal, which only opens once every item has gone. Watch out for the guardians, poisonous plants, crumbling floors and conveyor belts.

The game runs on the original's own data: the caverns, guardians and tunes come from the Spectrum game's 64K memory image. Play it with the **ZX Spectrum 48K picture and beeper**, or switch at any time to a **Hi-Res picture** with drawn art and softer, modern sounds (`F12`).

## Gallery

| Title Screen (Spectrum) | Title Screen (Hi-Res) | Central Cavern (Spectrum) |
|---|---|---|
| ![Spectrum title](docs/00_spectrum_title.png) | ![Hi-Res title](docs/01_hires_title.png) | ![Spectrum Central Cavern](docs/02_spectrum_central.png) |

| Central Cavern (Hi-Res) | Miner Willy meets the Kong Beast | The Final Barrier |
|---|---|---|
| ![Hi-Res Central Cavern](docs/03_hires_central.png) | ![Kong Beast](docs/04_hires_kong_demo.png) | ![The Final Barrier](docs/05_hires_final_barrier.png) |

| Skylab Landing Bay | Solar Power Generator | Eugene's Lair |
|---|---|---|
| ![Skylab Landing Bay](docs/06_hires_skylab.png) | ![Solar Power Generator](docs/07_hires_solar.png) | ![Eugene's Lair](docs/08_hires_eugene.png) |

| Game Over |
|---|
| ![Game over](docs/09_hires_game_over.png) |

## Downloads

| Release | What | Files |
|---|---|---|
| **v2.6** | Controller rumble (this code) | `Manic-Miner-v2.6-macOS-arm64.dmg` / `.zip` |
| **v2.5** | `P` pauses the game | `Manic-Miner-v2.5-macOS-arm64.dmg` / `.zip` |
| **v2.4** | A clean start | `Manic-Miner-v2.4-macOS-arm64.dmg` / `.zip` |
| **v2.3** | Standard window and a remembered display | `Manic-Miner-v2.3-macOS-arm64.dmg` / `.zip` |
| **v2.2** | Controller support and a new icon | `Manic-Miner-v2.2-macOS-arm64.dmg` / `.zip` |
| **v2.1** | Animated Hi-Res Willy | `Manic-Miner-v2.1-macOS-arm64.dmg` / `.zip` |
| **v2.0** | First native Swift app | `Manic-Miner-v2.0-macOS-arm64.dmg` / `.zip` |
| **v1.0** | The earlier Python and Rust versions, for Mac | `Manic-Miner-v1.0-Python-macOS-arm64.zip`, `Manic-Miner-v1.0-Rust-macOS-arm64.zip` |

Both are on the [Releases](../../releases) page. The app needs a Mac with Apple silicon and macOS 14 or later. It is ad hoc signed, not notarised: the first time, right-click **Manic Miner.app** and choose **Open** (or allow it in **System Settings › Privacy & Security**).

## What's New in v2.6

- **Controller rumble**: when a floor crumbles under you, when you land after a long fall, when the Kong Beast falls and when he lands, when you lose a life and when the boot comes down at the end of the game.

The game plays exactly as before.

## What Was New in v2.5

- **`P` pauses the game**: it was also a walk-right key, as on the Spectrum, so the pause ended at once.

## What Was New in v2.4

- **A clean start**: the key or button that starts a game no longer also makes Willy jump.

## What Was New in v2.3

- **The window matches the other games in the series**: it opens at the same size, larger on a big screen, keeps its shape and stops shrinking at 640 × 520.
- **The game remembers your display**: it now starts in the Spectrum picture the first time (it always started in Hi-Res), then in whichever you last chose with `F12`.
- **The key strip scales with the window**, so its labels no longer overlap when the window is small, and are easier to read when it is large.
- **Updated gallery**, showing the new shape.

The game is unchanged.

## What Was New in v2.2

- **Controllers**: play with a DualSense or Xbox controller, by USB or Bluetooth. The game uses it as soon as it connects, and the keyboard still works.
- **Losing the controller pauses the game**, and a message says when it has reconnected.
- **Low-battery warning** for the controller.
- **A Game menu**, and a **new app icon** with more of the cavern in it.

## What Was New in v2.1

- **Animated Hi-Res Miner Willy**: an 8-frame walking stride, locked step for step to his movement, a standing pose when he stops, and a turn to face the front when he changes direction. The Spectrum picture is unchanged.
- **New app icon** with the new Hi-Res Willy.
- **User guide in the downloads**: `Manic_Miner_UserGuide.pdf`, an illustrated A4 guide, is now beside the app in the .dmg and .zip.

## What Was New in v2.0

- **Native Swift app**: one small app with no Python or Rust runtime. The picture keeps its shape as the window is resized (`F10` or `Ctrl+Cmd+F` for full screen).
- **Proven against v1.0**: the Swift and Rust versions give byte-for-byte identical logs for 14,220 scripted frames covering the title screens, the demo through all 20 caverns, play in both pictures, the cheat, every function key, the key strip and two game overs: every drawing call, every picture and every sound.
- **Steadier Hi-Res text**: v1.0 drew the Hi-Res text in a random order, so an old score could sometimes show over the new one. It is now drawn in a fixed order.

## Key Features

- **Two pictures and two sound sets (`F12`)**: the Spectrum screen (256×192 with its border) and beeper, or a Hi-Res picture with drawn tiles, guardians and title art and modern sounds.
- **All 20 caverns** from the original, with the title tune, the in-game music, the demo and the swordfish ending.
- **Function keys**: choose any cavern (`F5` / `F6`), retry a cavern (`F9`), change the speed (`F8`), switch the cheat on (`F7`), or watch the demo (`F11`). Every function key also has a button on the red strip under the picture.
- **The original's cheat**: type `6031769` during a game, then hold `6` and press keys `1`–`5` to jump between caverns.

## Controls

Every key and controller button is listed in [`CONTROLS.md`](CONTROLS.md).

- **Move**: `←` `→`, or the Spectrum keys `Q` `E` `T` `U` `O` (left) and `W` `R` `Y` `I` (right) · **Jump**: `Space`, `↑`, `Shift`, `Z`–`M`, `0` or `7`
- **Game**: `Enter` start · `A`–`G` or `P` pause · `H`–`L` music on or off · `Esc` (or `Shift+Space`) back to the title screen
- **Controllers (Xbox / PlayStation)**: left stick or D-pad walk · `A` / `Cross` jump and start · `Menu` / `Options` pause · rumble for falls, crumbling floors, the Kong Beast and lost lives
- **Function keys** (`F1`–`F12`, or click the red strip under the picture): start / title · pause · music · sound · previous cavern · next cavern · cheat · speed · retry cavern · full screen · demo · Spectrum / Hi-Res

On a Mac keyboard you may need to hold `fn` for the function keys, and macOS may use some of them itself; the strip's buttons always work.

## User Guide

The illustrated user guide, `Manic_Miner_UserGuide.pdf`, is packed beside the app in the release downloads.

It is built from `docs/guide/Manic_Miner_UserGuide.md` by `python3 docs/guide/build_guide.py` (it needs `wordcraft-cli`, and Swift to check the page layout). Edit the Markdown, not the PDF: the PDF is not kept in the repository, and `./package_release.sh` rebuilds it.

## Building & Testing

```bash
./run_tests.sh          # the proof tests (about 20 seconds)
./bundle_app.sh         # ~/Developer/Builds/Manic-Miner/Manic Miner.app
./package_release.sh 2.6
```

Everything builds outside iCloud Drive, in `~/Developer/Builds/Manic-Miner` (`MANIC_MINER_BUILD_DIR` to change it). `docs/make_gallery.sh` renders the gallery pictures with the app's `--snapshot` option.

## Project Structure

- [`Sources/ManicMinerCore/`](Sources/ManicMinerCore/): the game, with no Mac frameworks
  - `Data.swift`: the original's memory image and the parts the game reads from it
  - `Game.swift`: the caverns, Willy, the guardians, the title screen, the demo and the function keys
  - `Spectrum.swift`, `Font.swift`: the Spectrum screen, its colours and its font
  - `HiResArt.swift`: the Hi-Res art, loaded from `assets/`
  - `Sound.swift`: the beeper and modern sounds
  - `Screen.swift`, `KeyStrip.swift`, `Painter.swift`: the window layout, the function-key strip and the drawing calls
  - `Trace.swift`: the proof log and the key-script player
- [`Sources/ManicMinerApp/`](Sources/ManicMinerApp/): the Mac app (window, Core Graphics drawing, sound, keys, snapshots)
- [`Sources/ManicMinerTrace/`](Sources/ManicMinerTrace/): `manic-miner-trace`, which prints the proof log
- [`Tests/`](Tests/): the proof tests and their key scripts, with the v1.0 Rust results pinned
- [`Original_Source/`](Original_Source/): `ManicMiner.bin`, the original's 64K memory image, and its disassembly
- [`Web/`](Web/): the web version
- [`assets/`](assets/): the Hi-Res and Spectrum-size art and the app icon
- [`docs/`](docs/): the gallery; [`docs/guide/`](docs/guide/): the guide's source (see User Guide).

### The web version

`Web` builds the same game for a web browser, from the same source: see [Web/README.md](Web/README.md). It is not part of the Mac downloads, and the Mac app doesn't need it.
