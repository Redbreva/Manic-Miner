"""Generate 3D Phong-shaded, full-height (64x64) Tracked CRT Robot guardian sprites."""

from __future__ import annotations

import math
import os
import numpy as np
from PIL import Image, ImageDraw


def _render_robot_frame(
    step: int,
    facing_left: bool,
    torso_col: tuple[float, float, float] = (32.0, 118.0, 98.0),
    badge_text: str = "00",
) -> Image.Image:
    S = 256
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)

    # Light direction (always top-front-left in final image)
    lx = -0.36
    ly, lz = -0.46, 0.81
    ln = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / ln, ly / ln, lz / ln

    hx, hy, hz = lx, ly, lz + 1.0
    hn = math.sqrt(hx * hx + hy * hy + hz * hz)
    hx, hy, hz = hx / hn, hy / hn, hz / hn

    zbuf = np.full((S, S), -1e9, dtype=np.float32)
    rgb = np.zeros((S, S, 3), dtype=np.float32)
    alpha = np.zeros((S, S), dtype=np.float32)

    rng = np.random.default_rng(77)
    noise = rng.normal(0.0, 1.0, (S, S)).astype(np.float32)

    def draw_superellipsoid(
        cx: float,
        cy: float,
        cz: float,
        rx: float,
        ry: float,
        rz: float,
        power: float,
        base_col: tuple[float, float, float],
        spec_strength: float = 0.3,
        shininess: float = 20.0,
        tex_amp: float = 0.015,
        outline_dark: bool = True,
    ) -> None:
        dx = (xx - cx) / rx
        dy = (yy - cy) / ry
        r_p = (np.abs(dx) ** power) + (np.abs(dy) ** power)
        mask = r_p <= 1.0
        if not np.any(mask):
            return
        my, mx = np.where(mask)
        rp_v = r_p[my, mx]
        nz_v = np.sqrt(np.maximum(0.0, 1.0 - (rp_v ** (2.0 / power))))
        # Smooth surface normal
        nx_v = np.sign(dx[my, mx]) * (np.abs(dx[my, mx]) ** (power - 1.0))
        ny_v = np.sign(dy[my, mx]) * (np.abs(dy[my, mx]) ** (power - 1.0))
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
        rim = ((1.0 - nz_v) ** 2.5) * 0.16

        shade = 0.32 + 0.68 * ndotl + rim + noise[my, mx] * tex_amp
        if outline_dark:
            # Subtle dark metallic rim at the silhouette edge (like the template's crisp dark border)
            edge_rim = np.clip((rp_v ** (1.0 / power) - 0.86) / 0.14, 0.0, 1.0)
            shade = shade * (1.0 - 0.72 * edge_rim)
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
        radius: float,
        rz: float,
        base_col: tuple[float, float, float],
        spec_strength: float = 0.3,
        shininess: float = 18.0,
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

        ndotl = np.maximum(0.0, nx_v * lx + ny_v * ly + nz_v * lz)
        ndoth = np.maximum(0.0, nx_v * hx + ny_v * hy + nz_v * hz)
        spec = (ndoth ** shininess) * spec_strength
        shade = 0.30 + 0.70 * ndotl
        for c in range(3):
            rgb[my, mx, c] = np.clip(base_col[c] * shade + 255.0 * spec, 0.0, 255.0)
        zbuf[my, mx] = z_v
        edge_a = np.clip((1.0 - np.sqrt(r2_v[vis])) * 20.0, 0.0, 1.0)
        alpha[my, mx] = np.maximum(alpha[my, mx], edge_a)

    # Colors matching the reference template with rich 3D material shading
    cream_bezel = (238.0, 235.0, 224.0)
    crt_glass = (22.0, 28.0, 32.0)
    amber_gold = (234.0, 180.0, 52.0)
    red_led = (236.0, 68.0, 44.0)
    dark_steel = (32.0, 38.0, 44.0)
    track_rubber = (28.0, 32.0, 38.0)
    wheel_steel = (140.0, 152.0, 165.0)

    # Keep head & torso vertically steady while rolling on tracks (eliminates vertical jitter)
    bob = 0.0
    dir_sign = -1.0 if facing_left else 1.0

    # 1. Antenna mast & glowing red orb at top (reaches y=4 -> row 0!)
    ant_tilt = dir_sign * (-2.0)
    draw_capsule(128.0, 42.0 + bob, 128.0 + ant_tilt, 18.0 + bob, 10.0, 4.5, 6.0, dark_steel, 0.4, 24.0)
    beacon_glow = 0.85 if (step & 1) == 0 else 1.0
    draw_superellipsoid(
        128.0 + ant_tilt, 14.0 + bob, 16.0, 11.5, 11.5, 11.5, 2.0,
        (255.0 * beacon_glow, 65.0, 42.0), 0.9, 48.0
    )

    # 2. Golden side-ear pods on CRT head
    draw_superellipsoid(56.0, 82.0 + bob, 8.0, 12.0, 22.0, 12.0, 3.5, amber_gold, 0.45, 24.0)
    draw_superellipsoid(200.0, 82.0 + bob, 8.0, 12.0, 22.0, 12.0, 3.5, amber_gold, 0.45, 24.0)

    # 3. Wide Rounded-Rectangle 3D CRT Monitor Head
    draw_superellipsoid(128.0, 82.0 + bob, 18.0, 68.0, 44.0, 26.0, 4.2, cream_bezel, 0.38, 26.0, 0.012)
    # Recessed dark CRT glass screen
    draw_superellipsoid(128.0, 82.0 + bob, 32.0, 52.0, 31.0, 14.0, 4.0, crt_glass, 0.65, 56.0, 0.005, outline_dark=False)

    #Glowing red status dot on CRT screen
    dot_x = 96.0 if facing_left else 160.0
    draw_superellipsoid(dot_x, 66.0 + bob, 46.0, 4.8, 4.8, 3.0, 2.0, red_led, 0.9, 48.0, outline_dark=False)

    # Glowing neon-mint '>' or '<' terminal prompt on CRT screen
    prompt_cx = 148.0 if facing_left else 108.0
    prompt_tip_x = prompt_cx + dir_sign * 16.0
    prompt_base_x = prompt_cx - dir_sign * 6.0
    mint_col = (105.0, 242.0, 198.0)
    draw_capsule(prompt_base_x, 70.0 + bob, prompt_tip_x, 83.0 + bob, 46.0, 4.5, 4.0, mint_col, 0.8, 40.0)
    draw_capsule(prompt_tip_x, 83.0 + bob, prompt_base_x, 96.0 + bob, 46.0, 4.5, 4.0, mint_col, 0.8, 40.0)

    # 4. Neck & Teal/Metallic 3D Torso
    draw_superellipsoid(128.0, 130.0 + bob, 10.0, 18.0, 10.0, 14.0, 3.0, torso_col, 0.3, 18.0)
    draw_superellipsoid(128.0, 172.0 + bob, 18.0, 58.0, 36.0, 26.0, 4.2, torso_col, 0.35, 22.0, 0.02)

    # Cream chest display panel ('MCP' badge) — placed in front of torso (torso z_max = 44)
    draw_superellipsoid(128.0, 160.0 + bob, 41.0, 36.0, 13.0, 8.0, 3.8, cream_bezel, 0.3, 20.0)
    # Indicator buttons & status bar on lower torso (z > 44)
    draw_superellipsoid(98.0, 190.0 + bob, 42.0, 6.8, 6.8, 6.0, 2.0, red_led, 0.85, 42.0)
    draw_superellipsoid(116.0, 190.0 + bob, 42.0, 6.8, 6.8, 6.0, 2.0, amber_gold, 0.85, 42.0)
    draw_capsule(136.0, 190.0 + bob, 162.0, 190.0 + bob, 42.0, 5.0, 6.0, cream_bezel, 0.4, 24.0)

    # 5. Curved Tube Arms & Golden Spherical Hands (front arm raised, back arm down)
    arm_wave = math.sin(step * math.pi * 0.5) * 6.0
    if not facing_left:
        # Left arm down, Right arm raised
        draw_capsule(72.0, 162.0 + bob, 50.0, 178.0 + bob, 14.0, 6.5, 8.0, dark_steel, 0.35, 20.0)
        draw_capsule(50.0, 178.0 + bob, 46.0, 202.0 + bob + arm_wave, 18.0, 6.5, 8.0, dark_steel, 0.35, 20.0)
        draw_superellipsoid(46.0, 206.0 + bob + arm_wave, 24.0, 12.0, 12.0, 12.0, 2.0, amber_gold, 0.55, 32.0)

        draw_capsule(184.0, 162.0 + bob, 206.0, 148.0 + bob, 14.0, 6.5, 8.0, dark_steel, 0.35, 20.0)
        draw_capsule(206.0, 148.0 + bob, 212.0, 118.0 + bob - arm_wave, 18.0, 6.5, 8.0, dark_steel, 0.35, 20.0)
        draw_superellipsoid(212.0, 112.0 + bob - arm_wave, 24.0, 12.0, 12.0, 12.0, 2.0, amber_gold, 0.55, 32.0)
    else:
        # Left arm raised, Right arm down
        draw_capsule(72.0, 162.0 + bob, 50.0, 148.0 + bob, 14.0, 6.5, 8.0, dark_steel, 0.35, 20.0)
        draw_capsule(50.0, 148.0 + bob, 44.0, 118.0 + bob - arm_wave, 18.0, 6.5, 8.0, dark_steel, 0.35, 20.0)
        draw_superellipsoid(44.0, 112.0 + bob - arm_wave, 24.0, 12.0, 12.0, 12.0, 2.0, amber_gold, 0.55, 32.0)

        draw_capsule(184.0, 162.0 + bob, 206.0, 178.0 + bob, 14.0, 6.5, 8.0, dark_steel, 0.35, 20.0)
        draw_capsule(206.0, 178.0 + bob, 210.0, 202.0 + bob + arm_wave, 18.0, 6.5, 8.0, dark_steel, 0.35, 20.0)
        draw_superellipsoid(210.0, 206.0 + bob + arm_wave, 24.0, 12.0, 12.0, 12.0, 2.0, amber_gold, 0.55, 32.0)

    # 6. Heavy Caterpillar Track Unit & Rolling Bogie Wheels (y = 208..252 -> touches row 63!)
    draw_superellipsoid(128.0, 230.0, 20.0, 56.0, 20.0, 16.0, 3.2, track_rubber, 0.25, 14.0, 0.04)
    draw_superellipsoid(128.0, 230.0, 32.0, 46.0, 13.0, 8.0, 3.0, (18.0, 20.0, 24.0), 0.2, 12.0, outline_dark=False)

    # Animated tread cleats along top and bottom of track belt
    tread_shift = (step & 3) * 6.0 * (-dir_sign)
    for tx_base in range(80, 180, 24):
        tx = 80.0 + ((tx_base - 80.0 + tread_shift) % 96.0)
        draw_capsule(tx, 209.0, tx, 214.0, 40.0, 3.8, 4.0, wheel_steel, 0.45, 20.0)
        tx_bot = 80.0 + ((tx_base - 80.0 - tread_shift) % 96.0)
        draw_capsule(tx_bot, 246.0, tx_bot, 251.0, 40.0, 3.8, 4.0, wheel_steel, 0.45, 20.0)

    # 3 Rolling Bogie Wheels with rotating spokes!
    wheel_angle = (step & 3) * (math.pi * 0.25) * dir_sign
    for wx in (96.0, 128.0, 160.0):
        draw_superellipsoid(wx, 230.0, 38.0, 12.5, 12.5, 8.0, 2.0, wheel_steel, 0.55, 32.0)
        for s_i in range(2):
            ang = wheel_angle + s_i * (math.pi * 0.5)
            sx0 = wx - math.cos(ang) * 9.5
            sy0 = 230.0 - math.sin(ang) * 9.5
            sx1 = wx + math.cos(ang) * 9.5
            sy1 = 230.0 + math.sin(ang) * 9.5
            draw_capsule(sx0, sy0, sx1, sy1, 45.0, 2.4, 3.0, dark_steel, 0.3, 16.0)
        draw_superellipsoid(wx, 230.0, 48.0, 4.8, 4.8, 4.0, 2.0, amber_gold, 0.85, 48.0)

    rgba = np.zeros((S, S, 4), dtype=np.uint8)
    rgba[..., 0:3] = np.clip(rgb, 0.0, 255.0).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0.0, 255.0).astype(np.uint8)

    img = Image.fromarray(rgba, mode="RGBA")
    # Draw crisp level number (e.g. '00', '07', '11', '16') on the cream chest badge
    draw = ImageDraw.Draw(img)
    digit_strokes: dict[str, list[list[tuple[float, float]]]] = {
        "0": [[(-6, -6), (6, -6), (6, 6), (-6, 6), (-6, -6)]],
        "1": [[(-3, -4), (1, -6), (1, 6)], [(-5, 6), (6, 6)]],
        "2": [[(-6, -6), (6, -6), (6, 0), (-6, 0), (-6, 6), (6, 6)]],
        "3": [[(-6, -6), (6, -6), (6, 6), (-6, 6)], [(-3, 0), (6, 0)]],
        "4": [[(-6, -6), (-6, 1), (6, 1)], [(4, -6), (4, 6)]],
        "5": [[(6, -6), (-6, -6), (-6, 0), (6, 0), (6, 6), (-6, 6)]],
        "6": [[(6, -6), (-6, -6), (-6, 6), (6, 6), (6, 0), (-6, 0)]],
        "7": [[(-6, -6), (6, -6), (0, 6)]],
        "8": [[(-6, -6), (6, -6), (6, 6), (-6, 6), (-6, -6)], [(-6, 0), (6, 0)]],
        "9": [[(6, 0), (-6, 0), (-6, -6), (6, -6), (6, 6), (-6, 6)]],
    }
    n_ch = len(badge_text)
    spacing = 22.0
    start_x = 128.0 - 0.5 * (n_ch - 1) * spacing
    for idx_ch, ch in enumerate(badge_text):
        cx_ch = start_x + idx_ch * spacing
        for stroke in digit_strokes.get(ch, []):
            pts = [(cx_ch + px, 160.0 + bob + py) for px, py in stroke]
            draw.line(pts, fill=(24, 30, 36, 255), width=4, joint="curve")

    # Fixed vertical crop window (y = 2..252) so all 8 frames span full 0..63 height!
    cropped = img.crop((0, 2, S, 252))
    return cropped.resize((64, 64), Image.Resampling.LANCZOS)


