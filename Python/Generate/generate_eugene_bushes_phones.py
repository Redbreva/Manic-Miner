"""Generate 3D Phong-shaded sprites & tiles for:
1. C04-EUGENE.png (64x64): Magnolia-toned, 3D-shaded Eugene Wasilewski with dark-rimmed glasses, arms & feet.
2. C00..C19-NAST1.png (32x32): 3D Spiky Bush / Thorny Briar for every level, coloured from each level's original NAST1 attribute.
3. C10-NAST2.png (32x32): Faithful 3D-shaded vertical red beam / stalactite matching the C10-NAST2 lo-res graphic.
4. C10-HGUARD-0..7.png & C10-VGUARD-0..3.png (64x64): Full-height 3D-shaded vintage rotary dial telephones in Yellow and Pink with ringing handset animation.
"""

from __future__ import annotations

import math
import os
import numpy as np
from PIL import Image


def _make_canvas(seed: int = 1004):
    S = 256
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)

    lx, ly, lz = -0.36, -0.46, 0.81
    ln = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / ln, ly / ln, lz / ln

    hx, hy, hz = lx, ly, lz + 1.0
    hn = math.sqrt(hx * hx + hy * hy + hz * hz)
    hx, hy, hz = hx / hn, hy / hn, hz / hn

    zbuf = np.full((S, S), -1e9, dtype=np.float32)
    rgb = np.zeros((S, S, 3), dtype=np.float32)
    alpha = np.zeros((S, S), dtype=np.float32)

    rng = np.random.default_rng(seed)
    noise = rng.normal(0.0, 1.0, (S, S)).astype(np.float32)

    def shade_write(
        my: np.ndarray,
        mx: np.ndarray,
        nx_v: np.ndarray,
        ny_v: np.ndarray,
        nz_v: np.ndarray,
        z_v: np.ndarray,
        edge_dist: np.ndarray,
        base_col: tuple[float, float, float],
        spec_strength: float = 0.42,
        shininess: float = 28.0,
        tex_amp: float = 0.018,
        bevel_dark: float = 0.48,
    ) -> None:
        vis = z_v >= zbuf[my, mx]
        if not np.any(vis):
            return
        my, mx = my[vis], mx[vis]
        nx_v, ny_v, nz_v = nx_v[vis], ny_v[vis], nz_v[vis]
        z_v = z_v[vis]
        edge_dist = edge_dist[vis]

        ndotl = np.maximum(0.0, nx_v * lx + ny_v * ly + nz_v * lz)
        ndoth = np.maximum(0.0, nx_v * hx + ny_v * hy + nz_v * hz)
        spec = (ndoth ** shininess) * spec_strength
        rim = ((1.0 - nz_v) ** 2.4) * 0.18
        bevel = np.clip((0.12 - edge_dist) / 0.12, 0.0, 1.0)

        shade = (0.32 + 0.68 * ndotl + rim + noise[my, mx] * tex_amp) * (1.0 - bevel_dark * bevel)
        spec = spec * (1.0 - bevel)

        for c in range(3):
            rgb[my, mx, c] = np.clip(base_col[c] * shade + 255.0 * spec, 0.0, 255.0)
        zbuf[my, mx] = z_v
        alpha[my, mx] = np.maximum(alpha[my, mx], np.clip(edge_dist * 24.0, 0.0, 1.0))

    def draw_superellipsoid(
        cx: float,
        cy: float,
        cz: float,
        rx: float,
        ry: float,
        rz: float,
        power: float,
        base_col: tuple[float, float, float],
        spec_strength: float = 0.42,
        shininess: float = 28.0,
        tex_amp: float = 0.018,
        tilt_rad: float = 0.0,
        bevel_dark: float = 0.48,
    ) -> None:
        dx0 = xx - cx
        dy0 = yy - cy
        if abs(tilt_rad) > 1e-4:
            ca, sa = math.cos(tilt_rad), math.sin(tilt_rad)
            dx = (dx0 * ca + dy0 * sa) / rx
            dy = (-dx0 * sa + dy0 * ca) / ry
        else:
            dx = dx0 / rx
            dy = dy0 / ry
        r_p = (np.abs(dx) ** power) + (np.abs(dy) ** power)
        mask = r_p <= 1.0
        if not np.any(mask):
            return
        my, mx = np.where(mask)
        rp_v = r_p[my, mx]
        nz_v = np.sqrt(np.maximum(0.0, 1.0 - (rp_v ** (2.0 / power))))
        nx_v = np.sign(dx[my, mx]) * (np.abs(dx[my, mx]) ** (power - 1.0))
        ny_v = np.sign(dy[my, mx]) * (np.abs(dy[my, mx]) ** (power - 1.0))
        if abs(tilt_rad) > 1e-4:
            ca, sa = math.cos(tilt_rad), math.sin(tilt_rad)
            nx_r = nx_v * ca - ny_v * sa
            ny_r = nx_v * sa + ny_v * ca
            nx_v, ny_v = nx_r, ny_r
        n_len = np.sqrt(nx_v * nx_v + ny_v * ny_v + nz_v * nz_v + 1e-6)
        nx_v, ny_v, nz_v = nx_v / n_len, ny_v / n_len, nz_v / n_len
        z_v = cz + rz * nz_v
        edge_dist = 1.0 - (rp_v ** (1.0 / power))
        shade_write(my, mx, nx_v, ny_v, nz_v, z_v, edge_dist, base_col, spec_strength, shininess, tex_amp, bevel_dark)

    def draw_capsule(
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        cz: float,
        r0: float,
        r1: float,
        rz: float,
        base_col: tuple[float, float, float],
        spec_strength: float = 0.42,
        shininess: float = 28.0,
        tex_amp: float = 0.018,
        bevel_dark: float = 0.48,
    ) -> None:
        vx, vy = x1 - x0, y1 - y0
        seg_len2 = max(1e-4, vx * vx + vy * vy)
        t = np.clip(((xx - x0) * vx + (yy - y0) * vy) / seg_len2, 0.0, 1.0)
        px = x0 + t * vx
        py = y0 + t * vy
        rad = r0 + t * (r1 - r0)
        dx = (xx - px) / rad
        dy = (yy - py) / rad
        r2 = dx * dx + dy * dy
        mask = r2 <= 1.0
        if not np.any(mask):
            return
        my, mx = np.where(mask)
        r2_v = r2[my, mx]
        nz_v = np.sqrt(np.maximum(0.0, 1.0 - r2_v))
        nx_v, ny_v = dx[my, mx], dy[my, mx]
        z_v = cz + rz * nz_v
        edge_dist = 1.0 - np.sqrt(r2_v)
        shade_write(my, mx, nx_v, ny_v, nz_v, z_v, edge_dist, base_col, spec_strength, shininess, tex_amp, bevel_dark)

    return S, xx, yy, zbuf, rgb, alpha, noise, shade_write, draw_superellipsoid, draw_capsule


