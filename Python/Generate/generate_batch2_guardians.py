"""Batch 2 — Remaining Character Identity: Custom 3D Blinn-Phong shaded guardians for:
1. C14-HGUARD-0..7 (The Bank, Cyan):       Hopping 3D Cyan Steel Bank Safe / Strongbox (with dial & handle)
2. C14-VGUARD-0..3 (The Bank, Yellow):     3D Golden Wind-Up Vault Tumbler (spinning butterfly key + pulsing rings)
3. C16-VGUARD-0..3 (The Warehouse, Blue):  3D Cobalt Hydraulic Warehouse Press / Crushing Pallet Stack
4. C17-HGUARD-0..7 (Amoebatrons' Revenge, Green): 3D Emerald Wheeled Periscope / Mast Cart (spinning spoked wheels)

All sprites are rendered at 256x256 with 3D Blinn-Phong shading via Canvas and downsampled to 64x64 RGBA PNGs.
Run with system python3 (numpy + Pillow).
"""

from __future__ import annotations

import math
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE) if os.path.basename(HERE) == "Generate" else HERE
sys.path.insert(0, HERE)

from generate_skylab_jelly_zamboni_scorpion_seal import Canvas  # noqa: E402


def to_64(img: Image.Image) -> Image.Image:
    """Premultiplied-alpha downsample from 256x256 to 64x64 for crisp, halo-free edges."""
    a = np.asarray(img).astype(np.float32)
    pm = a.copy()
    pm[..., :3] *= pm[..., 3:4] / 255.0
    small = np.asarray(
        Image.fromarray(pm.astype(np.uint8), "RGBA").resize((64, 64), Image.Resampling.LANCZOS)
    ).astype(np.float32)
    al = small[..., 3:4] / 255.0
    small[..., :3] = np.where(al > 1e-3, small[..., :3] / np.maximum(al, 1e-3), 0.0)
    return Image.fromarray(np.clip(small, 0, 255).astype(np.uint8), "RGBA")


def _rim_boost(img: Image.Image, rim_rgb: tuple[int, int, int], strength: float = 0.45) -> Image.Image:
    """Add a subtle crisp rim-light around the outer 1-2px edge of a 64x64 sprite so it pops on dark caverns."""
    a = np.asarray(img).astype(np.float32)
    al = a[..., 3] / 255.0
    # Approximate interior erosion via min of 4-neighbors
    eroded = np.minimum(
        np.minimum(np.roll(al, 1, 0), np.roll(al, -1, 0)),
        np.minimum(np.roll(al, 1, 1), np.roll(al, -1, 1)),
    )
    edge = np.clip(al - eroded, 0.0, 1.0) * (al > 0.25)
    rim = np.array(rim_rgb, dtype=np.float32)
    a[..., :3] = np.clip(
        a[..., :3] * (1.0 - strength * edge[..., None]) + rim[None, None] * (strength * edge[..., None]),
        0,
        255,
    )
    return Image.fromarray(a.astype(np.uint8), "RGBA")


