"""Generate 3D Phong-shaded, full-height (64x64) Arcade Pac-Man (Yellow C06, Blue C09) and Threatening King Kong Gorilla (C07, C11) guardian sprites."""

from __future__ import annotations

import math
import os
import numpy as np
from PIL import Image


# ---------------------------------------------------------------------------
# 1. Classic Arcade Pac-Man (No Feet, Full 64x64 Sphere with 3D Shading & Chomping Mouth)
#    - C06: Traditional Arcade Yellow
#    - C09: Royal Arcade Blue
# ---------------------------------------------------------------------------
def _render_pacman_frame(
    step: int,
    facing_left: bool,
    body_col: tuple[float, float, float],
    inner_mouth_col: tuple[float, float, float],
) -> Image.Image:
    S = 256
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)

    # Light from top-front-left (invert lx before horizontal flip so final light is always top-left)
    lx = 0.36 if facing_left else -0.36
    ly, lz = -0.46, 0.81
    ln = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / ln, ly / ln, lz / ln

    hx, hy, hz = lx, ly, lz + 1.0
    hn = math.sqrt(hx * hx + hy * hy + hz * hz)
    hx, hy, hz = hx / hn, hy / hn, hz / hn

    zbuf = np.full((S, S), -1e9, dtype=np.float32)
    rgb = np.zeros((S, S, 3), dtype=np.float32)
    alpha = np.zeros((S, S), dtype=np.float32)

    cx, cy = 128.0, 128.0
    R = 116.0  # Spans y = 12..244 -> cropped (8..248) fills the entire 64x64 height (0..63)!

    # Gentle 4-phase arcade chomping cycle (half-angle of mouth wedge in degrees):
    # Only 9 degrees between adjacent steps (10 -> 19 -> 28 -> 19) so the mouth glides open/shut smoothly without strobing!
    mouth_half_deg = [10.0, 19.0, 28.0, 19.0][step & 3]
    mouth_rad = math.radians(mouth_half_deg)

    dx = (xx - cx) / R
    dy = (yy - cy) / R
    r2 = dx * dx + dy * dy
    ang = np.arctan2(dy, dx)  # -pi..pi, 0 is pointing right (+x)

    # Smooth signed angular distance outside the mouth wedge:
    # > 0 means part of Pac-Man's solid body; < 0 means inside the open mouth wedge (for dx > -0.05)
    ang_abs = np.abs(ang)
    in_wedge = (dx > -0.05) & (ang_abs < mouth_rad)

    # 1B. Main 3D Glossy Spherical Pac-Man Body (excluding the open mouth wedge so the mouth is a clean open arcade wedge!)
    body_mask = (r2 <= 1.0) & (~in_wedge)
    if np.any(body_mask):
        my, mx = np.where(body_mask)
        r2_v = r2[my, mx]
        nz_v = np.sqrt(np.maximum(0.0, 1.0 - r2_v))
        nx_v, ny_v = dx[my, mx], dy[my, mx]

        # Distance to the mouth cut planes so we can bevel the upper and lower lips in 3D!
        lip_ang_dist = np.where(
            dx[my, mx] > -0.05,
            np.abs(ang_abs[my, mx] - mouth_rad) * np.maximum(12.0, np.sqrt(r2_v) * R),
            999.0,
        )
        lip_bevel = np.clip((16.0 - lip_ang_dist) / 16.0, 0.0, 1.0)
        # Tilt the normal toward the mouth opening along the lip bevel for a sculpted 3D rim
        lip_ny = np.where(dy[my, mx] < 0, 0.72, -0.72)
        lip_nx = 0.58
        nx_v = nx_v * (1.0 - 0.60 * lip_bevel) + lip_nx * (0.60 * lip_bevel)
        ny_v = ny_v * (1.0 - 0.60 * lip_bevel) + lip_ny * (0.60 * lip_bevel)
        n_len = np.sqrt(nx_v * nx_v + ny_v * ny_v + nz_v * nz_v + 1e-6)
        nx_v, ny_v, nz_v = nx_v / n_len, ny_v / n_len, nz_v / n_len

        z_v = 10.0 + R * nz_v
        outer_dist = (1.0 - np.sqrt(r2_v)) * R
        min_edge_px = np.minimum(outer_dist, lip_ang_dist)

        ndotl = np.maximum(0.0, nx_v * lx + ny_v * ly + nz_v * lz)
        ndoth = np.maximum(0.0, nx_v * hx + ny_v * hy + nz_v * hz)
        # Dual-lobe arcade gloss: warm broad sheen + bright specular highlight
        spec = (ndoth ** 42.0) * 0.72 + (ndoth ** 12.0) * 0.18
        rim = ((1.0 - nz_v) ** 2.4) * 0.22
        bevel_dark = np.clip((9.0 - min_edge_px) / 9.0, 0.0, 1.0)

        shade = (0.30 + 0.70 * ndotl + rim) * (1.0 - 0.62 * bevel_dark)
        spec = spec * (1.0 - bevel_dark)

        for c in range(3):
            rgb[my, mx, c] = np.clip(body_col[c] * shade + 255.0 * spec, 0.0, 255.0)
        zbuf[my, mx] = z_v
        edge_a = np.clip(min_edge_px / 3.5, 0.0, 1.0)
        alpha[my, mx] = np.maximum(alpha[my, mx], edge_a)

    # 1C. Classic Arcade Eye (Glossy Dark-Slate/Black Eye with Pie-Cut / Specular Catchlight)
    eye_cx = cx + 18.0
    eye_cy = cy - 56.0
    for e_cx, e_cy, e_rx, e_ry, e_cz, e_col, e_spec, e_shin in (
        # Subtle recessed eye socket rim
        (eye_cx, eye_cy, 19.5, 21.5, 118.0, (body_col[0] * 0.65, body_col[1] * 0.65, body_col[2] * 0.65), 0.25, 16.0),
        # Deep glossy obsidian arcade eye
        (eye_cx + 1.0, eye_cy, 16.0, 18.0, 124.0, (18.0, 22.0, 32.0), 0.90, 56.0),
        # Crisp white specular catchlight
        (eye_cx - 4.5, eye_cy - 5.5, 6.2, 6.2, 134.0, (255.0, 255.0, 255.0), 1.0, 64.0),
    ):
        edx = (xx - e_cx) / e_rx
        edy = (yy - e_cy) / e_ry
        er2 = edx * edx + edy * edy
        emask = er2 <= 1.0
        if np.any(emask):
            my, mx = np.where(emask)
            er2_v = er2[my, mx]
            enz = np.sqrt(np.maximum(0.0, 1.0 - er2_v))
            enx, eny = edx[my, mx], edy[my, mx]
            ndotl = np.maximum(0.0, enx * lx + eny * ly + enz * lz)
            ndoth = np.maximum(0.0, enx * hx + eny * hy + enz * hz)
            spec = (ndoth ** e_shin) * e_spec
            sh = 0.35 + 0.65 * ndotl
            for c in range(3):
                rgb[my, mx, c] = np.clip(e_col[c] * sh + 255.0 * spec, 0.0, 255.0)
            zbuf[my, mx] = e_cz + 8.0 * enz
            alpha[my, mx] = np.maximum(alpha[my, mx], np.clip((1.0 - np.sqrt(er2_v)) * 20.0, 0.0, 1.0))

    rgba = np.zeros((S, S, 4), dtype=np.uint8)
    rgba[..., 0:3] = np.clip(rgb, 0.0, 255.0).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0.0, 255.0).astype(np.uint8)

    img = Image.fromarray(rgba, mode="RGBA")
    if facing_left:
        img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    cropped = img.crop((8, 8, 248, 248))
    return cropped.resize((64, 64), Image.Resampling.LANCZOS)


