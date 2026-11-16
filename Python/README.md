# Manic Miner — Python Port

A faithful Python port of the 1983 ZX Spectrum 48K classic **Manic Miner**, converted from the Z80 assembly disassembly in `../Original_Source/ManicMiner.asm` (`ManicMiner.bin`).

## Features

- All 20 original caverns with authentic layouts, tiles, crumbling floors, conveyors, items, and portals
- All guardian types: horizontal guardians, vertical guardians, Eugene, Kong Beast (with both switches and collapsible wall/floor), Skylabs, and the Solar Power Generator light beam
- Authentic 256x192 ZX Spectrum display, 32x24 colour attributes (including BRIGHT and FLASH), and border colour
- Synthesized 1-bit ZX Spectrum beeper audio (*The Blue Danube* title screen with animated piano keys, *In the Hall of the Mountain King* in-game music, and original sound effects)
- Title screen scrolling banner, demo mode, Game Over boot sequence, and The Final Barrier swordfish ending
- Classic `6031769` cheat code + cavern teleportation (`6` + binary `1`–`5`)

## Running

From the `ManicMiner` root directory:

```bash
.venv/bin/python Python/main.py
```

Or with your own Python environment:

```bash
pip install -r Python/requirements.txt
python3 Python/main.py
```

### Options

- `--mute` — Disable beeper audio
- `--scale N` — Set initial window scale factor (default: `3`)
- `--cavern N` — Start directly in cavern `0`–`19`

## Controls

| Action | Keys |
|---|---|
| Move Left | `Left Arrow`, `Q`, `E`, `T`, `U`, `O`, `5` |
| Move Right | `Right Arrow`, `W`, `R`, `Y`, `I`, `P`, `8` |
| Jump | `Space`, `Up Arrow`, `Z`, `X`, `C`, `V`, `B`, `N`, `M`, `Shift`, `0`, `7` |
| Start Game (Title Screen) | `Enter` or `Space` |
| Toggle Music | `M` or `H`/`J`/`K`/`L`/`Enter` |
| Pause | `P` or `A`/`S`/`D`/`F`/`G` |
| Quit to Title | `Esc` or `Shift + Space` |
