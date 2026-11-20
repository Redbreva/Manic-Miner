"""Generate smooth, 3D-shaded Hi-Res tiles that keep the Lo-Res designs but lose the jaggies:

1. C00..C19-WALL.png        (32x32): the original 8x8 wall bitmap turned into a smooth bevelled relief,
                                     ink pattern raised over a textured paper-coloured base. Tiles seamlessly.
1b. C00..C19-FLOOR.png / -CRUMB.png (32x32): [standard floor design -> floor_tiles_hd.py] solid stone ledges and dry, cracked crumbling floors made from the
                                     original bitmaps (crumble pebbles = the original dots); tile horizontally.
2. C00..C19-CONV.png        (32x32): conveyor belt relief from the original bitmap: glossy belt treads on top,
                                     metal rollers below. Wraps horizontally so the in-game scroll stays seamless.
3. C00..C19-PORTAL.png      (64x64): the original 16x16 portal bitmap embossed in polished metal on a recessed
                                     panel in the portal's paper colour, inside a riveted frame.
   C00..C19-PORTAL-OPEN.png (64x64): same design, but the panel is a glowing energy field and the relief glows.
4. C07/C11/C15-EXTRA.png    (32x32): detailed golden ceiling-mounted switches, lever hanging down-left (off).
   C07/C11/C15-EXTRA-ON.png (32x32): the same switch flipped, lever swung down-right (shown once Willy hits it).

Colours come from the original cavern attributes (ink / paper), mapped to richer material tones.
Run with the system python3 (numpy + Pillow); cavern data is read from Python/data.py.
"""

from __future__ import annotations

import math
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE) if os.path.basename(HERE) == "Generate" else HERE
sys.path.insert(0, BASE)
sys.path.insert(0, HERE)
import data  # noqa: E402
from generate_skylab_jelly_zamboni_scorpion_seal import Canvas  # noqa: E402

# Richer material versions of the 8 Spectrum colours (normal, bright)
MATERIAL = {
    0: ((52, 54, 62), (66, 70, 80)),        # black -> gunmetal
    1: ((46, 70, 196), (70, 104, 236)),      # blue
    2: ((184, 52, 40), (226, 72, 52)),       # red -> brick
    3: ((196, 56, 186), (236, 92, 226)),     # magenta
    4: ((52, 176, 70), (84, 220, 96)),       # green
    5: ((44, 186, 200), (86, 228, 236)),     # cyan
    6: ((226, 190, 52), (250, 222, 86)),     # yellow -> gold / sandstone
    7: ((200, 204, 214), (236, 238, 244)),   # white -> silver
}

LIGHT = np.array([-0.40, -0.50, 0.77])
LIGHT /= np.linalg.norm(LIGHT)
HALF = LIGHT + np.array([0.0, 0.0, 1.0])
HALF /= np.linalg.norm(HALF)


def mat(idx: int, bright: bool) -> np.ndarray:
    return np.array(MATERIAL[idx][1 if bright else 0], dtype=np.float32)


def attr_cols(attr: int) -> tuple[int, int, bool]:
    return attr & 7, (attr >> 3) & 7, bool(attr & 0x40)


def bits8(pix: bytes) -> np.ndarray:
    return np.array([[(b >> (7 - x)) & 1 for x in range(8)] for b in pix], dtype=np.float32)


def bits16(raw: bytes) -> np.ndarray:
    out = np.zeros((16, 16), dtype=np.float32)
    for y in range(16):
        v = (raw[y * 2] << 8) | raw[y * 2 + 1]
        for x in range(16):
            out[y, x] = (v >> (15 - x)) & 1
    return out


def blur(a: np.ndarray, sigma: float) -> np.ndarray:
    """Circular (wrap-around) gaussian blur via FFT."""
    h, w = a.shape
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    g = np.exp(-2.0 * (math.pi ** 2) * (sigma ** 2) * (fx * fx + fy * fy))
    return np.real(np.fft.ifft2(np.fft.fft2(a) * g))


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def noise(shape, sigma, seed):
    rng = np.random.default_rng(seed)
    n = blur(rng.normal(0, 1, shape), sigma)
    return n / (np.abs(n).max() + 1e-6)


