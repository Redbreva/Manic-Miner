"""Generate assets/sprites_hires/TITLE-PICTURE.png (1024x256): a painterly, near photo-real Hi-Res version of
the title-screen picture, which is also the top third of The Final Barrier (Cavern 19).

Every element is repainted, but on the exact footprint of the original 256x64 picture (TITLE_SCREEN_TOP pixels
+ The Final Barrier's attributes), so the portal, keys and ledges of Cavern 19 still line up:

* sky gradient with a low sun, bloom and soft god-rays (replacing the blocky ray wedges);
* sea with depth gradient, wave streaks and a glittering sun path;
* lush shaded grass with clumps, blade texture, grass tufts on the skyline and little yellow flowers;
* leafy tree canopy built from hundreds of lit leaf clusters, bark-textured trunk, red apples;
* fluffy volumetric cloud, chalk rock, log cabin with shingle roof and glass window, painted picket fence,
  glossy red tractor and real flower blooms;
* the cavern openings (black) stay transparent with an earthy rim, so the Hi-Res cavern shows through (C19).
* TITLE-PICTURE-FULL.png is the same picture with those openings painted as hillside, for the title screen.

Run with the system python3 (numpy + Pillow).
"""

from __future__ import annotations

import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE) if os.path.basename(HERE) == "Generate" else HERE
sys.path.insert(0, BASE)
import data  # noqa: E402

K = 4
W, H = 256 * K, 64 * K
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)
RNG = np.random.default_rng(1983)
LIGHT = np.array([-0.55, -0.62, 0.56], np.float32)
LIGHT /= np.linalg.norm(LIGHT)
SUN = (73 * K + 2.0, 48 * K - 2.0)  # sun centre sits on the horizon


# ------------------------------------------------------------------------------------------------- helpers
def screen_offset(col: int, y: int) -> int:
    return ((y & 0xC0) << 5) | ((y & 0x07) << 8) | ((y & 0x38) << 2) | col


def lores_labels() -> np.ndarray:
    pix = data.TITLE_SCREEN_TOP
    attrs = data.CAVERNS[19][0:256]
    out = np.zeros((64, 256), dtype=np.int32)
    for y in range(64):
        for col in range(32):
            a = attrs[(y >> 3) * 32 + col]
            ink, paper = a & 7, (a >> 3) & 7
            b = pix[screen_offset(col, y)]
            for bit in range(8):
                out[y, col * 8 + bit] = ink if (b >> (7 - bit)) & 1 else paper
    return out


def blur(a: np.ndarray, sx: float, sy: float | None = None) -> np.ndarray:
    sy = sx if sy is None else sy
    pad = int(max(sx, sy) * 4) + 2
    p = np.pad(a.astype(np.float32), pad, mode="edge")
    h, w = p.shape
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    g = np.exp(-2.0 * (math.pi ** 2) * ((sx * fx) ** 2 + (sy * fy) ** 2))
    return np.real(np.fft.ifft2(np.fft.fft2(p) * g))[pad:-pad, pad:-pad]


def noise(sx: float, sy: float | None = None, seed: int | None = None) -> np.ndarray:
    rng = RNG if seed is None else np.random.default_rng(seed)
    n = blur(rng.normal(0, 1, (H, W)), sx, sy)
    return n / (np.abs(n).max() + 1e-6)


def smooth_upscale(lab: np.ndarray, sigma: float = 1.35) -> np.ndarray:
    up = np.kron(lab, np.ones((K, K), dtype=np.int32))
    labels = sorted(int(v) for v in np.unique(lab))
    fields = np.stack([blur((up == l).astype(np.float32), sigma) for l in labels])
    return np.array(labels)[fields.argmax(axis=0)]


def box(x0, x1, y0, y1):
    """Boolean mask for a lo-res box (inclusive-exclusive), in hi-res space."""
    return (XX >= x0 * K) & (XX < x1 * K) & (YY >= y0 * K) & (YY < y1 * K)


