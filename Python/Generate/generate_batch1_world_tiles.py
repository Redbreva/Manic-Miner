"""Batch 1 — World Cohesion: Upgrade CONV (all 20), CRUMB (all 20), and EXTRA (all 9 + 3 flipped) tiles.

Design goals:
- Stay 100% faithful to each cavern's original ZX Spectrum ink/paper colour theme and iconic silhouettes.
- Elevate world tiles to match the 3D Blinn-Phong shaded sprites & items:
  1. CONV (C00..C19): Chunky, high-contrast 3D metallic conveyor tracks with glossy segmented treads
     (wrapping seamlessly for 4px horizontal scroll animation), bright chrome rollers with axles,
     and bevelled lower support struts/rails where present.
  2. CRUMB (C00..C19): Crisp, higher-contrast 3D fractured stone slabs with visibly cracked, sagging
     top plates and faceted loose pebbles (plus 3D cracked masonry checkerboards for C06 & C16, and
     enhanced custom silhouettes for C02, C09, C13).
  3. EXTRA (C02, C07, C09, C10, C11, C12, C13, C14, C15): Custom 3D-shaded artwork for all 6 previously
     un-upgraded EXTRA tiles (silk thread, cyan canopy ledge, riveted cyan girder, gold refinery arch,
     green landing-bay bracket, gold bank T-pillar), plus crisp golden switches for C07/C11/C15.

Run with system python3 (numpy, Pillow, scipy).
"""

from __future__ import annotations

import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE) if os.path.basename(HERE) == "Generate" else HERE
sys.path.insert(0, BASE)
sys.path.insert(0, HERE)

import data  # noqa: E402
import floor_tiles_hd as FT  # noqa: E402
import generate_tiles_portals_switches as G  # noqa: E402
from generate_skylab_jelly_zamboni_scorpion_seal import Canvas  # noqa: E402

R = 128
YY, XX = np.mgrid[0:R, 0:R].astype(np.float32)


def _snapped_32(rgb: np.ndarray, alpha: np.ndarray, thresh: int = 105) -> Image.Image:
    im = G.to_img(rgb, alpha, 32)
    arr = np.asarray(im).copy()
    arr[..., 3] = np.where(arr[..., 3] >= thresh, 255, 0)
    return Image.fromarray(arr, "RGBA")


def _soft_32(rgb: np.ndarray, alpha: np.ndarray) -> Image.Image:
    return G.to_img(rgb, alpha, 32)


def _spec_rich(idx: int, bright: bool = True) -> np.ndarray:
    if idx == 0:
        return np.array([150, 158, 174], dtype=np.float32)
    return G.mat(idx, bright).astype(np.float32)


