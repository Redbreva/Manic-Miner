# Manic Miner — Standalone Rust Edition (v0.2)

Feature-complete native Rust port of **Manic Miner**, matching the Python v0.2 edition.

## Features

- Embeds `Original_Source/ManicMiner.bin` directly at compile time (`include_bytes!`)
- All 20 caverns, exact Willy physics, crumbling floors, conveyors, items, portals, and all guardian types (horizontal, vertical, Eugene, Kong Beast + switches, Skylabs, Solar Power Generator light beam)
- Interactive 12-button **Function Key Strip (`F1`–`F12`)** at the bottom of the window
- **`F12` Hi-Res Toggle**: switches between `HI-RES` (file-backed `32×32` / `64×64` PNG sprites from `Python/assets/sprites_hires/`, native crisp HUD text, smooth Air Bar, modern polyphonic synth soundscape) and `ORIG 48K` (1983 Spectrum 256×192 display, `Python/assets/sprites_lores/` overrides, 1-bit beeper audio)
- **`F10` Fullscreen** toggle, Demo mode (`F11`), and `6031769` cheat code + teleport

## Building & Running

Run directly with Cargo:

```bash
cd Rust
cargo run --release
```

Or build the standalone macOS `.app` bundle (`Manic Miner (Rust).app`):

```bash
bash Rust/build_app.sh
```