# ---------------------------------------------------------------------------
# 1. C04-EUGENE.png (64x64): Magnolia-toned, 3D-shaded Eugene with Dark-Rimmed Glasses
# ---------------------------------------------------------------------------
def render_eugene() -> Image.Image:
    S, xx, yy, zbuf, rgb, alpha, noise, shade_write, draw_superellipsoid, draw_capsule = _make_canvas(1004)
    cx = 128.0

    # Warm Magnolia / Creamy-Ivory Palette (NOT bright white!)
    magnolia_base = (232.0, 220.0, 194.0)      # Warm magnolia / parchment cream
    magnolia_warm = (218.0, 202.0, 174.0)      # Shaded lower-cheek / limb magnolia
    magnolia_tuft = (238.0, 226.0, 202.0)      # Crown & cheek hair tufts
    frame_dark = (26.0, 24.0, 30.0)            # Thick dark-rimmed tortoise/ebony glasses frame
    lens_tint = (214.0, 224.0, 228.0)          # Subtle reflective spectacle lens
    pupil_dark = (20.0, 22.0, 28.0)            # Expressive eyes behind the lenses
    mouth_dark = (48.0, 34.0, 32.0)            # Grinning mouth cavity

    # 1. Dangling Arms & Hands on Left & Right (matching original Eugene's raised shoulders & hanging hands!)
    for sign in (-1.0, 1.0):
        sh_x = cx + sign * 84.0
        sh_y = 108.0
        hand_x = cx + sign * 102.0
        hand_y = 186.0
        # Curved shoulder to elbow
        draw_capsule(cx + sign * 62.0, 108.0, sh_x + sign * 14.0, 114.0, 10.0, 14.0, 13.0, 16.0, magnolia_warm, 0.30, 20.0)
        # Vertical forearm dangling down
        draw_capsule(sh_x + sign * 14.0, 114.0, hand_x, hand_y, 12.0, 13.0, 12.0, 16.0, magnolia_warm, 0.30, 20.0)
        # Round clenched hand/fist at bottom of arm
        draw_superellipsoid(hand_x - sign * 4.0, hand_y + 8.0, 16.0, 16.0, 15.0, 18.0, 2.2, magnolia_base, 0.35, 22.0)

    # 2. Short Legs & Splayed Feet at the bottom (reaching y = 246 -> row 63!)
    for sign in (-1.0, 1.0):
        leg_x = cx + sign * 26.0
        draw_capsule(leg_x, 184.0, leg_x, 234.0, 10.0, 15.0, 14.0, 18.0, magnolia_warm, 0.28, 18.0)
        # Splayed outward foot at bottom (y = 236..247)
        draw_capsule(leg_x - sign * 4.0, 236.0, leg_x + sign * 36.0, 238.0, 14.0, 12.0, 10.5, 16.0, magnolia_base, 0.35, 22.0)

    # 3. Fluffy / Scruffy Side Hair & Brow Tufts around the Head (giving Eugene his iconic jagged/frizzy silhouette)
    # for tuft_y, tuft_rx in ((62.0, 88.0), (84.0, 96.0), (144.0, 84.0), (166.0, 72.0)):
    #    draw_superellipsoid(cx, tuft_y, 12.0, tuft_rx, 16.0, 22.0, 2.4, magnolia_tuft, 0.28, 18.0, 0.03)
    # Top crown tuft reaching y = 10 -> row 0!
    # draw_superellipsoid(cx, 26.0, 16.0, 42.0, 18.0, 24.0, 2.4, magnolia_tuft, 0.30, 20.0, 0.03)

    # 4. Main Sculpted 3D Magnolia Head/Body Egg (cx=128, cy=110, rx=78, ry=88)
    draw_superellipsoid(cx, 110.0, 18.0, 76.0, 86.0, 58.0, 2.2, magnolia_base, 0.36, 24.0, 0.022, bevel_dark=0.42)

    # Subtle 3D cheek & nose contour in warm magnolia
    draw_superellipsoid(cx - 38.0, 136.0, 62.0, 22.0, 16.0, 16.0, 2.0, magnolia_warm, 0.32, 20.0, bevel_dark=0.2)
    draw_superellipsoid(cx + 38.0, 136.0, 62.0, 22.0, 16.0, 16.0, 2.0, magnolia_warm, 0.32, 20.0, bevel_dark=0.2)
    # Button nose nestled just below the glasses bridge
    draw_superellipsoid(cx, 124.0, 76.0, 13.0, 11.0, 14.0, 2.0, magnolia_base, 0.42, 26.0, bevel_dark=0.3)

    # 5. Iconic Thick Dark-Rimmed Geek Glasses (Square/Wayfarer frames + thick bridge + temple arms)
    # Temple arms extending out to the sides of the head
    draw_capsule(cx - 86.0, 88.0, cx + 86.0, 88.0, 66.0, 7.5, 7.5, 10.0, frame_dark, 0.75, 44.0)
    # Thick central nose bridge connecting left and right frames
    draw_capsule(cx - 18.0, 96.0, cx + 18.0, 96.0, 80.0, 9.5, 9.5, 12.0, frame_dark, 0.80, 48.0)

    for sign in (-1.0, 1.0):
        gx = cx + sign * 38.0
        gy = 96.0
        # Outer thick dark rim of the spectacle frame (rounded-square power=3.6)
        draw_superellipsoid(gx, gy, 76.0, 29.0, 27.0, 14.0, 3.6, frame_dark, 0.82, 48.0, 0.01, bevel_dark=0.3)
        # Slightly recessed glass lens inside the dark frame
        draw_superellipsoid(gx, gy, 84.0, 20.5, 18.5, 8.0, 3.4, lens_tint, 0.92, 60.0, 0.005, bevel_dark=0.25)
        # Subtle pupil / eye looking out from behind the glasses + bright lens reflection glint
        draw_superellipsoid(gx + sign * 2.0, gy + 2.0, 90.0, 6.5, 7.5, 4.0, 2.0, pupil_dark, 0.85, 52.0, 0.0, bevel_dark=0.1)
        draw_capsule(gx - 11.0, gy - 10.0, gx - 4.0, gy - 3.0, 93.0, 3.2, 2.2, 2.0, (255.0, 255.0, 255.0), 1.0, 64.0, 0.0, bevel_dark=0.0)

    # 6. Classic Cheeky Curved Smile (matching the original's upturned mouth corners)
    smile_pts = [
        (cx - 32.0, 154.0, cx - 18.0, 166.0),
        (cx - 18.0, 166.0, cx + 18.0, 166.0),
        (cx + 18.0, 166.0, cx + 32.0, 154.0),
    ]
    for x0, y0, x1, y1 in smile_pts:
        draw_capsule(x0, y0, x1, y1, 74.0, 6.5, 6.5, 8.0, mouth_dark, 0.35, 22.0)
    # Smile dimples at corners
    for sign in (-1.0, 1.0):
        draw_superellipsoid(cx + sign * 34.0, 152.0, 74.0, 7.5, 7.5, 8.0, 2.0, mouth_dark, 0.35, 22.0)

    rgba = np.zeros((S, S, 4), dtype=np.uint8)
    rgba[..., 0:3] = np.clip(rgb, 0.0, 255.0).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0.0, 255.0).astype(np.uint8)
    img = Image.fromarray(rgba, mode="RGBA")
    return img.crop((8, 8, 248, 248)).resize((64, 64), Image.Resampling.LANCZOS)