# =================================================================================================
# 1. C14-HGUARD: Cyan Steel Bank Safe / Strongbox (The Bank, 8 frames: 0..3 right, 4..7 left)
# =================================================================================================
def render_c14_bank_safe(step: int, flip: bool) -> Image.Image:
    """Playful hopping 3D cyan bank strongbox matching the Lo-Res C14-HGUARD bounce & rectangular safe shape."""
    c = Canvas(flip=flip, seed=6140 + step)

    # Smooth vertical bounce across the 4 walk frames (matches Lo-Res hopping rhythm without horizontal jitter)
    hop_y = (18.0, -8.0, -24.0, -6.0)[step]
    dial_ang = step * (math.pi / 2.0)

    cyan = (48.0, 212.0, 232.0)
    cyan_l = (128.0, 244.0, 255.0)
    cyan_d = (22.0, 118.0, 148.0)
    navy = (18.0, 42.0, 62.0)
    gold = (242.0, 198.0, 68.0)
    chrome = (226.0, 236.0, 246.0)

    cy = 152.0 + hop_y
    x0, x1 = 36.0, 220.0
    y0, y1 = cy - 58.0, cy + 58.0

    # Little rubberized steel feet at bottom corners (squash slightly on landing frame 0)
    foot_h = 10.0 if step == 0 else 15.0
    for fx in (58.0, 198.0):
        c.ellipsoid(fx, y1 + foot_h * 0.45, 10.0, 15.0, foot_h, 12.0, cyan_d, spec=0.45, shin=26.0, bevel_dark=0.55)

    # Main heavy bevelled cyan safe body
    c.slab(
        [(x0, y0 + 14), (x0 + 14, y0), (x1 - 14, y0), (x1, y0 + 14),
         (x1, y1 - 14), (x1 - 14, y1), (x0 + 14, y1), (x0, y1 - 14)],
        14.0,
        cyan,
        bevel=18.0,
        height=30.0,
        spec=0.80,
        shin=42.0,
        bevel_dark=0.55,
    )

    # Top metallic sheen strip & recessed dark door frame
    c.slab(
        [(x0 + 16, y0 + 14), (x1 - 16, y0 + 14), (x1 - 16, y1 - 14), (x0 + 16, y1 - 14)],
        38.0,
        navy,
        bevel=6.0,
        height=8.0,
        spec=0.35,
        shin=20.0,
        bevel_dark=0.35,
    )

    # Raised cyan vault door panel inside the frame
    c.slab(
        [(x0 + 24, y0 + 22), (x1 - 24, y0 + 22), (x1 - 24, y1 - 22), (x0 + 24, y1 - 22)],
        44.0,
        cyan_l * np.array([0.85, 0.94, 0.98]),
        bevel=10.0,
        height=14.0,
        spec=0.75,
        shin=38.0,
        bevel_dark=0.50,
    )

    # Horizontal security band (matches the Lo-Res middle stripe)
    c.slab(
        [(x0 + 22, cy - 8), (x1 - 22, cy - 8), (x1 - 22, cy + 8), (x0 + 22, cy + 8)],
        54.0,
        cyan_d,
        bevel=4.0,
        height=6.0,
        spec=0.60,
        shin=30.0,
        bevel_dark=0.45,
    )

    # Brass hinges on the left edge
    for hy in (y0 + 34, y1 - 34):
        c.capsule(x0 + 8, hy - 10, x0 + 8, hy + 10, 56.0, 7.5, None, gold, spec=0.90, shin=52.0, bevel_dark=0.45)

    # Rotating chrome combination dial on the right side (matches Lo-Res right-side lock box)
    dx, dy = 166.0, cy + 2.0
    c.ellipsoid(dx, dy, 58.0, 26.0, 26.0, 14.0, navy, spec=0.45, shin=26.0, bevel_dark=0.35)
    c.ellipsoid(dx, dy, 66.0, 20.0, 20.0, 12.0, chrome, spec=1.0, shin=60.0, bevel_dark=0.45)
    # Rotating dial spokes / pointer
    for k in range(3):
        a = dial_ang + k * (2.0 * math.pi / 3.0)
        c.capsule(dx, dy, dx + 13.0 * math.cos(a), dy + 13.0 * math.sin(a), 76.0, 3.2, None, gold, spec=0.95, shin=55.0)
    c.ellipsoid(dx, dy, 80.0, 6.5, 6.5, 6.0, gold, spec=1.0, shin=60.0)

    # Cash-slot / handle bar on the upper-left door
    c.slab(
        [(x0 + 38, y0 + 30), (x0 + 96, y0 + 30), (x0 + 96, y0 + 44), (x0 + 38, y0 + 44)],
        60.0,
        navy,
        bevel=3.0,
        height=4.0,
        spec=0.25,
    )
    c.capsule(x0 + 44, y0 + 37, x0 + 90, y0 + 37, 66.0, 4.5, None, gold, spec=0.95, shin=56.0)

    # Corner steel rivets
    for rx_, ry_ in ((x0 + 12, y0 + 12), (x1 - 12, y0 + 12), (x0 + 12, y1 - 12), (x1 - 12, y1 - 12)):
        c.ellipsoid(rx_, ry_, 50.0, 5.5, 5.5, 5.0, chrome, spec=0.95, shin=56.0)

    return _rim_boost(to_64(c.image()), (175, 250, 255), strength=0.38)