def lambert(height: np.ndarray, depth: float, amb: float = 0.42) -> np.ndarray:
    gy, gx = np.gradient(height)
    nx, ny, nz = -gx * depth, -gy * depth, np.ones_like(height)
    n = np.sqrt(nx * nx + ny * ny + nz * nz)
    return amb + (1 - amb) * np.clip((nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2]) / n, 0, 1)


def C(*c):
    return np.array(c, np.float32)


def lerp(a, b, t):
    t = np.asarray(t, np.float32)[..., None]
    return a * (1 - t) + b * t


def paint_sphere(rgb, cx, cy, r, col, spec=0.25, clip=None, squash=1.0):
    x0, x1 = int(max(0, cx - r - 1)), int(min(W, cx + r + 2))
    y0, y1 = int(max(0, cy - r * squash - 1)), int(min(H, cy + r * squash + 2))
    if x0 >= x1 or y0 >= y1:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dx, dy = (xx - cx) / r, (yy - cy) / (r * squash)
    d2 = dx * dx + dy * dy
    m = d2 <= 1.0
    if clip is not None:
        m &= clip[y0:y1, x0:x1]
    if not m.any():
        return
    nz = np.sqrt(np.clip(1 - d2, 0, 1))
    ndl = np.clip(dx * LIGHT[0] + dy * LIGHT[1] + nz * LIGHT[2], 0, 1)
    shade = 0.38 + 0.72 * ndl
    h = (LIGHT + C(0, 0, 1)) / np.linalg.norm(LIGHT + C(0, 0, 1))
    sp = np.clip(dx * h[0] + dy * h[1] + nz * h[2], 0, 1) ** 24 * spec
    edge_a = np.clip((1 - np.sqrt(d2)) * r * 0.9, 0, 1)
    val = np.clip(C(*col) * shade[..., None] + 255 * sp[..., None], 0, 255)
    sub = rgb[y0:y1, x0:x1]
    a = (edge_a * m)[..., None]
    sub[:] = sub * (1 - a) + val * a