def main() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    base_dir = os.path.dirname(here) if os.path.basename(here) == "Generate" else here
    hi_dir = os.path.join(base_dir, "assets", "sprites_hires")
    preview_dir = os.path.join(base_dir, "Preview")
    os.makedirs(hi_dir, exist_ok=True)
    os.makedirs(preview_dir, exist_ok=True)

    # Robot caverns and their torso accent colors (C00 = template teal, others cavern-themed)
    robot_caverns = {
        0: (32.0, 118.0, 98.0),    # Central Cavern: classic template teal
        7: (42.0, 108.0, 165.0),   # Miner Willy meets the Kong Beast: steel blue
        11: (135.0, 52.0, 145.0),  # Return of Alien Kong: alien purple
        16: (175.0, 115.0, 38.0),  # The Warehouse: industrial amber
    }

    c00_frames: list[Image.Image] = []
    for cav_idx, col in robot_caverns.items():
        badge = f"{cav_idx:02d}"
        for f in range(8):
            facing_left = f >= 4
            step = f & 3
            im = _render_robot_frame(step, facing_left, torso_col=col, badge_text=badge)
            out_path = os.path.join(hi_dir, f"C{cav_idx:02d}-HGUARD-{f}.png")
            im.save(out_path)
            if cav_idx == 0:
                c00_frames.append(im)
        print(f"Generated 8 tracked CRT robot frames for Cavern {cav_idx:02d} (badge '{badge}')")

    # Note: C16-VGUARD is now the Cobalt Hydraulic Press (generate_batch2_guardians.py),
    # so we only generate HGUARD frames for the 4 robot caverns above.

    # Save a 2x preview strip of C00-HGUARD-0..7
    strip = Image.new("RGBA", (64 * 8 * 2, 128), (18, 22, 36, 255))
    for i, im in enumerate(c00_frames):
        up = im.resize((128, 128), Image.Resampling.NEAREST)
        strip.paste(up, (i * 128, 0), up)
    preview_path = os.path.join(preview_dir, "robot_preview.png")
    strip.save(preview_path)
    print(f"Saved preview strip: {preview_path}")


if __name__ == "__main__":
    main()