# =================================================================================================
# 1. CONVEYOR BELTS (C00..C19-CONV)
# =================================================================================================
def render_conv_v2(cav: int, attr: int, pix: bytes, bg_paper: int) -> Image.Image:
    """Chunky 3D industrial conveyor belt that wraps seamlessly horizontally (for 4px scroll steps)."""
    ink, paper, br = G.attr_cols(attr)
    bm = G.bits8(pix)
    ink_c = _spec_rich(ink, True)
    is_dark_ink = (ink == 0)

    rgb = np.zeros((R, R, 3), dtype=np.float32)
    alpha = np.zeros((R, R), dtype=np.float32)

    # Optional solid housing behind conveyor when paper != bg_paper (e.g., C16 The Warehouse: green)
    has_backing = (paper != bg_paper and paper != 0)
    if has_backing:
        pc = _spec_rich(paper, br) * 0.78
        # 3D bevelled metal panel with horizontal groove & rivets
        panel_h = np.ones((R, R), dtype=np.float32) * 0.65
        edge_y = np.minimum(YY, R - 1 - YY)
        bevel_y = np.clip(edge_y / 10.0, 0.0, 1.0)
        # Subtle vertical panel seam at x=0/64
        seam = np.exp(-((np.minimum(XX % 64.0, 64.0 - (XX % 64.0))) / 2.2) ** 2)
        panel_h = panel_h * (0.65 + 0.35 * bevel_y) - 0.18 * seam
        grain = G.noise((R, R), 1.4, 3000 + cav) * 0.05
        nx, ny, nz = G.normals(panel_h + grain, 18.0, wrap=True)
        pcol = pc * (1.0 + 0.08 * grain)[..., None] * (1.0 - 0.28 * seam[..., None])
        rgb = G.phong(nx, ny, nz, pcol, spec=0.30, shin=22.0, amb=0.38)
        alpha = np.ones((R, R), dtype=np.float32)

    # Belt geometry (128px canvas -> 32px output)
    # Top belt: y=2..20, Roller bay: y=20..52, Bottom belt: y=52..68
    top0, top1 = 2.0, 20.0
    bot0, bot1 = 52.0, 68.0
    rcy = 0.5 * (top1 + bot0)

    # 1) Recessed brushed steel roller bay chassis (so rollers pop cleanly against black caverns)
    bay_m = (YY >= top1 - 2) & (YY <= bot0 + 2)
    chassis_base = np.array([46, 52, 66], dtype=np.float32) * 0.72 + ink_c * 0.28
    # Horizontal brushed-metal shading inside the bay
    bay_t = (YY - rcy) / ((bot0 - top1) * 0.5 + 1e-5)
    bay_shade = 0.62 + 0.38 * (1.0 - np.clip(bay_t * bay_t, 0, 1))
    bay_col = chassis_base[None, None] * bay_shade[..., None]
    # Thin bright horizontal guide rail through the roller centers
    rail_m = np.abs(YY - rcy) < 3.5
    bay_col[rail_m] = bay_col[rail_m] * 0.55 + np.array([150, 160, 180], dtype=np.float32) * 0.45
    rgb[bay_m] = bay_col[bay_m]
    alpha[bay_m] = 1.0

    # 2) Gleaming 3D cylindrical rollers along row 1 (wrapping around X)
    runs = G._runs(bm[1])
    if not runs:
        runs = [(1, 3), (5, 7)]
    for r0, r1 in runs:
        rcx = 0.5 * (r0 + r1) * 16.0
        rad = 15.5 if (r1 - r0) >= 2 else 11.5
        for off in (-R, 0, R):
            dx = (XX - rcx - off) / rad
            dy = (YY - rcy) / rad
            d2 = dx * dx + dy * dy
            mm = d2 <= 1.0
            if not mm.any():
                continue
            rr = np.sqrt(np.clip(d2, 0.0, 1.0))
            nz = np.sqrt(np.clip(1.0 - d2, 0.0, 1.0))
            # Outer metallic collar tinted in cavern ink, inner bright chrome drum, dark steel axle pin
            chrome = np.array([228, 234, 246], dtype=np.float32)
            rim_c = ink_c * 0.55 + chrome * 0.45
            axle_c = np.array([32, 36, 46], dtype=np.float32)
            col = np.broadcast_to(chrome, (R, R, 3)).copy()
            col[rr > 0.72] = rim_c
            col[rr < 0.30] = axle_c
            # Highlight ring around axle
            ring = (rr >= 0.30) & (rr < 0.44)
            col[ring] = ink_c * 0.75 + chrome * 0.25
            shaded = G.phong(dx * 0.92, dy * 0.92, nz, col, spec=0.95, shin=48.0, amb=0.38)
            # Crisp dark rim for 3D separation
            rim_dark = np.clip((rr - 0.86) / 0.14, 0.0, 1.0)
            shaded *= (1.0 - 0.55 * rim_dark)[..., None]
            rgb[mm] = shaded[mm]
            alpha[mm] = 1.0

    # 3) Top & Bottom 3D segmented tread belts (scroll visibly in 4px increments!)
    belt_dark = np.array([36, 40, 50], dtype=np.float32) * 0.65 + ink_c * 0.22
    belt_lit = np.minimum(ink_c * 1.08 + 18.0, 255.0)
    if is_dark_ink:
        belt_dark = np.array([34, 38, 48], dtype=np.float32)
        belt_lit = np.array([196, 206, 224], dtype=np.float32)

    # 8 crisp tread cleats per tile -> wraps seamlessly at every 4px scroll step
    cleat_phase = (XX % 16.0) / 16.0
    cleat_bump = np.clip(1.0 - np.abs(cleat_phase - 0.5) * 2.4, 0.0, 1.0)

    def draw_belt(y0: float, y1: float, pattern_row: int, is_top: bool) -> None:
        cy, hh = 0.5 * (y0 + y1), 0.5 * (y1 - y0)
        m = (YY >= y0) & (YY < y1)
        t = np.clip((YY - cy) / hh, -1.0, 1.0)
        ny = t * 0.88
        nx = (np.roll(cleat_bump, 1, 1) - np.roll(cleat_bump, -1, 1)) * 0.55
        nz = np.sqrt(np.clip(1.0 - ny * ny - nx * nx, 0.08, 1.0))

        # Pattern segments from Lo-Res row (kept crisp so scrolling motion pops!)
        seg = np.kron(bm[pattern_row], np.ones(16, dtype=np.float32))[None, :] * np.ones((R, 1), dtype=np.float32)
        seg = G.blur(seg, 1.5)
        col = belt_dark[None, None] * (1.0 - seg[..., None]) + belt_lit[None, None] * seg[..., None]
        # Raise brightness on cleat crests
        col = col * (0.82 + 0.26 * cleat_bump[..., None])
        # Extra bright walking-edge rim highlight on top belt
        if is_top:
            top_lip = np.clip(1.0 - (YY - y0) / 5.0, 0.0, 1.0)
            col = col * (1.0 - 0.35 * top_lip[..., None]) + np.minimum(ink_c * 1.35 + 70.0, 255.0)[None, None] * (0.35 * top_lip[..., None])

        shaded = G.phong(nx, ny, nz, col, spec=0.65, shin=32.0, amb=0.40)
        # Dark outline at top/bottom edges of belt run
        edge_fade = np.clip(1.0 - np.abs(t) ** 5, 0.0, 1.0)
        shaded *= (0.48 + 0.52 * edge_fade)[..., None]
        rgb[m] = shaded[m]
        alpha[m] = 1.0

    draw_belt(top0, top1, 0, is_top=True)
    draw_belt(bot0, bot1, 2, is_top=False)

    # 4) Lower support structure (rows 3..7) when present
    has_bottom_rail = (pix[6] == 0xFF)
    has_mid_struts = (pix[5] != 0) or (pix[3] != 0 and pix[3] != pix[1]) or (pix[4] != 0)

    if has_bottom_rail:
        # Crisp 3D vertical struts from row 5 (usually 0x99 -> x near 0..16, 48..64, 64..80, 112..128)
        strut_mask = np.zeros((R, R), dtype=np.float32)
        strut_runs = G._runs(bm[5]) or [(0, 1), (3, 5), (7, 8)]
        for s0, s1 in strut_runs:
            scx = 0.5 * (s0 + s1) * 16.0
            hw = max(6.0, (s1 - s0) * 6.5)
            for off in (-R, 0, R):
                m_s = (np.abs(XX - scx - off) <= hw) & (YY >= bot1) & (YY < 104.0)
                strut_mask[m_s] = 1.0
        # Horizontal lower mounting rail (y=98..118)
        rail_mask = (YY >= 98.0) & (YY < 118.0)
        frame_mask = (strut_mask > 0.5) | rail_mask

        # Compute crisp 3D bevel normals for frame
        d = FT.edt_wrapx(frame_mask)
        h = np.clip(d / 6.0, 0.0, 1.0)
        h = h * h * (3.0 - 2.0 * h)
        gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
        gy = np.gradient(h, axis=0)
        fnx, fny = -gx * 5.2, -gy * 5.2
        fnz = np.ones_like(fnx)
        fn = np.sqrt(fnx * fnx + fny * fny + 1.0)
        fnx, fny, fnz = fnx / fn, fny / fn, fnz / fn

        frame_c = ink_c * 0.88 + np.array([24, 28, 36], dtype=np.float32) * 0.12
        fr = G.phong(fnx, fny, fnz, np.broadcast_to(frame_c, (R, R, 3)), spec=0.55, shin=30.0, amb=0.38)
        # Rivet dots along the lower rail
        for rx_ in (16.0, 48.0, 80.0, 112.0):
            rd2 = (XX - rx_) ** 2 + (YY - 108.0) ** 2
            rm = rd2 < 14.0
            fr[rm] = np.minimum(ink_c * 1.25 + 65.0, 255.0)
        rgb[frame_mask] = fr[frame_mask]
        alpha[frame_mask] = 1.0
    elif has_mid_struts:
        # Teeth / hanger brackets (e.g., C02, C07, C11, C15)
        teeth_row = bm[4] if bm[4].any() else bm[3]
        tooth_mask = np.zeros((R, R), dtype=np.float32)
        for t0, t1 in G._runs(teeth_row):
            tcx = 0.5 * (t0 + t1) * 16.0
            hw = max(6.5, (t1 - t0) * 6.0)
            y_end = 94.0 if bm[4].any() else 84.0
            for off in (-R, 0, R):
                m_t = (np.abs(XX - tcx - off) <= hw) & (YY >= bot1) & (YY < y_end)
                tooth_mask[m_t] = 1.0
        tm = tooth_mask > 0.5
        if tm.any():
            d = FT.edt_wrapx(tm)
            h = np.clip(d / 5.0, 0.0, 1.0)
            h = h * h * (3.0 - 2.0 * h)
            gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
            gy = np.gradient(h, axis=0)
            fnx, fny = -gx * 4.5, -gy * 4.5
            fn = np.sqrt(fnx * fnx + fny * fny + 1.0)
            fr = G.phong(fnx / fn, fny / fn, 1.0 / fn, np.broadcast_to(ink_c * 0.85, (R, R, 3)), spec=0.55, shin=28.0, amb=0.38)
            rgb[tm] = fr[tm]
            alpha[tm] = 1.0

    return _snapped_32(rgb, alpha, thresh=110)