# ------------------------------------------------------------------------------------------------- main
def render(fill_holes: bool = False) -> tuple[Image.Image, np.ndarray]:
    """Paint the picture. fill_holes=True paints the cavern openings as more hillside (title screen version)."""
    lab = lores_labels()
    if fill_holes:
        rows = np.arange(lab.shape[0])[:, None]
        lab = np.where((lab == 0) & (rows >= 40), 4, lab)
    hi = smooth_upscale(lab)
    rgb = np.zeros((H, W, 3), np.float32)
    alpha = np.ones((H, W), np.float32)

    # Black cells below lo-res row 40 are the cavern's playable area -> transparent. Black above that
    # (tractor wheels, window frame) is part of the picture.
    hole = (hi == 0) & (YY >= 40 * K)
    sky = hi == 5
    green = hi == 4
    yellow = hi == 6
    white = hi == 7
    red = hi == 2
    blue = hi == 1
    magenta = hi == 3
    black_pic = (hi == 0) & ~hole

    tree_box = box(0, 57, 0, 30)
    trunk_box = box(22, 34, 6, 50)
    rays_box = box(36, 112, 14, 48)
    cloud_box = box(98, 140, 6, 26)
    rock_box = box(102, 116, 38, 53)
    flower_box = box(138, 176, 16, 32)
    roof_box = box(170, 216, 0, 8)
    house_box = box(176, 208, 8, 32)
    fence_box = box(208, 232, 15, 32)
    tractor_box = box(232, 256, 7, 32)
    sand_box = box(110, 120, 51, 54)

    # Base tones for every region first, so nothing is ever left unpainted
    base = {0: (20, 20, 24), 1: (40, 90, 170), 2: (190, 40, 36), 3: (220, 70, 196), 4: (70, 150, 50),
            5: (150, 210, 240), 6: (236, 200, 70), 7: (230, 230, 226)}
    for k_, c_ in base.items():
        rgb[hi == k_] = c_
    ground_box = box(0, 256, 56, 64)

    # ---------------------------------------------------------------- sky, sun, god-rays
    t = np.clip(YY / (48 * K), 0, 1)
    sky_col = lerp(C(48, 128, 214), C(206, 238, 248), t ** 1.3)
    dsun = np.hypot(XX - SUN[0], (YY - SUN[1]) * 1.15)
    glow = np.clip(1 - dsun / 520.0, 0, 1) ** 2.2
    sky_col = lerp(sky_col, C(255, 234, 176), glow * 0.85)
    # God-rays: angular profile taken from the original ray wedges
    ray_pix = yellow & rays_box & (dsun > 70)
    ang = np.arctan2(YY - SUN[1], XX - SUN[0])
    bins = np.linspace(-math.pi, 0, 361)
    hist, _ = np.histogram(ang[ray_pix], bins=bins)
    hist = np.convolve(hist.astype(np.float32), np.exp(-np.linspace(-3, 3, 25) ** 2), mode="same")
    hist /= hist.max() + 1e-6
    idx = np.clip(((ang + math.pi) / math.pi * 360).astype(int), 0, 359)
    beams = hist[idx] * np.clip(1 - dsun / 700.0, 0, 1) ** 1.2 * (YY < SUN[1])
    sky_col = sky_col + (C(255, 250, 222) - sky_col) * (beams * 0.42)[..., None]
    paint_sky = sky | ray_pix | (yellow & rays_box & (YY < SUN[1] + 2) & (dsun > 54))
    rgb[paint_sky] = sky_col[paint_sky]

    # Sun disc with bloom
    disc = (dsun <= 54) & (YY < SUN[1] + 2)
    disc_col = lerp(C(255, 252, 228), C(255, 176, 46), np.clip(dsun / 54.0, 0, 1) ** 1.6)
    rgb[disc] = disc_col[disc]
    bloom = np.clip(1 - np.clip(dsun - 50, 0, None) / 60.0, 0, 1) ** 2 * (YY < SUN[1])
    m = paint_sky & ~disc
    rgb[m] = rgb[m] + (C(255, 240, 190) - rgb[m]) * (bloom[m] * 0.75)[:, None]

    # ---------------------------------------------------------------- sea with sun glitter path
    sea = blue | (yellow & box(56, 92, 47, 57))
    st = np.clip((YY - 48 * K) / (8 * K), 0, 1)
    sea_col = lerp(C(70, 140, 205), C(18, 58, 132), st)
    waves = noise(14, 0.9, seed=11)
    sea_col *= (1 + 0.22 * waves)[..., None]
    path_w = 24 + st * 52
    path = np.exp(-((XX - SUN[0]) / path_w) ** 2)
    glitter = (noise(1.2, 0.5, seed=12) > 0.25).astype(np.float32)
    sea_col = sea_col + (C(255, 236, 170) - sea_col) * np.clip(path * (0.35 + 0.65 * glitter), 0, 1)[..., None]
    rgb[sea] = sea_col[sea]

    # ---------------------------------------------------------------- grass & hills
    grass = (green | (yellow & ground_box)) & ~tree_box & ~flower_box
    grass |= green & tree_box & (YY >= 28 * K)
    # depth below the grass surface, per column
    solid = (grass | hole | (yellow & ground_box)).astype(np.int32)
    depth = np.zeros((H, W), np.float32)
    run = np.zeros(W, np.float32)
    for y in range(H):
        run = np.where(solid[y] > 0, run + 1, 0)
        depth[y] = run
    depth = blur(depth, 7.0, 1.0)  # smooth column-to-column steps on slopes
    clumps = blur(RNG.normal(0, 1, (H, W)), 5.0)
    clumps = clumps / np.abs(clumps).max()
    height = clumps * 6 + np.minimum(depth, 30) * 0.15
    shade = lambert(height, 1.6)
    blades = noise(0.6, 3.2, seed=21)
    patches = noise(26, 18, seed=22)
    gcol = lerp(C(168, 220, 74), C(74, 160, 46), np.clip(depth / 14.0, 0, 1))
    gcol = lerp(gcol, C(34, 104, 34), np.clip((depth - 14) / 60.0, 0, 1))
    gcol *= (1 + 0.11 * blades + 0.12 * patches)[..., None] * shade[..., None]
    rgb[grass] = gcol[grass]

    # ---------------------------------------------------------------- earthy rim around cavern openings
    hole_f = blur(hole.astype(np.float32), 5.0)
    rim = np.clip(hole_f * 3.0, 0, 1) * ~hole
    earth = C(92, 64, 38) * (1 + 0.25 * noise(1.5, seed=31))[..., None]
    rgb = rgb * (1 - rim[..., None] * 0.85) + earth * (rim[..., None] * 0.85)

    # ---------------------------------------------------------------- sandy patch by the rock
    sand = yellow & sand_box
    rgb[sand] = (C(214, 192, 136) * (1 + 0.12 * noise(0.8, seed=43))[..., None])[sand]

    # ---------------------------------------------------------------- chalk rock by the sea
    rock = white & rock_box
    rh = blur(rock.astype(np.float32), 3.0) * 10 + noise(2.0, seed=41) * 3
    rcol = C(222, 220, 212) * lambert(rh, 1.2)[..., None] * (1 + 0.10 * noise(1.0, seed=42))[..., None]
    rcol = lerp(rcol, C(150, 150, 146), np.clip((YY - 44 * K) / (9 * K), 0, 1) * 0.5)
    rgb[rock] = rcol[rock]

    # ---------------------------------------------------------------- tree: trunk + leafy canopy + apples
    trunk = (red | yellow) & trunk_box
    tl, tr = 23 * K, 33 * K
    u = np.clip((XX - tl) / (tr - tl), 0, 1)
    cyl = 0.45 + 0.75 * np.clip(np.sin(u * math.pi) * 0.8 + (0.5 - u) * 0.5, 0, 1)
    bark = noise(0.8, 6.0, seed=51)
    tcol = C(118, 78, 44) * cyl[..., None] * (1 + 0.35 * bark)[..., None]
    rgb[trunk] = tcol[trunk]

    canopy = green & tree_box & (YY < 30 * K)
    canopy_soft = blur(canopy.astype(np.float32), 2.5) > 0.35
    rgb[canopy] = C(30, 82, 30)
    ys, xs = np.where(canopy_soft)
    pick = RNG.choice(len(xs), 1700, replace=False)
    order = np.argsort(RNG.random(len(pick)))
    for i in pick[order]:
        cx, cy = float(xs[i]), float(ys[i])
        rr = RNG.uniform(4.0, 9.0)
        tone = RNG.uniform(0, 1)
        light_bias = np.clip(1.0 - (cy / (30 * K)) * 0.5 - (cx / (57 * K)) * 0.2, 0.5, 1.0)
        col = lerp(C(46, 112, 38), C(120, 190, 64), tone) * light_bias
        paint_sphere(rgb, cx, cy, rr, tuple(col), spec=0.12, clip=canopy_soft, squash=0.8)
    for y, x in zip(*np.where(red & tree_box & ~trunk_box & (YY % K == 2) & (XX % K == 2))):
        paint_sphere(rgb, float(x), float(y), 5.0, (210, 36, 30), spec=0.6)

    # ---------------------------------------------------------------- fluffy cloud
    cl = white & cloud_box
    cl_soft = np.clip(blur(cl.astype(np.float32), 2.2) * 1.6, 0, 1) * cloud_box
    ch = blur(cl.astype(np.float32), 5.0) * 14 + noise(2.5, seed=61) * 2.5
    ccol = lerp(C(255, 255, 255), C(176, 190, 214), np.clip((YY - 8 * K) / (16 * K), 0, 1))
    ccol = ccol * lambert(ch, 1.2, amb=0.6)[..., None]
    a = cl_soft[..., None]
    rgb = rgb * (1 - a) + np.clip(ccol, 0, 255) * a

    # ---------------------------------------------------------------- log cabin: walls, window, roof
    walls = white & house_box & ~box(185, 199, 9, 23)
    plank = 10.0
    v = (YY % plank) / plank
    log = 0.62 + 0.45 * np.sin(v * math.pi)
    grain = noise(10.0, 0.5, seed=71)
    wcol = C(178, 118, 62) * log[..., None] * (1 + 0.22 * grain)[..., None]
    wcol = lerp(wcol, wcol * 0.7, np.clip((YY - 8 * K) / (24 * K), 0, 1))
    corner = (np.abs(XX - 176 * K - 3) < 5) | (np.abs(XX - 208 * K + 3) < 5)
    wcol[corner] *= 0.75
    rgb[walls] = wcol[walls]
    frame = black_pic & house_box
    rgb[frame] = C(66, 42, 24) * (1 + 0.2 * grain[frame])[:, None]
    panes = white & box(185, 199, 9, 23)
    gl = lerp(C(160, 204, 236), C(40, 70, 120), np.clip((YY - 9 * K) / (14 * K), 0, 1))
    streak = np.exp(-(((XX - 185 * K) + (YY - 9 * K) * 0.9 - 14) / 6.0) ** 2) * 0.6
    streak += np.exp(-(((XX - 193 * K) + (YY - 9 * K) * 0.9 - 14) / 6.0) ** 2) * 0.6
    gl = gl + (255 - gl) * streak[..., None]
    rgb[panes] = gl[panes]

    roof = (yellow | red) & roof_box
    row = (YY // 9).astype(int)
    off = (row % 2) * 8
    shingle_v = (YY % 9) / 9.0
    shingle_u = ((XX + off) % 16) / 16.0
    sh = 0.7 + 0.35 * shingle_v - 0.25 * (shingle_u < 0.08)
    rcol = C(156, 82, 46) * sh[..., None] * (1 + 0.15 * noise(3, seed=72))[..., None]
    rcol = lerp(rcol, rcol * 1.25, np.clip((214 * K - XX) / (40 * K), 0, 1) * 0.4)
    rgb[roof] = np.clip(rcol[roof], 0, 255)
    eave = roof_box & (YY >= 7 * K) & (yellow | red)
    rgb[eave] = C(92, 56, 30)

    # ---------------------------------------------------------------- picket fence
    fence = white & fence_box
    fh = blur(fence.astype(np.float32), 1.6)
    fcol = C(244, 244, 238) * lambert(fh * 8, 1.5, amb=0.55)[..., None]
    fcol = lerp(fcol, fcol * 0.82, np.clip((YY - 16 * K) / (16 * K), 0, 1))
    rgb[fence] = fcol[fence]

    # ---------------------------------------------------------------- red tractor
    tr_body = red & tractor_box
    bh = blur(tr_body.astype(np.float32), 2.5) * 12
    bcol = C(196, 28, 26) * lambert(bh, 1.6, amb=0.5)[..., None]
    hn = (LIGHT + C(0, 0, 1)) / np.linalg.norm(LIGHT + C(0, 0, 1))
    gy, gx = np.gradient(bh)
    nn = np.sqrt(gx * gx + gy * gy + 1)
    spec = np.clip((-gx * hn[0] - gy * hn[1] + hn[2]) / nn, 0, 1) ** 30 * 0.8
    bcol = np.clip(bcol + 255 * spec[..., None], 0, 255)
    rgb[tr_body] = bcol[tr_body]
    wheels = black_pic & tractor_box
    wcol2 = C(34, 34, 38) * (1 + 0.35 * (np.sin(XX * 1.3 + YY * 1.3) > 0.6))[..., None]
    rgb[wheels] = wcol2[wheels]

    # ---------------------------------------------------------------- flowers: stems + blooms
    stems = green & flower_box
    rgb[stems] = (C(60, 150, 50) * (1 + 0.25 * noise(0.7, 3, seed=81))[..., None])[stems]
    heads = (yellow | magenta | red) & box(138, 187, 16, 24)
    blooms = []
    for y in range(16, 24, 2):
        for x in range(138, 176, 2):
            cell = lab[y:y + 2, x:x + 2]
            heads_c = [int(v) for v in cell.ravel() if v in (2, 3, 6)]
            if heads_c:
                blooms.append((x * K + 4.0, y * K + 4.0, max(set(heads_c), key=heads_c.count)))
    head_px = (yellow | magenta | red) & box(138, 176, 16, 24)
    rgb[head_px] = sky_col[head_px]
    for cx, cy, kcol in blooms[::2]:
        col = {2: (222, 44, 40), 3: (230, 72, 200), 6: (252, 216, 52)}[kcol]
        rot = RNG.uniform(0, 1.2)
        cy += RNG.uniform(-3, 3)
        paint_sphere(rgb, cx, cy + 6, 1.6, (60, 140, 46))
        rgb[int(cy):int(cy) + 16, int(cx) - 1:int(cx) + 1] = (64, 146, 48)
        for p in range(6):
            a = p * 2 * math.pi / 6 + rot
            paint_sphere(rgb, cx + math.cos(a) * 4.2, cy + math.sin(a) * 4.2, 3.4, col, spec=0.25)
        paint_sphere(rgb, cx, cy, 2.6, (250, 182, 40) if kcol != 6 else (150, 82, 22), spec=0.3)
    _ = heads

    # ---------------------------------------------------------------- yellow meadow flowers in the ground strip
    for y, x in zip(*np.where(lab == 6)):
        if y >= 56 and RNG.random() < 0.7:
            cx, cy = x * K + 2.0 + RNG.uniform(-1, 1), y * K + 2.0 + RNG.uniform(-1, 1)
            for p in range(5):
                a = p * 2 * math.pi / 5 + RNG.uniform(0, 1)
                paint_sphere(rgb, cx + math.cos(a) * 1.8, cy + math.sin(a) * 1.8, 1.7, (250, 220, 70), spec=0.2)
            paint_sphere(rgb, cx, cy, 1.1, (220, 120, 30))

    # ---------------------------------------------------------------- grass tufts on the skyline
    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").resize((W * 2, H * 2), Image.Resampling.BICUBIC)
    draw = ImageDraw.Draw(img)
    gr = grass | (green & tree_box & (YY >= 28 * K))
    above_sky = np.roll(sky | paint_sky | sea, 1, axis=0)
    top_edge = gr & above_sky & ~box(138, 176, 16, 33)
    ys, xs = np.where(top_edge)
    for i in RNG.choice(len(xs), min(len(xs), 900), replace=False):
        x, y = xs[i] * 2, ys[i] * 2
        hgt = RNG.uniform(5, 16)
        lean = RNG.uniform(-5, 5)
        col = tuple(int(c) for c in lerp(C(70, 150, 44), C(170, 222, 80), RNG.random()))
        draw.line([(x, y + 3), (x + lean, y - hgt)], fill=col, width=2)
    img = img.resize((W, H), Image.Resampling.LANCZOS)
    rgb = np.asarray(img).astype(np.float32)

    # Film grain for a photographic finish
    rgb = rgb * (1 + 0.012 * RNG.normal(0, 1, (H, W)))[..., None]
    alpha[hole] = 0.0

    out = np.dstack([np.clip(rgb, 0, 255), alpha * 255]).astype(np.uint8)
    pic = Image.fromarray(out, "RGBA")
    return pic, lab


def main() -> None:
    state = RNG.bit_generator.state
    pic, lab = render(fill_holes=False)
    path = os.path.join(BASE, "assets", "sprites_hires", "TITLE-PICTURE.png")
    pic.save(path)
    print(f"Saved {path} {pic.size}")
    # Title-screen version: same painting, cavern openings filled in with hillside
    RNG.bit_generator.state = state
    full, _ = render(fill_holes=True)
    fpath = os.path.join(BASE, "assets", "sprites_hires", "TITLE-PICTURE-FULL.png")
    full.save(fpath)
    print(f"Saved {fpath} {full.size}")

    pal = np.array([[0, 0, 0], [0, 0, 215], [215, 0, 0], [215, 0, 215], [0, 215, 0], [0, 215, 215],
                    [215, 215, 0], [215, 215, 215]], dtype=np.uint8)
    lo = Image.fromarray(pal[lab]).resize((W, H), Image.Resampling.NEAREST)
    prev = Image.new("RGB", (W, H * 3 + 16), (14, 16, 30))
    prev.paste(lo, (0, 0))
    prev.paste(pic, (0, H + 8), pic)
    prev.paste(full, (0, 2 * H + 16), full)
    ppath = os.path.join(BASE, "Preview", "title_picture_preview.png")
    prev.save(ppath)
    print(f"Saved preview: {ppath}")


if __name__ == "__main__":
    main()
