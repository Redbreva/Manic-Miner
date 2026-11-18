"""Generate 3D Phong-shaded, full-height (64x64), realistically proportioned Emu (C02) and Flapping Toilet (C04, C05) guardian sprites."""

from __future__ import annotations

import math
import os
import numpy as np
from PIL import Image


def _render_emu_frame(step: int, facing_left: bool) -> Image.Image:
    S = 256
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)

    # Light from top-front-left (invert lx when pre-rendering before horizontal flip so final light is always top-left)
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

    rng = np.random.default_rng(303)
    # Shaggy, drooping feather strand texture characteristic of an Australian Emu
    shaggy_tex = (
        rng.normal(0.0, 1.0, (S, S)).astype(np.float32) * 0.55
        + np.sin((xx * 0.75 + yy * 0.45)) * 0.55
        + np.cos((xx * 1.65 - yy * 0.35)) * 0.40
    )

    def draw_ellipsoid(
        cx: float,
        cy: float,
        cz: float,
        rx: float,
        ry: float,
        rz: float,
        base_col: tuple[float, float, float],
        spec_strength: float = 0.18,
        shininess: float = 14.0,
        tex_amp: float = 0.06,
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
        rim = ((1.0 - nz_v) ** 2.4) * 0.14

        shade = 0.30 + 0.70 * ndotl + rim + shaggy_tex[my, mx] * tex_amp
        for c in range(3):
            rgb[my, mx, c] = np.clip(base_col[c] * shade + 255.0 * spec, 0.0, 255.0)
        zbuf[my, mx] = z_v
        edge_a = np.clip((1.0 - np.sqrt(r2_v)) * 20.0, 0.0, 1.0)
        alpha[my, mx] = np.maximum(alpha[my, mx], edge_a)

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
        tex_amp: float = 0.035,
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
        rim = ((1.0 - nz_v) ** 2.2) * 0.12
        shade = 0.30 + 0.70 * ndotl + rim + shaggy_tex[my, mx] * tex_amp
        for c in range(3):
            rgb[my, mx, c] = np.clip(base_col[c] * shade + 255.0 * spec, 0.0, 255.0)
        zbuf[my, mx] = z_v
        edge_a = np.clip((1.0 - np.sqrt(r2_v)) * 20.0, 0.0, 1.0)
        alpha[my, mx] = np.maximum(alpha[my, mx], edge_a)

    # Authentic Australian Emu Palette
    plumage_base = (122.0, 92.0, 64.0)      # Warm medium-brown shaggy body plumage
    plumage_dark = (72.0, 52.0, 36.0)       # Dark brown-black feather tips & tail skirt
    plumage_tan = (164.0, 132.0, 96.0)      # Sunlit buff/tan upper feathers
    ruff_dark = (46.0, 36.0, 28.0)          # Dark shaggy lower-neck collar
    neck_skin = (104.0, 122.0, 138.0)       # Bluish-grey bare upper neck skin showing through sparse feathers
    head_crown = (42.0, 34.0, 30.0)         # Dark velvety crown tuft
    beak_col = (44.0, 42.0, 40.0)           # Dark slate-black ratite bill
    leg_scaly = (84.0, 68.0, 54.0)          # Tough scaly greyish-brown ratite legs
    claw_col = (32.0, 28.0, 26.0)           # Dark claws

    # 4-phase ratite running/walking stride (frames 0..3)
    # Ratites have a high hip, short feathered thigh, backward-bending intertarsal ("ankle/hock") joint,
    # and long tarsometatarsus down to 3 strong forward toes.
    stride_phases = [1.0, 0.28, -1.0, -0.28]
    s_val = stride_phases[step & 3]
    bob = -2.5 if (step & 1) == 1 else 1.5
    neck_sway = s_val * 3.5

    # 1. Articulated Ratite Legs (Back leg cz=-16, Front leg cz=+20)
    for is_front, leg_s, cz_leg in ((False, -s_val, -16.0), (True, s_val, 20.0)):
        hip_x = 114.0 + (4.0 if is_front else -4.0)
        hip_y = 148.0 + bob

        # Drumstick/thigh angles down to the hock (backward-bending bird ankle)
        hock_x = hip_x - 8.0 + leg_s * 18.0
        hock_y = 188.0 + bob - (4.0 if leg_s > 0.4 else 0.0)

        # Foot position (reaches y=248 -> row 63 at bottom of sprite!)
        # In intermediate strides (step 1 & 3), one foot stays planted on the ground while the passing foot lifts slightly
        foot_x = hip_x + 4.0 + leg_s * 34.0
        lift = 7.0 if (abs(leg_s) < 0.4 and not is_front) else 0.0
        foot_y = 240.0 - lift

        # Feathered drumstick (upper leg)
        draw_capsule(hip_x, hip_y, hock_x, hock_y, cz_leg, 13.5, 8.5, 11.0, plumage_dark, 0.14, 10.0, 0.06)
        # Long scaly lower leg (tarsometatarsus)
        draw_capsule(hock_x, hock_y, foot_x, foot_y, cz_leg, 6.8, 5.2, 8.0, leg_scaly, 0.28, 20.0, 0.025)
        # Hock joint knob
        draw_ellipsoid(hock_x, hock_y, cz_leg + 1.0, 7.2, 7.2, 7.5, leg_scaly, 0.28, 20.0, 0.02)

        # 3-toed Ratite Foot + Claws (plantigrade/digitigrade stride touching y=247)
        draw_capsule(foot_x - 6.0, foot_y + 2.0, foot_x + 22.0, foot_y + 4.0, cz_leg + 2.0, 5.8, 4.2, 7.0, leg_scaly, 0.30, 22.0, 0.02)
        draw_capsule(foot_x - 4.0, foot_y + 3.0, foot_x + 15.0, foot_y + 5.5, cz_leg - 2.0, 4.8, 3.5, 5.0, leg_scaly, 0.25, 18.0, 0.02)
        draw_capsule(foot_x + 20.0, foot_y + 4.0, foot_x + 27.0, foot_y + 5.0, cz_leg + 4.0, 3.2, 1.5, 4.0, claw_col, 0.45, 28.0, 0.01)

    # 2. Continuous Shaggy Emu Body & Drooping Tail Skirt (smooth 3D contour with procedural feather strands, no lumpy blobs!)
    body_cx, body_cy = 106.0, 126.0 + bob
    # Drooping dark-brown tail bustle seamlessly blended behind the body
    draw_capsule(74.0, 124.0 + bob, 56.0, 150.0 + bob, -4.0, 26.0, 14.0, 24.0, plumage_dark, 0.12, 10.0, 0.09)
    draw_capsule(82.0, 128.0 + bob, 66.0, 156.0 + bob, 2.0, 24.0, 13.0, 22.0, plumage_dark, 0.12, 10.0, 0.09)

    # Main ovoid ratite body (continuous smooth ellipsoid with procedural shaggy feather-strand colour variation)
    dx_b = (xx - body_cx)
    dy_b = (yy - body_cy)
    ca_b, sa_b = math.cos(-0.12), math.sin(-0.12)
    dx_r = (dx_b * ca_b + dy_b * sa_b) / 52.0
    dy_r = (-dx_b * sa_b + dy_b * ca_b) / 37.0
    # Perturb bottom edge slightly with vertical feather fringe so the skirt looks naturally shaggy
    fringe = np.sin(xx * 0.95) * 0.035 + np.cos(xx * 2.1) * 0.025
    dy_r_mod = dy_r - np.where(dy_r > 0.2, fringe, 0.0)
    r2_b = dx_r * dx_r + dy_r_mod * dy_r_mod
    mask_b = r2_b <= 1.0
    if np.any(mask_b):
        my, mx = np.where(mask_b)
        r2_v = r2_b[my, mx]
        nz_v = np.sqrt(np.maximum(0.0, 1.0 - r2_v))
        nx_v, ny_v = dx_r[my, mx], dy_r_mod[my, mx]
        z_v = 4.0 + 34.0 * nz_v
        vis = z_v >= zbuf[my, mx]
        if np.any(vis):
            my, mx = my[vis], mx[vis]
            nx_v, ny_v, nz_v = nx_v[vis], ny_v[vis], nz_v[vis]
            z_v = z_v[vis]
            r2_v = r2_v[vis]
            # Add directional feather-strand normal perturbation so light catches individual plumes
            strand = (
                np.sin((mx * 0.65 + my * 0.35)) * 0.14
                + np.sin((mx * 1.45 - my * 0.55)) * 0.10
                + shaggy_tex[my, mx] * 0.08
            )
            nx_p = nx_v + strand * 0.35
            ny_p = ny_v + strand * 0.25
            n_len = np.sqrt(nx_p * nx_p + ny_p * ny_p + nz_v * nz_v + 1e-6)
            nx_p, ny_p, nz_p = nx_p / n_len, ny_p / n_len, nz_v / n_len

            ndotl = np.maximum(0.0, nx_p * lx + ny_p * ly + nz_p * lz)
            ndoth = np.maximum(0.0, nx_p * hx + ny_p * hy + nz_p * hz)
            spec = (ndoth ** 12.0) * 0.14
            rim = ((1.0 - nz_v) ** 2.4) * 0.12

            # Natural Emu plumage gradient: sunlit buff-tan along upper back, warm medium-brown mid-flank,
            # and dark brown-black shaggy skirt along the lower belly and rear tail
            upper_t = np.clip((-ny_v + 0.15) / 0.85, 0.0, 1.0)
            rear_t = np.clip((-nx_v - 0.10) / 0.85, 0.0, 1.0)
            shade = 0.30 + 0.70 * ndotl + rim + strand * 0.18
            for c_i in range(3):
                col_v = (
                    plumage_base[c_i] * (1.0 - 0.55 * upper_t)
                    + plumage_tan[c_i] * (0.55 * upper_t)
                )
                col_v = col_v * (1.0 - 0.48 * rear_t) + plumage_dark[c_i] * (0.48 * rear_t)
                rgb[my, mx, c_i] = np.clip(col_v * shade + 255.0 * spec, 0.0, 255.0)
            zbuf[my, mx] = z_v
            alpha[my, mx] = np.maximum(alpha[my, mx], np.clip((1.0 - np.sqrt(r2_v)) * 20.0, 0.0, 1.0))

    # 3. Long, Slender S-Curved Neck rising from chest (y=108) up to head (y=24)
    neck_base_x, neck_base_y = 138.0, 106.0 + bob
    neck_mid_x, neck_mid_y = 145.0 + neck_sway * 0.5, 66.0 + bob
    head_cx, head_cy = 148.0 + neck_sway, 26.0 + bob

    # Shaggy dark-brown feather ruff at base of neck
    draw_capsule(130.0, 114.0 + bob, neck_mid_x - 1.0, neck_mid_y + 10.0, 12.0, 18.0, 11.5, 18.0, ruff_dark, 0.16, 12.0, 0.07)
    # Slender bluish-grey & sparse-feathered upper neck
    draw_capsule(neck_mid_x, neck_mid_y + 6.0, head_cx, head_cy + 4.0, 14.0, 10.5, 8.5, 12.0, neck_skin, 0.24, 18.0, 0.04)

    # 4. Sculpted Emu Head, Dark Velvety Crown, Pointed Bill & Bright Amber-Red Eye (reaches y=8 -> row 0)
    draw_ellipsoid(head_cx, head_cy, 18.0, 14.5, 12.5, 14.0, neck_skin, 0.25, 18.0, 0.04)
    # Dark fuzzy crown feathers on top/back of head (reaches y = 26 - 16 = 10)
    draw_ellipsoid(head_cx - 2.0, head_cy - 5.0, 20.0, 13.5, 9.5, 12.0, head_crown, 0.15, 10.0, 0.08, tilt_rad=-0.15)

    # Pointed dark ratite beak with subtle culmen ridge & nostril
    draw_capsule(head_cx + 10.0, head_cy - 1.0, head_cx + 38.0, head_cy + 3.5, 22.0, 6.2, 1.8, 7.0, beak_col, 0.45, 28.0, 0.01)
    draw_capsule(head_cx + 10.0, head_cy + 2.5, head_cx + 34.0, head_cy + 5.0, 21.0, 4.0, 1.4, 5.5, (58.0, 54.0, 50.0), 0.35, 22.0, 0.01)

    # Characteristic bright reddish-amber Emu eye + pupil + specular catchlight
    draw_ellipsoid(head_cx + 4.5, head_cy - 1.5, 30.0, 4.6, 4.6, 4.0, (215.0, 92.0, 24.0), 0.55, 32.0, 0.0)
    draw_ellipsoid(head_cx + 5.2, head_cy - 1.5, 32.5, 2.6, 2.6, 2.5, (14.0, 14.0, 18.0), 0.80, 48.0, 0.0)
    draw_ellipsoid(head_cx + 4.0, head_cy - 2.6, 34.5, 1.3, 1.3, 1.0, (255.0, 255.0, 255.0), 1.0, 64.0, 0.0)

    rgba = np.zeros((S, S, 4), dtype=np.uint8)
    rgba[..., 0:3] = np.clip(rgb, 0.0, 255.0).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0.0, 255.0).astype(np.uint8)

    img = Image.fromarray(rgba, mode="RGBA")
    if facing_left:
        img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    # Fixed vertical crop window (y = 8..248 -> 240px scaled to 64x64) so the Emu
    # spans the full 0..63 height in every frame!
    cropped = img.crop((0, 8, S, 248))
    return cropped.resize((64, 64), Image.Resampling.LANCZOS)