def relief(bitmap: np.ndarray, k: int, sigma_px: float, wrap_x=True, wrap_y=True, lo=0.32, hi=0.68):
    """Upsample a bitmap by k, smooth it and return (coverage 0..1, height field 0..1)."""
    up = np.kron(bitmap, np.ones((k, k), dtype=np.float32))
    py = 0 if wrap_y else up.shape[0] // 2
    px = 0 if wrap_x else up.shape[1] // 2
    padded = np.pad(up, ((py, py), (px, px)))
    f = blur(padded, sigma_px)
    f = f[py:py + up.shape[0], px:px + up.shape[1]]
    return smoothstep(lo, hi, f), smoothstep(lo - 0.12, hi + 0.18, f)


def normals(hgt: np.ndarray, depth: float, wrap=True):
    if wrap:
        gx = (np.roll(hgt, -1, 1) - np.roll(hgt, 1, 1)) * 0.5
        gy = (np.roll(hgt, -1, 0) - np.roll(hgt, 1, 0)) * 0.5
    else:
        gy, gx = np.gradient(hgt)
    nx, ny, nz = -gx * depth, -gy * depth, np.ones_like(hgt)
    n = np.sqrt(nx * nx + ny * ny + nz * nz)
    return nx / n, ny / n, nz / n


def phong(nx, ny, nz, base, spec=0.5, shin=30.0, amb=0.34):
    ndl = np.clip(nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2], 0, 1)
    ndh = np.clip(nx * HALF[0] + ny * HALF[1] + nz * HALF[2], 0, 1)
    return base * (amb + (1 - amb) * ndl)[..., None] + 255.0 * (spec * ndh ** shin)[..., None]


def to_img(rgb, alpha, size):
    a = np.dstack([np.clip(rgb, 0, 255), np.clip(alpha, 0, 1) * 255]).astype(np.float32)
    pm = a.copy()
    pm[..., :3] *= pm[..., 3:4] / 255.0
    big = Image.fromarray(pm.astype(np.uint8), "RGBA")
    small = np.asarray(big.resize((size, size), Image.Resampling.BOX)).astype(np.float32)
    al = small[..., 3:4] / 255.0
    small[..., :3] = np.where(al > 1e-3, small[..., :3] / np.maximum(al, 1e-3), 0)
    return Image.fromarray(np.clip(small, 0, 255).astype(np.uint8), "RGBA")


def tile_raw(raw: bytes, t: int) -> tuple[int, bytes]:
    base = 0x220 + t * 9
    return raw[base], raw[base + 1: base + 9]


# =================================================================================================
# 1. WALLS
# =================================================================================================
def render_wall(cav: int, attr: int, pix: bytes) -> Image.Image:
    R, k = 128, 16
    ink, paper, br = attr_cols(attr)
    bm = bits8(pix)
    cov, hgt = relief(bm, k, sigma_px=5.0)
    ink_c = mat(ink, br or True)
    paper_c = mat(paper, br) * 0.62
    grain = noise((R, R), 1.2, 100 + cav) * 0.5 + noise((R, R), 5.0, 200 + cav) * 0.5
    # Raised ink: smooth bevelled stone/metal; recessed paper: rougher, darker base with ambient occlusion
    h = hgt + grain * 0.035
    nx, ny, nz = normals(h, 26.0)
    occl = np.clip(blur(hgt, 9.0) - hgt, 0, 1)
    base = paper_c[None, None] * (1 - cov[..., None]) + ink_c[None, None] * cov[..., None]
    base = base * (1.0 + 0.10 * grain[..., None]) * (1.0 - 0.55 * occl[..., None])
    rgb = phong(nx, ny, nz, base, spec=0.18 + 0.35 * cov, shin=24.0)
    return to_img(rgb, np.ones((R, R)), 32)