# =================================================================================================
# 2. C14-VGUARD: Golden Wind-Up Vault Tumbler / Alarm Safe (The Bank, 4 frames: 0..3)
# =================================================================================================
def render_c14_windup_vault(frame: int) -> Image.Image:
    """3D golden square vault box with a spinning brass butterfly wind-up key on top and pulsing
    concentric security rings inside — 100% faithful to the Lo-Res C14-VGUARD."""
    c = Canvas(seed=6144 + frame)

    gold = (242.0, 198.0, 56.0)
    gold_l = (255.0, 236.0, 132.0)
    gold_d = (164.0, 114.0, 24.0)
    bronze = (58.0, 38.0, 14.0)
    amber = (255.0, 174.0, 36.0)

    # 1) Spinning butterfly wind-up key at the top (y=12..78)
    # Key rotation angle: 0° (wide), 45°, 90° (edge-on), 135°
    key_cos = (1.0, 0.58, 0.16, 0.58)[frame]
    # Vertical stem
    c.capsule(128.0, 52.0, 128.0, 88.0, 26.0, 11.0, 11.0, gold_d, spec=0.85, shin=44.0, bevel_dark=0.5)
    # Horizontal bar / wing loops foreshortened by key_cos
    wing_span = 62.0 * key_cos
    if key_cos > 0.25:
        c.capsule(128.0 - wing_span, 34.0, 128.0 + wing_span, 34.0, 30.0, 11.0, None, gold, spec=0.92, shin=52.0, bevel_dark=0.45)
        for sgn in (-1.0, 1.0):
            wx = 128.0 + sgn * wing_span
            w_rx = max(12.0, 24.0 * key_cos)
            c.ellipsoid(wx, 34.0, 32.0, w_rx, 24.0, 16.0, gold_l, spec=0.95, shin=56.0, bevel_dark=0.45)
            # Dark cutout hole in each butterfly wing
            if key_cos > 0.45:
                c.ellipsoid(wx, 34.0, 44.0, w_rx * 0.46, 10.5, 6.0, bronze, spec=0.2, bevel_dark=0.2)
    else:
        # Edge-on view of the key
        c.ellipsoid(128.0, 34.0, 34.0, 16.0, 25.0, 16.0, gold_l, spec=1.0, shin=60.0, bevel_dark=0.45)

    # 2) Heavy bevelled square golden vault housing (y=80..246, x=18..238)
    x0, x1, y0, y1 = 18.0, 238.0, 80.0, 244.0
    c.slab(
        [(x0, y0 + 12), (x0 + 12, y0), (x1 - 12, y0), (x1, y0 + 12),
         (x1, y1 - 12), (x1 - 12, y1), (x0 + 12, y1), (x0, y1 - 12)],
        16.0,
        gold,
        bevel=16.0,
        height=26.0,
        spec=0.85,
        shin=44.0,
        bevel_dark=0.55,
    )

    # Recessed dark-bronze square chamber
    c.slab(
        [(x0 + 18, y0 + 18), (x1 - 18, y0 + 18), (x1 - 18, y1 - 18), (x0 + 18, y1 - 18)],
        38.0,
        bronze,
        bevel=8.0,
        height=8.0,
        spec=0.25,
        shin=16.0,
        bevel_dark=0.30,
    )

    # 3) Concentric pulsing golden security rings / tumbler frames (animating smoothly across frames 0..3)
    cx, cy = 128.0, 162.0
    phase = frame / 4.0
    for ring_i in range(3):
        frac = ((ring_i / 3.0) + phase) % 1.0
        hw = 18.0 + frac * 68.0
        hh = 14.0 + frac * 50.0
        thick = 7.0 + (1.0 - frac) * 3.0
        r_col = gold_l if ring_i == 0 else (gold if ring_i == 1 else amber)
        z_ring = 48.0 + (1.0 - frac) * 14.0
        # Draw 4 bevelled bars forming the concentric rectangular security ring
        c.capsule(cx - hw, cy - hh, cx + hw, cy - hh, z_ring, thick, None, r_col, spec=0.92, shin=50.0, bevel_dark=0.4)
        c.capsule(cx - hw, cy + hh, cx + hw, cy + hh, z_ring, thick, None, r_col, spec=0.92, shin=50.0, bevel_dark=0.4)
        c.capsule(cx - hw, cy - hh, cx - hw, cy + hh, z_ring, thick, None, r_col, spec=0.92, shin=50.0, bevel_dark=0.4)
        c.capsule(cx + hw, cy - hh, cx + hw, cy + hh, z_ring, thick, None, r_col, spec=0.92, shin=50.0, bevel_dark=0.4)

    # Glowing central vault core jewel/dial
    core_r = 16.0 + 4.0 * math.sin(frame * math.pi / 2.0)
    c.ellipsoid(cx, cy, 66.0, core_r, core_r * 0.85, 14.0, gold_l, spec=1.0, shin=64.0, bevel_dark=0.4)

    # Corner brass bolts
    for rx_, ry_ in ((x0 + 12, y0 + 12), (x1 - 12, y0 + 12), (x0 + 12, y1 - 12), (x1 - 12, y1 - 12)):
        c.ellipsoid(rx_, ry_, 50.0, 6.5, 6.5, 5.5, gold_l, spec=1.0, shin=58.0)

    return _rim_boost(to_64(c.image()), (255, 236, 150), strength=0.35)