# ---------------------------------------------------------------------------
# 2. C00..C19-NAST1.png (32x32): 3D Spiky Bush / Thorny Briar coloured from each cavern's original NAST1
# ---------------------------------------------------------------------------
def render_spiky_bush(base_rgb: tuple[int, int, int]) -> Image.Image:
    S, xx, yy, zbuf, rgb, alpha, noise, shade_write, draw_superellipsoid, draw_capsule = _make_canvas(1005)

    # Derive rich 3D foliage, bright thorn tips, and dark woody stem colours from the original Spectrum colour!
    br, bg, bb = float(base_rgb[0]), float(base_rgb[1]), float(base_rgb[2])
    foliage_main = (br * 0.82 + 18.0, bg * 0.82 + 18.0, bb * 0.82 + 18.0)
    foliage_deep = (br * 0.52 + 10.0, bg * 0.52 + 10.0, bb * 0.52 + 10.0)
    branch_col = (br * 0.68 + 24.0, bg * 0.68 + 20.0, bb * 0.68 + 16.0)
    thorn_bright = (
        min(255.0, br * 0.75 + 95.0),
        min(255.0, bg * 0.75 + 95.0),
        min(255.0, bb * 0.75 + 85.0),
    )

    # 1. Background dense thorny foliage clusters so it reads unmistakably as a hazardous spiky bush
    clusters = [
        (120.0, 168.0, 8.0, 56.0, 44.0, foliage_deep),
        (82.0, 134.0, 10.0, 46.0, 38.0, foliage_deep),
        (166.0, 142.0, 10.0, 48.0, 40.0, foliage_deep),
        (118.0, 92.0, 12.0, 48.0, 38.0, foliage_main),
        (124.0, 148.0, 16.0, 50.0, 42.0, foliage_main),
    ]
    for cx_c, cy_c, cz_c, rx_c, ry_c, col_c in clusters:
        draw_superellipsoid(cx_c, cy_c, cz_c, rx_c, ry_c, 24.0, 2.1, col_c, 0.32, 18.0, 0.065, bevel_dark=0.52)

    # 2. Gnarled Spiky Branches radiating from the root base (matching the original 8x8 NAST1 branching silhouette!)
    branches = [
        # Main central trunk from bottom (116, 248) up to center (114, 72)
        (116.0, 246.0, 114.0, 72.0, 22.0, 18.0, 12.0),
        # Upper-left fork (114, 86) -> (46, 18)
        (114.0, 86.0, 48.0, 20.0, 22.0, 13.0, 6.0),
        # Upper-right fork (114, 86) -> (182, 18)
        (114.0, 86.0, 180.0, 20.0, 22.0, 13.0, 6.0),
        # Mid-left branch (114, 144) -> (18, 82)
        (114.0, 144.0, 20.0, 82.0, 24.0, 14.0, 6.5),
        # Lower-left branch (114, 188) -> (22, 168)
        (114.0, 188.0, 24.0, 168.0, 24.0, 13.0, 6.5),
        # Mid-right branch (116, 174) -> (234, 112)
        (116.0, 174.0, 234.0, 112.0, 24.0, 14.0, 6.5),
    ]
    for x0, y0, x1, y1, cz_b, r0, r1 in branches:
        draw_capsule(x0, y0, x1, y1, cz_b, r0, r1, 18.0, branch_col, 0.45, 24.0, 0.04, bevel_dark=0.50)

    # 3. Razor-Sharp Conical Thorns / Spikes bristling outward in all directions (reaching all 4 edges of the 32x32 tile!)
    thorns = [
        # Top crown spikes (reaching y = 6 -> row 0!)
        (54.0, 28.0, 34.0, 8.0, 10.5),
        (114.0, 56.0, 114.0, 10.0, 11.0),
        (174.0, 28.0, 196.0, 8.0, 10.5),
        # Upper-left & mid-left spikes
        (74.0, 54.0, 42.0, 42.0, 9.5),
        (32.0, 88.0, 8.0, 68.0, 10.5),
        (58.0, 114.0, 28.0, 118.0, 9.5),
        # Lower-left spikes
        (36.0, 168.0, 8.0, 156.0, 10.5),
        (54.0, 182.0, 36.0, 218.0, 9.5),
        # Right & upper-right spikes
        (154.0, 54.0, 192.0, 46.0, 9.5),
        (168.0, 104.0, 206.0, 78.0, 10.0),
        (224.0, 118.0, 248.0, 94.0, 10.5),
        (216.0, 134.0, 248.0, 148.0, 10.0),
        # Lower-right & center-front spikes
        (168.0, 168.0, 214.0, 188.0, 10.5),
        (142.0, 196.0, 178.0, 228.0, 10.0),
        (92.0, 196.0, 66.0, 232.0, 9.5),
        (116.0, 132.0, 148.0, 108.0, 9.5),
        (112.0, 158.0, 78.0, 142.0, 9.5),
    ]
    for tx0, ty0, tx1, ty1, tr0 in thorns:
        draw_capsule(tx0, ty0, tx1, ty1, 32.0, tr0, 1.8, 14.0, thorn_bright, 0.72, 38.0, 0.015, bevel_dark=0.45)

    rgba = np.zeros((S, S, 4), dtype=np.uint8)
    rgba[..., 0:3] = np.clip(rgb, 0.0, 255.0).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0.0, 255.0).astype(np.uint8)
    img = Image.fromarray(rgba, mode="RGBA")
    return img.crop((6, 6, 250, 250)).resize((32, 32), Image.Resampling.LANCZOS)


