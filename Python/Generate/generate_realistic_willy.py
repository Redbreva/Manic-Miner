"""Generate 3D Phong-shaded, textured, full-height (64x64) Miner Willy walk-cycle sprites (WILLY-0..7)."""

from __future__ import annotations

import math
import os
import numpy as np
from PIL import Image


def _render_willy_frame(walk_step: int, facing_left: bool, out_size: int = 64) -> Image.Image:
    # Supersample at 256x256 -> Lanczos downsample to out_size x out_size
    S = 256
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)

    # Light direction (top-front-left; invert x when rendering pre-flipped left frames so final light is always top-left)
    lx = 0.38 if facing_left else -0.38
    ly, lz = -0.48, 0.79
    l_norm = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / l_norm, ly / l_norm, lz / l_norm

    # Output buffers: z-buffer, rgb, alpha
    zbuf = np.full((S, S), -1e9, dtype=np.float32)
    rgb = np.zeros((S, S, 3), dtype=np.float32)
    alpha = np.zeros((S, S), dtype=np.float32)

    # Walk cycle angles (4 phases: 0=contact, 1=recoil/pass, 2=opposite contact, 3=high point)
    phase_angles = [0.52, 0.16, -0.52, -0.16]
    stride = phase_angles[walk_step & 3]
    bob = -2.0 if (walk_step & 1) == 1 else 2.0

    # Procedural noise for denim / leather / skin micro-texture
    rng = np.random.default_rng(42)
    noise = rng.normal(0.0, 1.0, (S, S)).astype(np.float32)

    def draw_ellipsoid(
        cx: float,
        cy: float,
        cz: float,
        rx: float,
        ry: float,
        rz: float,
        base_col: tuple[float, float, float],
        spec_strength: float = 0.25,
        shininess: float = 16.0,
        tex_amp: float = 0.0,
        denim: bool = False,
    ) -> None:
        dx = (xx - cx) / rx
        dy = (yy - cy) / ry
        r2 = dx * dx + dy * dy
        mask = r2 <= 1.0
        if not np.any(mask):
            return
        nz = np.sqrt(np.maximum(0.0, 1.0 - r2[mask]))
        nx = dx[mask]
        ny = dy[mask]
        z_val = cz + rz * nz

        vis = z_val >= zbuf[mask]
        if not np.any(vis):
            return

        # Indices where visible
        my, mx = np.where(mask)
        my, mx = my[vis], mx[vis]
        nx_v, ny_v, nz_v = nx[vis], ny[vis], nz[vis]
        z_v = z_val[vis]

        # Diffuse + ambient + rim
        ndotl = np.maximum(0.0, nx_v * lx + ny_v * ly + nz_v * lz)
        # Half-vector for Blinn-Phong (viewer at (0, 0, 1))
        hx, hy, hz = lx, ly, lz + 1.0
        hn = math.sqrt(hx * hx + hy * hy + hz * hz)
        hx, hy, hz = hx / hn, hy / hn, hz / hn
        ndoth = np.maximum(0.0, nx_v * hx + ny_v * hy + nz_v * hz)
        spec = (ndoth ** shininess) * spec_strength
        rim = ((1.0 - nz_v) ** 2.5) * 0.18

        shade = 0.28 + 0.72 * ndotl + rim
        if tex_amp > 0.0:
            shade = shade + noise[my, mx] * tex_amp
        if denim:
            # Diagonal twill weave
            weave = np.sin((mx + my) * 0.9) * 0.04
            shade = shade + weave

        for c in range(3):
            col_c = np.clip(base_col[c] * shade + 255.0 * spec, 0.0, 255.0)
            rgb[my, mx, c] = col_c

        zbuf[my, mx] = z_v
        # Soft anti-aliased edge on outer 4% of radius
        edge_r = np.sqrt(r2[my, mx])
        edge_a = np.clip((1.0 - edge_r) * 18.0, 0.0, 1.0)
        alpha[my, mx] = np.maximum(alpha[my, mx], edge_a)

    def draw_capsule(
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        cz: float,
        radius: float,
        rz: float,
        base_col: tuple[float, float, float],
        spec_strength: float = 0.2,
        shininess: float = 12.0,
        tex_amp: float = 0.02,
        denim: bool = False,
    ) -> None:
        vx, vy = x1 - x0, y1 - y0
        seg_len2 = max(1e-4, vx * vx + vy * vy)
        t = np.clip(((xx - x0) * vx + (yy - y0) * vy) / seg_len2, 0.0, 1.0)
        px = x0 + t * vx
        py = y0 + t * vy
        dx = (xx - px) / radius
        dy = (yy - py) / radius
        r2 = dx * dx + dy * dy
        mask = r2 <= 1.0
        if not np.any(mask):
            return
        nz = np.sqrt(np.maximum(0.0, 1.0 - r2[mask]))
        nx, ny = dx[mask], dy[mask]
        z_val = cz + rz * nz

        my, mx = np.where(mask)
        vis = z_val >= zbuf[my, mx]
        my, mx = my[vis], mx[vis]
        nx_v, ny_v, nz_v = nx[vis], ny[vis], nz[vis]
        z_v = z_val[vis]

        ndotl = np.maximum(0.0, nx_v * lx + ny_v * ly + nz_v * lz)
        hx, hy, hz = lx, ly, lz + 1.0
        hn = math.sqrt(hx * hx + hy * hy + hz * hz)
        hx, hy, hz = hx / hn, hy / hn, hz / hn
        ndoth = np.maximum(0.0, nx_v * hx + ny_v * hy + nz_v * hz)
        spec = (ndoth ** shininess) * spec_strength
        rim = ((1.0 - nz_v) ** 2.2) * 0.15

        shade = 0.28 + 0.72 * ndotl + rim + noise[my, mx] * tex_amp
        if denim:
            shade += np.sin((mx + my) * 0.9) * 0.045

        for c in range(3):
            rgb[my, mx, c] = np.clip(base_col[c] * shade + 255.0 * spec, 0.0, 255.0)
        zbuf[my, mx] = z_v
        edge_a = np.clip((1.0 - np.sqrt(r2[my, mx])) * 18.0, 0.0, 1.0)
        alpha[my, mx] = np.maximum(alpha[my, mx], edge_a)

    # Palette (rich realistic materials)
    skin_col = (238.0, 182.0, 145.0)
    skin_warm = (225.0, 150.0, 118.0)
    hair_col = (72.0, 46.0, 28.0)
    helmet_gold = (242.0, 188.0, 28.0)
    brass_col = (218.0, 175.0, 62.0)
    shirt_red = (188.0, 38.0, 38.0)
    denim_blue = (46.0, 102.0, 188.0)
    denim_dark = (32.0, 74.0, 145.0)
    leather_boot = (112.0, 58.0, 26.0)
    sole_dark = (36.0, 28.0, 24.0)
    glove_tan = (198.0, 152.0, 96.0)

    # Full height layout (y = 4..252 out of 256 -> spans full 0..63 in 64x64!)
    hip_x, hip_y = 128.0, 154.0 + bob
    sh_x, sh_y = 128.0, 96.0 + bob

    # Articulated legs (back leg cz=-25, front leg cz=+25)
    for is_front, s_ang, cz_leg, col_leg in (
        (False, -stride, -28.0, denim_dark),
        (True, stride, 24.0, denim_blue),
    ):
        knee_x = hip_x + math.sin(s_ang) * 44.0
        knee_y = hip_y + math.cos(s_ang) * 42.0
        knee_bend = -0.32 if s_ang < 0 else -0.10
        ank_x = knee_x + math.sin(s_ang + knee_bend) * 44.0
        # Keep stance foot planted at y=236 so boots touch the very bottom (row 63)
        ank_y = 236.0 if abs(s_ang) > 0.3 else (236.0 if is_front else 228.0)

        # Thigh & calf
        draw_capsule(hip_x, hip_y, knee_x, knee_y, cz_leg, 18.0, 18.0, col_leg, 0.12, 8.0, 0.03, denim=True)
        draw_capsule(knee_x, knee_y, ank_x, ank_y, cz_leg, 16.0, 16.0, col_leg, 0.12, 8.0, 0.03, denim=True)

        # Heavy leather work boot + lugged sole (reaches y=250 -> row 63!)
        boot_cx = ank_x + 12.0
        boot_cy = ank_y + 6.0
        draw_ellipsoid(boot_cx, boot_cy + 5.0, cz_leg, 24.0, 9.0, 16.0, sole_dark, 0.1, 6.0, 0.04)
        draw_ellipsoid(boot_cx, boot_cy, cz_leg + 2.0, 22.0, 12.0, 16.0, leather_boot, 0.35, 20.0, 0.03)
        # Steel-toe highlight cap
        draw_ellipsoid(boot_cx + 10.0, boot_cy + 1.0, cz_leg + 4.0, 10.0, 9.0, 12.0, (135.0, 72.0, 34.0), 0.45, 28.0)

    # Back arm (cz = -35)
    b_arm_ang = stride * 0.85
    elb_bx = sh_x + math.sin(b_arm_ang) * 32.0
    elb_by = sh_y + math.cos(b_arm_ang) * 32.0
    wri_bx = elb_bx + math.sin(b_arm_ang + 0.45) * 30.0
    wri_by = elb_by + math.cos(b_arm_ang + 0.45) * 28.0
    draw_capsule(sh_x, sh_y, elb_bx, elb_by, -35.0, 13.0, 13.0, (145.0, 28.0, 28.0), 0.15, 10.0, 0.03)
    draw_capsule(elb_bx, elb_by, wri_bx, wri_by, -35.0, 11.5, 11.5, (145.0, 28.0, 28.0), 0.15, 10.0, 0.03)
    draw_ellipsoid(wri_bx, wri_by + 2.0, -34.0, 12.0, 12.0, 12.0, glove_tan, 0.2, 12.0, 0.03)

    # Torso: Red flannel shirt + Denim dungarees bib + Leather belt
    draw_ellipsoid(128.0, 116.0 + bob, 0.0, 34.0, 36.0, 28.0, shirt_red, 0.18, 10.0, 0.035)
    # Dungaree lower torso & bib
    draw_ellipsoid(128.0, 136.0 + bob, 6.0, 35.0, 28.0, 28.0, denim_blue, 0.15, 10.0, 0.03, denim=True)
    draw_capsule(114.0, 94.0 + bob, 114.0, 132.0 + bob, 22.0, 8.5, 8.0, denim_blue, 0.15, 10.0, denim=True)
    draw_capsule(142.0, 94.0 + bob, 142.0, 132.0 + bob, 22.0, 8.5, 8.0, denim_blue, 0.15, 10.0, denim=True)
    # Chest bib pocket
    draw_capsule(118.0, 118.0 + bob, 138.0, 118.0 + bob, 26.0, 14.0, 6.0, denim_blue, 0.15, 10.0, denim=True)
    # Gleaming brass suspender buttons & belt buckle
    draw_ellipsoid(114.0, 108.0 + bob, 32.0, 5.5, 5.5, 5.0, brass_col, 0.85, 48.0)
    draw_ellipsoid(142.0, 108.0 + bob, 32.0, 5.5, 5.5, 5.0, brass_col, 0.85, 48.0)
    draw_capsule(100.0, 144.0 + bob, 156.0, 144.0 + bob, 24.0, 6.0, 8.0, leather_boot, 0.35, 22.0)
    draw_ellipsoid(134.0, 144.0 + bob, 32.0, 8.0, 6.5, 5.0, brass_col, 0.85, 48.0)

    # Neck & Sculpted 3D Head
    draw_capsule(128.0, 74.0 + bob, 128.0, 92.0 + bob, 4.0, 15.0, 15.0, skin_warm, 0.2, 14.0)
    head_cx, head_cy = 130.0, 56.0 + bob
    draw_ellipsoid(head_cx, head_cy, 12.0, 28.0, 30.0, 28.0, skin_col, 0.28, 18.0, 0.015)
    # Cheekbone warmth & jaw
    draw_ellipsoid(head_cx + 8.0, head_cy + 6.0, 32.0, 12.0, 10.0, 10.0, skin_warm, 0.22, 14.0)
    # Ear & hair sideburn
    draw_ellipsoid(head_cx - 22.0, head_cy + 2.0, 14.0, 7.0, 10.0, 7.0, skin_warm, 0.25, 14.0)
    draw_capsule(head_cx - 16.0, head_cy - 10.0, head_cx - 14.0, head_cy + 8.0, 18.0, 6.0, 8.0, hair_col, 0.2, 12.0)

    # Prominent realistic 3D nose
    draw_ellipsoid(head_cx + 25.0, head_cy + 2.0, 28.0, 9.5, 7.5, 10.0, skin_col, 0.32, 22.0)
    # Bushy miner's moustache & chin
    draw_capsule(head_cx + 12.0, head_cy + 13.0, head_cx + 24.0, head_cy + 15.0, 30.0, 5.5, 8.0, hair_col, 0.2, 12.0)

    # Eye (sclera, iris, pupil, specular catchlight)
    draw_ellipsoid(head_cx + 13.0, head_cy - 4.0, 35.0, 6.5, 5.0, 5.0, (248.0, 248.0, 252.0), 0.4, 30.0)
    draw_ellipsoid(head_cx + 15.0, head_cy - 4.0, 39.0, 3.8, 3.8, 3.0, (55.0, 115.0, 185.0), 0.5, 32.0)
    draw_ellipsoid(head_cx + 16.0, head_cy - 4.0, 41.0, 2.2, 2.2, 2.0, (15.0, 18.0, 24.0), 0.8, 48.0)
    draw_ellipsoid(head_cx + 14.0, head_cy - 5.5, 43.0, 1.4, 1.4, 1.0, (255.0, 255.0, 255.0), 1.0, 64.0)
    # Eyebrow
    draw_capsule(head_cx + 8.0, head_cy - 11.0, head_cx + 19.0, head_cy - 10.0, 36.0, 2.5, 4.0, hair_col, 0.2, 12.0)

    # 3D Ribbed Miner's Hard Hat (reaches y=4 -> row 0..1!)
    draw_ellipsoid(head_cx - 1.0, 28.0 + bob, 16.0, 33.0, 22.0, 32.0, helmet_gold, 0.65, 38.0, 0.01)
    # Top reinforcement ridge
    draw_capsule(head_cx - 18.0, 14.0 + bob, head_cx + 16.0, 14.0 + bob, 32.0, 6.0, 14.0, helmet_gold, 0.75, 42.0)
    # Helmet brim
    draw_capsule(head_cx - 28.0, 36.0 + bob, head_cx + 34.0, 36.0 + bob, 30.0, 5.5, 18.0, helmet_gold, 0.65, 38.0)
    # Brass & Glass Headlamp on front of helmet
    draw_ellipsoid(head_cx + 26.0, 22.0 + bob, 36.0, 11.0, 11.0, 12.0, brass_col, 0.85, 52.0)
    draw_ellipsoid(head_cx + 29.0, 22.0 + bob, 44.0, 8.0, 8.0, 8.0, (175.0, 250.0, 255.0), 0.95, 64.0)
    draw_ellipsoid(head_cx + 30.0, 20.0 + bob, 50.0, 4.5, 4.5, 4.0, (255.0, 255.0, 255.0), 1.0, 64.0)

    # Front arm (cz = +38, swings opposite to front leg)
    f_arm_ang = -stride * 0.95
    elb_fx = sh_x - 2.0 + math.sin(f_arm_ang) * 32.0
    elb_fy = sh_y + math.cos(f_arm_ang) * 32.0
    wri_fx = elb_fx + math.sin(f_arm_ang + 0.5) * 30.0
    wri_fy = elb_fy + math.cos(f_arm_ang + 0.5) * 28.0
    draw_capsule(sh_x - 2.0, sh_y, elb_fx, elb_fy, 36.0, 14.0, 14.0, shirt_red, 0.22, 12.0, 0.03)
    draw_capsule(elb_fx, elb_fy, wri_fx, wri_fy, 38.0, 12.5, 12.5, shirt_red, 0.22, 12.0, 0.03)
    # Work glove & thumb
    draw_ellipsoid(wri_fx, wri_fy + 2.0, 42.0, 13.0, 12.0, 13.0, glove_tan, 0.28, 16.0, 0.03)
    draw_ellipsoid(wri_fx + 6.0, wri_fy - 2.0, 46.0, 6.0, 5.0, 6.0, glove_tan, 0.28, 16.0, 0.03)

    # Assemble RGBA image
    rgba = np.zeros((S, S, 4), dtype=np.uint8)
    rgba[..., 0:3] = np.clip(rgb, 0.0, 255.0).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0.0, 255.0).astype(np.uint8)

    img = Image.fromarray(rgba, mode="RGBA")
    if facing_left:
        img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    # Use a fixed vertical window (y = 2..250 -> 248px stretched to 256px) so proportions
    # stay 100% constant across all 8 frames while filling the full 0..63 height!
    cropped = img.crop((0, 2, S, 251))
    img = cropped.resize((out_size, out_size), Image.Resampling.LANCZOS)
    return img