# =================================================================================================
# 3. C16-VGUARD: Cobalt Hydraulic Warehouse Press / Crushing Stack (The Warehouse, 4 frames: 0..3)
# =================================================================================================
def render_c16_hydraulic_press(frame: int) -> Image.Image:
    """3D bright-blue industrial hydraulic pallet press / compactor whose 3 riveted decks compress
    and expand rhythmically on chrome pistons — faithful to the Lo-Res C16-VGUARD."""
    c = Canvas(seed=6160 + frame)

    blue = (58.0, 120.0, 250.0)
    blue_l = (126.0, 182.0, 255.0)
    blue_d = (26.0, 58.0, 156.0)
    chrome = (218.0, 232.0, 248.0)
    steel_d = (56.0, 72.0, 104.0)

    # Compression factor: 0 = fully expanded, 1 = half compressed, 2 = tightly compressed, 3 = half expanded
    comp = (0.0, 0.55, 1.0, 0.55)[frame]
    top_y = 26.0 + comp * 30.0
    mid_y = 128.0
    bot_y = 230.0 - comp * 30.0

    # 1) Twin gleaming chrome hydraulic piston rods connecting top -> mid -> bottom decks
    for px in (78.0, 178.0):
        # Outer hydraulic cylinder sleeve
        c.capsule(px, top_y + 10.0, px, bot_y - 10.0, 22.0, 13.0, 13.0, steel_d, spec=0.70, shin=36.0, bevel_dark=0.5)
        # Bright chrome inner rod
        c.capsule(px, top_y + 10.0, px, bot_y - 10.0, 28.0, 8.0, 8.0, chrome, spec=1.0, shin=64.0, bevel_dark=0.35)
        # Blue collar rings near mid-deck
        for cy_r in (mid_y - 26.0 * (1.0 - 0.35 * comp), mid_y + 26.0 * (1.0 - 0.35 * comp)):
            c.slab(
                [(px - 17, cy_r - 7), (px + 17, cy_r - 7), (px + 17, cy_r + 7), (px - 17, cy_r + 7)],
                34.0,
                blue_d,
                bevel=4.0,
                height=8.0,
                spec=0.70,
                shin=36.0,
            )

    # 2) Three heavy bevelled cobalt-blue industrial steel decks with top tread teeth & rivets
    def draw_deck(cy: float, is_mid: bool = False) -> None:
        hh = 19.0 if is_mid else 20.0
        x0, x1 = (24.0, 232.0) if is_mid else (14.0, 242.0)
        # Main bevelled steel girder
        c.slab(
            [(x0, cy - hh + 6), (x0 + 6, cy - hh), (x1 - 6, cy - hh), (x1, cy - hh + 6),
             (x1, cy + hh - 6), (x1 - 6, cy + hh), (x0 + 6, cy + hh), (x0, cy + hh - 6)],
            40.0,
            blue,
            bevel=10.0,
            height=18.0,
            spec=0.80,
            shin=42.0,
            bevel_dark=0.55,
        )
        # Bright upper flange highlight strip
        c.slab(
            [(x0 + 8, cy - hh + 3), (x1 - 8, cy - hh + 3), (x1 - 8, cy - hh + 10), (x0 + 8, cy - hh + 10)],
            56.0,
            blue_l,
            bevel=3.0,
            height=5.0,
            spec=0.90,
            shin=52.0,
        )
        # Ribbed traction teeth along top edge (matches Lo-Res .#.#.#.# row)
        for tx in range(int(x0 + 18), int(x1 - 10), 28):
            c.slab(
                [(tx - 7, cy - hh - 7), (tx + 7, cy - hh - 7), (tx + 7, cy - hh + 2), (tx - 7, cy - hh + 2)],
                44.0,
                blue_l,
                bevel=3.0,
                height=8.0,
                spec=0.85,
                shin=48.0,
            )
        # Chrome rivets along the beam face
        for rx_ in (x0 + 20, 78.0, 128.0, 178.0, x1 - 20):
            c.ellipsoid(rx_, cy + 4.0, 60.0, 5.5, 5.5, 5.0, chrome, spec=1.0, shin=60.0)

    draw_deck(top_y, is_mid=False)
    draw_deck(mid_y, is_mid=True)
    draw_deck(bot_y, is_mid=False)

    return _rim_boost(to_64(c.image()), (155, 208, 255), strength=0.45)