# ---------------------------------------------------------------------------
# 3. C10-NAST2.png (32x32): Identical layout to the Lo-Res C10-NAST2 (vertical red column at pixel x=3)
# ---------------------------------------------------------------------------
def render_c10_nast2() -> Image.Image:
    """Render a 32x32 vertical red column matching C10-NAST2.png in sprites_lores (0x10 per row -> col 3 of 0..7)."""
    W, H = 32, 32
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # In the 8x8 tile, bit 0x10 is pixel column 3 (which maps to x = 12..16 in 32x32, center = 14.0)
    cx = 14.0
    half_w = 2.6
    dx = (xx - cx) / half_w
    mask = np.abs(dx) <= 1.0

    rgba = np.zeros((H, W, 4), dtype=np.uint8)
    if np.any(mask):
        my, mx = np.where(mask)
        dx_v = dx[my, mx]
        nz_v = np.sqrt(np.maximum(0.0, 1.0 - dx_v * dx_v))
        # Cylindrical 3D red shading with a bright core highlight so it matches the lo-res vertical red line cleanly
        shade = 0.45 + 0.55 * nz_v
        spec = (nz_v ** 12.0) * 0.35
        rgba[my, mx, 0] = np.clip(255.0 * shade + 255.0 * spec, 0.0, 255.0).astype(np.uint8)
        rgba[my, mx, 1] = np.clip(24.0 * shade + 180.0 * spec, 0.0, 255.0).astype(np.uint8)
        rgba[my, mx, 2] = np.clip(24.0 * shade + 180.0 * spec, 0.0, 255.0).astype(np.uint8)
        edge_a = np.clip((1.0 - np.abs(dx_v)) * 4.0, 0.0, 1.0)
        rgba[my, mx, 3] = np.clip(edge_a * 255.0, 0.0, 255.0).astype(np.uint8)

    return Image.fromarray(rgba, mode="RGBA")


