"""Crisp Hi-Res solid & crumbling floor tiles for the caverns that share the standard Lo-Res floor design.

Solid floor : a walkway of cut-stone blocks (Lo-Res rows 0-1) with mortar joints and a bright walking edge,
              over a faceted rock underside that keeps the original drip outline (and its holes); each drip
              that ends the pattern tapers to a point.
Crumble     : the same colour family (non-bright ink as in the original), the top crust split by cracks into
              sagging plates, plus one faceted loose rock per original dot.
Colours stay close to the Spectrum ink; alpha is snapped so edges are crisp Hi-Res pixels.
Used by generate_tiles_portals_switches.py (run with the system python3: numpy, Pillow, scipy).
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import generate_tiles_portals_switches as G  # noqa: E402

# Lo-Res designs this renderer is for (other caverns keep their own treatment)
STD_FLOOR = bytes([0xFF, 0xFF, 0xDB, 0x6E, 0xC5, 0x40, 0x00, 0x00])
STD_CRUMB = bytes([0xFF, 0xDB, 0xA5, 0x24, 0x52, 0x20, 0x08, 0x00])
EXCLUDED_CAVERNS = {2, 5, 9, 12, 13, 14}
# Caverns whose crumbling floor is drawn in the solid floor's colour (C04: green crumble next to cyan floor looked odd)
CRUMB_USES_FLOOR_COLOUR = {4}

R = 128
K = 16
L = G.LIGHT
H = G.HALF
YY, XX = np.mgrid[0:R, 0:R].astype(np.float32)


def voronoi(cell, seed):
    """Periodic Voronoi: (cell id, edge distance) with roughly `cell`-px cells."""
    rng = np.random.default_rng(seed)
    n = max(4, int((R / cell) ** 2))
    pts = rng.uniform(0, R, (n, 2))
    tree = cKDTree(pts, boxsize=R)
    q = np.c_[(YY.ravel() + 0.5) % R, (XX.ravel() + 0.5) % R]
    d, i = tree.query(q, k=2)
    return i[:, 0].reshape(R, R), (d[:, 1] - d[:, 0]).reshape(R, R), n


def edt_wrapx(mask):
    """Distance to the edge of mask, wrapping horizontally (tile seam) but not vertically."""
    t = np.pad(np.tile(mask, (1, 3)), ((1, 1), (0, 0)))
    d = ndi.distance_transform_edt(t)[1:-1, R:2 * R]
    return d


def bevel_normals(mask, width):
    d = edt_wrapx(mask)
    h = np.clip(d / width, 0, 1)
    h = h * h * (3 - 2 * h)
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
    gy = np.gradient(h, axis=0)
    return -gx * width * 0.9, -gy * width * 0.9


def grit(seed, amp):
    """Pixel-scale grit aligned to the 32 px output grid so it survives downsampling as crisp detail."""
    rng = np.random.default_rng(seed)
    g = rng.normal(0, 1, (32, 32))
    return np.kron(g, np.ones((4, 4))) * amp


def shade(base, nx, ny, spec, shin, amb=0.30):
    nz = np.ones_like(nx)
    n = np.sqrt(nx * nx + ny * ny + 1)
    nx, ny, nz = nx / n, ny / n, nz / n
    ndl = np.clip(nx * L[0] + ny * L[1] + nz * L[2], 0, 1)
    ndh = np.clip(nx * H[0] + ny * H[1] + nz * H[2], 0, 1)
    return base * (amb + (1 - amb) * ndl)[..., None] + 255 * (spec * ndh ** shin)[..., None]


def finish(rgb, alpha):
    """Downsample, then snap alpha so silhouettes are crisp Hi-Res pixels, not soft blur."""
    a = np.asarray(G.to_img(rgb, alpha, 32)).copy()
    a[..., 3] = np.where(a[..., 3] >= 120, 255, 0)
    return Image.fromarray(a, "RGBA")


SPEC = [(0, 0, 0), (0, 0, 1), (1, 0, 0), (1, 0, 1), (0, 1, 0), (0, 1, 1), (1, 1, 0), (1, 1, 1)]


def rich(ink, bright):
    """Close to the original Spectrum colour, a touch softer so the shading has room."""
    if ink == 0:
        return np.array([120, 126, 140], np.float32)
    v = 248 if bright else 214
    c = np.array(SPEC[ink], np.float32) * v
    return np.where(c > 0, c, 22).astype(np.float32)


def bitmap_up(pix):
    return np.kron(G.bits8(pix), np.ones((K, K), np.float32))


# ------------------------------------------------------------------------------------------------
def rim(mask, w=3.5):
    """Crisp 1-px bevel normals: strong tilt in a thin band inside the silhouette edge."""
    return bevel_normals(mask, w)


def facets(cell, seed, sx, sy):
    cid, cedge, n = voronoi(cell, seed)
    r = np.random.default_rng(seed + 1)
    return cid, cedge, n, r.uniform(-sx, sx, n)[cid], r.uniform(-sy, sy, n)[cid], r.uniform(0.86, 1.10, n)[cid]


def solid(cav, attr, pix):
    ink, _, br = G.attr_cols(attr)
    ink_c = rich(ink, True)
    up = bitmap_up(pix)
    rng = np.random.default_rng(40 + cav)
    g1 = grit(80 + cav, 1.0)

    # silhouette: walking slab (Lo-Res rows 0-1) + faithful, crisp-edged rock underside (rows 2+)
    slab = YY < 32
    bm = G.bits8(pix)
    tips = []
    body = bm.copy()
    for y in range(4, 8):
        ex = [x for x in range(8) if bm[y, x] and (y == 7 or not bm[y + 1, x])]
        if not ex:
            continue
        # group into wrap-aware runs
        runs, seen = [], set()
        for x in ex:
            if x in seen:
                continue
            run = [x]
            seen.add(x)
            nx_ = (x + 1) % 8
            while nx_ in ex and nx_ not in seen:
                run.append(nx_); seen.add(nx_); nx_ = (nx_ + 1) % 8
            px_ = (x - 1) % 8
            while px_ in ex and px_ not in seen:
                run.insert(0, px_); seen.add(px_); px_ = (px_ - 1) % 8
            runs.append(run)
        for run in runs:
            for x in run:
                body[y, x] = 0
            x0 = run[0] * K
            w = len(run) * K
            tips.append((y, x0, w))
    up_b = np.kron(body, np.ones((K, K), np.float32))
    field = ndi.gaussian_filter(up_b, 3.4, mode=("nearest", "wrap"))
    rock = (field > 0.46) & ~slab

    tim = Image.new("L", (R, R), 0)
    td = ImageDraw.Draw(tim)
    for (ty, tx0, tw) in tips:
        top = ty * K - 6
        cxp = tx0 + tw / 2 + rng.uniform(-2, 2)
        ln = K + 10 + 4 * (tw // K)
        for off in (-R, 0, R):
            td.polygon([(tx0 - 3 + off, top), (tx0 + tw + 3 + off, top), (tx0 + tw * 0.72 + off, top + ln * 0.6),
                        (cxp + off, top + ln), (tx0 + tw * 0.28 + off, top + ln * 0.6)], fill=255)
    rock |= (np.asarray(tim) > 127) & ~slab
    mask = (slab | rock).astype(np.float32)

    # slab: two cut-stone blocks per tile, opaque dark mortar joints
    jxs = [int(rng.integers(-2, 3)), 64 + int(rng.integers(-2, 3))]
    jd = np.min([np.abs(((XX - j + 64) % R) - 64) for j in jxs], axis=0)
    mortar = slab & (jd < 2.0)
    block = (slab & ~mortar).astype(np.float32)
    bx, by = rim(block, 3.5)
    bid = (((XX - jxs[0]) % R) >= (jxs[1] - jxs[0])).astype(int)
    btone = np.array([rng.uniform(0.94, 1.06), rng.uniform(0.94, 1.06)])[bid]
    _, sedge, _, sfx, sfy, stone = facets(20, 90 + cav, 0.12, 0.08)
    slab_c = ink_c * 0.96
    base_s = slab_c * (btone * stone + 0.07 * g1)[..., None]
    pits = (G.noise((R, R), 1.0, 91 + cav) > 0.62) & slab
    base_s *= (1 - 0.28 * pits)[..., None]
    walk = np.clip(1 - YY / 4.5, 0, 1)
    base_s = base_s * (1 - walk[..., None]) + np.minimum(ink_c * 1.12 + 46, 255) * walk[..., None]
    rgb_s = shade(base_s, bx + sfx, by + sfy, spec=0.40, shin=40, amb=0.45)
    rgb_s[mortar] = ink_c * 0.30

    # rock underside: chunky facets with crisp creases, lit rims, occluded under the slab
    rk = rock.astype(np.float32)
    rx, ry = rim(rk, 4.0)
    _, cedge, _, fx, fy, tone = facets(14, 70 + cav, 0.50, 0.45)
    base_r = ink_c * 0.92 * (tone + 0.07 * g1)[..., None]
    base_r *= (1 - 0.38 * (cedge < 1.6))[..., None]
    base_r *= (1 - 0.40 * np.exp(-np.clip(YY - 32, 0, None) / 9.0))[..., None]
    base_r *= (1 + 0.22 * ((fx + fy) < -0.35))[..., None]
    rgb_r = shade(base_r, rx + fx, ry + fy + 0.15, spec=0.22, shin=22, amb=0.36)

    rgb = np.where(slab[..., None], rgb_s, rgb_r)
    return finish(rgb, mask)


def crumble(cav, attr, pix):
    ink, _, br = G.attr_cols(attr)
    ink_c = rich(ink, br)
    dusty = ink_c * 0.94 + np.array([150, 110, 80], np.float32) * 0.06
    up = bitmap_up(pix)
    bm = G.bits8(pix)
    g1 = grit(320 + cav, 1.0)

    # broken crust from Lo-Res rows 0-1: faithful outline, split into plates by cracks, plates sag
    top = up.copy()
    top[32:] = 0
    crust_m = ndi.gaussian_filter(top, 3.0, mode=("nearest", "wrap")) > 0.46
    rng = np.random.default_rng(300 + cav)
    # cracks: 3 jagged near-vertical cracks per tile
    crack = np.zeros((R, R), np.float32)
    plate = np.zeros((R, R), int)
    xs = np.sort((np.array([20, 62, 102]) + rng.integers(-4, 5, 3)) % R)
    for i, x0 in enumerate(xs):
        x = float(x0)
        for y in range(0, 40):
            x += rng.uniform(-1.6, 1.6)
            xi = int(round(x))
            for d in range(-2, 3):
                crack[y, (xi + d) % R] = 1
            plate[y, :] += (((XX[y] - xi) % R) < ((xs[(i + 1) % 3] - x0) % R)).astype(int) * 0
        xs[i] = x0
    # plate index from crack x positions (wrap-aware)
    lab, nlab = ndi.label(~(crack > 0) & crust_m)
    sag = np.array([0] + [((i * 5 + 2) % 9) for i in range(nlab)], np.float32)
    sag[0] = 0
    tilt = rng.uniform(-0.35, 0.35, nlab + 1)
    sh = np.zeros((R, R), np.float32)
    crust = np.zeros((R, R), bool)
    labs = np.zeros((R, R), int)
    for l in range(1, nlab + 1):
        m = lab == l
        s = int(sag[l])
        mm = np.zeros_like(m)
        mm[s:] = m[:R - s]
        crust |= mm
        labs[mm] = l
    cf = crust.astype(np.float32)
    cx_, cy_ = rim(cf, 3.5)
    _, cedge, _, fx, fy, tone = facets(12, 303 + cav, 0.40, 0.35)
    base_c = dusty * (tone + 0.11 * g1)[..., None]
    pores = G.noise((R, R), 1.0, 330 + cav) > 0.55
    base_c *= (1 - 0.30 * pores)[..., None]
    base_c *= (1 - 0.30 * (cedge < 1.4))[..., None]
    # pale broken top edge of each plate
    first = np.zeros((R, R), np.float32)
    for l in range(1, nlab + 1):
        m = labs == l
        if m.any():
            ys = np.argmax(m, axis=0)
            has = m.any(axis=0)
            for xcol in np.where(has)[0]:
                first[ys[xcol]:ys[xcol] + 4, xcol] = 1
    base_c = base_c * (1 - 0.40 * first[..., None]) + np.minimum(dusty * 1.25 + 30, 255) * (0.40 * first[..., None])
    rgb_c = shade(base_c, cx_ + fx + tilt[labs], cy_ + fy, spec=0.06, shin=14, amb=0.46)

    # loose rubble: one chunky faceted rock per original dot below the crust

    mim = Image.new("L", (R, R), 0)
    dd = ImageDraw.Draw(mim)
    for y in range(2, 8):
        for x in range(8):
            if bm[y, x]:
                cy, cx = y * K + 8 + rng.uniform(-1.5, 1.5), x * K + 8 + rng.uniform(-1.5, 1.5)
                r = 9.0 - (y - 2) * 0.5
                m = int(rng.integers(5, 8))
                angs = rng.uniform(0, 2 * np.pi) + np.linspace(0, 2 * np.pi, m, endpoint=False) + rng.uniform(-0.3, 0.3, m)
                rad = r * rng.uniform(0.80, 1.10, m)
                vy, vx = cy + rad * np.sin(angs), cx + rad * np.cos(angs)
                for off in (-R, 0, R):
                    dd.polygon(list(zip(vx + off, vy)), fill=255)
    peb = (np.asarray(mim) > 127) & ~crust
    pf = peb.astype(np.float32)
    px_, py_ = rim(pf, 4.0)
    _, pedge, _, pfx, pfy, ptone = facets(7, 340 + cav, 0.55, 0.50)
    base_p = dusty * 0.98 * (ptone + 0.08 * g1)[..., None]
    base_p *= (1 - 0.30 * (pedge < 1.2))[..., None]
    rgb_p = shade(base_p, px_ + pfx, py_ + pfy, spec=0.14, shin=16, amb=0.42)

    alpha = (crust | peb).astype(np.float32)
    rgb = np.where(crust[..., None], rgb_c, rgb_p)
    return finish(rgb, alpha)