# ---------------------------------------------------------------------------
# 2. Threatening King Kong Gorilla (C07 & C11)
#    - C07-KONG-0..3 & C11-KONG-0..3: Menacing front-facing silverback gorilla
#      beating its chest / roaring on the top ledge (frames 0..1) and flailing as it falls (frames 2..3)
#    - C07-HGUARD-0..7: Powerful striding/stalking gorilla patrol guardian (4 frames right, 4 frames left)
# ---------------------------------------------------------------------------
def _make_kong_primitives(facing_left: bool = False, seed: int = 907):
    S = 256
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)

    lx = 0.36 if facing_left else -0.36
    ly, lz = -0.46, 0.81
    ln = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / ln, ly / ln, lz / ln

    hx, hy, hz = lx, ly, lz + 1.0
    hn = math.sqrt(hx * hx + hy * hy + hz * hz)
    hx, hy, hz = hx / hn, hy / hn, hz / hn

    zbuf = np.full((S, S), -1e9, dtype=np.float32)
    rgb = np.zeros((S, S, 3), dtype=np.float32)
    alpha = np.zeros((S, S), dtype=np.float32)

    rng = np.random.default_rng(seed)
    # Coarse, shaggy gorilla fur texture
    fur_tex = (
        rng.normal(0.0, 1.0, (S, S)).astype(np.float32) * 0.55
        + np.sin(xx * 1.25 + yy * 0.45) * 0.45
        + np.cos(xx * 0.55 - yy * 1.15) * 0.35
    )

    def draw_ellipsoid(
        cx: float,
        cy: float,
        cz: float,
        rx: float,
        ry: float,
        rz: float,
        base_col: tuple[float, float, float],
        spec_strength: float = 0.22,
        shininess: float = 16.0,
        tex_amp: float = 0.055,
        tilt_rad: float = 0.0,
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
        r2 = dx * dx + dy * dy
        mask = r2 <= 1.0
        if not np.any(mask):
            return
        my, mx = np.where(mask)
        r2_v = r2[my, mx]
        nz_v = np.sqrt(np.maximum(0.0, 1.0 - r2_v))
        nx_v, ny_v = dx[my, mx], dy[my, mx]
        if abs(tilt_rad) > 1e-4:
            ca, sa = math.cos(tilt_rad), math.sin(tilt_rad)
            nx_r = nx_v * ca - ny_v * sa
            ny_r = nx_v * sa + ny_v * ca
            nx_v, ny_v = nx_r, ny_r
        z_v = cz + rz * nz_v

        vis = z_v >= zbuf[my, mx]
        if not np.any(vis):
            return
        my, mx = my[vis], mx[vis]
        nx_v, ny_v, nz_v = nx_v[vis], ny_v[vis], nz_v[vis]
        z_v = z_v[vis]
        r2_v = r2_v[vis]

        ndotl = np.maximum(0.0, nx_v * lx + ny_v * ly + nz_v * lz)
        ndoth = np.maximum(0.0, nx_v * hx + ny_v * hy + nz_v * hz)
        spec = (ndoth ** shininess) * spec_strength
        rim = ((1.0 - nz_v) ** 2.3) * 0.18
        edge_dist = 1.0 - np.sqrt(r2_v)
        bevel = np.clip((0.12 - edge_dist) / 0.12, 0.0, 1.0)

        shade = (0.30 + 0.70 * ndotl + rim + fur_tex[my, mx] * tex_amp) * (1.0 - 0.45 * bevel)
        spec = spec * (1.0 - bevel)
        for c in range(3):
            rgb[my, mx, c] = np.clip(base_col[c] * shade + 255.0 * spec, 0.0, 255.0)
        zbuf[my, mx] = z_v
        alpha[my, mx] = np.maximum(alpha[my, mx], np.clip(edge_dist * 22.0, 0.0, 1.0))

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
        spec_strength: float = 0.22,
        shininess: float = 16.0,
        tex_amp: float = 0.055,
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

        vis = z_v >= zbuf[my, mx]
        if not np.any(vis):
            return
        my, mx = my[vis], mx[vis]
        nx_v, ny_v, nz_v = nx_v[vis], ny_v[vis], nz_v[vis]
        z_v = z_v[vis]
        r2_v = r2_v[vis]

        ndotl = np.maximum(0.0, nx_v * lx + ny_v * ly + nz_v * lz)
        ndoth = np.maximum(0.0, nx_v * hx + ny_v * hy + nz_v * hz)
        spec = (ndoth ** shininess) * spec_strength
        rim = ((1.0 - nz_v) ** 2.3) * 0.16
        edge_dist = 1.0 - np.sqrt(r2_v)
        bevel = np.clip((0.12 - edge_dist) / 0.12, 0.0, 1.0)

        shade = (0.30 + 0.70 * ndotl + rim + fur_tex[my, mx] * tex_amp) * (1.0 - 0.45 * bevel)
        spec = spec * (1.0 - bevel)
        for c in range(3):
            rgb[my, mx, c] = np.clip(base_col[c] * shade + 255.0 * spec, 0.0, 255.0)
        zbuf[my, mx] = z_v
        alpha[my, mx] = np.maximum(alpha[my, mx], np.clip(edge_dist * 22.0, 0.0, 1.0))

    return S, rgb, alpha, draw_ellipsoid, draw_capsule


def _render_kong_boss_frame(frame: int) -> Image.Image:
    """Render C07/C11-KONG-0..3: Menacing front-facing King Kong Gorilla in threatening chest-beating/roaring pose."""
    S, rgb, alpha, draw_ellipsoid, draw_capsule = _make_kong_primitives(facing_left=False, seed=907 + frame)

    # Rich Silverback Gorilla Palette
    fur_dark = (46.0, 38.0, 34.0)         # Deep charcoal-brown gorilla fur
    fur_mid = (68.0, 56.0, 48.0)          # Warm dark-brown shoulder/limb fur
    silver_hi = (118.0, 114.0, 112.0)     # Silverback highlight along upper traps/shoulders
    skin_leathery = (78.0, 66.0, 60.0)    # Sculpted leathery dark-slate chest & facial skin
    mouth_red = (155.0, 28.0, 34.0)       # Roaring open maw interior
    tooth_ivory = (248.0, 244.0, 232.0)   # Gleaming fangs & teeth
    eye_glow = (255.0, 46.0, 32.0)        # Fierce glowing red-amber eyes

    is_falling = frame >= 2
    alt = (frame & 1) == 1
    bob = -3.0 if alt else 2.0

    # 1. Powerful Bowed Gorilla Legs & Grasping Feet planted wide at the bottom (reaching y = 247 -> row 63!)
    for sign in (-1.0, 1.0):
        hip_x = 128.0 + sign * 42.0
        hip_y = 176.0 + bob
        knee_x = 128.0 + sign * 64.0
        knee_y = (198.0 if not is_falling else 188.0) + bob
        foot_x = 128.0 + sign * 54.0
        foot_y = (238.0 if not (alt and sign > 0) else 232.0) if not is_falling else (234.0 if alt else 240.0)

        # Massive thigh & calf
        draw_capsule(hip_x, hip_y, knee_x, knee_y, 8.0, 24.0, 20.0, 22.0, fur_dark, 0.20, 14.0, 0.065)
        draw_capsule(knee_x, knee_y, foot_x, foot_y, 10.0, 19.0, 15.0, 18.0, fur_mid, 0.22, 16.0, 0.06)
        # Wide leathery gorilla foot with toes
        draw_ellipsoid(foot_x + sign * 6.0, foot_y + 2.0, 14.0, 22.0, 9.5, 16.0, skin_leathery, 0.28, 20.0, 0.025)

    # 2. Massive Barrel Torso, Silverback Traps & Sculpted Pectorals / Abs
    draw_ellipsoid(128.0, 108.0 + bob, 6.0, 74.0, 42.0, 38.0, silver_hi, 0.25, 16.0, 0.07)
    draw_ellipsoid(128.0, 132.0 + bob, 12.0, 66.0, 56.0, 44.0, fur_dark, 0.20, 14.0, 0.065)

    # Sculpted bare leathery pectoral chest plates & abdominal muscles
    for sign in (-1.0, 1.0):
        draw_ellipsoid(
            128.0 + sign * 24.0, 114.0 + bob, 44.0,
            26.0, 20.0, 18.0, skin_leathery, 0.34, 22.0, 0.02, tilt_rad=sign * 0.12,
        )
    for ab_y, ab_w in ((142.0, 16.0), (158.0, 14.0)):
        draw_ellipsoid(128.0 - 12.0, ab_y + bob, 42.0, ab_w, 8.5, 10.0, skin_leathery, 0.30, 20.0, 0.02)
        draw_ellipsoid(128.0 + 12.0, ab_y + bob, 42.0, ab_w, 8.5, 10.0, skin_leathery, 0.30, 20.0, 0.02)

    # 3. Enormous Muscular Gorilla Arms in Threatening Pose!
    #    - Frame 0: Left arm raised high overhead brandishing a giant fist, right fist pounding chest
    #    - Frame 1: Right arm raised high overhead brandishing a giant fist, left fist pounding chest
    #    - Frames 2..3: Both arms raised high flailing wildly as Kong plummets!
    for is_right in (False, True):
        sign = 1.0 if is_right else -1.0
        sh_x = 128.0 + sign * 64.0
        sh_y = 96.0 + bob

        # Shoulder deltoid boulder
        draw_ellipsoid(sh_x, sh_y, 24.0, 26.0, 24.0, 26.0, fur_mid, 0.24, 16.0, 0.065)

        arm_up = is_falling or (is_right if alt else not is_right)
        if arm_up:
            # Raised threateningly high above shoulders!
            elb_x = 128.0 + sign * 98.0
            elb_y = (58.0 if not (is_falling and alt) else 72.0) + bob
            fist_x = 128.0 + sign * 84.0
            fist_y = (22.0 if not (is_falling and alt) else 34.0) + bob
            cz_arm = 28.0
        else:
            # Pounding massive fist across the pectoral chest!
            elb_x = 128.0 + sign * 94.0
            elb_y = 132.0 + bob
            fist_x = 128.0 + sign * 22.0
            fist_y = 118.0 + bob
            cz_arm = 54.0

        # Bicep & huge hairy forearm
        draw_capsule(sh_x, sh_y, elb_x, elb_y, cz_arm, 22.0, 19.0, 22.0, fur_dark, 0.22, 15.0, 0.065)
        draw_capsule(elb_x, elb_y, fist_x, fist_y, cz_arm + 6.0, 20.0, 22.0, 24.0, fur_mid, 0.24, 16.0, 0.065)
        # Clenched leathery gorilla fist with knuckle ridges
        draw_ellipsoid(fist_x, fist_y, cz_arm + 14.0, 21.0, 18.0, 22.0, skin_leathery, 0.36, 24.0, 0.025)

    # 4. High Conical Sagittal Crest, Heavy Brow Ridge & Roaring Fanged Jaw (reaches y = 8 -> row 0!)
    head_cx, head_cy = 128.0, 52.0 + bob
    # Sagittal crest & cranium dome (reaches y = 52 - 42 = 10 -> row 0!)
    draw_ellipsoid(head_cx, head_cy - 12.0, 36.0, 32.0, 30.0, 32.0, fur_dark, 0.22, 16.0, 0.07)
    # Wide jowls & cheek fur
    draw_ellipsoid(head_cx, head_cy + 6.0, 38.0, 38.0, 28.0, 34.0, fur_mid, 0.22, 16.0, 0.065)

    # Heavy overhanging supraorbital brow ridge (furrowed angrily inward)
    draw_capsule(head_cx - 24.0, head_cy - 10.0, head_cx - 4.0, head_cy - 6.0, 62.0, 8.5, 7.5, 12.0, skin_leathery, 0.35, 22.0, 0.02)
    draw_capsule(head_cx + 24.0, head_cy - 10.0, head_cx + 4.0, head_cy - 6.0, 62.0, 8.5, 7.5, 12.0, skin_leathery, 0.35, 22.0, 0.02)

    # Broad flared gorilla nose & nostrils
    draw_ellipsoid(head_cx, head_cy + 4.0, 66.0, 15.0, 11.0, 14.0, skin_leathery, 0.36, 24.0, 0.02)
    draw_ellipsoid(head_cx - 5.5, head_cy + 6.0, 78.0, 4.2, 5.2, 4.0, (20.0, 16.0, 16.0), 0.1, 10.0, 0.0)
    draw_ellipsoid(head_cx + 5.5, head_cy + 6.0, 78.0, 4.2, 5.2, 4.0, (20.0, 16.0, 16.0), 0.1, 10.0, 0.0)

    # Fierce Glowing Red Eyes beneath the heavy brow ridge
    for sign in (-1.0, 1.0):
        ex = head_cx + sign * 13.5
        ey = head_cy - 3.0
        draw_ellipsoid(ex, ey, 64.0, 6.2, 4.8, 6.0, eye_glow, 0.90, 48.0, 0.0)
        draw_ellipsoid(ex - sign * 1.0, ey - 1.0, 69.0, 2.2, 2.2, 2.0, (255.0, 235.0, 180.0), 1.0, 64.0, 0.0)

    # Massive Roaring Jaw & Bared Canine Fangs (wider open on alternate frames & when falling!)
    jaw_open = 14.0 if (alt or is_falling) else 9.5
    draw_ellipsoid(head_cx, head_cy + 22.0 + jaw_open * 0.35, 58.0, 28.0, 16.0, 22.0, skin_leathery, 0.32, 20.0, 0.02)
    # Dark crimson roaring mouth cavity
    draw_ellipsoid(head_cx, head_cy + 20.0 + jaw_open * 0.2, 68.0, 20.0, jaw_open, 10.0, mouth_red, 0.25, 16.0, 0.01)

    # Upper & lower rows of teeth + prominent sharp white canine fangs!
    draw_capsule(head_cx - 14.0, head_cy + 14.0, head_cx + 14.0, head_cy + 14.0, 74.0, 3.8, 3.8, 5.0, tooth_ivory, 0.85, 48.0, 0.0)
    draw_capsule(
        head_cx - 13.0, head_cy + 20.0 + jaw_open * 0.75,
        head_cx + 13.0, head_cy + 20.0 + jaw_open * 0.75,
        74.0, 3.5, 3.5, 5.0, tooth_ivory, 0.85, 48.0, 0.0,
    )
    for sign in (-1.0, 1.0):
        # Upper canine fang pointing down
        draw_capsule(
            head_cx + sign * 15.0, head_cy + 13.0,
            head_cx + sign * 14.0, head_cy + 22.0,
            76.0, 4.2, 1.6, 6.0, tooth_ivory, 0.90, 52.0, 0.0,
        )
        # Lower canine fang pointing up
        draw_capsule(
            head_cx + sign * 12.0, head_cy + 21.0 + jaw_open * 0.7,
            head_cx + sign * 11.5, head_cy + 14.0 + jaw_open * 0.5,
            76.0, 3.8, 1.5, 6.0, tooth_ivory, 0.90, 52.0, 0.0,
        )

    rgba = np.zeros((S, S, 4), dtype=np.uint8)
    rgba[..., 0:3] = np.clip(rgb, 0.0, 255.0).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0.0, 255.0).astype(np.uint8)
    img = Image.fromarray(rgba, mode="RGBA")
    if is_falling:
        # When Kong is flipped upside-down falling off the ledge!
        img = img.transpose(Image.Transpose.FLIP_TOP_BOTTOM)

    return img.crop((8, 8, 248, 248)).resize((64, 64), Image.Resampling.LANCZOS)