# ---------------------------------------------------------------------------
# 4. C10-HGUARD-0..7 & C10-VGUARD-0..3 (64x64): Two-Tone Yellow & Pink Old-Fashioned Rotary Dial Telephone
# ---------------------------------------------------------------------------
def render_rotary_telephone(
    step: int,
    facing_left: bool = False,
    primary_yellow: bool = True,
) -> Image.Image:
    """Render a full-height (0..63) 3D Bakelite/Glossy Yellow & Pink vintage rotary dial telephone."""
    S, xx, yy, zbuf, rgb, alpha, noise, shade_write, draw_superellipsoid, draw_capsule = _make_canvas(1010 + step)
    cx = 128.0

    # Two-Tone Yellow & Pink Palette:
    # Both HGUARD and VGUARD feature both Yellow and Pink!
    # - HGUARD (primary_yellow=True): Sunny Glossy Yellow body & handset ear/mouthpieces with Hot-Pink handset grip, trim & dial accent
    # - VGUARD (primary_yellow=False): Vibrant Glossy Pink body & handset ear/mouthpieces with Sunny Yellow handset grip, trim & dial accent
    yellow_bright = (255.0, 214.0, 28.0)
    yellow_deep = (224.0, 172.0, 18.0)
    pink_bright = (255.0, 58.0, 198.0)
    pink_deep = (212.0, 32.0, 158.0)
    chrome_col = (210.0, 222.0, 238.0)
    dial_plate = (246.0, 248.0, 252.0)
    hole_dark = (32.0, 36.0, 48.0)

    if primary_yellow:
        body_main, body_trim = yellow_bright, pink_bright
        handset_bar, handset_cups = pink_bright, yellow_bright
        foot_col = pink_deep
    else:
        body_main, body_trim = pink_bright, yellow_bright
        handset_bar, handset_cups = yellow_bright, pink_bright
        foot_col = yellow_deep

    # 4-phase ringing / rocking animation matching the original ZX Spectrum telephone frames!
    # step 0: level, step 1: tilted right (+14 deg) & lifted, step 2: level, step 3: tilted left (-14 deg) & lifted
    tilt_deg = [0.0, 14.0, 0.0, -14.0][step & 3]
    if facing_left:
        tilt_deg = -tilt_deg
    handset_tilt = math.radians(tilt_deg)
    handset_lift = -5.0 if (step & 1) == 1 else 0.0
    body_bob = 0.0

    # 1. Coiled Telephone Cord loop on the side & Moulded Base Feet at the bottom (reaching y = 247 -> row 63!)
    for sign in (-1.0, 1.0):
        fx = cx + sign * 68.0
        fy = 236.0 + body_bob
        draw_superellipsoid(fx, fy, 18.0, 26.0, 11.0, 20.0, 2.6, foot_col, 0.65, 36.0)

    # Coiled spiral telephone cord on the left side connecting handset to base
    for coil_i, cy_c in enumerate((98.0, 122.0, 146.0, 170.0, 194.0)):
        ox = -4.0 if (coil_i & 1) == 0 else 4.0
        draw_superellipsoid(36.0 + ox, cy_c + body_bob, 14.0, 14.0, 9.5, 14.0, 2.2, body_trim, 0.68, 38.0, tilt_rad=0.25)

    # 2. Classic Sculpted Trapezoidal 1950s/60s Rotary Telephone Base (y = 86..236)
    # Wide lower base plinth (y = 198..236)
    draw_superellipsoid(cx, 214.0 + body_bob, 24.0, 96.0, 22.0, 38.0, 3.4, body_main, 0.78, 46.0)
    # Decorative two-tone accent stripe around the lower base skirt
    draw_superellipsoid(cx, 226.0 + body_bob, 28.0, 98.0, 8.5, 40.0, 3.6, body_trim, 0.80, 48.0)

    # Sloped pyramidal/trapezoidal main telephone housing (built from smooth overlapping 3D superellipsoid tiers)
    tiers = [
        (188.0, 90.0, 28.0, 42.0),
        (160.0, 80.0, 30.0, 44.0),
        (132.0, 70.0, 28.0, 42.0),
        (106.0, 60.0, 22.0, 38.0),
    ]
    for ty, trx, try_, trz in tiers:
        draw_superellipsoid(cx, ty + body_bob, 26.0, trx, try_, trz, 3.2, body_main, 0.78, 46.0)

    # Moulded side ridges (characteristic 300/500-series Bakelite phone shoulders)
    for sign in (-1.0, 1.0):
        draw_capsule(
            cx + sign * 48.0, 100.0 + body_bob,
            cx + sign * 82.0, 206.0 + body_bob,
            48.0, 12.0, 18.0, 24.0, body_main, 0.82, 48.0,
        )

    # 3. Chrome Cradle Prongs / Plungers at the top of the body (y = 66..96)
    for sign in (-1.0, 1.0):
        px = cx + sign * 42.0
        # Twin chrome cradle horns
        draw_capsule(px - 10.0, 92.0 + body_bob, px - 14.0, 66.0 + body_bob, 36.0, 6.5, 5.0, 12.0, chrome_col, 0.92, 58.0)
        draw_capsule(px + 10.0, 92.0 + body_bob, px + 14.0, 66.0 + body_bob, 36.0, 6.5, 5.0, 12.0, chrome_col, 0.92, 58.0)
        draw_capsule(px - 12.0, 88.0 + body_bob, px + 12.0, 88.0 + body_bob, 38.0, 7.5, 7.5, 14.0, chrome_col, 0.92, 58.0)

    # 4. Large Iconic Circular Rotary Dial on the Front Face (cx=128, cy=160, R=48)
    dial_cx, dial_cy = cx, 160.0 + body_bob
    # Outer two-tone bezel ring around the rotary dial
    draw_superellipsoid(dial_cx, dial_cy, 62.0, 52.0, 52.0, 14.0, 2.0, body_trim, 0.85, 50.0)
    # Crisp white/ivory number plate
    draw_superellipsoid(dial_cx, dial_cy, 70.0, 44.0, 44.0, 10.0, 2.0, dial_plate, 0.75, 42.0)

    # 10 Circular Finger Holes arranged around the rotary dial wheel (rotated slightly with step!)
    dial_rot = (step & 3) * 0.18
    for h_i in range(10):
        # Classic rotary dial arc from ~40 deg clockwise to ~310 deg
        h_ang = math.radians(50.0 + h_i * 28.0) + dial_rot
        hx_c = dial_cx + math.cos(h_ang) * 30.0
        hy_c = dial_cy + math.sin(h_ang) * 30.0
        draw_superellipsoid(hx_c, hy_c, 77.0, 6.8, 6.8, 4.0, 2.0, hole_dark, 0.40, 24.0)

    # Chrome finger-stop bracket at the bottom-right of the rotary dial (around 35 deg)
    stop_ang = math.radians(28.0)
    draw_capsule(
        dial_cx + math.cos(stop_ang) * 46.0, dial_cy + math.sin(stop_ang) * 46.0,
        dial_cx + math.cos(stop_ang) * 24.0, dial_cy + math.sin(stop_ang) * 24.0,
        80.0, 6.5, 4.5, 6.0, chrome_col, 0.95, 60.0,
    )

    # Center two-tone telephone emblem cap inside the dial wheel
    draw_superellipsoid(dial_cx, dial_cy, 78.0, 15.5, 15.5, 8.0, 2.0, body_trim, 0.88, 52.0)
    draw_superellipsoid(dial_cx, dial_cy, 83.0, 9.5, 9.5, 5.0, 2.0, body_main, 0.88, 52.0)

    # 5. Heavy Sculpted Vintage Handset at the Top (reaches y = 8 -> row 0! Rocks/rings with handset_tilt)
    h_cx = cx
    h_cy = 38.0 + handset_lift
    ca_h, sa_h = math.cos(handset_tilt), math.sin(handset_tilt)

    # Central sculpted triangular/cylindrical grip bar of the handset
    grip_x0 = h_cx - ca_h * 74.0
    grip_y0 = h_cy - sa_h * 74.0
    grip_x1 = h_cx + ca_h * 74.0
    grip_y1 = h_cy + sa_h * 74.0
    draw_capsule(grip_x0, grip_y0, grip_x1, grip_y1, 46.0, 16.5, 16.5, 24.0, handset_bar, 0.84, 48.0)
    # Raised center ridge on top of handset bar (reaches y = 10 -> row 0!)
    draw_superellipsoid(
        h_cx + sa_h * 6.0, h_cy - ca_h * 6.0, 52.0,
        52.0, 18.0, 24.0, 2.6, handset_bar, 0.84, 48.0, tilt_rad=handset_tilt,
    )

    # Left & Right Angled Earpiece and Mouthpiece Bells
    for sign in (-1.0, 1.0):
        bell_x0 = h_cx + sign * ca_h * 68.0
        bell_y0 = h_cy + sign * sa_h * 68.0
        # Angle downwards & outwards like a classic Bakelite handset
        bell_x1 = bell_x0 + sign * ca_h * 22.0 - sa_h * 26.0
        bell_y1 = bell_y0 + sign * sa_h * 22.0 + ca_h * 26.0
        # Thick shoulder of the earpiece/mouthpiece
        draw_capsule(bell_x0, bell_y0, bell_x1, bell_y1, 50.0, 20.0, 25.0, 26.0, handset_cups, 0.85, 50.0)
        # Flared round Bakelite acoustic cup at the end of the handset
        draw_superellipsoid(
            bell_x1, bell_y1 + 4.0, 56.0,
            26.0, 16.0, 24.0, 2.4, handset_cups, 0.88, 52.0, tilt_rad=handset_tilt - sign * 0.35,
        )
        # Dark acoustic perforations rim on the underside of each cup
        draw_superellipsoid(
            bell_x1, bell_y1 + 10.0, 62.0,
            18.0, 8.0, 12.0, 2.2, body_trim, 0.75, 42.0, tilt_rad=handset_tilt - sign * 0.35,
        )

    rgba = np.zeros((S, S, 4), dtype=np.uint8)
    rgba[..., 0:3] = np.clip(rgb, 0.0, 255.0).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0.0, 255.0).astype(np.uint8)
    img = Image.fromarray(rgba, mode="RGBA")
    return img.crop((8, 8, 248, 248)).resize((64, 64), Image.Resampling.LANCZOS)


