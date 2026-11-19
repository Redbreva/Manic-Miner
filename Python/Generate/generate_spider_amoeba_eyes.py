"""Generate 3D Phong-shaded sprites & tiles for:
1. C06-NAST2.png (32x32): 3D Spider character in yellow/golden-amber tones matching the original lo-res spider hazard.
2. C08-HGUARD-0..7.png & C08-VGUARD-0..3.png (64x64): 3D Wacky Amoebatrons faithful to the original radiating-pseudopod lo-res shape & colour theme (Bright Green HGUARD, Vibrant Magenta VGUARD).
3. C12/C19-HGUARD-0..7.png & C12/C19-VGUARD-0..3.png (64x64): Large 3D Blinking Eye with radiating eyelashes across the 4 blink phases, using the original lo-res colour cues:
   - C12-HGUARD: Magenta/Violet tones
   - C12-VGUARD: Pearlescent White/Silver tones
   - C19-HGUARD: Golden-Yellow tones
   - C19-VGUARD: Pearlescent White/Silver tones
"""

from __future__ import annotations

import math
import os
import numpy as np
from PIL import Image


def _make_canvas(seed: int = 2006):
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
        spec_strength: float = 0.52,
        shininess: float = 32.0,
        tex_amp: float = 0.02,
        bevel_dark: float = 0.50,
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
        rim = ((1.0 - nz_v) ** 2.4) * 0.22
        bevel = np.clip((0.12 - edge_dist) / 0.12, 0.0, 1.0)

        shade = (0.30 + 0.70 * ndotl + rim + noise[my, mx] * tex_amp) * (1.0 - bevel_dark * bevel)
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
        spec_strength: float = 0.52,
        shininess: float = 32.0,
        tex_amp: float = 0.02,
        tilt_rad: float = 0.0,
        bevel_dark: float = 0.50,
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
        spec_strength: float = 0.52,
        shininess: float = 32.0,
        tex_amp: float = 0.02,
        bevel_dark: float = 0.50,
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
# 1. C06-NAST2.png (32x32): 3D Spider Character in Yellow/Golden-Amber Tones
# ---------------------------------------------------------------------------
def render_c06_spider() -> Image.Image:
    S, xx, yy, zbuf, rgb, alpha, noise, shade_write, draw_superellipsoid, draw_capsule = _make_canvas(2006)
    cx = 128.0

    # Yellow / Golden-Amber Arachnid Palette
    yellow_bright = (255.0, 224.0, 36.0)
    yellow_gold = (242.0, 186.0, 22.0)
    amber_bronze = (196.0, 134.0, 14.0)
    stripe_dark = (72.0, 48.0, 12.0)
    eye_red = (235.0, 32.0, 28.0)

    # 1. Eight Articulated 2-Segment Spider Legs splayed symmetrically to all 4 corners (matching the lo-res 8x8 spider!)
    # Each tuple: (hip_y, knee_dx, knee_dy, tip_dx, tip_dy)
    leg_specs = [
        # Pair 1 (front/top legs reaching top-left and top-right corners!)
        (110.0, 54.0, -54.0, 110.0, -96.0),
        # Pair 2 (upper-mid legs reaching upper sides)
        (120.0, 74.0, -28.0, 116.0, -34.0),
        # Pair 3 (lower-mid legs reaching lower sides)
        (134.0, 74.0, 14.0, 116.0, 44.0),
        # Pair 4 (rear/bottom legs reaching bottom-left and bottom-right corners!)
        (146.0, 56.0, 54.0, 98.0, 96.0),
    ]
    for sign in (-1.0, 1.0):
        for hip_y, k_dx, k_dy, t_dx, t_dy in leg_specs:
            hx_p = cx + sign * 22.0
            kx_p = cx + sign * k_dx
            ky_p = hip_y + k_dy
            tx_p = cx + sign * t_dx
            ty_p = hip_y + t_dy
            # Femur (upper leg segment)
            draw_capsule(hx_p, hip_y, kx_p, ky_p, 14.0, 10.5, 8.5, 14.0, yellow_gold, 0.58, 32.0, 0.03)
            # Joint knuckle
            draw_superellipsoid(kx_p, ky_p, 17.0, 9.5, 9.5, 12.0, 2.0, yellow_bright, 0.65, 36.0)
            # Tibia/Tarsus (tapered lower leg segment down to sharp claw tip)
            draw_capsule(kx_p, ky_p, tx_p, ty_p, 15.0, 8.5, 3.8, 12.0, amber_bronze, 0.55, 30.0, 0.03)

    # 2. Plump Sculpted Spider Abdomen (Opisthosoma) at Top/Center (y = 34..128) with Wasp/Tiger Stripes
    draw_superellipsoid(cx, 82.0, 22.0, 46.0, 48.0, 40.0, 2.1, yellow_bright, 0.62, 36.0, 0.035)
    # Dark bronze-amber chevron markings across the yellow abdomen
    for st_y, st_w in ((62.0, 28.0), (80.0, 34.0), (98.0, 26.0)):
        draw_capsule(cx - st_w, st_y, cx + st_w, st_y, 58.0, 4.8, 4.8, 6.0, stripe_dark, 0.40, 22.0)

    # 3. Sculpted Cephalothorax (Head/Thorax) below the Abdomen (y = 122..182)
    draw_superellipsoid(cx, 148.0, 26.0, 34.0, 30.0, 34.0, 2.2, yellow_gold, 0.65, 38.0, 0.03)

    # 4. Pair of Curved Golden Chelicerae (Fangs / Pedipalps) at the bottom (reaching y = 242!)
    for sign in (-1.0, 1.0):
        fx0 = cx + sign * 16.0
        fy0 = 172.0
        fx1 = cx + sign * 24.0
        fy1 = 212.0
        fx2 = cx + sign * 12.0
        fy2 = 240.0
        draw_capsule(fx0, fy0, fx1, fy1, 24.0, 10.0, 8.0, 14.0, amber_bronze, 0.60, 34.0)
        draw_capsule(fx1, fy1, fx2, fy2, 26.0, 8.0, 3.2, 12.0, yellow_bright, 0.75, 42.0)

    # 5. Cluster of Glowing Ruby-Red Arachnid Eyes on the Front of the Cephalothorax
    for sign in (-1.0, 1.0):
        # Main anterior median eyes
        draw_superellipsoid(cx + sign * 11.0, 162.0, 56.0, 7.5, 7.5, 8.0, 2.0, eye_red, 0.90, 54.0)
        draw_superellipsoid(cx + sign * 9.5, 160.0, 63.0, 2.6, 2.6, 2.0, 2.0, (255.0, 255.0, 255.0), 1.0, 64.0)
        # Secondary lateral eyes
        draw_superellipsoid(cx + sign * 23.0, 154.0, 52.0, 5.2, 5.2, 6.0, 2.0, eye_red, 0.85, 50.0)

    rgba = np.zeros((S, S, 4), dtype=np.uint8)
    rgba[..., 0:3] = np.clip(rgb, 0.0, 255.0).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0.0, 255.0).astype(np.uint8)
    img = Image.fromarray(rgba, mode="RGBA")
    return img.crop((6, 6, 250, 250)).resize((32, 32), Image.Resampling.LANCZOS)