# =================================================================================================
# 1b. SOLID & CRUMBLING FLOORS
# =================================================================================================
def render_floor(cav: int, attr: int, pix: bytes, crumble: bool) -> Image.Image:
    """Solid floor: a polished stone ledge - smooth relief of the Lo-Res pattern, bright worn lip along the
    walking surface, rounded drips below.
    Crumbling floor: the same shape family but dry, sandy and visibly broken - the top slab split into chunks
    by dark cracks, its Lo-Res dots becoming loose pebbles - so it reads as fragile.
    Paper stays transparent; tiles wrap horizontally."""
    R, k = 128, 16
    ink, paper, br = attr_cols(attr)
    bm = bits8(pix)
    ink_c = np.array([120, 126, 140], np.float32) if ink == 0 else mat(ink, True)
    cov, hgt = relief(bm, k, sigma_px=5.5, wrap_x=True, wrap_y=False, lo=0.40, hi=0.60)
    yy = np.arange(R, dtype=np.float32)[:, None] * np.ones((1, R), np.float32)
    grain = noise((R, R), 0.9, 900 + cav + (50 if crumble else 0))
    strata = noise((R, R), 6.0, 950 + cav)
    if not crumble:
        h = hgt + 0.04 * grain + 0.03 * strata
        nx, ny, nz = normals(h, 30.0)
        base = ink_c * (1.0 + 0.10 * grain + 0.08 * strata)[..., None]
        base *= (1.05 - 0.30 * np.clip((yy - 28) / 72.0, 0, 1))[..., None]
        lip = np.clip(1.0 - yy / 8.0, 0, 1) * cov
        hi_c = np.minimum(ink_c * 1.3 + 60, 255)
        base = base * (1 - 0.6 * lip[..., None]) + hi_c[None, None] * (0.6 * lip[..., None])
        rgb = phong(nx, ny, nz, base, spec=0.5, shin=36.0)
        alpha = cov
    else:
        sand = ink_c * 0.70 + np.array([236, 206, 156], np.float32) * 0.30
        rng = np.random.default_rng(1200 + cav)
        # Dark cracks splitting the top slab into chunks (+ a hairline branch), wrapping horizontally
        crack = np.zeros((R, R), np.float32)
        for cx0 in (30.0, 94.0):
            x = cx0 + rng.uniform(-8, 8)
            for y in range(0, 40):
                x += rng.uniform(-2.2, 2.2)
                for d in (-2, -1, 0, 1, 2):
                    crack[y, int(round(x + d)) % R] = 1.0
            bx, by = x, int(rng.integers(8, 20))
            for y in range(by, by + 16):
                bx += rng.uniform(0.8, 2.4)
                crack[y, int(bx) % R] = 0.9
                crack[y, int(bx + 1) % R] = 0.9
        crack = np.clip(blur(crack, 0.9) * 1.6, 0, 1)
        h = hgt * (1.0 - 0.9 * crack) + 0.12 * grain
        nx, ny, nz = normals(h, 34.0)
        base = sand * (1.0 + 0.20 * grain)[..., None]
        base *= (1.0 - 0.18 * np.clip((yy - 28) / 72.0, 0, 1))[..., None]
        pores = (noise((R, R), 1.4, 1300 + cav) > 0.6).astype(np.float32)
        base *= (1.0 - 0.25 * pores[..., None])
        base *= (1.0 - 0.85 * crack[..., None])
        rgb = phong(nx, ny, nz, base, spec=0.10, shin=14.0, amb=0.45)
        alpha = cov * (1.0 - 0.55 * crack)
    return to_img(rgb, alpha, 32)