# =================================================================================================
# 2. CRUMBLING FLOORS (C00..C19-CRUMB)
# =================================================================================================
def render_crumb_standard_v2(cav: int, attr: int, pix: bytes) -> Image.Image:
    """High-contrast 3D fractured stone crumbling floor:
    - Bright, readable broken top crust split by sharp dark cracks into 3 slightly sagging plates
    - Faceted 3D loose rock chunks/pebbles hanging below (matching Lo-Res dots), crisp against dark caverns.
    """
    ink, _, _ = G.attr_cols(attr)
    # Match FLOOR's exact Spectrum colour family (FT.rich) so CRUMB blends harmonically with FLOOR while
    # reading clearly as cracked, brittle stone.
    base_c = FT.rich(ink, bright=True) * 0.88
    if ink == 1:  # blue (C10, C14): lift luminance slightly so cracks and pebbles read cleanly on black
        base_c = np.array([78, 118, 248], dtype=np.float32)

    rng = np.random.default_rng(4100 + cav)
    rgb = np.zeros((R, R, 3), dtype=np.float32)
    alpha = np.zeros((R, R), dtype=np.float32)

    # 1) Top broken crust: 3 slightly offset, tilted stone slabs spanning x=0..128 (wrapping cleanly)
    splits = [0.0, 42.0 + rng.uniform(-3, 3), 86.0 + rng.uniform(-3, 3), 128.0]
    crust_mask = np.zeros((R, R), dtype=bool)
    plate_id = np.full((R, R), -1, dtype=np.int32)

    for pi in range(3):
        x0, x1 = splits[pi], splits[pi + 1]
        sag = (0.0, 4.5, 2.0)[pi]  # subtle sag makes it immediately look unstable!
        thick = 25.0 + rng.uniform(-2.0, 3.0)
        # Jagged vertical crack edges at x0 and x1
        j0 = 2.6 * np.sin(YY * 0.24 + pi * 2.1 + cav)
        j1 = 2.6 * np.sin(YY * 0.26 + (pi + 1) * 2.1 + cav)
        # Jagged broken underside
        bot_y = sag + thick + 4.5 * np.sin(XX * 0.22 + pi * 1.7 + cav) + 2.5 * np.cos(XX * 0.48 + cav)
        m = (
            (XX >= x0 + 2.8 + j0)
            & (XX <= x1 - 2.8 + j1)
            & (YY >= sag)
            & (YY <= bot_y)
        )
        crust_mask |= m
        plate_id[m] = pi

    # Shade the 3 broken crust plates with crisp 3D bevels + faceted stone grit + bright top edge
    cid, cedge, n_cells, fnx_v, fny_v, fv = FT.facets(18, 4200 + cav, 0.38, 0.38)
    rnx, rny = FT.rim(crust_mask, 5.5)
    # Slight per-plate tilt normal so adjacent plates catch light differently
    plate_tilt_x = np.where(plate_id == 1, 0.22, np.where(plate_id == 2, -0.18, 0.05))
    plate_tilt_y = np.where(plate_id == 1, 0.16, -0.08)
    nx = rnx + fnx_v * 0.65 + plate_tilt_x
    ny = rny + fny_v * 0.65 + plate_tilt_y

    gr = FT.grit(4300 + cav, 0.14)
    col = base_c[None, None] * (fv + gr)[..., None]
    # Bright worn top highlight on each plate so Willy's footing is crystal clear
    top_hi = np.clip(1.0 - (YY - 1.0) / 7.0, 0.0, 1.0) * crust_mask
    hi_c = np.minimum(base_c * 1.38 + 42.0, 255.0)
    col = col * (1.0 - 0.48 * top_hi[..., None]) + hi_c[None, None] * (0.48 * top_hi[..., None])
    # Hairline internal cracks across plates
    hairline = np.clip(1.0 - cedge / 1.4, 0.0, 1.0) * 0.35
    col *= (1.0 - hairline)[..., None]

    crust_rgb = FT.shade(col, nx, ny, spec=0.42, shin=26.0, amb=0.38)
    # Darken undersides slightly for 3D thickness
    crust_rgb *= (1.0 - 0.22 * np.clip((YY - 16.0) / 22.0, 0.0, 1.0))[..., None]
    rgb[crust_mask] = crust_rgb[crust_mask]
    alpha[crust_mask] = 1.0

    # 2) Faceted 3D loose pebbles / chunks beneath the crust (following Lo-Res dot coordinates)
    bm = G.bits8(pix)
    pebble_mask = np.zeros((R, R), dtype=bool)
    for row in range(2, 7):
        for col_i in range(8):
            if bm[row, col_i] > 0.5:
                px = col_i * 16.0 + 8.0 + rng.uniform(-2.0, 2.0)
                py = row * 16.0 + 6.0 + rng.uniform(-1.5, 1.5)
                rx = rng.uniform(7.5, 10.5) if row <= 3 else rng.uniform(6.0, 8.5)
                ry = rng.uniform(6.0, 8.5) if row <= 3 else rng.uniform(5.0, 7.2)
                ang = rng.uniform(0.0, math.pi)
                ca, sa = math.cos(ang), math.sin(ang)
                for off in (-R, 0, R):
                    dx = XX - px - off
                    dy = YY - py
                    ux = (dx * ca + dy * sa) / rx
                    uy = (-dx * sa + dy * ca) / ry
                    # Slightly polygonal stone silhouette
                    th = np.arctan2(uy, ux)
                    poly = 1.0 + 0.14 * np.cos(3.0 * th + rng.uniform(0, 6)) + 0.08 * np.sin(5.0 * th)
                    pm = (ux * ux + uy * uy) <= (poly * poly)
                    pebble_mask |= pm

    pebble_only = pebble_mask & (~crust_mask)
    if pebble_only.any():
        pnx, pny = FT.rim(pebble_only, 5.0)
        pcol = base_c[None, None] * (0.90 * fv + gr)[..., None]
        # Depth fade slightly for lower pebbles, still bright enough to read cleanly
        pcol *= (1.0 - 0.18 * np.clip((YY - 36.0) / 80.0, 0.0, 1.0))[..., None]
        prgb = FT.shade(pcol, pnx + fnx_v * 0.5, pny + fny_v * 0.5, spec=0.45, shin=28.0, amb=0.40)
        rgb[pebble_only] = prgb[pebble_only]
        alpha[pebble_only] = 1.0

    return _snapped_32(rgb, alpha, thresh=105)