def _render_kong_patrol_frame(step: int, facing_left: bool) -> Image.Image:
    """Render C07-HGUARD-0..7: Large silverback gorilla in an animated threatening stalk/roar pose."""
    S, rgb, alpha, draw_ellipsoid, draw_capsule = _make_kong_primitives(facing_left=facing_left, seed=920 + step)

    fur_dark = (46.0, 38.0, 34.0)
    fur_mid = (68.0, 56.0, 48.0)
    silver_back = (132.0, 128.0, 126.0)
    skin_leathery = (78.0, 66.0, 60.0)
    mouth_red = (155.0, 28.0, 34.0)
    tooth_ivory = (248.0, 244.0, 232.0)
    eye_glow = (255.0, 46.0, 32.0)

    stride_phases = [1.0, 0.28, -1.0, -0.28]
    s_val = stride_phases[step & 3]
    bob = -3.0 if (step & 1) == 1 else 2.0

    # 1. Back Arm & Back Leg (cz < 0)
    b_hip_x, b_hip_y = 104.0, 166.0 + bob
    b_foot_x = b_hip_x - s_val * 28.0
    b_foot_y = 238.0 if abs(s_val) > 0.5 else 233.0
    draw_capsule(b_hip_x, b_hip_y, b_foot_x, b_foot_y, -18.0, 22.0, 16.0, 18.0, fur_dark, 0.18, 14.0, 0.065)
    draw_ellipsoid(b_foot_x + 8.0, b_foot_y + 2.0, -14.0, 19.0, 8.5, 14.0, skin_leathery, 0.25, 18.0, 0.02)

    # Back arm raised in a threatening overhead wave/pound as it stalks!
    b_sh_x, b_sh_y = 136.0, 92.0 + bob
    b_elb_x = 162.0 + s_val * 12.0
    b_elb_y = 58.0 + bob - s_val * 10.0
    b_fist_x = 178.0 + s_val * 14.0
    b_fist_y = 26.0 + bob - s_val * 12.0
    draw_capsule(b_sh_x, b_sh_y, b_elb_x, b_elb_y, -14.0, 20.0, 17.0, 18.0, fur_dark, 0.20, 14.0, 0.065)
    draw_capsule(b_elb_x, b_elb_y, b_fist_x, b_fist_y, -10.0, 17.0, 19.0, 18.0, fur_mid, 0.22, 16.0, 0.065)
    draw_ellipsoid(b_fist_x, b_fist_y, -6.0, 19.0, 17.0, 18.0, skin_leathery, 0.32, 22.0, 0.02)

    # 2. Massive Hunched Silverback Torso & Pectoral Chest (3/4 profile facing right)
    draw_ellipsoid(114.0, 128.0 + bob, 4.0, 58.0, 56.0, 42.0, fur_dark, 0.20, 14.0, 0.07, tilt_rad=-0.22)
    # Broad silverback saddle across the upper back & shoulders
    draw_ellipsoid(98.0, 108.0 + bob, 10.0, 46.0, 38.0, 36.0, silver_back, 0.26, 18.0, 0.075, tilt_rad=-0.28)
    # Muscular bare chest pectorals facing forward-right
    draw_ellipsoid(144.0, 118.0 + bob, 22.0, 28.0, 26.0, 24.0, skin_leathery, 0.34, 22.0, 0.025, tilt_rad=0.15)

    # 3. Front Leg striding powerfully (reaches y = 247 -> row 63!)
    f_hip_x, f_hip_y = 112.0, 168.0 + bob
    f_knee_x = f_hip_x + 12.0 + s_val * 20.0
    f_knee_y = 202.0 + bob
    f_foot_x = f_hip_x + 6.0 + s_val * 30.0
    f_foot_y = 238.0
    draw_capsule(f_hip_x, f_hip_y, f_knee_x, f_knee_y, 18.0, 24.0, 19.0, 22.0, fur_mid, 0.22, 16.0, 0.065)
    draw_capsule(f_knee_x, f_knee_y, f_foot_x, f_foot_y, 20.0, 18.0, 15.0, 18.0, fur_dark, 0.20, 14.0, 0.065)
    draw_ellipsoid(f_foot_x + 10.0, f_foot_y + 2.0, 24.0, 21.0, 9.0, 16.0, skin_leathery, 0.30, 20.0, 0.02)

    # 4. Aggressive Roaring Gorilla Head, Sagittal Crest & Bared Fangs (reaches y = 10 -> row 0!)
    head_cx, head_cy = 142.0, 48.0 + bob
    # High sagittal crest dome at top of skull
    draw_ellipsoid(head_cx - 8.0, head_cy - 10.0, 24.0, 30.0, 28.0, 30.0, fur_dark, 0.22, 16.0, 0.07, tilt_rad=-0.15)
    draw_ellipsoid(head_cx, head_cy + 4.0, 28.0, 32.0, 26.0, 30.0, fur_mid, 0.22, 16.0, 0.065)

    # Heavy protruding brow ridge & snout
    draw_capsule(head_cx - 4.0, head_cy - 10.0, head_cx + 26.0, head_cy - 6.0, 48.0, 9.5, 8.5, 14.0, skin_leathery, 0.36, 24.0, 0.02)
    draw_ellipsoid(head_cx + 20.0, head_cy + 6.0, 44.0, 20.0, 14.0, 20.0, skin_leathery, 0.34, 22.0, 0.02)

    # Glowing Red Eye glaring forward under the brow
    draw_ellipsoid(head_cx + 12.0, head_cy - 1.5, 52.0, 6.0, 4.8, 6.0, eye_glow, 0.90, 48.0, 0.0)
    draw_ellipsoid(head_cx + 13.0, head_cy - 2.5, 56.0, 2.2, 2.2, 2.0, (255.0, 240.0, 190.0), 1.0, 64.0, 0.0)

    # Open roaring mouth & gleaming canine fangs
    jaw_open = 13.0 if (step & 1) == 0 else 8.5
    draw_ellipsoid(head_cx + 18.0, head_cy + 22.0 + jaw_open * 0.3, 42.0, 22.0, 12.0, 18.0, skin_leathery, 0.30, 20.0, 0.02)
    draw_ellipsoid(head_cx + 22.0, head_cy + 17.0 + jaw_open * 0.15, 50.0, 16.0, jaw_open, 10.0, mouth_red, 0.25, 16.0, 0.01)
    # Upper & lower canine fangs
    draw_capsule(head_cx + 28.0, head_cy + 10.0, head_cx + 27.0, head_cy + 19.0, 56.0, 3.8, 1.5, 5.0, tooth_ivory, 0.90, 52.0, 0.0)
    draw_capsule(
        head_cx + 24.0, head_cy + 18.0 + jaw_open * 0.65,
        head_cx + 23.5, head_cy + 11.0 + jaw_open * 0.45,
        56.0, 3.5, 1.4, 5.0, tooth_ivory, 0.90, 52.0, 0.0,
    )

    # 5. Massive Front Arm swinging / beating chest threateningly (cz = +34)
    f_sh_x, f_sh_y = 104.0, 96.0 + bob
    draw_ellipsoid(f_sh_x, f_sh_y, 32.0, 26.0, 24.0, 26.0, silver_back, 0.26, 18.0, 0.07)
    f_elb_x = 82.0 - s_val * 16.0
    f_elb_y = 138.0 + bob
    f_fist_x = 128.0 - s_val * 28.0
    f_fist_y = 148.0 + bob + s_val * 16.0
    draw_capsule(f_sh_x, f_sh_y, f_elb_x, f_elb_y, 36.0, 23.0, 20.0, 24.0, fur_dark, 0.22, 16.0, 0.065)
    draw_capsule(f_elb_x, f_elb_y, f_fist_x, f_fist_y, 40.0, 20.0, 22.0, 24.0, fur_mid, 0.24, 16.0, 0.065)
    draw_ellipsoid(f_fist_x, f_fist_y, 46.0, 21.0, 18.0, 22.0, skin_leathery, 0.36, 24.0, 0.025)

    rgba = np.zeros((S, S, 4), dtype=np.uint8)
    rgba[..., 0:3] = np.clip(rgb, 0.0, 255.0).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0.0, 255.0).astype(np.uint8)

    img = Image.fromarray(rgba, mode="RGBA")
    if facing_left:
        img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    return img.crop((8, 8, 248, 248)).resize((64, 64), Image.Resampling.LANCZOS)