# ---------------------------------------------------------------------------
# 2. C08-HGUARD-0..7 & C08-VGUARD-0..3 (64x64): 3D Wacky Amoebatrons matching the Lo-Res Pseudopod Shape & Colour Theme
# ---------------------------------------------------------------------------
def render_amoebatron(
    step: int,
    facing_left: bool,
    primary_rgb: tuple[float, float, float],
) -> Image.Image:
    """Render a 3D gelatinous Amoebatron matching the original lo-res radiating-tentacle bitmap and colour theme."""
    S, xx, yy, zbuf, rgb, alpha, noise, shade_write, draw_superellipsoid, draw_capsule = _make_canvas(2008 + step)
    cx, cy = 128.0, 132.0

    # Derive rich 3D gelatinous bioluminescent palette from the lo-res color (Green for HGUARD, Magenta for VGUARD)
    pr, pg, pb = primary_rgb
    core_col = (
        min(255.0, pr * 0.85 + 32.0),
        min(255.0, pg * 0.85 + 32.0),
        min(255.0, pb * 0.85 + 32.0),
    )
    pod_col = (
        min(255.0, pr * 0.72 + 18.0),
        min(255.0, pg * 0.72 + 18.0),
        min(255.0, pb * 0.72 + 18.0),
    )
    tip_col = (
        min(255.0, pr * 0.90 + 68.0),
        min(255.0, pg * 0.90 + 68.0),
        min(255.0, pb * 0.90 + 68.0),
    )
    nucleus_col = (
        min(255.0, pr * 0.55 + 140.0),
        min(255.0, pg * 0.55 + 140.0),
        min(255.0, pb * 0.55 + 140.0),
    )

    # 4-phase organic pulsation matching the 4 lo-res Amoebatron frames (0: wide spread, 1: mid pulse, 2: contracted, 3: mid pulse)
    reach_scale = [1.04, 0.94, 0.82, 0.94][step & 3]
    wave_phase = (step & 3) * (math.pi * 0.5)

    # 1. Radiating Branching Pseudopods / Tentacles (matching the 12 organic arms of the original 16x16 lo-res Amoebatron!)
    # Angles around the clock (in degrees) and base lengths reaching out to the 0..63 edges
    arm_defs = [
        (-102.0, 108.0, -18.0),   # Top-left crown tentacle (reaches y = 10 -> row 0!)
        (-74.0,  112.0,  22.0),   # Top-right crown tentacle (reaches y = 10 -> row 0!)
        (-142.0, 104.0, -24.0),   # Upper-left hooked pseudopod
        (-36.0,  104.0,  26.0),   # Upper-right hooked pseudopod
        (180.0,  112.0,  18.0),   # Left horizontal pseudopod (reaches x = 10)
        (-4.0,   112.0, -18.0),   # Right horizontal pseudopod (reaches x = 246)
        (152.0,  106.0,  22.0),   # Lower-mid left pseudopod
        (24.0,   106.0, -22.0),   # Lower-mid right pseudopod
        (124.0,  108.0, -20.0),   # Bottom-left leg pseudopod (reaches y = 244 -> row 63!)
        (92.0,   112.0,   8.0),   # Bottom-center main stalk (reaches y = 246 -> row 63!)
        (58.0,   108.0,  20.0),   # Bottom-right leg pseudopod (reaches y = 244 -> row 63!)
    ]

    for idx_a, (ang_deg, base_len, bend_deg) in enumerate(arm_defs):
        # Keep top (-74) and bottom (92) anchor tentacles at full vertical reach so height is always 0..63,
        # while lateral tentacles pulse rhythmically with reach_scale!
        is_vertical_anchor = idx_a in (0, 1, 9)
        sc = 1.0 if is_vertical_anchor else reach_scale
        wiggle = math.sin(wave_phase + idx_a * 0.85) * 7.0

        a1 = math.radians(ang_deg + wiggle * 0.5)
        len1 = base_len * 0.56 * sc
        mx1 = cx + math.cos(a1) * len1
        my1 = cy + math.sin(a1) * len1

        a2 = a1 + math.radians(bend_deg + wiggle)
        len2 = base_len * 0.44 * sc
        mx2 = mx1 + math.cos(a2) * len2
        my2 = my1 + math.sin(a2) * len2

        # Inner thick pseudopod arm
        draw_capsule(cx, cy, mx1, my1, 14.0, 18.0, 11.5, 18.0, pod_col, 0.58, 34.0, 0.035)
        # Elbow vacuole nodule
        draw_superellipsoid(mx1, my1, 18.0, 12.5, 12.5, 16.0, 2.0, core_col, 0.65, 38.0, 0.03)
        # Outer pseudopod branch
        draw_capsule(mx1, my1, mx2, my2, 16.0, 11.0, 7.5, 15.0, pod_col, 0.60, 36.0, 0.035)
        # Swollen bulbous pseudopod tip (like the pixelated tips on the lo-res Amoebatron)
        draw_superellipsoid(mx2, my2, 22.0, 10.5, 10.5, 14.0, 2.0, tip_col, 0.78, 44.0, 0.02)

        # Secondary side-sprout twig on alternating major arms for authentic fractal amoeba look
        if idx_a in (1, 3, 4, 7, 8):
            a_sub = a1 - math.radians(bend_deg * 1.3)
            sx = mx1 + math.cos(a_sub) * (28.0 * sc)
            sy = my1 + math.sin(a_sub) * (28.0 * sc)
            draw_capsule(mx1, my1, sx, sy, 15.0, 8.0, 5.5, 12.0, pod_col, 0.58, 34.0, 0.03)
            draw_superellipsoid(sx, sy, 20.0, 7.8, 7.8, 10.0, 2.0, tip_col, 0.75, 42.0, 0.02)

    # 2. Lobed Gelatinous Central Amoeba Cytoplasm Body (cx=128, cy=132)
    body_rx = 52.0 * (0.94 + 0.06 * reach_scale)
    body_ry = 48.0 * (1.04 - 0.04 * reach_scale)
    draw_superellipsoid(cx, cy, 24.0, body_rx, body_ry, 42.0, 2.1, core_col, 0.72, 42.0, 0.04)

    # Surrounding cytoplasmic lobes merged into the central mass
    for lobe_i in range(5):
        l_ang = lobe_i * (2.0 * math.pi / 5.0) + wave_phase * 0.25
        lx_c = cx + math.cos(l_ang) * 24.0
        ly_c = cy + math.sin(l_ang) * 22.0
        draw_superellipsoid(lx_c, ly_c, 28.0, 30.0, 28.0, 34.0, 2.0, core_col, 0.75, 44.0, 0.035, bevel_dark=0.32)

    # 3. Translucent Glowing Inner Nucleus & Cytoplasmic Vacuoles
    draw_superellipsoid(cx - 4.0, cy - 4.0, 54.0, 22.0, 20.0, 18.0, 2.0, nucleus_col, 0.88, 54.0, 0.02, bevel_dark=0.25)
    for vx_o, vy_o, vr in ((-20.0, 14.0, 8.5), (18.0, -12.0, 9.5), (14.0, 18.0, 7.5)):
        draw_superellipsoid(cx + vx_o, cy + vy_o, 52.0, vr, vr, 10.0, 2.0, tip_col, 0.85, 50.0, 0.01, bevel_dark=0.20)

    rgba = np.zeros((S, S, 4), dtype=np.uint8)
    rgba[..., 0:3] = np.clip(rgb, 0.0, 255.0).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0.0, 255.0).astype(np.uint8)
    img = Image.fromarray(rgba, mode="RGBA")
    if facing_left:
        img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    return img.crop((8, 8, 248, 248)).resize((64, 64), Image.Resampling.LANCZOS)