def render_crumb_checker_v2(cav: int, attr: int) -> Image.Image:
    """Crisp 3D cracked/brittle alternating masonry for C06 (The Vat, red) and C16 (The Warehouse, green)."""
    ink, _, _ = G.attr_cols(attr)
    base_c = _spec_rich(ink, True)
    mortar_c = base_c * 0.18 + np.array([10, 10, 14], dtype=np.float32)

    rng = np.random.default_rng(4500 + cav)
    rgb = np.zeros((R, R, 3), dtype=np.float32)
    alpha = np.ones((R, R), dtype=np.float32)

    # Start with dark recessed mortar/shadow cavities (preserving the alternating checkerboard silhouette!)
    gr = FT.grit(4600 + cav, 0.10)
    rgb[:] = mortar_c[None, None] * (1.0 + gr)[..., None]

    # Top solid fractured cap (y=0..18) so walking surface reads clearly as a ledge
    cap_mask = np.zeros((R, R), dtype=bool)
    for x0, x1 in ((2, 61), (66, 126)):
        m = (XX >= x0) & (XX < x1) & (YY >= 0) & (YY < 17)
        cap_mask |= m

    # 4x4 alternating protruding cracked stone/brick blocks below the cap (y=18..128)
    block_mask = np.zeros((R, R), dtype=bool)
    cell_w = 32.0
    cell_h = 27.5
    for row in range(4):
        y0 = 18.0 + row * cell_h
        y1 = y0 + cell_h - 3.5
        for col_i in range(4):
            if (row + col_i) % 2 == 0:
                x0 = col_i * cell_w + 2.5
                x1 = (col_i + 1) * cell_w - 2.5
                # Chipped corners make each block look brittle/crumbling
                cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
                hw, hh = 0.5 * (x1 - x0), 0.5 * (y1 - y0)
                in_box = (np.abs(XX - cx) <= hw) & (np.abs(YY - cy) <= hh)
                corner_cut = (np.abs(XX - cx) / hw + np.abs(YY - cy) / hh) <= 1.78
                block_mask |= (in_box & corner_cut)

    solid_m = cap_mask | block_mask
    # Add 2 sharp diagonal hairline cracks cutting across the tile
    crack = np.zeros((R, R), dtype=np.float32)
    for cx0, slope in ((28.0, 0.35), (92.0, -0.28)):
        for y in range(R):
            x = (cx0 + y * slope + 2.2 * math.sin(y * 0.18 + cav)) % R
            for d in (-1, 0, 1):
                crack[y, int(round(x + d)) % R] = 1.0
    crack_m = (crack > 0.5) & solid_m
    solid_cracked = solid_m & (~crack_m)

    cid, cedge, _, fnx_v, fny_v, fv = FT.facets(22, 4700 + cav, 0.30, 0.30)
    rnx, rny = FT.rim(solid_cracked, 5.0)
    col = base_c[None, None] * (0.95 * fv + gr)[..., None]
    # Bright top walking edge on cap
    top_hi = np.clip(1.0 - YY / 6.0, 0.0, 1.0) * cap_mask
    hi_c = np.minimum(base_c * 1.35 + 65.0, 255.0)
    col = col * (1.0 - 0.50 * top_hi[..., None]) + hi_c[None, None] * (0.50 * top_hi[..., None])

    shaded = FT.shade(col, rnx + fnx_v * 0.45, rny + fny_v * 0.45, spec=0.45, shin=28.0, amb=0.36)
    rgb[solid_cracked] = shaded[solid_cracked]
    rgb[crack_m] = mortar_c * 0.45
    return _snapped_32(rgb, alpha, thresh=105)


