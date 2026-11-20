"""Generate 3D-shaded Hi-Res NAST2 hazard tiles (32x32) that follow the original Lo-Res layouts:

1. Stalactites (C00, C01 = wide rock with two drips; C04, C07, C08, C11, C12, C15, C17, C18, C19 = single
   tapering spike): smooth flowstone cones with ring ridges, speckle and a wet glossy drip at the tip.
2. C02: purple spider hanging on a silk thread (patterned abdomen, banded legs, glossy eyes).
3. C03: faceted six-armed ice crystal hanging from a thin icicle.
4. C05: golden sea-mine - ribbed sphere with four capped horns and a glowing core where the original has a hole.
5. C09: tangle of leafy creeper (curving stems, veined leaves, buds); C13 (same Lo-Res design, black ink on
   blue) gets the same creeper frosted silver-white.
6. C16: furry cobalt-blue tarantula (thick hairy legs, velvet carapace) - a different spider from C06.
7. C10 / C14: thin shaded red line lining up with the thread of the NAST1 creature below it;
   C02-EXTRA: the spider's silk thread continued, matching C02-NAST2.

Colours follow each cavern's NAST2 ink colour. Rendered at 256 px with the guardian Canvas (z-buffered Phong)
and downsampled to 32x32. Run with the system python3 (numpy + Pillow); cavern data is read from Python/data.py.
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
from generate_skylab_jelly_zamboni_scorpion_seal import Canvas, S, mix  # noqa: E402
from generate_tiles_portals_switches import blur  # noqa: E402

STALACTITE_WIDE = (0, 1)
STALACTITE_SPIKE = (4, 7, 8, 11, 12, 15, 17, 18, 19)

SPEC = [(0, 0, 0), (0, 0, 1), (1, 0, 0), (1, 0, 1), (0, 1, 0), (0, 1, 1), (1, 1, 0), (1, 1, 1)]


def rich(attr: int) -> np.ndarray:
    """Close to the Spectrum ink colour (bright aware), slightly softened so shading has room."""
    ink, bright = attr & 7, bool(attr & 0x40)
    if ink == 0:
        return np.array([130, 136, 150], np.float32)
    v = 246 if bright else 214
    c = np.array(SPEC[ink], np.float32) * v
    return np.where(c > 0, c, 34).astype(np.float32)


def _field(sigma: float, seed: int) -> np.ndarray:
    n = blur(np.random.default_rng(seed).normal(0, 1, (S, S)), sigma)
    return (n / (np.abs(n).max() + 1e-6)).astype(np.float32)


FINE = _field(1.2, 11)
COARSE = _field(7.0, 12)
HAIR = _field(0.7, 13)


def sample(f: np.ndarray, x, y) -> np.ndarray:
    xi = np.clip(np.asarray(x, int), 0, S - 1)
    yi = np.clip(np.asarray(y, int), 0, S - 1)
    return f[yi, xi]


def to32(c: Canvas) -> Image.Image:
    """Premultiplied-alpha downsample 256 -> 32."""
    a = np.asarray(c.image()).astype(np.float32) / 255.0
    pm = a.copy()
    pm[..., :3] *= pm[..., 3:4]
    chans = [Image.fromarray((pm[..., k] * 255).astype(np.uint8)).resize((32, 32), Image.Resampling.LANCZOS)
             for k in range(4)]
    out = np.stack([np.asarray(ch).astype(np.float32) / 255.0 for ch in chans], axis=-1)
    al = np.clip(out[..., 3:4], 1e-4, 1.0)
    out[..., :3] = np.where(out[..., 3:4] > 1e-3, out[..., :3] / al, 0.0)
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8), "RGBA")


# =================================================================================================
# 1. STALACTITES
# =================================================================================================
def _stone(base: np.ndarray):
    def f(x, y, nx, ny, nz):
        ridge = np.sin(y * 0.16 + 6.0 * sample(COARSE, x, y))
        groove = (ridge > 0.75) * -0.30
        k = 0.98 + 0.14 * ridge + groove + 0.16 * sample(FINE, x, y) + 0.30 * sample(COARSE, x * 2 % S, y)
        speck = (sample(HAIR, x, y) > 0.45) * -0.22 + (sample(HAIR, x, y) < -0.6) * 0.18
        return base[None, :] * (k + speck)[:, None]
    return f


def _cone(c: Canvas, pts, r_top: float, r_tip: float, col, z=0.0, radii=None):
    """Chain of tapering capsules; `radii` (one per point) gives a concave, icicle-like taper."""
    if radii is None:
        c.chain(pts, z, r_top, r_tip, col, spec=0.55, shin=34.0, tex=0.03, bevel_dark=0.35)
        return
    for (p0, p1, r0, r1) in zip(pts[:-1], pts[1:], radii[:-1], radii[1:]):
        c.capsule(p0[0], p0[1], p1[0], p1[1], z, r0, r1, col, spec=0.55, shin=34.0, tex=0.03, bevel_dark=0.35)


def _drip(c: Canvas, x: float, y: float, base: np.ndarray, r: float = 7.0):
    wet = tuple(np.minimum(base * 0.55 + 120, 255))
    c.ellipsoid(x, y, 30.0, r * 0.85, r, r, wet, spec=1.0, shin=80.0, tex=0.0, bevel_dark=0.2)


def render_stalactite_spike(attr: int, seed: int) -> Image.Image:
    base = rich(attr)
    col = _stone(base)
    c = Canvas(seed=seed)
    rng = np.random.default_rng(seed)
    # Main body: a bent, lop-sided spike. The spine leans from the ceiling (Lo-Res .######.) to a tip
    # offset to the right (....#...), so the right flank is steep and the left one a long, lumpy slope.
    spine = [(124, -40), (122, 18), (128, 60), (138, 102), (150, 146), (158, 192), (160, 238)]
    radii = [112, 80, 56, 38, 24, 13, 4]
    _cone(c, spine, 0, 0, col, radii=radii)
    sm = dict(spec=0.45, shin=30.0, tex=0.03, bevel_dark=0.35)
    # irregular flowstone ledges stepping down the long left flank
    for (sx, sy), r in zip(spine[1:5], radii[1:5]):
        for _ in range(2):
            ly = sy + rng.uniform(-14, 10)
            lr = r * rng.uniform(0.35, 0.55)
            lx = sx - r * rng.uniform(0.55, 0.85)
            c.ellipsoid(lx, ly, 14.0, lr, lr * rng.uniform(0.7, 1.1), lr * 0.8, col, tilt=rng.uniform(-0.5, 0.5),
                        power=rng.uniform(1.9, 2.4), **sm)
    # a few smaller knobbles on the steep right flank
    for (sx, sy), r in zip(spine[1:4], radii[1:4]):
        kr = r * rng.uniform(0.22, 0.34)
        c.ellipsoid(sx + r * rng.uniform(0.6, 0.85), sy + rng.uniform(-6, 12), 16.0, kr, kr * 1.3, kr, col, **sm)
    # uneven ceiling attachment
    for bx, by, r in ((44, 4, 30), (96, 10, 36), (178, 2, 34), (214, 8, 22)):
        c.ellipsoid(bx + rng.uniform(-6, 6), by, 20.0, r, r * rng.uniform(0.5, 0.8), r * 0.7, col, **sm)
    # short secondary drip on the left slope
    _cone(c, [(86, 46), (84, 84), (88, 112)], 0, 0, col, z=10.0, radii=[16, 9, 3])
    _drip(c, 160, 246, base, 7.5)
    _drip(c, 88, 118, base, 4.0)
    return to32(c)


def render_stalactite_wide(attr: int, seed: int) -> Image.Image:
    base = rich(attr)
    col = _stone(base)
    c = Canvas(seed=seed)
    # rock mass along the ceiling (Lo-Res ######## / #######.)
    for bx, by, rx, ry in ((40, 8, 70, 50), (128, 12, 80, 56), (214, 6, 70, 46), (110, 50, 70, 40)):
        c.ellipsoid(bx, by, 0.0, rx, ry, 40.0, col, power=2.3, spec=0.45, shin=30.0, tex=0.03, bevel_dark=0.35)
    # main stalactite (cols 4-5 down to the bottom row) and thin drip on the left (col 1 down to row 5)
    _cone(c, [(150, 30), (150, 96), (148, 160), (146, 236)], 0, 0, col, z=10.0, radii=[52, 34, 18, 4])
    _cone(c, [(52, 40), (52, 110), (50, 178)], 22.0, 4.0, col, z=10.0)
    _drip(c, 146, 244, base, 7.5)
    _drip(c, 50, 186, base, 5.5)
    return to32(c)


# =================================================================================================
# THREADS: hanging lines that must line up exactly with the hazard they lead to
# =================================================================================================
THREAD_X = 112.0          # 256-space centre of Lo-Res column 3 (Hi-Res pixels 13-14)
SILK_R = 5.0              # C02 spider silk (~1 px)
ROPE_R = 7.5              # C10 / C14 red line down to the NAST1 creature (~2 px, matches its own thread)
SILK = (226.0, 210.0, 240.0)


def render_thread(col, r: float, spec: float = 0.9) -> Image.Image:
    """Full-height vertical thread at THREAD_X; tiles seamlessly when stacked."""
    c = Canvas(seed=77)
    c.capsule(THREAD_X, -40, THREAD_X, S + 40, 0.0, r, r, col, spec=spec, shin=60.0, tex=0.0, bevel_dark=0.1)
    return to32(c)


# =================================================================================================
# 2. C02: PURPLE SPIDER ON A THREAD
# =================================================================================================
def render_hanging_spider(attr: int) -> Image.Image:
    c = Canvas(seed=202)
    purple = (206.0, 72.0, 236.0)
    purple_d = (132.0, 40.0, 168.0)
    purple_l = (252.0, 176.0, 255.0)
    silk = (226.0, 210.0, 240.0)
    cx = 112.0

    # silk thread from the ceiling (Lo-Res col 3, rows 0-1)
    c.capsule(THREAD_X, -10, THREAD_X, 70, 0.0, SILK_R, SILK_R, SILK, spec=0.9, shin=60.0, tex=0.0, bevel_dark=0.1)

    # legs: 4 pairs, femur up-and-out then tibia bending down (hanging spider pose)
    legs = [  # hip_dy, knee (dx, y), tip (dx, y)
        (-6, (52, 64), (92, 30)),
        (2, (74, 104), (112, 126)),
        (10, (70, 160), (108, 206)),
        (18, (42, 196), (64, 248)),
    ]
    for side in (-1, 1):
        for hip_dy, (kdx, ky), (tdx, ty) in legs:
            hx, hy = cx + side * 14, 150 + hip_dy * 0.6
            kx, tx = cx + side * kdx, cx + side * tdx
            c.chain([(hx, hy), (kx, ky)], 10.0, 10.0, 8.0, purple_d, spec=0.6, shin=36.0, bevel_dark=0.5)
            c.ellipsoid(kx, ky, 18.0, 9.5, 9.5, 9.0, purple_l, spec=0.7, shin=40.0)
            c.chain([(kx, ky), (tx, ty)], 12.0, 8.0, 3.0, purple, spec=0.6, shin=36.0, bevel_dark=0.5)

    # abdomen (spinnerets up, attached to the thread) with a pale chevron / spot pattern
    def abdomen(x, y, nx, ny, nz):
        u = (x - cx) / 50.0
        v = (y - 112.0) / 54.0
        chev = np.abs(np.abs(u) * 1.2 - (v * 0.9 + 0.2) % 0.55) < 0.10
        spots = ((u * u + (v + 0.55) ** 2) < 0.05) | (((np.abs(u) - 0.45) ** 2 + (v - 0.05) ** 2) < 0.02)
        base = mix(purple, purple_d, np.clip(v * 0.6 + 0.3, 0, 1))
        return np.where((chev | spots)[:, None], np.array(purple_l, np.float32), base)

    c.ellipsoid(cx, 114, 30.0, 50.0, 56.0, 44.0, abdomen, power=2.1, spec=0.75, shin=48.0, bevel_dark=0.45)
    # cephalothorax and fangs below, eyes glossy black
    c.ellipsoid(cx, 176, 40.0, 32.0, 26.0, 28.0, purple, power=2.2, spec=0.7, shin=44.0, bevel_dark=0.45)
    for side in (-1, 1):
        c.chain([(cx + side * 9, 196), (cx + side * 14, 214), (cx + side * 7, 228)], 52.0, 7.0, 3.0, purple_d,
                spec=0.7, shin=40.0)
        c.ellipsoid(cx + side * 9, 184, 64.0, 6.5, 6.5, 5.0, (20, 8, 26), spec=1.0, shin=90.0, bevel_dark=0.0)
        c.ellipsoid(cx + side * 20, 178, 60.0, 4.5, 4.5, 4.0, (20, 8, 26), spec=1.0, shin=90.0, bevel_dark=0.0)
    return to32(c)


# =================================================================================================
# 3. C03: ICE CRYSTAL
# =================================================================================================
def render_ice_crystal(attr: int) -> Image.Image:
    c = Canvas(seed=303)
    ice = np.minimum(rich(attr) * 0.95 + np.array([10, 10, 10]), 255)
    ice_l = (236.0, 252.0, 255.0)
    cx, cy, R = 112.0, 166.0, 86.0

    def icy(x, y, nx, ny, nz):
        fres = np.clip(1.0 - nz, 0, 1) ** 1.5
        return mix(tuple(ice), ice_l, np.clip(fres * 0.9 + 0.15 * sample(FINE, x, y), 0, 1))

    kw = dict(spec=1.0, shin=70.0, tex=0.0, bevel_dark=0.25)
    # thin icicle stem from the ceiling (Lo-Res col 3, rows 0-2)
    c.chain([(cx, -6), (cx, 40), (cx, cy - R + 6)], 4.0, 9.0, 6.0, icy, **kw)
    # six arms with paired side branches
    for k in range(6):
        a = math.pi / 2 + k * math.pi / 3
        ex, ey = cx + R * math.cos(a), cy - R * math.sin(a)
        c.capsule(cx, cy, ex, ey, 6.0, 12.0, 6.0, icy, **kw)
        for t, ln in ((0.42, 32.0), (0.70, 22.0)):
            px, py = cx + R * t * math.cos(a), cy - R * t * math.sin(a)
            for s in (-1, 1):
                b = a + s * math.pi / 3
                c.capsule(px, py, px + ln * math.cos(b), py - ln * math.sin(b), 8.0, 6.5, 3.5, icy, **kw)
        c.ellipsoid(ex, ey, 14.0, 8.0, 8.0, 8.0, ice_l, spec=1.0, shin=90.0, bevel_dark=0.1)
    # faceted hexagonal centre plate
    hexp = [(cx + 24 * math.cos(math.pi / 6 + i * math.pi / 3), cy - 24 * math.sin(math.pi / 6 + i * math.pi / 3))
            for i in range(6)]
    c.slab(hexp, 14.0, icy, bevel=10.0, height=8.0, spec=1.0, shin=70.0, tex=0.0)
    c.ellipsoid(cx - 6, cy - 6, 30.0, 6.0, 6.0, 4.0, (255, 255, 255), spec=1.0, shin=120.0, bevel_dark=0.0)
    return to32(c)


# =================================================================================================
# 4. C05: GOLDEN SEA-MINE WITH A GLOWING CORE
# =================================================================================================
def render_sea_mine(attr: int) -> Image.Image:
    c = Canvas(seed=505)
    gold = (246.0, 198.0, 52.0)
    gold_d = (184.0, 124.0, 26.0)
    gold_l = (255.0, 228.0, 120.0)
    cx, cy = 128.0, 128.0

    def ribbed(x, y, nx, ny, nz):
        band = (np.abs(np.sin(np.arctan2(y - cy, x - cx) * 6)) < 0.22)
        k = 0.92 + 0.08 * sample(FINE, x, y)
        return mix(gold, gold_d, band * 0.55) * k[:, None]

    # four capped horns (Lo-Res: bars top & bottom, studs left & right)
    for ang in (0, math.pi / 2, math.pi, 3 * math.pi / 2):
        ex, ey = cx + 104 * math.cos(ang), cy + 104 * math.sin(ang)
        c.capsule(cx, cy, ex, ey, 0.0, 22.0, 13.0, gold_d, spec=0.8, shin=50.0, bevel_dark=0.4)
        rx, ry = (10.0, 28.0) if ang in (0, math.pi) else (28.0, 10.0)
        c.ellipsoid(ex, ey, 20.0, rx, ry, 14.0, gold_l, power=2.4, spec=0.9, shin=60.0, bevel_dark=0.4)
    # smaller diagonal studs
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        c.ellipsoid(cx + 70 * math.cos(a), cy + 70 * math.sin(a), 30.0, 12.0, 12.0, 12.0, gold_l, spec=0.9,
                    shin=60.0)
    c.ellipsoid(cx, cy, 10.0, 70.0, 70.0, 56.0, ribbed, spec=0.9, shin=56.0, bevel_dark=0.35)
    # recessed porthole and glowing core (the hole in the Lo-Res design)
    c.ellipsoid(cx, cy, 58.0, 30.0, 30.0, 8.0, (60, 30, 10), spec=0.4, shin=20.0, bevel_dark=0.6)

    def core(x, y, nx, ny, nz):
        r = np.hypot(x - cx, y - cy) / 22.0
        return mix((255, 250, 200), (255, 70, 20), np.clip(r, 0, 1))

    c.ellipsoid(cx, cy, 66.0, 22.0, 22.0, 10.0, core, spec=0.8, shin=60.0, emissive=0.85, bevel_dark=0.0)
    return to32(c)


# =================================================================================================
# 5. C09: LEAFY CREEPER
# =================================================================================================
FOLIAGE_GREEN = ((70.0, 96.0, 40.0), [(60.0, 196.0, 56.0), (96.0, 222.0, 70.0), (44.0, 164.0, 52.0),
                                       (126.0, 232.0, 86.0)], (170.0, 220.0, 90.0), (200.0, 240.0, 150.0))
FOLIAGE_FROST = ((96.0, 104.0, 120.0), [(196.0, 210.0, 222.0), (226.0, 234.0, 242.0), (168.0, 184.0, 200.0),
                                         (236.0, 242.0, 250.0)], (250.0, 252.0, 255.0), (255.0, 255.0, 255.0))


def render_foliage(attr: int, palette=FOLIAGE_GREEN, seed: int = 909) -> Image.Image:
    c = Canvas(seed=seed)
    rng = np.random.default_rng(909)
    stem, greens, bud, rib = palette

    def leaf_col(g):
        def f(x, y, nx, ny, nz):
            mid = np.clip(nz, 0, 1) ** 6
            vein = 0.88 + 0.10 * sample(FINE, x * 1.7 % S, y)
            return mix(g, rib, mid * 0.45) * vein[:, None]
        return f

    # three curving stems that follow the Lo-Res scatter
    stems = [
        [(20, 250), (40, 196), (30, 150), (60, 100), (40, 50), (60, 6)],
        [(130, 250), (150, 200), (120, 150), (150, 100), (180, 60), (160, 10)],
        [(250, 230), (210, 196), (220, 140), (250, 100)],
    ]
    leaves = []
    for pts in stems:
        c.chain(pts, 0.0, 6.0, 3.5, stem, spec=0.3, shin=20.0, bevel_dark=0.4)
        for i in range(len(pts) - 1):
            (x0, y0), (x1, y1) = pts[i], pts[i + 1]
            for t in (0.35, 0.8):
                px, py = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
                d = math.atan2(y1 - y0, x1 - x0)
                side = 1 if (i + (t > 0.5)) % 2 else -1
                a = d + side * rng.uniform(0.8, 1.2)
                L = rng.uniform(28, 36)
                leaves.append((px + math.cos(a) * L * 0.8, py + math.sin(a) * L * 0.8, L, a))
    for i, (lx, ly, L, a) in enumerate(leaves):
        g = greens[i % len(greens)]
        c.ellipsoid(lx, ly, 10.0 + (i % 5) * 3, L, L * 0.42, 9.0, leaf_col(g), power=1.8, tilt=a, spec=0.55,
                    shin=36.0, tex=0.02, bevel_dark=0.45)
    # small buds at the stem tips
    for pts in stems:
        x, y = pts[-1]
        c.ellipsoid(x, y, 30.0, 8.0, 8.0, 8.0, bud, spec=0.7, shin=40.0)
    return to32(c)


# =================================================================================================
# 6. C16: COBALT-BLUE TARANTULA
# =================================================================================================
def render_tarantula(attr: int) -> Image.Image:
    c = Canvas(seed=1616)
    cobalt = (66.0, 112.0, 255.0)
    cobalt_l = (150.0, 190.0, 255.0)
    navy = (30.0, 40.0, 120.0)
    cx = 128.0

    def fur(base, tip):
        def f(x, y, nx, ny, nz):
            h = sample(HAIR, x, y)
            return mix(base, tip, np.clip(h * 1.6 + 0.2, 0, 1)) * (0.85 + 0.25 * np.clip(nz, 0, 1))[:, None]
        return f

    kw = dict(spec=0.18, shin=12.0, tex=0.05, bevel_dark=0.5)
    # eight thick, hairy legs sprawled to all sides (the dense Lo-Res blob)
    legs = [  # hip (dx, y), knee (dx, y), tip (dx, y)
        ((18, 104), (64, 48), (96, 10)),
        ((24, 120), (88, 92), (124, 66)),
        ((24, 140), (90, 158), (124, 196)),
        ((18, 156), (62, 214), (92, 250)),
    ]
    for side in (-1, 1):
        for (hdx, hy), (kdx, ky), (tdx, ty) in legs:
            h, k, t = (cx + side * hdx, hy), (cx + side * kdx, ky), (cx + side * tdx, ty)
            c.chain([h, k], 4.0, 13.0, 11.0, fur(cobalt, cobalt_l), **kw)
            c.ellipsoid(k[0], k[1], 14.0, 11.0, 11.0, 10.0, fur(navy, cobalt), **kw)
            c.chain([k, t], 6.0, 10.0, 6.0, fur(cobalt, cobalt_l), **kw)
            c.ellipsoid(t[0], t[1], 10.0, 6.5, 6.5, 6.0, navy, spec=0.3, shin=20.0)
    # pedipalps
    for side in (-1, 1):
        c.chain([(cx + side * 10, 92), (cx + side * 22, 64), (cx + side * 16, 46)], 20.0, 8.0, 6.0,
                fur(cobalt, cobalt_l), **kw)
    # velvet carapace with a starburst, furry abdomen behind
    c.ellipsoid(cx, 186, 20.0, 46.0, 52.0, 40.0, fur(navy, (70, 100, 200)), power=2.1, **kw)

    def carapace(x, y, nx, ny, nz):
        ang = np.arctan2(y - 120.0, x - cx)
        ray = (np.abs(np.sin(ang * 4)) > 0.85) * 0.35
        base = mix(navy, cobalt, 0.35 + ray)
        return base * (0.9 + 0.2 * sample(HAIR, x, y))[:, None]

    c.ellipsoid(cx, 122, 34.0, 38.0, 36.0, 30.0, carapace, power=2.2, spec=0.55, shin=40.0, tex=0.03,
                bevel_dark=0.45)
    for dx, dy, r in ((-6, -26, 4.5), (6, -26, 4.5), (-14, -20, 3.0), (14, -20, 3.0)):
        c.ellipsoid(cx + dx, 122 + dy, 68.0, r, r, r, (10, 10, 20), spec=1.0, shin=90.0, bevel_dark=0.0)
    return to32(c)


# =================================================================================================
def build() -> dict[int, Image.Image]:
    out: dict[int, Image.Image] = {}
    for cav, raw in enumerate(data.CAVERNS):
        attr = raw[0x220 + 6 * 9]
        if cav in STALACTITE_SPIKE:
            out[cav] = render_stalactite_spike(attr, 4000 + cav)
        elif cav in STALACTITE_WIDE:
            out[cav] = render_stalactite_wide(attr, 4000 + cav)
    a = lambda cav: data.CAVERNS[cav][0x220 + 6 * 9]  # noqa: E731
    out[2] = render_hanging_spider(a(2))
    out[3] = render_ice_crystal(a(3))
    out[5] = render_sea_mine(a(5))
    out[9] = render_foliage(a(9))
    out[13] = render_foliage(a(13), FOLIAGE_FROST, seed=913)
    out[16] = render_tarantula(a(16))
    # C10 / C14: red line down to the yellow NAST1 creature - same shaded red in both, as thin as its thread
    for cav in (10, 14):
        out[cav] = render_thread(tuple(rich(a(cav))), ROPE_R, spec=0.7)
    return out


def build_extras() -> dict[str, Image.Image]:
    """C02-EXTRA: the spider's silk continued up from C02-NAST2 (same position, width and colour)."""
    return {"C02-EXTRA": render_thread(SILK, SILK_R)}


def main() -> None:
    hi_dir = os.path.join(BASE, "assets", "sprites_hires")
    preview_dir = os.path.join(BASE, "Preview")
    os.makedirs(preview_dir, exist_ok=True)
    tiles = build()
    for cav, im in sorted(tiles.items()):
        im.save(os.path.join(hi_dir, f"C{cav:02d}-NAST2.png"))
    for name, im in build_extras().items():
        im.save(os.path.join(hi_dir, f"{name}.png"))
    print(f"Saved {len(tiles)} NAST2 tiles: " + ", ".join(f"C{c:02d}" for c in sorted(tiles)))

    sheet = Image.new("RGBA", (len(tiles) * 136 + 8, 144), (18, 22, 36, 255))
    for i, (cav, im) in enumerate(sorted(tiles.items())):
        sheet.alpha_composite(im.resize((128, 128), Image.Resampling.NEAREST), (8 + i * 136, 8))
    path = os.path.join(preview_dir, "nasties2_preview.png")
    sheet.save(path)
    print(f"Saved preview: {path}")


if __name__ == "__main__":
    main()
