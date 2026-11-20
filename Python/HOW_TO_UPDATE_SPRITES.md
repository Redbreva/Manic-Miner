# How-To: Updating Sprites, Regenerating the Comparison Sheet & Rebuilding the Apps

Both the **Python** (`Python/`) and **Rust** (`Rust/`) versions of **Manic Miner** read their graphics from the shared PNG folders inside `Python/assets/`:

- **Hi-Res Mode (`F12` = `HI-RES`)**: `Python/assets/sprites_hires/`
- **Original 48K Mode (`F12` = `ORIG 48K`)**: `Python/assets/sprites_lores/`

Whenever you edit, replace, or generate new PNG images in `Python/assets/sprites_hires/` (or `sprites_lores/`), follow the steps below from the project root directory (`/Users/mark/Documents/Programming Projects/ManicMiner`).

---

## Quick Reference 

## (Update Sheet + Rebuild Both `.app` Bundles)

Open a Terminal in the `ManicMiner` project root folder and run:

```bash
cd "/Users/mark/Documents/Programming Projects/ManicMiner"
.venv/bin/python Python/Generate/generate_sprite_sheet.py
bash Python/build_app.sh
bash Rust/build_app.sh
```

---

## Step-by-Step Guide

### 1. Sprite Naming & Size Conventions (`Python/assets/sprites_hires/`)

All PNG files must have a transparent background (`RGBA`). If a file is larger or smaller than its target size, the game automatically smooth-scales it, but matching the native resolution below gives the sharpest results:

| Asset Type | Filename Pattern | Native Hi-Res Size | Native Lo-Res Size | Notes |
|---|---|---|---|---|
| **Miner Willy** | `WILLY-0.png` .. `WILLY-7.png` | `64×64` | `16×16` | Frames `0..3` walk right; `4..7` walk left |
| **Collectible Item** | `C<XX>-ITEM.png` (e.g. `C01-ITEM.png`) | `32×32` | `8×8` | `<XX>` is the 2-digit cavern number (`00`–`19`) |
| **Portal (Closed / Open)** | `C<XX>-PORTAL.png`, `C<XX>-PORTAL-OPEN.png` | `64×64` | `16×16` | `PORTAL-OPEN` is shown when all items are collected |
| **Cavern Tiles** | `C<XX>-FLOOR.png`, `CRUMB`, `WALL`, `CONV`, `NAST1`, `NAST2`, `EXTRA` | `32×32` | `8×8` | `CRUMB` (crumbling floor) and `CONV` (conveyor) animate automatically |
| **Switches (Caverns 07, 11, 15)** | `C<XX>-EXTRA.png`, `C<XX>-EXTRA-ON.png` | `32×32` | `8×8` | Ceiling-mounted lever hanging down; `EXTRA-ON` (lever swung right) is shown once Willy jumps up and flips it |
| **Horizontal Guardians** | `C<XX>-HGUARD-0.png` .. `C<XX>-HGUARD-7.png` | `64×64` | `16×16` | Frames `0..3` move right; `4..7` move left |
| **Vertical Guardians** | `C<XX>-VGUARD-0.png` .. `C<XX>-VGUARD-3.png` | `64×64` | `16×16` | Used in Caverns `08`, `10`, `11`, `12`, `14`, `16`–`19` |
| **Eugene (Cavern 04)** | `C04-EUGENE.png` | `64×64` | `16×16` | Eugene's Lair vertical boss |
| **Kong Beast (Caverns 07, 11)** | `C07-KONG-0..3.png`, `C11-KONG-0..3.png` | `64×64` | `16×16` | `0..1` = standing on ledge; `2..3` = falling upside-down |
| **Title Picture** | `TITLE-PICTURE.png` | `1024×256` | `256×64` | Top third of The Final Barrier (Cavern 19); cavern openings transparent |
| **Title Picture (title screen)** | `TITLE-PICTURE-FULL.png` | `1024×256` | `256×64` | Same picture with the cavern openings painted as hillside; used on the title screen (falls back to `TITLE-PICTURE.png`) |
| **Title Logo & Piano** | `TITLE-LOGO.png` | `1024×256` | `256×64` | Middle third of the title screen; the game lights the piano keys and draws HD Willy on top |
| **Skylabs (Cavern 13)** | `C13-SKYLAB-0.png` .. `C13-SKYLAB-7.png` | `64×64` | `16×16` | `0` = falling intact; `1..7` = landing disintegration sequence |

---

### 2. Running the 3D Sprite Generator Scripts (`Python/Generate/`)

The custom 3D Phong-shaded sprite generators live in `Python/Generate/` and save their side-by-side preview strips into `Python/Preview/`:

```bash
# Regenerate Miner Willy (WILLY-0..7)
python3 Python/Generate/generate_realistic_willy.py

# Regenerate Tracked CRT Robot Guardians (C00, C07, C11, C16 HGUARD; C16 VGUARD)
python3 Python/Generate/generate_realistic_robot.py

# Regenerate Silver Skylab (C13), Purple Jellyfish (C17 VGUARD), Ice Resurfacer (C18 HGUARD),
# Scorpion (C15), Seal with Spinning Ball (C03), Yellow/Orange Ball (C18 VGUARD) and Green Ball (C17 HGUARD)
python3 Python/Generate/generate_skylab_jelly_zamboni_scorpion_seal.py

# Regenerate smooth FLOOR, CRUMB, WALL & CONV tiles (all caverns), PORTAL / PORTAL-OPEN (all caverns)
# and the Golden Switches (C07, C11, C15 EXTRA + flipped EXTRA-ON).
# Caverns with the standard Lo-Res floor / crumble design get the crisp stone-block floor and broken-crust
# crumble from Generate/floor_tiles_hd.py (needs scipy). C02, C05, C09, C12 and C13 have their own designs there
# (girders, truss, branch); C14 and the checkerboard crumbles (C06, C16) still use the older smooth treatment.
python3 Python/Generate/generate_tiles_portals_switches.py

# Regenerate the NAST2 hazards: 3D stalactites (C00, C01, C04, C07, C08, C11, C12, C15, C17, C18, C19),
# purple hanging spider (C02), ice crystal (C03), golden sea-mine (C05), leafy creeper (C09, frosted on C13)
# and cobalt tarantula (C16). C06 (spider) and C10/C14 (beam) come from their own generators.
python3 Python/Generate/generate_nasties2.py

# Regenerate the Hi-Res title picture: TITLE-PICTURE (top of The Final Barrier, with cut-outs) and
# TITLE-PICTURE-FULL (title screen, cut-outs filled in)
python3 Python/Generate/generate_title_picture.py

# Regenerate the Hi-Res title logo, PRESS ENTER text and piano keyboard (title screen middle third)
python3 Python/Generate/generate_title_logo.py

# Regenerate Waddling Emperor Penguin (C01-HGUARD-0..7)
python3 Python/Generate/generate_realistic_penguin.py

# Regenerate Australian Emu (C02) and Flapping Toilet (C04, C05)
python3 Python/Generate/generate_realistic_emu_and_toilet.py

# Regenerate 3D Metallic Keys (C00, C02, C03, C05, C06, C08, C16, C17, C18, C19)
python3 Python/Generate/generate_realistic_keys.py

# Regenerate Collectible Items (C01, C04, C07, C09, C10, C11, C12, C13, C14, C15)
python3 Python/Generate/generate_realistic_items.py

# Regenerate Arcade Pac-Man (C06 Yellow, C09 Blue) and King Kong Gorilla (C07, C11)
python3 Python/Generate/generate_realistic_pacman_and_kong.py
```

---

### 3. Regenerating the Comparison Sheets

To rebuild all three comparison sheets comparing Original 48K (`sprites_lores`), Archived Hi-Res (`sprites_hires_archive`), and current Hi-Res (`sprites_hires`):

```bash
.venv/bin/python Python/Generate/generate_sprite_sheet.py
```

- `Python/sprite_comparison.png` — All 64×64 sprites (`Lo-Res | Archived | Hi-Res`), grouped by category
- `Python/blocks_comparison.png` — All 32×32 blocks & items (`Lo-Res | Archived | Hi-Res`), grouped by tile type
- `Python/levels_comparison.png` — All 20 caverns (`C00`–`C19`), one row per level with Archived Hi-Res (left) vs New Hi-Res (right)

---

### 4. Rebuilding the Standalone macOS Applications

When running from source (`.venv/bin/python Python/main.py` or `cargo run --release` inside `Rust/`), both games load `Python/assets/sprites_hires/` directly from disk with no rebuild required.

However, the standalone double-clickable macOS `.app` bundles (**`Manic Miner.app`** and **`Manic Miner (Rust).app`**) package a copy of `Python/assets/` inside their `.app/Contents/Resources/` bundle so they can be distributed as self-contained apps. After changing any PNG assets, rebuild both `.app` bundles with:

#### Rebuild the Python App (`Manic Miner.app`)
```bash
bash Python/build_app.sh
```

#### Rebuild the Rust App (`Manic Miner (Rust).app`)
```bash
bash Rust/build_app.sh
```

---

### 5. Creating Release `.zip` Bundles for GitHub (Optional)

If you want to package both rebuilt `.app` bundles into `.zip` archives for a GitHub Release:

```bash
mkdir -p Releases
ditto -c -k --sequesterRsrc --keepParent "Manic Miner.app" "Releases/ManicMiner-Python-macOS.zip"
ditto -c -k --sequesterRsrc --keepParent "Manic Miner (Rust).app" "Releases/ManicMiner-Rust-macOS.zip"
```