def _render_toilet_frame(step: int, facing_left: bool) -> Image.Image:
    S = 256
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)

    # Light from top-front-left (invert lx when pre-rendering before horizontal flip so final light is always top-left)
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

    rng = np.random.default_rng(404)
    # Very subtle porcelain glaze micro-variation
    glaze_tex = rng.normal(0.0, 1.0, (S, S)).astype(np.float32)

    def draw_superellipsoid(
        cx: float,
        cy: float,
        cz: float,
        rx: float,
        ry: float,
        rz: float,
        power: float,
        base_col: tuple[float, float, float],
        spec_strength: float = 0.62,
        shininess: float = 42.0,
        tex_amp: float = 0.008,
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
            nx_rot = nx_v * ca - ny_v * sa
            ny_rot = nx_v * sa + ny_v * ca
            nx_v, ny_v = nx_rot, ny_rot
        n_len = np.sqrt(nx_v * nx_v + ny_v * ny_v + nz_v * nz_v + 1e-6)
        nx_v, ny_v, nz_v = nx_v / n_len, ny_v / n_len, nz_v / n_len
        z_v = cz + rz * nz_v

        vis = z_v >= zbuf[my, mx]
        if not np.any(vis):
            return
        my, mx = my[vis], mx[vis]
        nx_v, ny_v, nz_v = nx_v[vis], ny_v[vis], nz_v[vis]
        z_v = z_v[vis]
        rp_v = rp_v[vis]

        ndotl = np.maximum(0.0, nx_v * lx + ny_v * ly + nz_v * lz)
        ndoth = np.maximum(0.0, nx_v * hx + ny_v * hy + nz_v * hz)
        spec = (ndoth ** shininess) * spec_strength
        # Porcelain Fresnel rim + subtle dark ceramic contour so white porcelain pops on dark cavern backgrounds
        fresnel = ((1.0 - nz_v) ** 2.6) * 0.18
        edge_rim = np.clip((rp_v ** (1.0 / power) - 0.88) / 0.12, 0.0, 1.0)

        shade = (0.38 + 0.62 * ndotl + fresnel + glaze_tex[my, mx] * tex_amp) * (1.0 - 0.45 * edge_rim)
        spec = spec * (1.0 - edge_rim)
        for c in range(3):
            rgb[my, mx, c] = np.clip(base_col[c] * shade + 255.0 * spec, 0.0, 255.0)
        zbuf[my, mx] = z_v
        edge_a = np.clip((1.0 - (rp_v ** (1.0 / power))) * 22.0, 0.0, 1.0)
        alpha[my, mx] = np.maximum(alpha[my, mx], edge_a)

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
        spec_strength: float = 0.65,
        shininess: float = 44.0,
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
        edge_rim = np.clip((np.sqrt(r2_v) - 0.88) / 0.12, 0.0, 1.0)
        shade = (0.36 + 0.64 * ndotl + glaze_tex[my, mx] * 0.008) * (1.0 - 0.45 * edge_rim)
        spec = spec * (1.0 - edge_rim)
        for c in range(3):
            rgb[my, mx, c] = np.clip(base_col[c] * shade + 255.0 * spec, 0.0, 255.0)
        zbuf[my, mx] = z_v
        edge_a = np.clip((1.0 - np.sqrt(r2_v)) * 22.0, 0.0, 1.0)
        alpha[my, mx] = np.maximum(alpha[my, mx], edge_a)

    # High-Gloss Glazed Porcelain & Chrome Hardware Palette
    porcelain_bright = (236.0, 244.0, 252.0)
    porcelain_mid = (212.0, 226.0, 240.0)
    porcelain_base = (195.0, 212.0, 230.0)
    seat_ivory = (244.0, 248.0, 255.0)
    chrome_metal = (175.0, 192.0, 210.0)
    brass_hinge = (215.0, 178.0, 72.0)
    bowl_water = (28.0, 62.0, 96.0)
    boot_rubber = (62.0, 78.0, 96.0)

    # 4-phase flapping & marching cycle (frames 0..3):
    # Seat flaps dramatically open and shut (10 deg -> 42 deg -> 78 deg -> 36 deg) while feet march!
    flap_angles_deg = [8.0, 38.0, 74.0, 32.0]
    flap_rad = math.radians(flap_angles_deg[step & 3])
    stride_phases = [1.0, 0.25, -1.0, -0.25]
    stride = stride_phases[step & 3]
    bob = -2.0 if (step & 1) == 1 else 1.5

    # 1. Chrome Flush Pipe & Rear S-Trap Plumbing
    draw_capsule(74.0, 114.0 + bob, 74.0, 148.0 + bob, 4.0, 9.5, 9.5, 10.0, chrome_metal, 0.85, 56.0)
    draw_capsule(74.0, 144.0 + bob, 106.0, 148.0 + bob, 4.0, 9.5, 10.5, 10.0, chrome_metal, 0.85, 56.0)

    # 2. Tall Glazed Porcelain Cistern / Water Tank at Top-Left (reaches y=8 -> row 0!)
    tank_cx, tank_cy = 76.0, 66.0 + bob
    # Main cistern tank body (x=36..116, y=22..114)
    draw_superellipsoid(tank_cx, tank_cy, 12.0, 38.0, 46.0, 28.0, 3.6, porcelain_bright, 0.68, 46.0)
    # Recessed decorative panel on side of cistern
    draw_superellipsoid(tank_cx, tank_cy + 4.0, 38.5, 28.0, 32.0, 4.0, 3.4, porcelain_mid, 0.55, 38.0)
    # Overhanging moulded porcelain Cistern Lid at the very top (y=8..26)
    draw_superellipsoid(tank_cx, 18.0 + bob, 16.0, 43.0, 10.0, 32.0, 3.2, seat_ivory, 0.75, 52.0)

    # Chrome Flush Handle & Lever on front-right of cistern
    draw_superellipsoid(96.0, 44.0 + bob, 42.0, 7.0, 7.0, 6.0, 2.2, chrome_metal, 0.90, 64.0)
    lever_tilt = 0.25 if (step & 3) in (1, 2) else -0.05
    draw_capsule(
        96.0,
        44.0 + bob,
        114.0,
        44.0 + bob + math.sin(lever_tilt) * 14.0,
        45.0,
        4.2,
        5.5,
        5.0,
        chrome_metal,
        0.95,
        64.0,
    )

    # 3. Sculpted Porcelain Pedestal & Marching Legs/Feet (reaches y=248 -> row 63!)
    for is_front, leg_s, cz_leg in ((False, -stride, -14.0), (True, stride, 22.0)):
        hip_x = 132.0 + (18.0 if is_front else -16.0)
        hip_y = 194.0 + bob
        foot_x = hip_x + leg_s * 20.0
        foot_y = 238.0 if abs(leg_s) > 0.5 else (238.0 if is_front else 233.0)

        # Porcelain leg column
        draw_capsule(hip_x, hip_y, foot_x, foot_y, cz_leg, 13.0, 10.5, 12.0, porcelain_mid, 0.60, 40.0)
        # Heavy moulded rubber/porcelain plunger-boot foot touching y=248
        draw_superellipsoid(foot_x + 4.0, foot_y + 2.0, cz_leg + 4.0, 21.0, 9.5, 14.0, 2.6, boot_rubber, 0.50, 32.0)

    # Lower porcelain pedestal column under the bowl
    draw_superellipsoid(134.0, 188.0 + bob, 8.0, 36.0, 26.0, 24.0, 2.8, porcelain_base, 0.60, 40.0)

    # 4. Deep Sculpted Porcelain Toilet Bowl & Rim (x=88..218, y=126..186)
    bowl_cx, bowl_cy = 152.0, 152.0 + bob
    # Rounded porcelain bowl belly
    draw_superellipsoid(bowl_cx, bowl_cy + 8.0, 14.0, 62.0, 28.0, 36.0, 2.2, porcelain_bright, 0.72, 48.0)
    # Rear bowl housing where it meets the flush pipe
    draw_superellipsoid(108.0, bowl_cy + 2.0, 12.0, 24.0, 26.0, 30.0, 2.8, porcelain_mid, 0.62, 42.0)
    # Wide sculpted horizontal porcelain rim at top of bowl
    draw_superellipsoid(bowl_cx + 2.0, bowl_cy - 14.0, 18.0, 66.0, 13.0, 38.0, 2.2, seat_ivory, 0.75, 52.0)
    # Deep dark-blue water interior visible inside the bowl rim
    draw_superellipsoid(bowl_cx + 4.0, bowl_cy - 14.0, 52.0, 48.0, 7.5, 6.0, 2.0, bowl_water, 0.85, 60.0)

    # 5. Hinged Flapping Toilet Seat & Lid (pivots around (104, 132) from 8 deg up to 74 deg!)
    hinge_x, hinge_y = 104.0, 132.0 + bob
    seat_len = 114.0
    tip_x = hinge_x + math.cos(flap_rad) * seat_len
    tip_y = hinge_y - math.sin(flap_rad) * seat_len
    mid_x = 0.5 * (hinge_x + tip_x)
    mid_y = 0.5 * (hinge_y + tip_y)

    # Underside of the raised lid/seat (visible when flapping open, with moulded rim)
    if flap_angles_deg[step & 3] > 20.0:
        draw_superellipsoid(
            mid_x + math.sin(flap_rad) * 4.0,
            mid_y + math.cos(flap_rad) * 4.0,
            20.0,
            seat_len * 0.50,
            10.5,
            28.0,
            2.4,
            porcelain_mid,
            0.65,
            44.0,
            tilt_rad=-flap_rad,
        )
        # Inner dark cavity shadow of the raised toilet seat ring
        draw_superellipsoid(
            mid_x + math.sin(flap_rad) * 6.0,
            mid_y + math.cos(flap_rad) * 6.0,
            45.0,
            seat_len * 0.34,
            5.0,
            4.0,
            2.0,
            (46.0, 64.0, 84.0),
            0.35,
            24.0,
            tilt_rad=-flap_rad,
        )

    # Glossy top/side profile of the hinged toilet lid
    draw_capsule(hinge_x, hinge_y, tip_x, tip_y, 26.0, 10.5, 8.5, 24.0, seat_ivory, 0.78, 54.0)
    # Rubber seat bumpers under the lid
    for b_t in (0.38, 0.78):
        bx = hinge_x + math.cos(flap_rad) * (seat_len * b_t) + math.sin(flap_rad) * 8.0
        by = hinge_y - math.sin(flap_rad) * (seat_len * b_t) + math.cos(flap_rad) * 8.0
        draw_superellipsoid(bx, by, 24.0, 5.5, 4.0, 8.0, 2.2, porcelain_base, 0.5, 30.0, tilt_rad=-flap_rad)

    # Brass/Chrome Hinge Pivot Assembly at (hinge_x, hinge_y)
    draw_superellipsoid(hinge_x, hinge_y, 46.0, 12.0, 10.0, 12.0, 2.2, brass_hinge, 0.88, 56.0)
    draw_superellipsoid(hinge_x, hinge_y, 56.0, 6.0, 6.0, 6.0, 2.0, chrome_metal, 0.95, 64.0)

    rgba = np.zeros((S, S, 4), dtype=np.uint8)
    rgba[..., 0:3] = np.clip(rgb, 0.0, 255.0).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0.0, 255.0).astype(np.uint8)

    img = Image.fromarray(rgba, mode="RGBA")
    if facing_left:
        img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    # Fixed vertical crop window (y = 8..248 -> 240px scaled to 64x64) so the Toilet
    # spans the full 0..63 height from the cistern lid to the marching feet!
    cropped = img.crop((0, 8, S, 248))
    return cropped.resize((64, 64), Image.Resampling.LANCZOS)