def main() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    base_dir = os.path.dirname(here) if os.path.basename(here) == "Generate" else here
    hi_dir = os.path.join(base_dir, "assets", "sprites_hires")
    lo_dir = os.path.join(base_dir, "assets", "sprites_lores")
    preview_dir = os.path.join(base_dir, "Preview")
    os.makedirs(hi_dir, exist_ok=True)
    os.makedirs(preview_dir, exist_ok=True)

    # 1. Generate C04-EUGENE.png (64x64)
    eugene_img = render_eugene()
    eugene_path = os.path.join(hi_dir, "C04-EUGENE.png")
    eugene_img.save(eugene_path)
    print(f"Saved {eugene_path} (size={eugene_img.size}, bbox={eugene_img.getbbox()})")

    # 2. Generate C00..C19-NAST1.png (32x32 Spiky Bush coloured from each cavern's lo-res NAST1 PNG)
    bush_cache: dict[tuple[int, int, int], Image.Image] = {}
    bush_samples: list[Image.Image] = []
    for c_idx in range(20):
        lo_path = os.path.join(lo_dir, f"C{c_idx:02d}-NAST1.png")
        lo_im = Image.open(lo_path).convert("RGBA")
        arr = np.array(lo_im)
        vis = arr[arr[..., 3] > 0][:, :3]
        col = (int(vis[0][0]), int(vis[0][1]), int(vis[0][2])) if len(vis) else (220, 220, 220)
        if col not in bush_cache:
            bush_cache[col] = render_spiky_bush(col)
            bush_samples.append(bush_cache[col])
        out_path = os.path.join(hi_dir, f"C{c_idx:02d}-NAST1.png")
        bush_cache[col].save(out_path)
        print(f"Saved {out_path} [color={col}] (size={bush_cache[col].size}, bbox={bush_cache[col].getbbox()})")

    # 3. Generate C10-NAST2.png (32x32 matching lo-res vertical red line)
    c10_n2 = render_c10_nast2()
    c10_n2_path = os.path.join(hi_dir, "C10-NAST2.png")
    c10_n2.save(c10_n2_path)
    print(f"Saved {c10_n2_path} (size={c10_n2.size}, bbox={c10_n2.getbbox()})")

    # 4. Generate C10-HGUARD-0..7.png & C10-VGUARD-0..3.png (64x64 Yellow & Pink Rotary Telephones)
    hphone_frames: list[Image.Image] = []
    for f in range(8):
        im = render_rotary_telephone(step=f & 3, facing_left=(f >= 4), primary_yellow=True)
        out_path = os.path.join(hi_dir, f"C10-HGUARD-{f}.png")
        im.save(out_path)
        hphone_frames.append(im)
        print(f"Saved {out_path} (size={im.size}, bbox={im.getbbox()})")

    vphone_frames: list[Image.Image] = []
    for f in range(4):
        im = render_rotary_telephone(step=f & 3, facing_left=False, primary_yellow=False)
        out_path = os.path.join(hi_dir, f"C10-VGUARD-{f}.png")
        im.save(out_path)
        vphone_frames.append(im)
        print(f"Saved {out_path} (size={im.size}, bbox={im.getbbox()})")

    # Save a combined preview sheet in Python/Preview/eugene_bush_phone_preview.png for visual verification
    prev = Image.new("RGBA", (1024, 280), (18, 22, 36, 255))
    # Row 1: Eugene (2x) + 5 Spiky Bush colour variants (3x) + C10-NAST2 (3x)
    prev.paste(eugene_img.resize((128, 128), Image.Resampling.NEAREST), (12, 12), eugene_img.resize((128, 128), Image.Resampling.NEAREST))
    for i, b_im in enumerate(bush_samples):
        up_b = b_im.resize((96, 96), Image.Resampling.NEAREST)
        prev.paste(up_b, (168 + i * 112, 28), up_b)
    up_n2 = c10_n2.resize((96, 96), Image.Resampling.NEAREST)
    prev.paste(up_n2, (168 + len(bush_samples) * 112, 28), up_n2)

    # Row 2: 4 HGUARD Yellow/Pink Telephones (2x) + 4 VGUARD Pink/Yellow Telephones (2x)
    for i in range(4):
        up_h = hphone_frames[i].resize((120, 120), Image.Resampling.NEAREST)
        prev.paste(up_h, (12 + i * 126, 150), up_h)
        up_v = vphone_frames[i].resize((120, 120), Image.Resampling.NEAREST)
        prev.paste(up_v, (516 + i * 126, 150), up_v)

    preview_path = os.path.join(preview_dir, "eugene_bush_phone_preview.png")
    prev.save(preview_path)
    print(f"Saved preview: {preview_path}")


if __name__ == "__main__":
    main()