def render_crumb_custom_boost(cav: int, attr: int, pix: bytes) -> Image.Image:
    """Enhance C02 (cracked cyan girder), C09 (splintered forest branch), and C13 (broken Skylab rock)
    by lifting top-edge bevel contrast and saturation over floor_tiles_hd.SPECIAL."""
    im = FT.SPECIAL[(cav, "CRUMB")](cav, attr, pix)
    arr = np.asarray(im).astype(np.float32)
    mask = arr[..., 3] > 120
    # Boost brightness/saturation slightly (+18%) and add crisp top-row walking lip highlight
    arr[..., :3] = np.clip(arr[..., :3] * 1.18 + 10.0, 0, 255)
    for y in range(3):
        w = 0.38 * (1.0 - y / 3.0)
        m = mask[y]
        arr[y, m, :3] = np.clip(arr[y, m, :3] * (1.0 - w) + 255.0 * w, 0, 255)
    arr[~mask, :3] = 0
    return Image.fromarray(arr.astype(np.uint8), "RGBA")


# =================================================================================================
# 3. EXTRA TILES (C02, C07, C09, C10, C11, C12, C13, C14, C15)
# =================================================================================================
def render_extra_c02_silk() -> Image.Image:
    """C02-EXTRA (The Menagerie): Glistening 3D magenta spider-silk thread (matches C02-NAST2 spiders)."""
    rgb = np.zeros((R, R, 3), dtype=np.float32)
    alpha = np.zeros((R, R), dtype=np.float32)

    cx = 60.0 + 1.4 * np.sin(YY * 2.0 * math.pi / R)  # gentle silk tension wave wrapping vertically
    dx = (XX - cx) / 7.5
    m = np.abs(dx) <= 1.0
    nz = np.sqrt(np.clip(1.0 - dx * dx, 0.0, 1.0))
    # Subtle braided sheen & tiny specular dewdrop beads along the strand
    bead = 0.5 + 0.5 * np.cos(YY * 2.0 * math.pi * 4.0 / R)
    base = np.array([228, 92, 232], dtype=np.float32) * (0.78 + 0.22 * bead)[..., None]
    # Bright white-lavender specular core
    core = np.exp(-(dx * 2.2) ** 2)
    col = base * (1.0 - 0.45 * core[..., None]) + np.array([255, 232, 255], dtype=np.float32)[None, None] * (0.45 * core[..., None])
    shaded = G.phong(dx * 0.9, np.zeros_like(dx), nz, col, spec=0.95, shin=50.0, amb=0.45)
    rgb[m] = shaded[m]
    alpha[m] = 1.0
    return _soft_32(rgb, alpha)