def main() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    base_dir = os.path.dirname(here) if os.path.basename(here) == "Generate" else here
    hi_dir = os.path.join(base_dir, "assets", "sprites_hires")
    preview_dir = os.path.join(base_dir, "Preview")
    os.makedirs(hi_dir, exist_ok=True)
    os.makedirs(preview_dir, exist_ok=True)

    # 1. C06: Traditional Arcade Yellow Pac-Man (No Feet, 3D Shaded)
    pac_yellow_frames: list[Image.Image] = []
    for f in range(8):
        im = _render_pacman_frame(
            step=f & 3,
            facing_left=(f >= 4),
            body_col=(255.0, 214.0, 18.0),
            inner_mouth_col=(145.0, 72.0, 12.0),
        )
        out_path = os.path.join(hi_dir, f"C06-HGUARD-{f}.png")
        im.save(out_path)
        pac_yellow_frames.append(im)
        print(f"Saved {out_path} (size={im.size}, bbox={im.getbbox()})")

    # 2. C09: Royal Arcade Blue Pac-Man (No Feet, 3D Shaded)
    pac_blue_frames: list[Image.Image] = []
    for f in range(8):
        im = _render_pacman_frame(
            step=f & 3,
            facing_left=(f >= 4),
            body_col=(32.0, 148.0, 255.0),
            inner_mouth_col=(16.0, 52.0, 128.0),
        )
        out_path = os.path.join(hi_dir, f"C09-HGUARD-{f}.png")
        im.save(out_path)
        pac_blue_frames.append(im)
        print(f"Saved {out_path} (size={im.size}, bbox={im.getbbox()})")

    # Save combined Yellow + Blue Pac-Man preview
    pac_strip = Image.new("RGBA", (64 * 8 * 2, 256), (18, 22, 36, 255))
    for i, im in enumerate(pac_yellow_frames):
        up = im.resize((128, 128), Image.Resampling.NEAREST)
        pac_strip.paste(up, (i * 128, 0), up)
    for i, im in enumerate(pac_blue_frames):
        up = im.resize((128, 128), Image.Resampling.NEAREST)
        pac_strip.paste(up, (i * 128, 128), up)
    pac_preview_path = os.path.join(preview_dir, "pacman_preview.png")
    pac_strip.save(pac_preview_path)
    print(f"Saved Pac-Man preview: {pac_preview_path}")

    # 3. C07 & C11: King Kong Gorilla (Standing/Falling Boss KONG-0..3)
    kong_boss_frames: list[Image.Image] = []
    for f in range(4):
        im = _render_kong_boss_frame(f)
        for c_idx in (7, 11):
            out_path = os.path.join(hi_dir, f"C{c_idx:02d}-KONG-{f}.png")
            im.save(out_path)
        kong_boss_frames.append(im)
        print(f"Saved C07/C11-KONG-{f}.png (size={im.size}, bbox={im.getbbox()})")

    # Save Kong Boss preview
    kong_strip = Image.new("RGBA", (64 * 4 * 2, 128), (18, 22, 36, 255))
    for i, im in enumerate(kong_boss_frames):
        up = im.resize((128, 128), Image.Resampling.NEAREST)
        kong_strip.paste(up, (i * 128, 0), up)
    kong_preview_path = os.path.join(preview_dir, "kong_preview.png")
    kong_strip.save(kong_preview_path)
    print(f"Saved King Kong preview: {kong_preview_path}")


if __name__ == "__main__":
    main()
