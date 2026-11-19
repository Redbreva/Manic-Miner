"""Generate 3D Phong-shaded, full-bleed (32x32), photorealistic metallic Key sprites for all 11 Key caverns (C00, C02, C03, C05, C06, C08, C10, C16, C17, C18, C19)."""

from __future__ import annotations

import math
import os
import numpy as np
from PIL import Image


def _render_realistic_key(
    metal_col: tuple[float, float, float] = (238.0, 192.0, 58.0),
    gem_col: tuple[float, float, float] | None = None,
    sheen_col: tuple[float, float, float] = (255.0, 244.0, 195.0),
    ornate_bow: bool = False,
) -> Image.Image:
    """Render a high-detail 3D Blinn-Phong shaded ornate key at 256x256 and downsample to 32x32."""
    S = 256
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)

    # Light from top-front-left for rich metallic specular gleam
    lx, ly, lz = -0.38, -0.46, 0.80
    ln = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / ln, ly / ln, lz / ln

    hx, hy, hz = lx, ly, lz + 1.0
    hn = math.sqrt(hx * hx + hy * hy + hz * hz)
    hx, hy, hz = hx / hn, hy / hn, hz / hn

    zbuf = np.full((S, S), -1e9, dtype=np.float32)
    rgb = np.zeros((S, S, 3), dtype=np.float32)
    alpha = np.zeros((S, S), dtype=np.float32)

    rng = np.random.default_rng(707)
    # Subtle brushed-metal micro-grain along the 45-degree key axis
    diag_coord = (xx + yy) * 0.7071
    perp_coord = (xx - yy) * 0.7071
    metal_grain = (
        rng.normal(0.0, 1.0, (S, S)).astype(np.float32) * 0.35
        + np.sin(perp_coord * 1.2) * 0.45
        + np.cos(diag_coord * 0.6) * 0.20
    )

    def shade_metal(
        my: np.ndarray,
        mx: np.ndarray,
        nx_v: np.ndarray,
        ny_v: np.ndarray,
        nz_v: np.ndarray,
        z_v: np.ndarray,
        edge_dist: np.ndarray,
        base_col: tuple[float, float, float],
        spec_strength: float = 0.88,
        shininess: float = 34.0,
        aniso_col: tuple[float, float, float] | None = None,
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
        # Dual-lobe metallic specular: broad warm gold sheen + razor-sharp white glint
        spec_broad = (ndoth ** 12.0) * (spec_strength * 0.55)
        spec_sharp = (ndoth ** shininess) * spec_strength
        # Environment reflection rim so dark edges still look like polished metal
        env_rim = ((1.0 - nz_v) ** 2.2) * 0.28
        # Crisp dark metallic bevel at the outer silhouette so the key pops on any background
        outline_bevel = np.clip((0.14 - edge_dist) / 0.14, 0.0, 1.0)

        shade = (0.30 + 0.72 * ndotl + env_rim + metal_grain[my, mx] * 0.025) * (1.0 - 0.62 * outline_bevel)
        spec_sharp = spec_sharp * (1.0 - outline_bevel)
        spec_broad = spec_broad * (1.0 - 0.7 * outline_bevel)

        hi_tint = aniso_col if aniso_col is not None else sheen_col
        for c in range(3):
            val = (
                base_col[c] * shade
                + hi_tint[c] * spec_broad
                + 255.0 * spec_sharp
            )
            rgb[my, mx, c] = np.clip(val, 0.0, 255.0)
        zbuf[my, mx] = z_v
        edge_a = np.clip(edge_dist * 24.0, 0.0, 1.0)
        alpha[my, mx] = np.maximum(alpha[my, mx], edge_a)

    def draw_torus(
        cx: float,
        cy: float,
        cz: float,
        major_r: float,
        minor_r: float,
        rz: float,
        base_col: tuple[float, float, float],
        spec_strength: float = 0.92,
        shininess: float = 38.0,
    ) -> None:
        dx = xx - cx
        dy = yy - cy
        dist = np.sqrt(dx * dx + dy * dy + 1e-6)
        # Radial distance from the torus centerline circle
        d_tube = (dist - major_r) / minor_r
        mask = np.abs(d_tube) <= 1.0
        if not np.any(mask):
            return
        my, mx = np.where(mask)
        dt_v = d_tube[my, mx]
        nz_v = np.sqrt(np.maximum(0.0, 1.0 - dt_v * dt_v))
        # Outward radial unit vector on the torus ring
        ur_x = dx[my, mx] / dist[my, mx]
        ur_y = dy[my, mx] / dist[my, mx]
        nx_v = ur_x * dt_v
        ny_v = ur_y * dt_v
        z_v = cz + rz * nz_v
        edge_dist = 1.0 - np.abs(dt_v)
        shade_metal(my, mx, nx_v, ny_v, nz_v, z_v, edge_dist, base_col, spec_strength, shininess)

    def draw_ellipsoid(
        cx: float,
        cy: float,
        cz: float,
        rx: float,
        ry: float,
        rz: float,
        base_col: tuple[float, float, float],
        spec_strength: float = 0.90,
        shininess: float = 36.0,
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
        edge_dist = 1.0 - np.sqrt(r2_v)
        shade_metal(my, mx, nx_v, ny_v, nz_v, z_v, edge_dist, base_col, spec_strength, shininess)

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
        spec_strength: float = 0.90,
        shininess: float = 36.0,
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
        shade_metal(my, mx, nx_v, ny_v, nz_v, z_v, edge_dist, base_col, spec_strength, shininess)

    # Rich Metallic Gold / Brass Palette with subtle warm/dark accents
    gold_bright = metal_col
    gold_rich = (
        max(0.0, metal_col[0] * 0.88),
        max(0.0, metal_col[1] * 0.82),
        max(0.0, metal_col[2] * 0.72),
    )
    gold_deep = (
        max(0.0, metal_col[0] * 0.74),
        max(0.0, metal_col[1] * 0.66),
        max(0.0, metal_col[2] * 0.52),
    )

    # Key geometry oriented along the classic Manic Miner 45-degree diagonal:
    # Ornate bow (handle ring) in top-left (cx=74, cy=74) -> reaches (8, 8)
    # Long cylindrical shaft & bit teeth reaching bottom-right (246, 246)
    bow_cx, bow_cy = 74.0, 74.0
    ang = math.radians(45.0)
    ux, uy = math.cos(ang), math.sin(ang)       # Along shaft (+x, +y)
    px_u, py_u = -math.sin(ang), math.cos(ang)  # Perpendicular towards bottom-left (-x, +y)

    # 1. Key Bit / Teeth Assembly (at the lower-right end of the shaft, before main shaft so shaft overlaps cleanly)
    # Main bit plate extending perpendicular to shaft (down-left from the shaft near t=145..218)
    s_start_x = bow_cx + ux * 46.0
    s_start_y = bow_cy + uy * 46.0
    s_end_x = bow_cx + ux * 228.0
    s_end_y = bow_cy + uy * 228.0

    # Three sculpted ward teeth / bit wards with a classic skeleton-key bridge
    # Tooth 1 (upper ward tooth)
    t1_x0, t1_y0 = bow_cx + ux * 150.0, bow_cy + uy * 150.0
    t1_x1, t1_y1 = t1_x0 + px_u * 54.0, t1_y0 + py_u * 54.0
    draw_capsule(t1_x0, t1_y0, t1_x1, t1_y1, 10.0, 12.5, 11.0, 14.0, gold_rich, 0.88, 34.0)

    # Tooth 2 (middle ward tooth — shorter notch creating key ward slot)
    t2_x0, t2_y0 = bow_cx + ux * 178.0, bow_cy + uy * 178.0
    t2_x1, t2_y1 = t2_x0 + px_u * 36.0, t2_y0 + py_u * 36.0
    draw_capsule(t2_x0, t2_y0, t2_x1, t2_y1, 8.0, 11.5, 10.0, 12.0, gold_deep, 0.82, 30.0)

    # Tooth 3 (main lower-tip ward tooth)
    t3_x0, t3_y0 = bow_cx + ux * 206.0, bow_cy + uy * 206.0
    t3_x1, t3_y1 = t3_x0 + px_u * 58.0, t3_y0 + py_u * 58.0
    draw_capsule(t3_x0, t3_y0, t3_x1, t3_y1, 11.0, 13.0, 11.5, 15.0, gold_bright, 0.92, 38.0)

    # Bottom bar connecting the outer tips of Tooth 1 and Tooth 3 (classic skeleton key bit profile!)
    b1_x, b1_y = t1_x0 + px_u * 48.0, t1_y0 + py_u * 48.0
    b3_x, b3_y = t3_x0 + px_u * 52.0, t3_y0 + py_u * 52.0
    draw_capsule(b1_x, b1_y, b3_x, b3_y, 12.0, 10.5, 11.0, 14.0, gold_bright, 0.92, 38.0)

    # 2. Long Cylindrical Key Shaft (Stem) with Flute Groove & Finial Tip
    draw_capsule(s_start_x, s_start_y, s_end_x, s_end_y, 16.0, 15.5, 13.5, 18.0, gold_bright, 0.95, 42.0)
    # Rounded finial tip at the very end of the shaft (reaches ~246, 246 -> row/col 31)
    draw_ellipsoid(s_end_x + ux * 4.0, s_end_y + uy * 4.0, 17.0, 14.5, 14.5, 16.0, gold_bright, 0.95, 44.0)

    # 3. Decorative Turned Collar / Neck Ring where the Bow meets the Shaft
    c1_x, c1_y = bow_cx + ux * 58.0, bow_cy + uy * 58.0
    c2_x, c2_y = bow_cx + ux * 74.0, bow_cy + uy * 74.0
    draw_ellipsoid(c1_x, c1_y, 22.0, 24.0, 13.5, 22.0, gold_bright, 0.96, 44.0, tilt_rad=ang)
    draw_ellipsoid(c2_x, c2_y, 20.0, 19.0, 11.0, 19.0, gold_rich, 0.90, 38.0, tilt_rad=ang)

    # 4. Ornate 3D Torus Bow (Handle Ring) in the top-left
    # Outer bevelled recessed rim + main thick polished torus ring
    draw_torus(bow_cx, bow_cy, 14.0, 44.0, 21.0, 16.0, gold_deep, 0.80, 28.0)
    draw_torus(bow_cx, bow_cy, 20.0, 44.0, 16.5, 20.0, gold_bright, 0.98, 46.0)

    # Ornate trefoil/crown bosses around the outer bow so it looks like a real vintage master key
    # (Optional) bosses & inner cusps - off by default: at 32x32 they read as four bright
    # blobs around the ring at 2/4/8/10 o'clock rather than as ornament.
    for boss_deg in ((-135.0, -45.0, 135.0) if ornate_bow else ()):
        b_rad = math.radians(boss_deg)
        bx = bow_cx + math.cos(b_rad) * 58.0
        by = bow_cy + math.sin(b_rad) * 58.0
        draw_ellipsoid(bx, by, 21.0, 12.5, 12.5, 15.0, gold_bright, 0.95, 42.0)
        if gem_col is not None and boss_deg == -135.0:
            # Tiny gleaming magenta/ruby jewel set into the crown of the key bow!
            draw_ellipsoid(bx, by, 33.0, 6.5, 6.5, 7.0, gem_col, 1.0, 60.0)

    # Inner decorative cusps inside the bow ring for a regal clover/heart-cutout silhouette
    for cusp_deg in ((-90.0, 180.0) if ornate_bow else ()):
        c_rad = math.radians(cusp_deg)
        cx_i = bow_cx + math.cos(c_rad) * 30.0
        cy_i = bow_cy + math.sin(c_rad) * 30.0
        draw_ellipsoid(cx_i, cy_i, 17.0, 9.0, 9.0, 12.0, gold_rich, 0.88, 34.0)

    rgba = np.zeros((S, S, 4), dtype=np.uint8)
    rgba[..., 0:3] = np.clip(rgb, 0.0, 255.0).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0.0, 255.0).astype(np.uint8)

    img = Image.fromarray(rgba, mode="RGBA")
    # Crop tight to the 3D key (y=6..250, x=6..250) so it fills the entire 32x32 sprite!
    cropped = img.crop((6, 6, 250, 250))
    return cropped.resize((32, 32), Image.Resampling.LANCZOS)


def main() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    base_dir = os.path.dirname(here) if os.path.basename(here) == "Generate" else here
    hi_dir = os.path.join(base_dir, "assets", "sprites_hires")
    preview_dir = os.path.join(base_dir, "Preview")
    os.makedirs(hi_dir, exist_ok=True)
    os.makedirs(preview_dir, exist_ok=True)

    # All 11 Key caverns (the 10 caverns using the original Manic Miner key bitmap + C10 which had the small pink key)
    key_caverns = [0, 2, 3, 5, 6, 8, 16, 17, 18, 19]  # C10 & C12 items come from generate_realistic_items.py

    # Render a polished rose-pink / magenta metallic key, tinted towards the Lo-Res magenta key
    key_img = _render_realistic_key(
        metal_col=(238.0, 96.0, 206.0),
        gem_col=None,
        sheen_col=(255.0, 206.0, 246.0),
    )

    for c_idx in key_caverns:
        out_path = os.path.join(hi_dir, f"C{c_idx:02d}-ITEM.png")
        key_img.save(out_path)
        print(f"Saved {out_path} (size={key_img.size}, bbox={key_img.getbbox()})")

    # Save a 4x magnified preview (128x128) alongside a 1x (32x32) view for inspection
    preview = Image.new("RGBA", (256, 144), (18, 22, 36, 255))
    up4 = key_img.resize((128, 128), Image.Resampling.NEAREST)
    preview.paste(up4, (8, 8), up4)
    preview.paste(key_img, (168, 56), key_img)
    preview_path = os.path.join(preview_dir, "key_preview.png")
    preview.save(preview_path)
    print(f"Saved key preview: {preview_path}")


if __name__ == "__main__":
    main()