def render_extra_c09_canopy(attr: int, pix: bytes) -> Image.Image:
    """C09-EXTRA (The Endorian Forest): Crisp 3D faceted cyan crystal/moss canopy ledge with hanging drips."""
    ink_c = _spec_rich(attr & 7, True)
    bm = G.bits8(pix)
    cov, hgt = G.relief(bm, 16, sigma_px=4.2, wrap_x=True, wrap_y=False, lo=0.36, hi=0.60)
    mask = cov > 0.45
    cid, _, _, fnx_v, fny_v, fv = FT.facets(20, 5109, 0.40, 0.40)
    rnx, rny = FT.rim(mask, 5.5)
    gr = FT.grit(5110, 0.12)
    col = ink_c[None, None] * (0.95 * fv + gr)[..., None]
    # Bright bevelled top walking lip
    top_hi = np.clip(1.0 - YY / 10.0, 0.0, 1.0) * mask
    hi_c = np.minimum(ink_c * 1.3 + 70.0, 255.0)
    col = col * (1.0 - 0.55 * top_hi[..., None]) + hi_c[None, None] * (0.55 * top_hi[..., None])
    rgb = FT.shade(col, rnx + fnx_v * 0.55, rny + fny_v * 0.55, spec=0.60, shin=36.0, amb=0.36)
    return _snapped_32(rgb, mask.astype(np.float32), thresh=110)