# =================================================================================================
# 4. C17-HGUARD: Emerald Wheeled Radar / Periscope Rover (Amoebatrons' Revenge, 8 frames: 0..7)
# =================================================================================================
def render_c17_periscope_cart(step: int, flip: bool) -> Image.Image:
    """3D bright-green sci-fi wheeled radar/periscope rover for C17 (Amoebatrons' Revenge):
    boxy armored rover chassis with wheel fenders, twin spinning spoked wheels, angular hydraulic
    sensor mast with diagonal support struts, and a rectangular forward-facing optical scanner head."""
    c = Canvas(flip=flip, seed=6170 + step)

    green = (54.0, 208.0, 74.0)
    green_l = (142.0, 252.0, 146.0)
    green_d = (22.0, 108.0, 38.0)
    steel = (64.0, 76.0, 72.0)
    dark_hub = (18.0, 40.0, 24.0)
    chrome = (218.0, 242.0, 224.0)
    visor = (248.0, 236.0, 78.0)   # bright yellow-amber scanner eye
    cyan_gl = (110.0, 248.0, 238.0)

    wheel_ang = step * (math.pi / 4.0)
    bob = (0.0, -3.0, 0.0, -2.0)[step]
    cx = 128.0

    # 1) Diagonal dark-steel support struts bracing the mast to the rover deck (breaks any vertical-pole silhouette)
    c.capsule(cx - 42.0, 156.0 + bob, cx - 10.0, 96.0 + bob, 24.0, 5.5, None, steel, spec=0.70, shin=36.0)
    c.capsule(cx + 42.0, 156.0 + bob, cx + 10.0, 96.0 + bob, 24.0, 5.5, None, steel, spec=0.70, shin=36.0)

    # 2) Angular rectangular vertical scanner tower / mast (steel frame + green armor plates)
    c.slab(
        [(cx - 14.0, 56.0 + bob), (cx + 14.0, 56.0 + bob),
         (cx + 18.0, 154.0 + bob), (cx - 18.0, 154.0 + bob)],
        32.0,
        green_d,
        bevel=5.0,
        height=12.0,
        spec=0.75,
        shin=38.0,
        bevel_dark=0.52,
    )
    # Two horizontal armored cross-plates on the mast
    for ry in (86.0, 122.0):
        c.slab(
            [(cx - 24.0, ry - 6.0 + bob), (cx + 24.0, ry - 6.0 + bob),
             (cx + 24.0, ry + 6.0 + bob), (cx - 24.0, ry + 6.0 + bob)],
            44.0,
            green,
            bevel=4.0,
            height=9.0,
            spec=0.85,
            shin=46.0,
        )

    # 3) Wide boxy armored Optical Periscope / Radar Turret Head at the top (angular, facing right)
    hy = 40.0 + bob
    # Rear counterweight / radar fin on the back-left
    c.slab(
        [(cx - 56.0, hy - 14.0), (cx - 28.0, hy - 18.0),
         (cx - 28.0, hy + 14.0), (cx - 50.0, hy + 10.0)],
        36.0,
        green_d,
        bevel=5.0,
        height=12.0,
        spec=0.75,
        shin=40.0,
    )
    # Main rectangular turret head
    c.slab(
        [(cx - 32.0, hy - 22.0), (cx + 44.0, hy - 22.0), (cx + 52.0, hy - 12.0),
         (cx + 52.0, hy + 14.0), (cx + 42.0, hy + 20.0), (cx - 32.0, hy + 20.0)],
        44.0,
        green,
        bevel=9.0,
        height=18.0,
        spec=0.88,
        shin=48.0,
        bevel_dark=0.52,
    )
    # Top armored visor brow
    c.slab(
        [(cx - 26.0, hy - 22.0), (cx + 42.0, hy - 22.0),
         (cx + 42.0, hy - 13.0), (cx - 26.0, hy - 13.0)],
        58.0,
        green_l,
        bevel=3.0,
        height=5.0,
        spec=0.92,
    )
    # Recessed dark optical housing + glowing amber scanner eye facing forward (right)
    c.slab(
        [(cx + 4.0, hy - 10.0), (cx + 48.0, hy - 10.0),
         (cx + 48.0, hy + 10.0), (cx + 4.0, hy + 10.0)],
        58.0,
        dark_hub,
        bevel=3.0,
        height=4.0,
        spec=0.30,
    )
    # Scanning glowing lens bar (pulses slightly across frames)
    lens_x = cx + 28.0 + (4.0 * math.sin(step * math.pi / 2.0))
    c.ellipsoid(lens_x, hy, 66.0, 12.0, 7.5, 8.0, visor, spec=1.0, shin=68.0, bevel_dark=0.25)
    # Small twin side antenna fin on top-back
    c.capsule(cx - 18.0, hy - 20.0, cx - 30.0, hy - 36.0, 42.0, 3.2, None, chrome, spec=0.95, shin=56.0)
    c.ellipsoid(cx - 30.0, hy - 36.0, 48.0, 5.5, 5.5, 5.5, cyan_gl, spec=1.0, shin=64.0)

    # 4) Wide boxy armored Rover Hull & Wheel Fenders (y=144..198, x=18..238)
    c.slab(
        [(36.0, 146.0 + bob), (220.0, 146.0 + bob), (236.0, 164.0 + bob),
         (236.0, 194.0 + bob), (20.0, 194.0 + bob), (20.0, 164.0 + bob)],
        46.0,
        green,
        bevel=10.0,
        height=20.0,
        spec=0.86,
        shin=46.0,
        bevel_dark=0.55,
    )
    # Armored top deck highlight & recessed dark center engine grille
    c.slab(
        [(44.0, 149.0 + bob), (212.0, 149.0 + bob), (212.0, 156.0 + bob), (44.0, 156.0 + bob)],
        62.0,
        green_l,
        bevel=2.5,
        height=4.0,
        spec=0.92,
    )
    c.slab(
        [(94.0, 164.0 + bob), (162.0, 164.0 + bob), (162.0, 184.0 + bob), (94.0, 184.0 + bob)],
        60.0,
        dark_hub,
        bevel=3.0,
        height=4.0,
        spec=0.30,
    )
    # Three glowing status LEDs in the chassis grille
    for gx_ in (108.0, 128.0, 148.0):
        c.ellipsoid(gx_, 174.0 + bob, 66.0, 5.5, 4.5, 4.5, cyan_gl, spec=1.0, shin=64.0)
    # Front headlight (right side) & rear bumper (left side)
    c.ellipsoid(232.0, 176.0 + bob, 64.0, 6.5, 8.0, 6.0, visor, spec=1.0, shin=64.0)
    c.slab([(18.0, 170.0 + bob), (28.0, 170.0 + bob), (28.0, 188.0 + bob), (18.0, 188.0 + bob)],
           62.0, chrome, bevel=2.5, height=6.0, spec=0.95)

    # 5) Two armored spoked rover wheels tucked cleanly under the wheel fenders (y=216)
    for wx in (66.0, 190.0):
        wy = 216.0
        # Dark wheel-well fender arch
        c.ellipsoid(wx, wy - 4.0, 38.0, 38.0, 34.0, 12.0, dark_hub, ymax=wy + 4.0, spec=0.2)
        # Outer rubber/green treaded tire
        c.ellipsoid(wx, wy, 48.0, 30.0, 30.0, 16.0, steel, spec=0.65, shin=32.0, bevel_dark=0.55)
        c.ellipsoid(wx, wy, 56.0, 22.0, 22.0, 10.0, green_d, spec=0.75, shin=40.0, bevel_dark=0.45)
        # 4 rotating bright-green spokes
        for k in range(4):
            a = wheel_ang + k * (math.pi / 2.0)
            c.capsule(
                wx + 18.0 * math.cos(a), wy + 18.0 * math.sin(a),
                wx - 18.0 * math.cos(a), wy - 18.0 * math.sin(a),
                64.0, 3.8, None, green_l, spec=0.95, shin=55.0,
            )
        # Center chrome axle hub
        c.ellipsoid(wx, wy, 70.0, 8.0, 8.0, 7.5, chrome, spec=1.0, shin=64.0)

    return _rim_boost(to_64(c.image()), (165, 255, 165), strength=0.38)


