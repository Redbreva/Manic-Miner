"""Generate 3D Phong-shaded, full-height (64x64), realistically proportioned waddling Penguin sprites (C01-HGUARD-0..7)."""

from __future__ import annotations

import math
import os
import numpy as np
from PIL import Image


def _render_penguin_frame(step: int, facing_left: bool) -> Image.Image:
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

    rng = np.random.default_rng(101)
    # Fine vertical feather micro-texture
    feather_tex = (rng.normal(0.0, 1.0, (S, S)).astype(np.float32) * 0.6 + np.sin(xx * 1.4) * 0.4)

    def draw_ellipsoid(
        cx: float,
        cy: float,
        cz: float,
        rx: float,
        ry: float,
        rz: float,
        base_col: tuple[float, float, float],
        spec_strength: float = 0.28,
        shininess: float = 22.0,
        tex_amp: float = 0.02,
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
        rim = ((1.0 - nz_v) ** 2.4) * 0.16

        shade = 0.30 + 0.70 * ndotl + rim + feather_tex[my, mx] * tex_amp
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
        spec_strength: float = 0.28,
        shininess: float = 20.0,
        tex_amp: float = 0.015,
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
        rim = ((1.0 - nz_v) ** 2.2) * 0.14
        shade = 0.30 + 0.70 * ndotl + rim + feather_tex[my, mx] * tex_amp
        for c in range(3):
            rgb[my, mx, c] = np.clip(base_col[c] * shade + 255.0 * spec, 0.0, 255.0)
        zbuf[my, mx] = z_v
        edge_a = np.clip((1.0 - np.sqrt(r2_v)) * 20.0, 0.0, 1.0)
        alpha[my, mx] = np.maximum(alpha[my, mx], edge_a)

    # Realistic Emperor/Adelie Penguin Palette
    plumage_dark = (22.0, 30.0, 46.0)
    plumage_slate = (34.0, 48.0, 72.0)
    belly_white = (244.0, 246.0, 250.0)
    neck_gold = (245.0, 192.0, 68.0)
    beak_dark = (36.0, 38.0, 46.0)
    beak_orange = (238.0, 122.0, 38.0)
    foot_orange = (228.0, 128.0, 34.0)
    claw_dark = (38.0, 34.0, 32.0)

    # 4-phase waddle stride & gentle body sway
    waddle_phases = [1.0, 0.25, -1.0, -0.25]
    stride = waddle_phases[step & 3]
    bob = -2.0 if (step & 1) == 1 else 1.5
    body_tilt = stride * 0.045  # subtle forward/back lean while waddling

    # 1. Back Flipper (cz = -22, swings opposite to front flipper)
    b_wing_ang = stride * 0.32 - 0.15
    w_bx0, w_by0 = 122.0, 96.0 + bob
    w_bx1 = w_bx0 + math.sin(b_wing_ang) * 76.0
    w_by1 = w_by0 + math.cos(b_wing_ang) * 76.0
    draw_capsule(w_bx0, w_by0, w_bx1, w_by1, -22.0, 13.0, 5.5, 10.0, plumage_dark, 0.35, 24.0)

    # 2. Waddling Legs & Webbed Feet (y reaches 248 -> row 63!)
    for is_front, s_dir, cz_foot in ((False, -stride, -18.0), (True, stride, 22.0)):
        hip_x = 124.0 + (4.0 if is_front else -4.0)
        hip_y = 204.0 + bob
        foot_x = hip_x + s_dir * 22.0
        foot_y = 238.0 if abs(s_dir) > 0.5 else (238.0 if is_front else 233.0)

        # Feathered lower leg & ankle
        draw_capsule(hip_x, hip_y, foot_x, foot_y, cz_foot, 11.0, 8.5, 10.0, plumage_dark, 0.2, 14.0)
        # Webbed orange foot + 3 toes + dark claws
        draw_capsule(foot_x - 6.0, foot_y + 4.0, foot_x + 22.0, foot_y + 5.0, cz_foot + 4.0, 7.5, 6.0, 9.0, foot_orange, 0.35, 20.0)
        draw_capsule(foot_x + 20.0, foot_y + 5.0, foot_x + 26.0, foot_y + 6.0, cz_foot + 6.0, 3.5, 1.8, 4.0, claw_dark, 0.4, 24.0)

    # 3. Short tail at lower back
    draw_capsule(100.0, 206.0 + bob, 82.0, 222.0 + bob, -8.0, 12.0, 4.5, 10.0, plumage_dark, 0.25, 18.0)

    # 4. Sleek, Upright Torpedo-Shaped Torso (slender rx=33, tall ry=76)
    draw_ellipsoid(120.0, 142.0 + bob, 0.0, 33.0, 74.0, 32.0, plumage_dark, 0.32, 24.0, 0.025, tilt_rad=body_tilt)
    # Subtle blue-slate sheen along upper back
    draw_ellipsoid(110.0, 126.0 + bob, 8.0, 22.0, 56.0, 22.0, plumage_slate, 0.38, 28.0, 0.02, tilt_rad=body_tilt)

    # Snowy White Chest & Belly Plumage with seamless golden Emperor-penguin upper-chest gradient!
    # (Drawn directly on the torso contour so there are no protruding spheres)
    dx_b = (xx - 130.0) / 24.0
    dy_b = (yy - (142.0 + bob)) / 68.0
    r2_b = dx_b * dx_b + dy_b * dy_b
    mask_b = r2_b <= 1.0
    if np.any(mask_b):
        my, mx = np.where(mask_b)
        r2_v = r2_b[my, mx]
        nz_v = np.sqrt(np.maximum(0.0, 1.0 - r2_v))
        nx_v, ny_v = dx_b[my, mx], dy_b[my, mx]
        z_v = 11.0 + 24.0 * nz_v
        vis = z_v >= zbuf[my, mx]
        if np.any(vis):
            my, mx = my[vis], mx[vis]
            nx_v, ny_v, nz_v = nx_v[vis], ny_v[vis], nz_v[vis]
            z_v = z_v[vis]
            r2_v = r2_v[vis]
            ndotl = np.maximum(0.0, nx_v * lx + ny_v * ly + nz_v * lz)
            shade = 0.32 + 0.68 * ndotl + feather_tex[my, mx] * 0.02
            # Smooth golden tint near top of chest (ny_v < -0.45) fading into pure white belly
            gold_t = np.clip((-ny_v - 0.35) / 0.55, 0.0, 1.0)
            for c_i, (wc, gc) in enumerate(zip(belly_white, (252.0, 212.0, 95.0))):
                base_c = wc * (1.0 - gold_t) + gc * gold_t
                rgb[my, mx, c_i] = np.clip(base_c * shade, 0.0, 255.0)
            zbuf[my, mx] = z_v
            alpha[my, mx] = np.maximum(alpha[my, mx], np.clip((1.0 - np.sqrt(r2_v)) * 20.0, 0.0, 1.0))

    # 5. Sculpted Head & Neck (reaches y=8 -> row 0..1!)
    draw_capsule(122.0, 46.0 + bob, 122.0, 92.0 + bob, 6.0, 22.0, 26.0, 24.0, plumage_dark, 0.35, 26.0)
    head_cx, head_cy = 124.0, 36.0 + bob
    draw_ellipsoid(head_cx, head_cy, 10.0, 24.0, 24.0, 24.0, plumage_dark, 0.38, 28.0, 0.02)
    # Seamless golden-amber auricular cheek patch flushed into the side of the head/neck
    draw_ellipsoid(head_cx + 3.0, head_cy + 14.0, 15.0, 10.5, 13.0, 18.5, neck_gold, 0.15, 12.0, 0.02)

    # 6. Sleek, Tapered Two-Tone Beak
    draw_capsule(head_cx + 18.0, head_cy + 1.0, head_cx + 50.0, head_cy + 5.0, 22.0, 7.5, 2.2, 9.0, beak_dark, 0.5, 32.0)
    draw_capsule(head_cx + 18.0, head_cy + 4.0, head_cx + 46.0, head_cy + 6.5, 25.0, 4.2, 1.5, 6.0, beak_orange, 0.55, 36.0)

    # 7. Realistic Eye (subtle white orbital ring, dark iris, bright catchlight)
    draw_ellipsoid(head_cx + 9.0, head_cy - 3.0, 31.0, 5.2, 5.2, 4.0, (220.0, 228.0, 240.0), 0.3, 20.0)
    draw_ellipsoid(head_cx + 9.5, head_cy - 3.0, 33.0, 3.8, 3.8, 3.0, (12.0, 14.0, 20.0), 0.85, 52.0)
    draw_ellipsoid(head_cx + 8.5, head_cy - 4.2, 35.5, 1.4, 1.4, 1.0, (255.0, 255.0, 255.0), 1.0, 64.0)

    # 8. Front Flipper (cz = +28, sleek paddle wing swinging with waddle)
    f_wing_ang = -stride * 0.35 - 0.12
    w_fx0, w_fy0 = 116.0, 98.0 + bob
    w_fx1 = w_fx0 + math.sin(f_wing_ang) * 78.0
    w_fy1 = w_fy0 + math.cos(f_wing_ang) * 78.0
    draw_capsule(w_fx0, w_fy0, w_fx1, w_fy1, 28.0, 14.0, 5.5, 12.0, plumage_slate, 0.42, 28.0, 0.02)

    rgba = np.zeros((S, S, 4), dtype=np.uint8)
    rgba[..., 0:3] = np.clip(rgb, 0.0, 255.0).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0.0, 255.0).astype(np.uint8)

    img = Image.fromarray(rgba, mode="RGBA")
    if facing_left:
        img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    # Fixed vertical crop window (y = 8..248 -> 240px scaled to 64x64) so the penguin
    # spans the full 0..63 height with consistent head/body proportions!
    cropped = img.crop((0, 8, S, 248))
    return cropped.resize((64, 64), Image.Resampling.LANCZOS)


def main() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    base_dir = os.path.dirname(here) if os.path.basename(here) == "Generate" else here
    hi_dir = os.path.join(base_dir, "assets", "sprites_hires")
    preview_dir = os.path.join(base_dir, "Preview")
    os.makedirs(hi_dir, exist_ok=True)
    os.makedirs(preview_dir, exist_ok=True)

    frames: list[Image.Image] = []
    for f in range(8):
        facing_left = f >= 4
        step = f & 3
        im = _render_penguin_frame(step, facing_left)
        out_path = os.path.join(hi_dir, f"C01-HGUARD-{f}.png")
        im.save(out_path)
        frames.append(im)
        print(f"Saved {out_path} (size={im.size}, bbox={im.getbbox()})")

    strip = Image.new("RGBA", (64 * 8 * 2, 128), (18, 22, 36, 255))
    for i, im in enumerate(frames):
        up = im.resize((128, 128), Image.Resampling.NEAREST)
        strip.paste(up, (i * 128, 0), up)
    preview_path = os.path.join(preview_dir, "penguin_preview.png")
    strip.save(preview_path)
    print(f"Saved preview strip: {preview_path}")


if __name__ == "__main__":
    main()