# ---------------------------------------------------------------------------
# 3. C12/C19-HGUARD-0..7 & VGUARD-0..3 (64x64): Large 3D Blinking Eye with Radiating Eyelashes
# ---------------------------------------------------------------------------
def render_blinking_eye(
    step: int,
    facing_left: bool,
    theme_rgb: tuple[float, float, float],
) -> Image.Image:
    """Render a full-height (0..63) 3D Blinking Eye matching the 4 lo-res blink phases and colour cues."""
    S, xx, yy, zbuf, rgb, alpha, noise, shade_write, draw_superellipsoid, draw_capsule = _make_canvas(2012 + step)
    cx, cy = 128.0, 132.0

    # Derive rich 3D eyelid, lash, and iris palette from the lo-res attribute colour:
    # - C12-HGUARD: Magenta (255, 0, 255)
    # - C19-HGUARD: Yellow/Gold (255, 255, 0)
    # - C12/C19-VGUARD: Pearlescent Silver-White (235, 240, 255)
    tr, tg, tb = theme_rgb
    lid_main = (
        min(255.0, tr * 0.82 + 28.0),
        min(255.0, tg * 0.82 + 24.0),
        min(255.0, tb * 0.82 + 32.0),
    )
    lid_deep = (
        min(255.0, tr * 0.58 + 16.0),
        min(255.0, tg * 0.58 + 14.0),
        min(255.0, tb * 0.58 + 20.0),
    )
    lash_col = (
        min(255.0, tr * 0.72 + 48.0),
        min(255.0, tg * 0.72 + 42.0),
        min(255.0, tb * 0.72 + 52.0),
    )
    iris_outer = (
        min(255.0, tr * 0.65 + 20.0),
        min(255.0, tg * 0.65 + 35.0),
        min(255.0, tb * 0.65 + 55.0),
    )
    iris_inner = (
        min(255.0, tr * 0.88 + 55.0),
        min(255.0, tg * 0.88 + 55.0),
        min(255.0, tb * 0.88 + 65.0),
    )
    sclera_col = (244.0, 240.0, 236.0)

    # 4-phase blinking animation matching the original lo-res eye sequence:
    # step 0: Eyelid closed/sleeping (lashes pointing down at the bottom)
    # step 1: Eyelid half-open (upper lid at mid-eye, iris peeking out below)
    # step 2: Eyelid wide open (full round iris & pupil visible, lashes radiating up at the top!)
    # step 3: Eyelid half-closing (upper lid descending across mid-eye)
    # We use a smooth openness factor: 0.08 (nearly closed), 0.52 (half open), 0.96 (wide open), 0.52 (half open)
    openness = [0.10, 0.54, 0.96, 0.54][step & 3]

    # 1. Fixed Crown & Base Anchors + Radiating 3D Eyelashes (ensures full 0..63 height on every frame!)
    # Top crown socket ridge / upper brow lashes (reaches y = 10 -> row 0!)
    top_lashes = [
        (-16.0, 54.0, -24.0, 12.0),
        (16.0,  54.0,  24.0, 12.0),
        (-48.0, 62.0, -72.0, 22.0),
        (48.0,  62.0,  72.0, 22.0),
        (-76.0, 82.0, -106.0, 48.0),
        (76.0,  82.0,  106.0, 48.0),
    ]
    for x0_o, y0_o, x1_o, y1_o in top_lashes:
        draw_capsule(cx + x0_o, y0_o, cx + x1_o, y1_o, 14.0, 9.5, 4.5, 14.0, lash_col, 0.62, 34.0)
        draw_superellipsoid(cx + x1_o, y1_o, 18.0, 7.5, 7.5, 10.0, 2.0, lid_main, 0.72, 40.0)

    # Lower cheek lashes & central stalk at the bottom (reaches y = 246 -> row 63, matching lo-res frames 0 & 1!)
    bot_lashes = [
        (-18.0, 198.0, -22.0, 244.0),
        (18.0,  198.0,  22.0, 244.0),
        (-52.0, 190.0, -72.0, 232.0),
        (52.0,  190.0,  72.0, 232.0),
        (-82.0, 172.0, -108.0, 206.0),
        (82.0,  172.0,  108.0, 206.0),
    ]
    for x0_o, y0_o, x1_o, y1_o in bot_lashes:
        draw_capsule(cx + x0_o, y0_o, cx + x1_o, y1_o, 14.0, 9.5, 4.5, 14.0, lash_col, 0.62, 34.0)
        draw_superellipsoid(cx + x1_o, y1_o, 18.0, 7.5, 7.5, 10.0, 2.0, lid_main, 0.72, 40.0)

    # Horizontal canthus (left & right corner extensions reaching x = 10 and x = 246)
    draw_capsule(10.0, cy, 38.0, cy, 20.0, 9.0, 12.0, 14.0, lid_main, 0.65, 36.0)
    draw_capsule(218.0, cy, 246.0, cy, 20.0, 12.0, 9.0, 14.0, lid_main, 0.65, 36.0)

    # 2. Outer Sculpted Orbital Rim / Eye Socket Housing (Almond-shaped 3D bezel: rx=104, ry=76)
    draw_superellipsoid(cx, cy, 18.0, 104.0, 76.0, 38.0, 2.0, lid_deep, 0.55, 32.0, 0.025)

    # 3. 3D Spherical Sclera (Eyeball), Radial-Fiber Iris & Glossy Pupil inside the Almond Aperture
    eye_rx, eye_ry = 88.0, 62.0
    dx_e = (xx - cx) / eye_rx
    dy_e = (yy - cy) / eye_ry
    r2_e = dx_e * dx_e + dy_e * dy_e

    # Almond eyelid opening boundaries:
    # Lower lid curve sits near the bottom of the eye; upper lid sweeps down from top (-1.0) to closed (+0.65) as openness goes 1 -> 0
    x_arch = np.maximum(0.0, 1.0 - dx_e * dx_e)
    lower_lid_y = 0.72 * np.sqrt(x_arch)
    upper_lid_y = (0.58 - 1.48 * openness) * np.sqrt(x_arch)

    in_eyeball = r2_e <= 1.0
    in_opening = in_eyeball & (dy_e >= upper_lid_y) & (dy_e <= lower_lid_y)

    # 3A. Render the exposed Eyeball (Sclera + Textured Iris + Pupil + Specular Cornea Reflection)
    if np.any(in_opening):
        my, mx = np.where(in_opening)
        # 3D sphere normal on the eyeball (radius 78)
        gaze_x = -6.0 if facing_left else 6.0
        sx = (xx[my, mx] - (cx + gaze_x)) / 78.0
        sy = (yy[my, mx] - cy) / 78.0
        sr2 = np.clip(sx * sx + sy * sy, 0.0, 0.98)
        snz = np.sqrt(1.0 - sr2)
        snx, sny = sx, sy

        # Distance from iris center (cx + gaze_x, cy)
        iris_r = np.sqrt((xx[my, mx] - (cx + gaze_x)) ** 2 + (yy[my, mx] - cy) ** 2 + 1e-6)
        in_iris = iris_r <= 42.0
        in_pupil = iris_r <= 18.0

        # Base eyeball colors: creamy sclera with subtle blood-vessel pink tint near outer edges
        sclera_edge = np.clip(sr2 ** 1.4, 0.0, 1.0)
        col_r = sclera_col[0] * (1.0 - 0.12 * sclera_edge) + lid_main[0] * (0.12 * sclera_edge)
        col_g = sclera_col[1] * (1.0 - 0.22 * sclera_edge)
        col_b = sclera_col[2] * (1.0 - 0.20 * sclera_edge)

        # Radial iris fibers & limbal ring
        if np.any(in_iris):
            ang_i = np.arctan2(yy[my, mx] - cy, xx[my, mx] - (cx + gaze_x))
            fibers = 0.5 + 0.5 * np.sin(ang_i * 24.0 + np.cos(iris_r * 0.35) * 2.0)
            rad_t = np.clip((iris_r - 18.0) / 24.0, 0.0, 1.0)
            limbal = np.clip((iris_r - 36.0) / 6.0, 0.0, 1.0)
            ir_c = (iris_inner[0] * (1.0 - rad_t * 0.5) + iris_outer[0] * (rad_t * 0.5) + fibers * 28.0) * (1.0 - 0.55 * limbal)
            ig_c = (iris_inner[1] * (1.0 - rad_t * 0.5) + iris_outer[1] * (rad_t * 0.5) + fibers * 24.0) * (1.0 - 0.55 * limbal)
            ib_c = (iris_inner[2] * (1.0 - rad_t * 0.5) + iris_outer[2] * (rad_t * 0.5) + fibers * 28.0) * (1.0 - 0.55 * limbal)
            col_r = np.where(in_iris, ir_c, col_r)
            col_g = np.where(in_iris, ig_c, col_g)
            col_b = np.where(in_iris, ib_c, col_b)

        # Deep obsidian pupil
        col_r = np.where(in_pupil, 14.0, col_r)
        col_g = np.where(in_pupil, 16.0, col_g)
        col_b = np.where(in_pupil, 24.0, col_b)

        # Eyelid cast shadow just below the upper eyelid rim
        lid_shadow = 1.0 - 0.45 * np.exp(-((dy_e[my, mx] - upper_lid_y[my, mx]) * 9.0) ** 2)

        lx, ly, lz = -0.36 / 1.0, -0.46 / 1.0, 0.81 / 1.0
        ln = math.sqrt(lx * lx + ly * ly + lz * lz)
        lx, ly, lz = lx / ln, ly / ln, lz / ln
        hx, hy, hz = lx, ly, lz + 1.0
        hn = math.sqrt(hx * hx + hy * hy + hz * hz)
        hx, hy, hz = hx / hn, hy / hn, hz / hn

        ndotl = np.maximum(0.0, snx * lx + sny * ly + snz * lz)
        ndoth = np.maximum(0.0, snx * hx + sny * hy + snz * hz)
        # Wet corneal specular reflection!
        cornea_spec = (ndoth ** 64.0) * 0.98 + (ndoth ** 18.0) * 0.20
        shade = (0.35 + 0.65 * ndotl) * lid_shadow

        rgb[my, mx, 0] = np.clip(col_r * shade + 255.0 * cornea_spec, 0.0, 255.0)
        rgb[my, mx, 1] = np.clip(col_g * shade + 255.0 * cornea_spec, 0.0, 255.0)
        rgb[my, mx, 2] = np.clip(col_b * shade + 255.0 * cornea_spec, 0.0, 255.0)
        zbuf[my, mx] = 28.0 + 48.0 * snz
        alpha[my, mx] = 1.0

    # 3B. Render the 3D Upper and Lower Eyelids covering the non-open portion of the eye
    in_lids = in_eyeball & (~in_opening)
    if np.any(in_lids):
        my, mx = np.where(in_lids)
        r2_v = r2_e[my, mx]
        nz_v = np.sqrt(np.maximum(0.0, 1.0 - r2_v))
        nx_v, ny_v = dx_e[my, mx], dy_e[my, mx]

        # Distance from the eyelid margin crease so we can sculpt a thick 3D eyelid fold
        dist_upper = np.abs(dy_e[my, mx] - upper_lid_y[my, mx])
        dist_lower = np.abs(dy_e[my, mx] - lower_lid_y[my, mx])
        margin_d = np.minimum(dist_upper, dist_lower)
        edge_dist = np.minimum(1.0 - np.sqrt(r2_v), margin_d * 2.5)

        z_v = 32.0 + 52.0 * nz_v
        shade_write(my, mx, nx_v, ny_v, nz_v, z_v, edge_dist, lid_main, 0.65, 38.0, 0.025, bevel_dark=0.52)

    # 3C. Sculpted 3D Eyelid Rim Crease Line along the upper & lower lid margins
    rim_mask = in_eyeball & (
        (np.abs(dy_e - upper_lid_y) < 0.085) | (np.abs(dy_e - lower_lid_y) < 0.075)
    )
    if np.any(rim_mask):
        my, mx = np.where(rim_mask)
        r2_v = r2_e[my, mx]
        nz_v = np.sqrt(np.maximum(0.0, 1.0 - r2_v))
        nx_v, ny_v = dx_e[my, mx], dy_e[my, mx]
        z_v = 36.0 + 54.0 * nz_v
        shade_write(my, mx, nx_v, ny_v, nz_v, z_v, np.full_like(nz_v, 0.25), lash_col, 0.75, 44.0, 0.015, bevel_dark=0.35)

    rgba = np.zeros((S, S, 4), dtype=np.uint8)
    rgba[..., 0:3] = np.clip(rgb, 0.0, 255.0).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0.0, 255.0).astype(np.uint8)
    img = Image.fromarray(rgba, mode="RGBA")
    return img.crop((8, 8, 248, 248)).resize((64, 64), Image.Resampling.LANCZOS)