# =================================================================================================
# 2. CONVEYORS
# =================================================================================================
def _runs(bits: np.ndarray) -> list[tuple[int, int]]:
    out, start = [], None
    for i, v in enumerate(list(bits) + [0]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            out.append((start, i))
            start = None
    return out


def render_conveyor(cav: int, attr: int, pix: bytes, bg_paper: int) -> Image.Image:
    """Belt loop built from the Lo-Res layout: rows 0 & 2 = top / bottom belt runs (their bit pattern becomes
    the light / dark belt segments that visibly scroll), row 1 = rollers, rows 3+ = teeth / support frame."""
    R, k = 128, 16
    ink, paper, br = attr_cols(attr)
    bm = bits8(pix)
    ink_c = np.array([150, 156, 170], dtype=np.float32) if ink == 0 else mat(ink, True)
    yy, xx = np.mgrid[0:R, 0:R].astype(np.float32)
    rgb = np.zeros((R, R, 3), dtype=np.float32)
    alpha = np.zeros((R, R), dtype=np.float32)

    rubber_dark = np.array([34, 36, 42], dtype=np.float32) * 0.6 + ink_c * 0.12
    rubber_lit = ink_c * 0.95
    ribs = 0.5 + 0.5 * np.cos(xx * 2 * math.pi * 8 / R)  # 8 tread ribs per tile -> seamless scroll

    def belt_run(y0, y1, pattern_row):
        cy, hh = (y0 + y1) / 2, (y1 - y0) / 2
        m = (yy >= y0) & (yy < y1)
        t = np.clip((yy - cy) / hh, -1, 1)
        ny = t * 0.85
        nx = (np.roll(ribs, 1, 1) - np.roll(ribs, -1, 1)) * 0.25
        nz = np.sqrt(np.clip(1 - ny * ny - nx * nx, 0.05, 1))
        seg = np.kron(bm[pattern_row], np.ones(k))[None, :] * np.ones((R, 1))
        seg = blur(seg, 2.0)  # soften segment edges (wraps horizontally)
        col = rubber_dark[None, None] * (1 - seg[..., None]) + rubber_lit[None, None] * seg[..., None]
        col = col * (0.85 + 0.15 * ribs[..., None])
        shaded = phong(nx, ny, nz, col, spec=0.45, shin=26.0)
        edge = np.clip(1 - np.abs(t) ** 6, 0, 1)
        shaded = shaded * (0.55 + 0.45 * edge[..., None])
        rgb[m] = shaded[m]
        alpha[m] = 1.0

    top0, top1, bot0, bot1 = 0.0, 15.0, 33.0, 48.0
    # Belt interior (underside of the loop)
    m = (yy >= top1) & (yy < bot0)
    rgb[m] = rubber_dark * 0.55
    alpha[m] = 1.0
    # Rollers from row 1
    rcy = (top1 + bot0) / 2
    for r0, r1 in _runs(bm[1]):
        rcx = (r0 + r1) / 2 * k
        rad = 10.5 if (r1 - r0) >= 2 else 7.0
        for off in (-R, 0, R):  # wrap
            dx, dy = (xx - rcx - off) / rad, (yy - rcy) / rad
            d2 = dx * dx + dy * dy
            mm = d2 <= 1
            if not mm.any():
                continue
            nz = np.sqrt(np.clip(1 - d2, 0, 1))
            chrome = np.array([210, 216, 228], dtype=np.float32) * 0.65 + ink_c * 0.35
            rr = np.sqrt(d2)
            hub = (rr < 0.38).astype(np.float32)
            col = chrome[None, None] * (1 - hub[..., None]) + (ink_c * 0.8)[None, None] * hub[..., None]
            shaded = phong(dx * 0.9, dy * 0.9, nz, col, spec=0.9, shin=50.0)
            shaded = shaded * (1 - 0.5 * np.clip((rr - 0.82) / 0.18, 0, 1))[..., None]
            rgb[mm] = shaded[mm]
    belt_run(top0, top1, 0)
    belt_run(bot0, bot1, 2)

    # Rows 3..7: teeth / support frame as a smooth relief in darker ink metal
    lower = bm.copy()
    lower[:3] = 0
    for r in range(3, 8):  # rows repeating the roller pattern are already shown by the belt loop
        if (bm[r] == bm[1]).all():
            lower[r] = 0
    if lower.any():
        cov, hgt = relief(lower, k, sigma_px=3.2, wrap_x=True, wrap_y=False, lo=0.38, hi=0.6)
        nx, ny, nz = normals(hgt, 24.0)
        fr = phong(nx, ny, nz, np.broadcast_to(ink_c * 0.78, (R, R, 3)), spec=0.5, shin=30.0)
        m = (cov > 0.01) & (yy >= bot1)
        rgb[m] = fr[m] * cov[m][:, None] / np.maximum(cov[m][:, None], 1e-3)
        alpha[m] = cov[m]

    if paper != bg_paper and paper != 0:
        pc = mat(paper, br) * 0.7
        rgb = rgb * alpha[..., None] + pc[None, None] * (1 - alpha[..., None])
        alpha = np.ones_like(alpha)
    return to_img(rgb, alpha, 32)


# =================================================================================================
# 3. PORTALS
# =================================================================================================
def render_portal(cav: int, attr: int, raw32: bytes, opened: bool) -> Image.Image:
    R = 256
    ink, paper, br = attr_cols(attr)
    ink_c = mat(ink, True)
    paper_c = mat(paper, br)
    if paper == 0:
        paper_c = np.array([40, 44, 70], dtype=np.float32)
    bm = bits16(raw32)
    inner0, inner1 = 20, 236
    span = inner1 - inner0
    # Pattern relief scaled into the inner panel
    up = np.asarray(Image.fromarray((bm * 255).astype(np.uint8)).resize((span, span), Image.Resampling.NEAREST)) / 255.0
    canvas = np.zeros((R, R), dtype=np.float32)
    canvas[inner0:inner1, inner0:inner1] = up
    f = blur(np.pad(canvas, 64), 4.6)[64:-64, 64:-64]
    cov = smoothstep(0.33, 0.62, f)
    hgt = smoothstep(0.2, 0.85, f)

    yy, xx = np.mgrid[0:R, 0:R].astype(np.float32)
    # Frame: rounded square ring with bevel
    d_edge = np.minimum(np.minimum(xx, R - 1 - xx), np.minimum(yy, R - 1 - yy))
    frame = (d_edge < inner0 - 2).astype(np.float32)
    frame_h = np.clip(np.sin(np.clip(d_edge / (inner0 - 2), 0, 1) * math.pi), 0, 1)
    panel_r = np.hypot(xx - 128, yy - 128) / 128.0
    ang = np.arctan2(yy - 128, xx - 128)

    if opened:
        # Glowing energy field: radial burst + swirling rays in ink/paper colours
        glow = np.clip(1.15 - panel_r, 0, 1) ** 1.4
        swirl = 0.5 + 0.5 * np.sin(ang * 6 + panel_r * 9.0)
        core = np.array([255, 255, 240], dtype=np.float32)
        field = (paper_c * 0.55)[None, None] * (1 - glow[..., None]) + (ink_c * 0.6 + core * 0.4)[None, None] * glow[..., None]
        field = field * (0.78 + 0.32 * swirl[..., None])
        panel_rgb = field
    else:
        vign = np.clip(1.0 - 0.55 * panel_r ** 2, 0.25, 1)
        panel_rgb = (paper_c * 0.42)[None, None] * vign[..., None]
        brushed = noise((R, R), 1.0, 500 + cav)
        panel_rgb = panel_rgb * (1.0 + 0.08 * brushed[..., None])

    # Ambient occlusion around the relief & inside the frame edge
    occl = np.clip(blur(np.pad(hgt, 32), 10.0)[32:-32, 32:-32] - hgt, 0, 1)
    inner_shadow = smoothstep(14.0, 0.0, d_edge - inner0) * (1 - frame)
    panel_rgb = panel_rgb * (1.0 - (0.25 if opened else 0.6) * occl[..., None]) * (1.0 - 0.5 * inner_shadow[..., None])

    # Relief (pattern): polished metal when closed, glowing when open
    rnx, rny, rnz = normals(hgt, 18.0, wrap=False)
    if opened:
        rel = phong(rnx, rny, rnz, np.broadcast_to(np.clip(ink_c * 0.5 + 150, 0, 255), (R, R, 3)), spec=0.8, shin=30.0, amb=0.85)
    else:
        rel = phong(rnx, rny, rnz, np.broadcast_to(ink_c, (R, R, 3)), spec=0.85, shin=42.0)
    rgb = panel_rgb * (1 - cov[..., None]) + rel * cov[..., None]

    # Frame: gunmetal with an ink-tinted inner lip and four gold rivets
    fnx, fny, fnz = normals(frame_h * 1.0, 10.0, wrap=False)
    frame_col = np.array([70, 74, 86], dtype=np.float32) * 0.6 + ink_c * 0.4
    if opened:
        frame_col = frame_col * 0.8 + ink_c * 0.35
    frgb = phong(fnx, fny, fnz, np.broadcast_to(frame_col, (R, R, 3)), spec=0.6, shin=26.0)
    rgb = rgb * (1 - frame[..., None]) + frgb * frame[..., None]

    img_rgb, alpha = rgb, np.ones((R, R), dtype=np.float32)
    out = to_img(img_rgb, alpha, 256)
    c = Canvas(seed=cav)
    for rx_, ry_ in ((10, 10), (246, 10), (10, 246), (246, 246)):
        c.ellipsoid(rx_, ry_, 10.0, 8.0, 8.0, 6.0, (236, 196, 70), spec=0.9, shin=50.0, bevel_dark=0.4)
    out.alpha_composite(c.image())
    return out.resize((64, 64), Image.Resampling.LANCZOS)


# =================================================================================================
# 4. GOLDEN TOGGLE SWITCHES (C07, C11, C15 EXTRA)
# =================================================================================================
def render_switch(cav: int, flipped: bool = False) -> Image.Image:
    """Ceiling-mounted lever, as in the Lo-Res tile: housing at the top, lever hanging down so Willy has to
    jump up to hit it. Off = knob hangs down-left; flipped (-ON) = knob swung down-right."""
    c = Canvas(flip=flipped, seed=700 + cav)
    gold = (236.0, 190.0, 64.0)
    gold_d = (176.0, 126.0, 34.0)
    gold_l = (255.0, 228.0, 130.0)
    steel = (62.0, 62.0, 70.0)
    # Ceiling mounting plate across the top with two screws
    c.slab([(14, 0), (242, 0), (242, 26), (230, 38), (26, 38), (14, 26)], 0.0, gold_d, bevel=10.0, height=12.0,
           spec=0.6, shin=30.0, bevel_dark=0.55)
    for sx in (40, 216):
        c.ellipsoid(sx, 18, 16.0, 10.0, 10.0, 7.0, gold_l, spec=0.9, shin=60.0, bevel_dark=0.5)
        c.capsule(sx - 6, 18, sx + 6, 18, 24.0, 2.2, None, gold_d, spec=0.3)
    # Cup-shaped pivot housing hanging from the plate (the Lo-Res "bowl")
    c.ellipsoid(128, 40, 20.0, 92.0, 92.0, 30.0, gold, ymin=36, spec=0.85, shin=44.0, bevel_dark=0.55)
    c.ellipsoid(128, 40, 36.0, 70.0, 64.0, 18.0, gold_d, ymin=40, spec=0.5, shin=30.0, bevel_dark=0.4)
    c.ellipsoid(128, 112, 52.0, 26.0, 14.0, 6.0, steel, spec=0.3, bevel_dark=0.2)  # lever slot
    # Lever hanging down to the lower-left, ending in a polished ball knob
    pivot = (128.0, 112.0)
    knob = (64.0, 214.0)
    c.capsule(pivot[0], pivot[1], knob[0] + 10, knob[1] - 16, 60.0, 13.0, 9.0, gold, spec=0.9, shin=52.0,
              bevel_dark=0.45)
    c.ellipsoid(pivot[0], pivot[1], 70.0, 15.0, 15.0, 11.0, gold_l, spec=0.9, shin=50.0, bevel_dark=0.4)
    c.ellipsoid(knob[0], knob[1], 76.0, 34.0, 34.0, 28.0, gold_l, spec=1.0, shin=64.0, bevel_dark=0.5)
    img = c.image()
    a = np.asarray(img).astype(np.float32)
    return to_img(a[..., :3], a[..., 3] / 255.0, 32)


# =================================================================================================
def main() -> None:
    import floor_tiles_hd as FT  # crisp floors for the standard Lo-Res floor design

    hi_dir = os.path.join(BASE, "assets", "sprites_hires")
    preview_dir = os.path.join(BASE, "Preview")
    os.makedirs(preview_dir, exist_ok=True)

    walls, convs, portals, opens, switches = [], [], [], [], []
    floors: list[tuple[str, int, Image.Image]] = []
    for cav, raw in enumerate(data.CAVERNS):
        bg_paper = (raw[0x220] >> 3) & 7
        for t_kind, t_name, flag in ((1, "FLOOR", False), (2, "CRUMB", True)):
            f_attr, f_pix = tile_raw(raw, t_kind)
            if flag and cav in FT.CRUMB_USES_FLOOR_COLOUR:
                f_attr = tile_raw(raw, 1)[0]
            if any(f_pix):
                std = FT.STD_CRUMB if flag else FT.STD_FLOOR
                if (cav, t_name) in FT.SPECIAL:
                    im = FT.SPECIAL[(cav, t_name)](cav, f_attr, f_pix)
                elif cav not in FT.EXCLUDED_CAVERNS and bytes(f_pix) == std:
                    im = (FT.crumble if flag else FT.solid)(cav, f_attr, f_pix)
                else:
                    im = render_floor(cav, f_attr, f_pix, flag)
                im.save(os.path.join(hi_dir, f"C{cav:02d}-{t_name}.png"))
                floors.append((t_name, cav, im))
        w_attr, w_pix = tile_raw(raw, 3)
        if any(w_pix):
            im = render_wall(cav, w_attr, w_pix)
            im.save(os.path.join(hi_dir, f"C{cav:02d}-WALL.png"))
            walls.append(im)
        c_attr, c_pix = tile_raw(raw, 4)
        if any(c_pix):
            im = render_conveyor(cav, c_attr, c_pix, bg_paper)
            im.save(os.path.join(hi_dir, f"C{cav:02d}-CONV.png"))
            convs.append(im)
        p_attr, p_raw = raw[0x28F], raw[0x290:0x2B0]
        closed = render_portal(cav, p_attr, p_raw, opened=False)
        opened = render_portal(cav, p_attr, p_raw, opened=True)
        closed.save(os.path.join(hi_dir, f"C{cav:02d}-PORTAL.png"))
        opened.save(os.path.join(hi_dir, f"C{cav:02d}-PORTAL-OPEN.png"))
        portals.append(closed)
        opens.append(opened)
    for cav in (7, 11, 15):
        im = render_switch(cav)
        im.save(os.path.join(hi_dir, f"C{cav:02d}-EXTRA.png"))
        on = render_switch(cav, flipped=True)
        on.save(os.path.join(hi_dir, f"C{cav:02d}-EXTRA-ON.png"))
        switches += [im, on]
    print(f"Saved {sum(1 for f in floors if f[0] == 'FLOOR')} FLOOR, {sum(1 for f in floors if f[0] == 'CRUMB')} CRUMB, {len(walls)} WALL, {len(convs)} CONV, {len(portals)} PORTAL + PORTAL-OPEN, 3 switch EXTRA + EXTRA-ON tiles")

    # Preview: walls & conveyors (3x3 tiled to show seams), portals closed/open, switches
    sheet = Image.new("RGBA", (20 * 100, 100 * 2 + 140 * 2 + 100), (18, 22, 36, 255))
    for i, im in enumerate(walls):
        for ty in range(3):
            for tx in range(3):
                sheet.alpha_composite(im, (i * 100 + tx * 32, ty * 32))
    for i, im in enumerate(convs):
        for tx in range(3):
            sheet.alpha_composite(im.resize((32, 32)), (i * 100 + tx * 32, 120))
    for i, (a, b) in enumerate(zip(portals, opens)):
        sheet.alpha_composite(a.resize((96, 96), Image.Resampling.LANCZOS), (i * 100, 200))
        sheet.alpha_composite(b.resize((96, 96), Image.Resampling.LANCZOS), (i * 100, 340))
    for i, im in enumerate(switches):
        sheet.alpha_composite(im.resize((96, 96), Image.Resampling.NEAREST), (i * 100, 480))
    path = os.path.join(preview_dir, "tiles_portals_switches_preview.png")
    sheet.save(path)
    print(f"Saved preview: {path}")


if __name__ == "__main__":
    main()