# =================================================================================================
def main() -> None:
    hi_dir = os.path.join(BASE, "assets", "sprites_hires")

    # 1. C14-HGUARD-0..7 (Cyan Bank Safe)
    for f in range(8):
        im = render_c14_bank_safe(f & 3, flip=(f >= 4))
        im.save(os.path.join(hi_dir, f"C14-HGUARD-{f}.png"))

    # 2. C14-VGUARD-0..3 (Golden Wind-Up Vault)
    for f in range(4):
        im = render_c14_windup_vault(f)
        im.save(os.path.join(hi_dir, f"C14-VGUARD-{f}.png"))

    # 3. C16-VGUARD-0..3 (Cobalt Hydraulic Press)
    for f in range(4):
        im = render_c16_hydraulic_press(f)
        im.save(os.path.join(hi_dir, f"C16-VGUARD-{f}.png"))

    # 4. C17-HGUARD-0..7 (Emerald Wheeled Periscope Cart)
    for f in range(8):
        im = render_c17_periscope_cart(f & 3, flip=(f >= 4))
        im.save(os.path.join(hi_dir, f"C17-HGUARD-{f}.png"))

    print(f"Batch 2 complete: saved 24 guardian frames (C14-HGUARD-0..7, C14-VGUARD-0..3, C16-VGUARD-0..3, C17-HGUARD-0..7) to {hi_dir}")


if __name__ == "__main__":
    main()