def main() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    base_dir = os.path.dirname(here) if os.path.basename(here) == "Generate" else here
    hi_dir = os.path.join(base_dir, "assets", "sprites_hires")
    preview_dir = os.path.join(base_dir, "Preview")
    os.makedirs(hi_dir, exist_ok=True)
    os.makedirs(preview_dir, exist_ok=True)

    frames: list[Image.Image] = []
    for idx in range(8):
        facing_left = idx >= 4
        step = idx & 3
        im = _render_willy_frame(step, facing_left)
        out_path = os.path.join(hi_dir, f"WILLY-{idx}.png")
        im.save(out_path)
        frames.append(im)
        bbox = im.getbbox()
        print(f"Saved {out_path} (size={im.size}, bbox={bbox})")

    # Save a preview strip of all 8 frames at 2x magnification for inspection
    strip = Image.new("RGBA", (64 * 8 * 2, 128), (18, 22, 36, 255))
    for i, im in enumerate(frames):
        up = im.resize((128, 128), Image.Resampling.NEAREST)
        strip.paste(up, (i * 128, 0), up)
    preview_path = os.path.join(preview_dir, "willy_preview.png")
    strip.save(preview_path)
    print(f"Saved preview strip: {preview_path}")


if __name__ == "__main__":
    main()