def main() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    base_dir = os.path.dirname(here) if os.path.basename(here) == "Generate" else here
    hi_dir = os.path.join(base_dir, "assets", "sprites_hires")
    preview_dir = os.path.join(base_dir, "Preview")
    os.makedirs(hi_dir, exist_ok=True)
    os.makedirs(preview_dir, exist_ok=True)

    # 1. C06-NAST2.png: 3D Yellow Spider (32x32)
    spider_img = render_c06_spider()
    spider_path = os.path.join(hi_dir, "C06-NAST2.png")
    spider_img.save(spider_path)
    print(f"Saved {spider_path} (size={spider_img.size}, bbox={spider_img.getbbox()})")

    # 2. C08-HGUARD-0..7 (Green Amoebatrons) & C08-VGUARD-0..3 (Magenta Amoebatrons)
    amoeba_h_frames: list[Image.Image] = []
    for f in range(8):
        im = render_amoebatron(step=f & 3, facing_left=(f >= 4), primary_rgb=(28.0, 248.0, 48.0))
        out_path = os.path.join(hi_dir, f"C08-HGUARD-{f}.png")
        im.save(out_path)
        amoeba_h_frames.append(im)
        print(f"Saved {out_path} (size={im.size}, bbox={im.getbbox()})")

    amoeba_v_frames: list[Image.Image] = []
    for f in range(4):
        im = render_amoebatron(step=f & 3, facing_left=False, primary_rgb=(248.0, 38.0, 224.0))
        out_path = os.path.join(hi_dir, f"C08-VGUARD-{f}.png")
        im.save(out_path)
        amoeba_v_frames.append(im)
        print(f"Saved {out_path} (size={im.size}, bbox={im.getbbox()})")

    # 3. C12 & C19 Blinking Eyes:
    #    - C12-HGUARD-0..7: Magenta Blinking Eye (matching C12-HGUARD lo-res)
    #    - C12-VGUARD-0..3: Silver-White Blinking Eye (matching C12-VGUARD lo-res)
    #    - C19-HGUARD-0..7: Golden-Yellow Blinking Eye (matching C19-HGUARD lo-res)
    #    - C19-VGUARD-0..3: Silver-White Blinking Eye (matching C19-VGUARD lo-res)
    c12_h_eyes: list[Image.Image] = []
    for f in range(8):
        im = render_blinking_eye(step=f & 3, facing_left=(f >= 4), theme_rgb=(245.0, 42.0, 228.0))
        out_path = os.path.join(hi_dir, f"C12-HGUARD-{f}.png")
        im.save(out_path)
        c12_h_eyes.append(im)
        print(f"Saved {out_path} (size={im.size}, bbox={im.getbbox()})")

    c19_h_eyes: list[Image.Image] = []
    for f in range(8):
        im = render_blinking_eye(step=f & 3, facing_left=(f >= 4), theme_rgb=(252.0, 214.0, 28.0))
        out_path = os.path.join(hi_dir, f"C19-HGUARD-{f}.png")
        im.save(out_path)
        c19_h_eyes.append(im)
        print(f"Saved {out_path} (size={im.size}, bbox={im.getbbox()})")

    v_eyes: list[Image.Image] = []
    for f in range(4):
        im = render_blinking_eye(step=f & 3, facing_left=False, theme_rgb=(224.0, 232.0, 248.0))
        for c_idx in (12, 19):
            out_path = os.path.join(hi_dir, f"C{c_idx:02d}-VGUARD-{f}.png")
            im.save(out_path)
        v_eyes.append(im)
        print(f"Saved C12/C19-VGUARD-{f}.png (size={im.size}, bbox={im.getbbox()})")

    # Build a comprehensive preview sheet in Python/Preview/spider_amoeba_eye_preview.png
    prev = Image.new("RGBA", (1040, 390), (18, 22, 36, 255))
    # Row 1: Spider (3x = 96x96) + 4 Green Amoebatrons (112x112) + 4 Magenta Amoebatrons (112x112)
    up_sp = spider_img.resize((96, 96), Image.Resampling.NEAREST)
    prev.paste(up_sp, (12, 16), up_sp)
    for i in range(4):
        up_ah = amoeba_h_frames[i].resize((112, 112), Image.Resampling.NEAREST)
        prev.paste(up_ah, (124 + i * 114, 8), up_ah)
        up_av = amoeba_v_frames[i].resize((112, 112), Image.Resampling.NEAREST)
        prev.paste(up_av, (584 + i * 114, 8), up_av)

    # Row 2: 4 Magenta Blinking Eyes (C12-HGUARD) + 4 Yellow Blinking Eyes (C19-HGUARD)
    for i in range(4):
        up_e12 = c12_h_eyes[i].resize((112, 112), Image.Resampling.NEAREST)
        prev.paste(up_e12, (124 + i * 114, 134), up_e12)
        up_e19 = c19_h_eyes[i].resize((112, 112), Image.Resampling.NEAREST)
        prev.paste(up_e19, (584 + i * 114, 134), up_e19)

    # Row 3: 4 Silver-White Blinking Eyes (C12/C19-VGUARD)
    for i in range(4):
        up_ev = v_eyes[i].resize((112, 112), Image.Resampling.NEAREST)
        prev.paste(up_ev, (124 + i * 114, 260), up_ev)

    preview_path = os.path.join(preview_dir, "spider_amoeba_eye_preview.png")
    prev.save(preview_path)
    print(f"Saved preview: {preview_path}")


if __name__ == "__main__":
    main()