def main() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    base_dir = os.path.dirname(here) if os.path.basename(here) == "Generate" else here
    hi_dir = os.path.join(base_dir, "assets", "sprites_hires")
    preview_dir = os.path.join(base_dir, "Preview")
    os.makedirs(hi_dir, exist_ok=True)
    os.makedirs(preview_dir, exist_ok=True)

    # 1. Generate Emu (Cavern 02: The Menagerie)
    emu_frames: list[Image.Image] = []
    for f in range(8):
        facing_left = f >= 4
        step = f & 3
        im = _render_emu_frame(step, facing_left)
        out_path = os.path.join(hi_dir, f"C02-HGUARD-{f}.png")
        im.save(out_path)
        emu_frames.append(im)
        print(f"Saved {out_path} (size={im.size}, bbox={im.getbbox()})")

    emu_strip = Image.new("RGBA", (64 * 8 * 2, 128), (18, 22, 36, 255))
    for i, im in enumerate(emu_frames):
        up = im.resize((128, 128), Image.Resampling.NEAREST)
        emu_strip.paste(up, (i * 128, 0), up)
    emu_preview_path = os.path.join(preview_dir, "emu_preview.png")
    emu_strip.save(emu_preview_path)
    print(f"Saved Emu preview strip: {emu_preview_path}")

    # 2. Generate Flapping Toilet (Cavern 04: Eugene's Lair & Cavern 05: Processing Plant)
    toilet_frames: list[Image.Image] = []
    for f in range(8):
        facing_left = f >= 4
        step = f & 3
        im = _render_toilet_frame(step, facing_left)
        for c_idx in (4, 5):
            out_path = os.path.join(hi_dir, f"C{c_idx:02d}-HGUARD-{f}.png")
            im.save(out_path)
        toilet_frames.append(im)
        print(f"Saved C04/C05-HGUARD-{f}.png (size={im.size}, bbox={im.getbbox()})")

    toilet_strip = Image.new("RGBA", (64 * 8 * 2, 128), (18, 22, 36, 255))
    for i, im in enumerate(toilet_frames):
        up = im.resize((128, 128), Image.Resampling.NEAREST)
        toilet_strip.paste(up, (i * 128, 0), up)
    toilet_preview_path = os.path.join(preview_dir, "toilet_preview.png")
    toilet_strip.save(toilet_preview_path)
    print(f"Saved Toilet preview strip: {toilet_preview_path}")


if __name__ == "__main__":
    main()