def render_extra_c10_girder() -> Image.Image:
    """C10-EXTRA (Attack of the Mutant Telephones): Riveted bright-cyan steel ceiling girder with teeth."""
    ink_c = _spec_rich(5, True)  # bright cyan
    # Solid upper beam y=0..64 + 4 bevelled metallic teeth along y=64..86
    beam_m = (YY >= 0) & (YY < 64)
    teeth_m = np.zeros((R, R), dtype=bool)
    for tx in (8.0, 40.0, 72.0, 104.0):
        teeth_m |= (np.abs(XX - tx) <= 7.5) & (YY >= 62) & (YY < 84)
    mask = beam_m | teeth_m

    d = FT.edt_wrapx(mask)
    h = np.clip(d / 7.0, 0.0, 1.0)
    h = h * h * (3.0 - 2.0 * h)
    # Recessed horizontal web channel in middle of girder (y=16..48)
    web = np.clip(1.0 - np.abs(YY - 32.0) / 16.0, 0.0, 1.0)
    h = h - 0.28 * web * beam_m
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
    gy = np.gradient(h, axis=0)
    nx, ny = -gx * 6.5, -gy * 6.5
    gr = FT.grit(5210, 0.08)
    col = ink_c[None, None] * (0.92 + gr - 0.18 * web)[..., None]
    # Bright top & bottom flanges
    flange = ((YY < 14) | ((YY >= 50) & (YY < 64))) & beam_m
    col[flange] = np.minimum(ink_c * 1.18 + 30.0, 255.0)
    rgb = FT.shade(col, nx, ny, spec=0.75, shin=40.0, amb=0.38)

    # Metallic rivets along the girder web
    for rx_ in (16.0, 48.0, 80.0, 112.0):
        rd2 = (XX - rx_) ** 2 + (YY - 32.0) ** 2
        rm = rd2 < 24.0
        if rm.any():
            dx, dy = (XX - rx_) / 5.0, (YY - 32.0) / 5.0
            nz = np.sqrt(np.clip(1.0 - (dx * dx + dy * dy), 0.0, 1.0))
            riv = G.phong(dx * 0.9, dy * 0.9, nz, np.broadcast_to(np.array([220, 250, 255], np.float32), (R, R, 3)), spec=1.0, shin=55.0, amb=0.4)
            rgb[rm] = riv[rm]
    return _snapped_32(rgb, mask.astype(np.float32), thresh=110)


def render_extra_c12_arch() -> Image.Image:
    """C12-EXTRA (Ore Refinery): 3D bevelled golden/brass refinery steel arch/cage frame."""
    gold = _spec_rich(6, True)
    top_bar = (YY >= 0) & (YY < 22)
    left_post = (XX >= 0) & (XX < 20)
    right_post = (XX >= 108) & (XX < 128)
    mask = top_bar | left_post | right_post

    # Distance to edge (non-wrapping horizontally so the two posts bevel cleanly)
    t = np.pad(mask, ((1, 1), (1, 1)))
    d = ndi.distance_transform_edt(t)[1:-1, 1:-1]
    h = np.clip(d / 7.5, 0.0, 1.0)
    h = h * h * (3.0 - 2.0 * h)
    gy, gx = np.gradient(h)
    nx, ny = -gx * 6.5, -gy * 6.5
    gr = FT.grit(5312, 0.07)
    col = gold[None, None] * (0.94 + gr)[..., None]
    rgb = FT.shade(col, nx, ny, spec=0.80, shin=44.0, amb=0.38)

    # Corner brass rivets
    for rx_, ry_ in ((10.0, 11.0), (118.0, 11.0), (10.0, 64.0), (118.0, 64.0), (10.0, 112.0), (118.0, 112.0)):
        rd2 = (XX - rx_) ** 2 + (YY - ry_) ** 2
        rm = rd2 < 18.0
        rgb[rm] = np.minimum(gold * 1.25 + 65.0, 255.0)
    return _snapped_32(rgb, mask.astype(np.float32), thresh=110)


def render_extra_c13_bracket() -> Image.Image:
    """C13-EXTRA (Skylab Landing Bay): Riveted emerald-green structural gusset bracket (transparent bg so
    it blends seamlessly with the Skylab Landing Bay dark-blue cavern backdrop just like C13-FLOOR)."""
    green = FT.rich(4, bright=True)
    rgb = np.zeros((R, R, 3), dtype=np.float32)

    # Green steel bracket: top beam (y=0..30), right vertical column (x=80..112), diagonal gusset brace
    top_m = (YY >= 0) & (YY < 30)
    col_m = (XX >= 80) & (XX < 112) & (YY >= 0)
    # Diagonal strut from (14, 24) to (90, 96)
    vx, vy = 76.0, 72.0
    len2 = vx * vx + vy * vy
    t_proj = np.clip(((XX - 14.0) * vx + (YY - 24.0) * vy) / len2, 0.0, 1.0)
    dist_diag = np.hypot(XX - (14.0 + t_proj * vx), YY - (24.0 + t_proj * vy))
    diag_m = dist_diag <= 10.5
    mask = top_m | col_m | diag_m

    t_pad = np.pad(mask, ((1, 1), (1, 1)))
    d = ndi.distance_transform_edt(t_pad)[1:-1, 1:-1]
    h = np.clip(d / 6.5, 0.0, 1.0)
    h = h * h * (3.0 - 2.0 * h)
    gy, gx = np.gradient(h)
    nx, ny = -gx * 6.0, -gy * 6.0
    gr = FT.grit(5414, 0.08)
    bcol = green[None, None] * (0.95 + gr)[..., None]
    brgb = FT.shade(bcol, nx, ny, spec=0.72, shin=38.0, amb=0.38)

    # Rivets at joints
    for rx_, ry_ in ((18.0, 15.0), (54.0, 15.0), (96.0, 15.0), (96.0, 56.0), (96.0, 96.0)):
        rd2 = (XX - rx_) ** 2 + (YY - ry_) ** 2
        rm = rd2 < 16.0
        brgb[rm] = np.minimum(green * 1.25 + 65.0, 255.0)

    rgb[mask] = brgb[mask]
    return _snapped_32(rgb, mask.astype(np.float32), thresh=110)


