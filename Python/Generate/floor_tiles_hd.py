"""Crisp Hi-Res solid & crumbling floor tiles for the caverns that share the standard Lo-Res floor design.

Solid floor : a walkway of cut-stone blocks (Lo-Res rows 0-1) with mortar joints and a bright walking edge,
              over a faceted rock underside that keeps the original drip outline (and its holes); each drip
              that ends the pattern tapers to a point.
Crumble     : the same colour family (non-bright ink as in the original), the top crust split by cracks into
              sagging plates, plus one faceted loose rock per original dot.
Caverns with their own Lo-Res floor patterns (see SPECIAL at the end):
  C02 riveted steel girder with a tube lattice (crumble: rusted, cracked, sagging), C05 riveted deck on bevelled
  posts and rail, C12 truss with diagonal tube braces, C13 deck on a column with a diagonal brace,
  C09 mossy branch with a hanging root (crumble: rotten splintered wood), C13 crumble: broken sagging rock.
  C05 and C12 crumbles use the standard crumble pattern, so they get crumble(). C14 keeps the older treatment.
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
EXCLUDED_CAVERNS = {14}   # still on the older smooth treatment
# Caverns whose crumbling floor is drawn in the solid floor's colour (originals mismatch, which looked odd in Hi-Res)
CRUMB_USES_FLOOR_COLOUR = {4, 9, 12, 13}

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


# =================================================================================================
# Individual floor designs for caverns with their own Lo-Res floor patterns
# =================================================================================================
def smooth_mask(pix, sigma, th=0.46, rows=None):
    """Bitmap upscaled and smoothed (wraps horizontally) -> crisp boolean silhouette."""
    up = bitmap_up(pix)
    if rows is not None:
        keep = np.zeros(8, bool)
        keep[rows[0]:rows[1]] = True
        up = up * np.repeat(keep, K)[:, None]
    if sigma <= 0:
        return up > 0.5
    return ndi.gaussian_filter(up, sigma, mode=("nearest", "wrap")) > th


def slope_normals(h, k):
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
    gy = np.gradient(h, axis=0)
    return -gx * k, -gy * k


def tube_height(mask, w):
    """Round (cylindrical) cross-section from the distance to the silhouette edge."""
    t = np.clip(edt_wrapx(mask) / w, 0, 1)
    return np.sqrt(1 - (1 - t) ** 2)


def beam_height(mask, w):
    """Flat-topped bar with a rounded bevel of width w."""
    t = np.clip(edt_wrapx(mask) / w, 0, 1)
    return t * t * (3 - 2 * t)


def brushed(seed):
    """Fine horizontal brushed-metal streaks."""
    n = np.random.default_rng(seed).normal(0, 1, (R, R))
    n = ndi.gaussian_filter(n, (0.7, 12), mode="wrap")
    return n / (np.abs(n).max() + 1e-6)


def rivets(mask, y, xs, r=5.0):
    """Dome-head rivets (height 0..1) at (x, y) positions, only where they sit on the mask."""
    h = np.zeros((R, R), np.float32)
    for x in xs:
        dx = ((XX - x + 64) % R) - 64
        d = np.hypot(dx, YY - y) / r
        h = np.maximum(h, np.sqrt(np.clip(1 - d * d, 0, 1)))
    return h * mask


def jagged_cracks(rng, xs, y0, y1, width=2):
    crack = np.zeros((R, R), bool)
    for x0 in xs:
        x = float(x0)
        for y in range(y0, y1):
            x += rng.uniform(-1.8, 1.8)
            for d in range(-width, width + 1):
                crack[y, int(round(x + d)) % R] = True
    return crack


def sag_pieces(mask, rng, max_sag):
    """Split mask into connected pieces and drop each by a different amount -> (mask, label map)."""
    lab, n = ndi.label(mask)
    out = np.zeros_like(mask)
    labs = np.zeros((R, R), int)
    for i in range(1, n + 1):
        s = int(rng.integers(0, max_sag + 1)) if i > 1 else int(rng.integers(0, max(1, max_sag // 2) + 1))
        m = lab == i
        mm = np.zeros_like(m)
        mm[s:] = m[:R - s]
        out |= mm
        labs[mm] = i
    return out, labs


RUST = np.array([150, 78, 40], np.float32)


def metal_floor(cav, attr, pix, plates, profile="tube", bright=True, broken=False, tube_w=8.0):
    """Steel girder floors: riveted deck / flange plates (Lo-Res rows in `plates`) joined by the original
    lattice / braces / posts as round tubes or bevelled bars. broken=True: rusted, cracked and sagging."""
    ink, _, br = G.attr_cols(attr)
    metal = rich(ink, bright or br)
    rng = np.random.default_rng(500 + cav * 7 + broken)

    plate = np.zeros((R, R), bool)
    for r0, r1 in plates:
        plate |= smooth_mask(pix, 1.2, 0.5, rows=(r0, r1))
    struct = smooth_mask(pix, 3.4, 0.42) & ~plate
    if broken:
        # cracks split the plates into pieces that sag; the (already broken) lattice keeps its place
        xs = (np.array([30, 92]) + rng.integers(-6, 7, 2)) % R
        crack = jagged_cracks(rng, xs, 0, R, width=2) & plate
        plate, _ = sag_pieces(plate & ~crack, rng, 6)
        struct &= ~plate
        struct = ndi.binary_opening(struct, iterations=2)

    # heights: bevelled plates with seams and rivets, struts as tubes or bars
    seam = plate & (np.minimum(np.abs(((XX - 0 + 64) % R) - 64), np.abs(((XX - 64 + 64) % R) - 64)) < 1.5)
    pl = plate & ~seam
    h_plate = beam_height(pl, 5.0)
    rv = np.zeros((R, R), np.float32)
    for r0, r1 in plates:
        rv = np.maximum(rv, rivets(pl, (r0 + r1) * K / 2.0, [16, 48, 80, 112]))
    h_plate = h_plate + 0.55 * rv
    h_struct = (tube_height(struct, tube_w) if profile == "tube" else beam_height(struct, 5.0)) * 0.9
    h = np.where(plate, h_plate, h_struct)
    nx, ny = slope_normals(h, 6.0)

    br_n = brushed(600 + cav)
    g1 = grit(610 + cav, 1.0)
    base = metal[None, None] * np.ones((R, R, 1), np.float32)
    base *= (1.0 + 0.10 * br_n + 0.04 * g1)[..., None]
    base = np.where(plate[..., None], base * 1.02, base * 0.86)
    # struts darker right under the plates (ambient occlusion)
    occ = ndi.gaussian_filter(plate.astype(np.float32), 5.0, mode=("nearest", "wrap"))
    base *= (1.0 - 0.45 * occ * struct)[..., None]
    base[seam] = metal * 0.35
    top = plate & (YY < 5)
    base[top] = np.minimum(metal * 1.15 + 50, 255)
    spec, shin = 0.60, 36.0
    if broken:
        rmask = np.clip(G.noise((R, R), 2.5, 620 + cav) * 1.8 + 0.2, 0, 1)
        base = base * (1 - 0.65 * rmask[..., None]) + RUST * (0.65 * rmask[..., None]) * (1 + 0.15 * g1)[..., None]
        pits = G.noise((R, R), 0.9, 630 + cav) > 0.55
        base *= (1 - 0.30 * pits)[..., None]
        spec, shin = 0.22, 18.0
    rgb = shade(base, nx, ny, spec=spec, shin=shin, amb=0.42)
    alpha = (plate | struct).astype(np.float32)
    return finish(rgb, alpha)


def branch_floor(cav, attr, pix):
    """Endorian Forest: a mossy branch (Lo-Res rows 0-2, knot hole included) with a root / vine hanging from it."""
    ink, _, br = G.attr_cols(attr)
    leaf = rich(ink, True)
    bark = leaf * 0.25 + np.array([132, 88, 50], np.float32) * 0.75
    m = smooth_mask(pix, 3.2, 0.44)
    h = tube_height(m, 11.0)
    g1 = grit(700 + cav, 1.0)
    wob = G.noise((R, R), 4.0, 701 + cav)
    on_log = YY < 3 * K + 4
    grain = np.where(on_log, np.sin(YY * 1.25 + 5 * wob), np.sin(XX * 1.4 + 5 * wob))
    h = h + 0.06 * grain
    nx, ny = slope_normals(h, 9.0)
    base = bark[None, None] * (1.0 + 0.16 * grain + 0.08 * g1)[..., None]
    # moss on upward-facing surfaces and in tufts along the top
    up = np.clip(-ny * 0.6 + 0.2, 0, 1)
    tuft = np.clip(G.noise((R, R), 1.6, 702 + cav) * 2.0 + 0.3, 0, 1)
    moss_amt = np.clip(up * 1.4 * tuft + (YY < 10) * 0.8 * tuft, 0, 1) * on_log
    moss_amt += (G.noise((R, R), 2.0, 703 + cav) > 0.45) * (~on_log) * 0.7
    moss = leaf[None, None] * (0.95 + 0.25 * g1)[..., None]
    base = base * (1 - moss_amt[..., None]) + moss * moss_amt[..., None]
    rgb = shade(base, nx, ny, spec=0.22, shin=18.0, amb=0.48)
    return finish(rgb, m.astype(np.float32))


def chunky_crumble(cav, attr, pix, material="rock"):
    """Generic crumbling floor for non-standard patterns: the original silhouette broken by cracks into
    chunks that sag at different heights. material 'rock' (dusty stone) or 'wood' (rotten, splintered)."""
    ink, _, br = G.attr_cols(attr)
    col = rich(ink, br)
    rng = np.random.default_rng(800 + cav)
    m = smooth_mask(pix, 2.8, 0.46)
    xs = (np.array([18, 58, 98]) + rng.integers(-6, 7, 3)) % R
    crack = jagged_cracks(rng, xs, 0, R, width=2)
    pieces, labs = sag_pieces(m & ~crack, rng, 7)
    pieces = ndi.binary_opening(pieces, iterations=2)
    g1 = grit(810 + cav, 1.0)
    cx_, cy_ = rim(pieces.astype(np.float32), 3.5)
    _, fedge, _, fx, fy, tone = facets(16, 820 + cav, 0.35, 0.30)
    tone = 0.94 + (tone - 0.98) * 0.5
    if material == "wood":
        # same bark as the solid branch, with patchy moss, so it reads as the same branch rotting away
        base_c = col * 0.25 + np.array([132, 88, 50], np.float32) * 0.75
        grain = np.sin(YY * 1.3 + 5 * G.noise((R, R), 4.0, 830 + cav))
        base = base_c[None, None] * (tone + 0.15 * grain + 0.10 * g1)[..., None]
        moss = np.clip((G.noise((R, R), 1.8, 831 + cav) - 0.25) * 2.0, 0, 1) * (YY < 2 * K)
        base = base * (1 - 0.5 * moss[..., None]) + (col * 0.9)[None, None] * (0.5 * moss[..., None])
        fx, fy = fx * 0.5, fy * 0.5
    else:
        base_c = col * 0.94 + np.array([150, 110, 80], np.float32) * 0.06
        base = base_c[None, None] * (tone + 0.08 * g1)[..., None]
        base *= (1 - 0.25 * (fedge < 1.4))[..., None]
    pores = G.noise((R, R), 1.0, 840 + cav) > 0.62
    base *= (1 - 0.22 * pores)[..., None]
    rgb = shade(base, cx_ + fx, cy_ + fy, spec=0.06, shin=14, amb=0.46)
    return finish(rgb, pieces.astype(np.float32))


# (cavern, 'FLOOR' | 'CRUMB') -> renderer for the caverns with their own Lo-Res floor designs.
# Caverns not listed here but sharing the standard patterns use solid() / crumble().
SPECIAL = {
    (2, "FLOOR"): lambda c, a, p: metal_floor(c, a, p, plates=[(0, 2), (6, 7)], profile="tube"),
    (2, "CRUMB"): lambda c, a, p: metal_floor(c, a, p, plates=[(0, 2), (6, 7)], profile="tube", bright=False,
                                              broken=True),
    (5, "FLOOR"): lambda c, a, p: metal_floor(c, a, p, plates=[(0, 2)], profile="beam"),
    (9, "FLOOR"): branch_floor,
    (9, "CRUMB"): lambda c, a, p: chunky_crumble(c, a, p, "wood"),
    (12, "FLOOR"): lambda c, a, p: metal_floor(c, a, p, plates=[(0, 2), (6, 8)], profile="tube", tube_w=7.0),
    (13, "FLOOR"): lambda c, a, p: metal_floor(c, a, p, plates=[(0, 2)], profile="beam"),
    (13, "CRUMB"): lambda c, a, p: chunky_crumble(c, a, p, "rock"),
}