def render_extra_c14_pillar() -> Image.Image:
    """C14-EXTRA (The Bank): 3D bevelled golden vault T-pillar with fluted column shaft."""
    gold = _spec_rich(6, True)
    # Top capital beam (y=0..30) + collar (y=30..40, x=38..90) + central shaft (x=46..82, y=30..128)
    beam_m = (YY >= 0) & (YY < 30)
    collar_m = (YY >= 28) & (YY < 40) & (XX >= 36) & (XX < 92)
    shaft_m = (YY >= 30) & (XX >= 46) & (XX < 82)
    mask = beam_m | collar_m | shaft_m

    t_pad = np.pad(mask, ((1, 1), (1, 1)))
    d = ndi.distance_transform_edt(t_pad)[1:-1, 1:-1]
    h = np.clip(d / 7.5, 0.0, 1.0)
    h = h * h * (3.0 - 2.0 * h)
    # Cylindrical fluting on the vertical shaft
    sx = np.clip((XX - 64.0) / 18.0, -1.0, 1.0)
    flute = 0.14 * np.cos(sx * math.pi * 2.5) * shaft_m
    h = h + flute
    gy, gx = np.gradient(h)
    nx, ny = -gx * 6.5, -gy * 6.5
    # Add cylindrical normal on shaft
    nx = np.where(shaft_m & (~beam_m), nx * 0.5 + sx * 0.85, nx)
    gr = FT.grit(5514, 0.06)
    col = gold[None, None] * (0.94 + gr)[..., None]
    rgb = FT.shade(col, nx, ny, spec=0.88, shin=48.0, amb=0.38)
    return _snapped_32(rgb, mask.astype(np.float32), thresh=110)


# =================================================================================================
def main() -> None:
    hi_dir = os.path.join(BASE, "assets", "sprites_hires")
    conv_count = 0
    crumb_count = 0
    extra_count = 0

    for cav, raw in enumerate(data.CAVERNS):
        bg_paper = (raw[0x220] >> 3) & 7

        # 1. CONV
        c_attr, c_pix = G.tile_raw(raw, 4)
        if any(c_pix):
            im = render_conv_v2(cav, c_attr, c_pix, bg_paper)
            im.save(os.path.join(hi_dir, f"C{cav:02d}-CONV.png"))
            conv_count += 1

        # 2. CRUMB
        cr_attr, cr_pix = G.tile_raw(raw, 2)
        if cav in FT.CRUMB_USES_FLOOR_COLOUR:
            cr_attr = G.tile_raw(raw, 1)[0]
        if any(cr_pix):
            if cav in (6, 16):
                im = render_crumb_checker_v2(cav, cr_attr)
            elif (cav, "CRUMB") in FT.SPECIAL:
                im = render_crumb_custom_boost(cav, cr_attr, cr_pix)
            else:
                im = render_crumb_standard_v2(cav, cr_attr, cr_pix)
            im.save(os.path.join(hi_dir, f"C{cav:02d}-CRUMB.png"))
            crumb_count += 1

    # 3. EXTRA (all 9 caverns with EXTRA tiles)
    render_extra_c02_silk().save(os.path.join(hi_dir, "C02-EXTRA.png"))
    c09_attr, c09_pix = G.tile_raw(data.CAVERNS[9], 7)
    render_extra_c09_canopy(c09_attr, c09_pix).save(os.path.join(hi_dir, "C09-EXTRA.png"))
    render_extra_c10_girder().save(os.path.join(hi_dir, "C10-EXTRA.png"))
    render_extra_c12_arch().save(os.path.join(hi_dir, "C12-EXTRA.png"))
    render_extra_c13_bracket().save(os.path.join(hi_dir, "C13-EXTRA.png"))
    render_extra_c14_pillar().save(os.path.join(hi_dir, "C14-EXTRA.png"))
    extra_count += 6

    for cav in (7, 11, 15):
        G.render_switch(cav, flipped=False).save(os.path.join(hi_dir, f"C{cav:02d}-EXTRA.png"))
        G.render_switch(cav, flipped=True).save(os.path.join(hi_dir, f"C{cav:02d}-EXTRA-ON.png"))
        extra_count += 1

    print(f"Batch 1 complete: saved {conv_count} CONV, {crumb_count} CRUMB, {extra_count} EXTRA (+3 EXTRA-ON) tiles to {hi_dir}")


if __name__ == "__main__":
    main()
