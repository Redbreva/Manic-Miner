"""Generate 3D Phong-shaded (64x64) Hi-Res guardian sprites that follow the original Lo-Res designs:

1. C13-SKYLAB-0..7   : Silver Skylab space station (solar wing, workshop drum, X-shaped telescope-mount
                       solar arrays). Frame 0 = falling intact, frames 1..7 = shattering into a debris heap.
2. C17-VGUARD-0..3   : Pulsing purple jellyfish with frilled bell, oral arms and waving tentacles.
3. C18-HGUARD-0..7   : Yellow ice-resurfacing machine (snow tank, driver, rotating wheels, rear conditioner).
4. C15-HGUARD-0..7   : Green scorpion with curled segmented tail, chequered stinger bulb and walking legs.
5. C03-HGUARD-0..7   : Grey seal balancing a spinning red / white / yellow beach ball on its nose.
6. C18-VGUARD-0..3   : Rotating yellow / orange segmented ball.
7. C17-HGUARD-0..7   : Big glossy green striped ball that rolls and bounces.

HGUARD frames 0..3 face right, 4..7 face left (re-rendered, not mirrored, so the light stays top-left).
"""

from __future__ import annotations

import math
import os
from typing import Callable, Sequence

import numpy as np
from PIL import Image

S = 256
Color = tuple[float, float, float]
ColorFn = Callable[[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray], np.ndarray]


class Canvas:
    """Tiny z-buffered Phong rasteriser working in a 256x256 space (y down), downsampled to 64x64."""

    def __init__(self, flip: bool = False, seed: int = 1303) -> None:
        self.flip = flip
        yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
        self.xx, self.yy = xx + 0.5, yy + 0.5
        l = np.array([-0.36, -0.46, 0.81]); l /= np.linalg.norm(l)
        h = l + np.array([0.0, 0.0, 1.0]); h /= np.linalg.norm(h)
        self.l, self.h = l, h
        self.zbuf = np.full((S, S), -1e9, dtype=np.float32)
        self.rgb = np.zeros((S, S, 3), dtype=np.float32)
        self.alpha = np.zeros((S, S), dtype=np.float32)
        self.noise = np.random.default_rng(seed).normal(0.0, 1.0, (S, S)).astype(np.float32)

    # -- helpers ---------------------------------------------------------------------------------
    def X(self, x: float) -> float:
        return S - x if self.flip else x

    def _write(self, my, mx, nx, ny, nz, z, edge, col, spec=0.5, shin=30.0, tex=0.02,
               bevel_dark=0.5, bevel_w=0.12, emissive=0.0) -> None:
        vis = z >= self.zbuf[my, mx]
        if not np.any(vis):
            return
        my, mx, nx, ny, nz, z, edge = my[vis], mx[vis], nx[vis], ny[vis], nz[vis], z[vis], edge[vis]
        l, h = self.l, self.h
        ndl = np.maximum(0.0, nx * l[0] + ny * l[1] + nz * l[2])
        ndh = np.maximum(0.0, nx * h[0] + ny * h[1] + nz * h[2])
        sp = (ndh ** shin) * spec
        rim = ((1.0 - np.clip(nz, 0, 1)) ** 2.4) * 0.2
        bevel = np.clip((bevel_w - edge) / bevel_w, 0.0, 1.0)
        shade = (0.30 + 0.70 * ndl + rim + self.noise[my, mx] * tex) * (1.0 - bevel_dark * bevel)
        shade = shade * (1.0 - emissive) + emissive
        sp = sp * (1.0 - bevel)
        if callable(col):
            fx = (S - self.xx[my, mx]) if self.flip else self.xx[my, mx]
            base = col(fx, self.yy[my, mx], -nx if self.flip else nx, ny, nz)
        else:
            base = np.broadcast_to(np.array(col, dtype=np.float32), (len(my), 3))
        self.rgb[my, mx] = np.clip(base * shade[:, None] + 255.0 * sp[:, None], 0.0, 255.0)
        self.zbuf[my, mx] = z
        self.alpha[my, mx] = np.maximum(self.alpha[my, mx], np.clip(edge * 22.0, 0.0, 1.0))

    # -- primitives ------------------------------------------------------------------------------
    def ellipsoid(self, cx, cy, cz, rx, ry, rz, col, power=2.0, tilt=0.0, ymax=None, ymin=None, **kw) -> None:
        cx = self.X(cx)
        tilt = -tilt if self.flip else tilt
        dx0, dy0 = self.xx - cx, self.yy - cy
        ca, sa = math.cos(tilt), math.sin(tilt)
        dx = (dx0 * ca + dy0 * sa) / rx
        dy = (-dx0 * sa + dy0 * ca) / ry
        rp = np.abs(dx) ** power + np.abs(dy) ** power
        mask = rp <= 1.0
        if ymax is not None:
            mask &= self.yy <= ymax
        if ymin is not None:
            mask &= self.yy >= ymin
        if not np.any(mask):
            return
        my, mx = np.where(mask)
        r = rp[my, mx]
        ddx, ddy = dx[my, mx], dy[my, mx]
        nz = np.sqrt(np.maximum(0.0, 1.0 - r ** (2.0 / power)))
        nx = np.sign(ddx) * np.abs(ddx) ** (power - 1.0)
        ny = np.sign(ddy) * np.abs(ddy) ** (power - 1.0)
        nx, ny = nx * ca - ny * sa, nx * sa + ny * ca
        nx, ny = nx * (rz / rx), ny * (rz / ry)
        n = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
        self._write(my, mx, nx / n, ny / n, nz / n, cz + rz * nz, 1.0 - r ** (1.0 / power), col, **kw)

    def capsule(self, x0, y0, x1, y1, cz, r0, r1=None, col=(200, 200, 200), rz=None, caps=True, **kw) -> None:
        r1 = r0 if r1 is None else r1
        x0, x1 = self.X(x0), self.X(x1)
        vx, vy = x1 - x0, y1 - y0
        L2 = max(1e-4, vx * vx + vy * vy)
        traw = ((self.xx - x0) * vx + (self.yy - y0) * vy) / L2
        t = np.clip(traw, 0.0, 1.0)
        rad = r0 + (r1 - r0) * t
        dx = (self.xx - (x0 + t * vx)) / rad
        dy = (self.yy - (y0 + t * vy)) / rad
        r2 = dx * dx + dy * dy
        mask = r2 <= 1.0
        if not caps:
            mask &= (traw >= 0.0) & (traw <= 1.0)
        if not np.any(mask):
            return
        my, mx = np.where(mask)
        d2 = r2[my, mx]
        nz = np.sqrt(np.maximum(0.0, 1.0 - d2))
        nx, ny = dx[my, mx], dy[my, mx]
        zr = rad[my, mx] if rz is None else rz
        edge = 1.0 - np.sqrt(d2)
        if not caps:
            L = math.sqrt(L2)
            tv = traw[my, mx]
            edge = np.minimum(edge, np.minimum(tv, 1.0 - tv) * L / 6.0)
        self._write(my, mx, nx, ny, nz, cz + zr * nz, edge, col, **kw)

    def chain(self, pts: Sequence[tuple[float, float]], cz, r0, r1, col, **kw) -> None:
        n = len(pts) - 1
        for i in range(n):
            ra = r0 + (r1 - r0) * i / n
            rb = r0 + (r1 - r0) * (i + 1) / n
            self.capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], cz, ra, rb, col, **kw)

    def slab(self, pts: Sequence[tuple[float, float]], cz, col, bevel=6.0, height=6.0, **kw) -> None:
        """Flat convex panel with a rounded bevel along its edges."""
        P = [(self.X(x), y) for x, y in pts]
        area = sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P)))
        if area < 0:
            P = P[::-1]
        dists, outs = [], []
        for i in range(len(P)):
            ax, ay = P[i]
            bx, by = P[(i + 1) % len(P)]
            ex, ey = bx - ax, by - ay
            el = math.hypot(ex, ey) + 1e-6
            inx, iny = -ey / el, ex / el  # inward normal for CCW (y-down => clockwise visually)
            dists.append((self.xx - ax) * inx + (self.yy - ay) * iny)
            outs.append((-inx, -iny))
        D = np.stack(dists)
        if np.mean(D.min(axis=0) >= 0) == 0:
            D = -D
            outs = [(-a, -b) for a, b in outs]
        dmin = D.min(axis=0)
        mask = dmin >= 0
        if not np.any(mask):
            return
        my, mx = np.where(mask)
        d = dmin[my, mx]
        idx = D[:, my, mx].argmin(axis=0)
        ox = np.array([o[0] for o in outs])[idx]
        oy = np.array([o[1] for o in outs])[idx]
        k = np.clip(1.0 - d / bevel, 0.0, 1.0)
        nx, ny = ox * k * 1.2, oy * k * 1.2
        nz = np.ones_like(d)
        n = np.sqrt(nx * nx + ny * ny + nz * nz)
        z = cz + height * (1.0 - k * k)
        self._write(my, mx, nx / n, ny / n, nz / n, z, np.clip(d / (bevel * 4.0), 0, 1), col,
                    bevel_w=0.25, **kw)

    def rect(self, x0, y0, x1, y1, cz, col, angle=0.0, cx=None, cy=None, **kw) -> None:
        cx = (x0 + x1) / 2 if cx is None else cx
        cy = (y0 + y1) / 2 if cy is None else cy
        ca, sa = math.cos(angle), math.sin(angle)
        pts = []
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            dx, dy = x - cx, y - cy
            pts.append((cx + dx * ca - dy * sa, cy + dx * sa + dy * ca))
        self.slab(pts, cz, col, **kw)

    def sphere_tex(self, cx, cy, cz, r, rot: np.ndarray, pattern: Callable[[np.ndarray], np.ndarray], **kw) -> None:
        """Sphere whose colour comes from pattern(p) with p = object-space unit vector (N x 3)."""
        flip = self.flip

        def col(fx, fy, nx, ny, nz):
            # nx is already un-mirrored by _write, so the texture keeps its handedness when flipped
            n = np.stack([nx, ny, nz], axis=1)
            return pattern(n @ rot)

        self.ellipsoid(cx, cy, cz, r, r, r, col, **kw)
        _ = flip

    def image(self) -> Image.Image:
        rgba = np.zeros((S, S, 4), dtype=np.uint8)
        rgba[..., :3] = np.clip(self.rgb, 0, 255).astype(np.uint8)
        rgba[..., 3] = np.clip(self.alpha * 255.0, 0, 255).astype(np.uint8)
        return Image.fromarray(rgba, "RGBA")


def downsample(img: Image.Image) -> Image.Image:
    """Premultiplied-alpha LANCZOS downsample 256 -> 64 (avoids dark fringes)."""
    a = np.asarray(img).astype(np.float32) / 255.0
    pm = a.copy()
    pm[..., :3] *= pm[..., 3:4]
    chans = [Image.fromarray((pm[..., c] * 255).astype(np.uint8)).resize((64, 64), Image.Resampling.LANCZOS)
             for c in range(4)]
    out = np.stack([np.asarray(c).astype(np.float32) / 255.0 for c in chans], axis=-1)
    al = np.clip(out[..., 3:4], 1e-4, 1.0)
    out[..., :3] = np.where(out[..., 3:4] > 1e-3, out[..., :3] / al, 0.0)
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8), "RGBA")


def rot_x(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], dtype=np.float32)


def rot_y(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], dtype=np.float32)


def rot_z(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], dtype=np.float32)


def mix(a, b, t):
    t = np.asarray(t, dtype=np.float32)[..., None]
    return np.array(a, dtype=np.float32) * (1 - t) + np.array(b, dtype=np.float32) * t


# =================================================================================================
# 1. C13-SKYLAB: silver space station + shatter sequence
# =================================================================================================
def _panel_grid(base: Color, line: Color, cell: float, angle: float = 0.0) -> ColorFn:
    ca, sa = math.cos(angle), math.sin(angle)

    def f(x, y, nx, ny, nz):
        u = (x * ca + y * sa) / cell
        v = (-x * sa + y * ca) / cell
        g = np.minimum(np.abs(u - np.round(u)), np.abs(v - np.round(v)))
        t = np.clip((0.12 - g) / 0.06, 0, 1)
        sheen = np.clip(0.5 + 0.5 * np.sin((x + y) * 0.05), 0, 1) * 0.15
        return mix(base, line, t) * (1.0 + sheen[:, None])

    return f


def render_skylab_intact() -> Image.Image:
    c = Canvas(seed=1313)
    silver = (205.0, 210.0, 218.0)
    steel = (150.0, 156.0, 166.0)
    dark = (70.0, 76.0, 88.0)
    panel = _panel_grid((176.0, 186.0, 204.0), (92.0, 100.0, 118.0), 13.0)

    # Rear (far-side) X arrays of the telescope mount, peeking above the hub
    for ang in (-0.62, 0.62):
        c.rect(118, 100, 138, 196, 2.0, _panel_grid((150, 160, 178), (80, 88, 104), 12.0, ang),
               angle=ang, cx=128, cy=196, bevel=4.0, spec=0.35)
    # Main workshop drum (vertical cylinder) with ribbed bands
    def drum(x, y, nx, ny, nz):
        band = (np.abs(((y - 52) % 26) - 13) < 1.8).astype(np.float32)
        return mix(silver, steel, band * 0.8)
    c.capsule(128, 34, 128, 150, 20.0, 40.0, None, drum, caps=False, spec=0.75, shin=40.0, bevel_dark=0.55)
    # Gold-ish micrometeoroid shield seam & portholes (kept subtle for silver theme)
    for wy in (70, 118):
        c.ellipsoid(112, wy, 62.0, 5.0, 5.0, 3.0, (40, 70, 110), spec=0.9, shin=60.0, bevel_dark=0.3)
    c.capsule(128, 150, 128, 172, 16.0, 26.0, None, steel, caps=False, spec=0.6)
    # Main solar wing across the top
    c.capsule(20, 26, 236, 26, 30.0, 4.0, None, dark, spec=0.4)
    c.rect(10, 12, 106, 40, 36.0, panel, bevel=4.0, spec=0.55)
    c.rect(150, 12, 246, 40, 36.0, panel, bevel=4.0, spec=0.55)
    c.ellipsoid(128, 26, 58.0, 26.0, 16.0, 12.0, silver, power=3.2, spec=0.7)
    # Telescope-mount hub
    c.ellipsoid(128, 192, 40.0, 26.0, 22.0, 18.0, silver, power=3.0, spec=0.8, shin=44.0)
    c.ellipsoid(128, 192, 56.0, 10.0, 10.0, 6.0, dark, spec=0.9, shin=60.0, bevel_dark=0.2)
    # Front X arrays hanging below the hub
    for ang in (0.62, -0.62):
        c.rect(117, 192, 139, 268, 30.0, _panel_grid((186, 196, 214), (92, 100, 118), 12.0, ang),
               angle=ang, cx=128, cy=192, bevel=4.0, spec=0.55)
    return c.image()


def skylab_frames() -> list[Image.Image]:
    base = render_skylab_intact()
    arr = np.asarray(base).astype(np.float32)
    alpha = arr[..., 3] > 8
    rng = np.random.default_rng(1983)
    ys, xs = np.where(alpha)
    pick = rng.choice(len(xs), 70, replace=False)
    seeds = np.stack([xs[pick], ys[pick]], axis=1).astype(np.float32)
    yy, xx = np.mgrid[0:S, 0:S]
    d = (xx[None] - seeds[:, 0, None, None]) ** 2 + (yy[None] - seeds[:, 1, None, None]) ** 2
    label = d.argmin(axis=0)

    frags = []
    for i in range(len(seeds)):
        m = (label == i) & alpha
        if m.sum() < 6:
            continue
        fy, fx = np.where(m)
        x0, x1, y0, y1 = fx.min(), fx.max() + 1, fy.min(), fy.max() + 1
        piece = arr[y0:y1, x0:x1].copy()
        piece[..., 3] *= m[y0:y1, x0:x1]
        cxp, cyp = fx.mean(), fy.mean()
        spread = (cxp - 128.0) * rng.uniform(0.25, 0.7) + rng.normal(0, 14)
        frags.append(dict(
            img=Image.fromarray(piece.astype(np.uint8), "RGBA"), cx=cxp, cy=cyp,
            ex=float(np.clip(128.0 + (cxp - 128.0) * 0.45 + spread * 0.5, 24, 232)),
            ey=250.0 - rng.uniform(4, 30),
            rot=rng.uniform(-150, 150), keep=rng.uniform(0, 1), delay=(250.0 - cyp) / 250.0,
        ))

    frames = [downsample(base)]
    for k in range(1, 8):
        t = k / 7.0
        PAD = 128
        canvas = Image.new("RGBA", (S + 2 * PAD, S + 2 * PAD), (0, 0, 0, 0))
        order = sorted(frags, key=lambda f: f["ey"])
        sparks = []
        for f in order:
            # Upper pieces start falling a little later -> the station collapses from the bottom up
            tt = np.clip((t - 0.25 * f["delay"] * (1 - t)) * 1.05, 0, 1)
            if f["keep"] < t * 0.55:
                continue
            e = tt ** 1.4
            px = f["cx"] + (f["ex"] - f["cx"]) * e
            py = f["cy"] + (f["ey"] - f["cy"]) * e
            sc = 1.0 - 0.55 * tt
            im = f["img"]
            w, h = im.size
            im = im.resize((max(1, int(w * sc)), max(1, int(h * sc))), Image.Resampling.BICUBIC)
            im = im.rotate(f["rot"] * tt, resample=Image.Resampling.BICUBIC, expand=True)
            a = np.asarray(im).astype(np.float32)
            a[..., :3] *= 1.0 - 0.38 * tt  # scorching
            im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
            ox = int(round(px - im.size[0] / 2)) + PAD
            oy = int(round(min(py, 252 - im.size[1] / 2) - im.size[1] / 2)) + PAD
            canvas.alpha_composite(im, (max(0, ox), max(0, oy)))
            if 2 <= k <= 4 and f["keep"] > 0.93:
                sparks.append((px, py))
        # Hot sparks during the break-up
        if sparks:
            sc_canvas = Canvas(seed=k)
            for sx, sy in sparks[:4]:
                rr = 6.0 - k
                sc_canvas.ellipsoid(sx + rng.normal(0, 8), sy - rng.uniform(4, 18), 0, rr, rr, rr,
                                    (255, 200, 120), emissive=0.6, spec=0.9, bevel_dark=0.0)
            canvas.alpha_composite(sc_canvas.image(), (PAD, PAD))
        canvas = canvas.crop((PAD, PAD, PAD + S, PAD + S))
        frames.append(downsample(canvas))
    return frames


# =================================================================================================
# 2. C17-VGUARD: purple jellyfish
# =================================================================================================
def jellyfish_frame(step: int) -> Image.Image:
    c = Canvas(seed=1717 + step)
    ph = step * math.pi / 2
    pulse = math.sin(ph)
    rx, ry, cy = 96.0 + 8.0 * pulse, 66.0 - 7.0 * pulse, 84.0 + 3.0 * pulse
    rim_y = cy + 6

    bell_top = (196.0, 112.0, 236.0)
    bell_low = (122.0, 44.0, 176.0)
    lilac = (232.0, 168.0, 250.0)
    tent = (186.0, 92.0, 226.0)
    arm = (214.0, 120.0, 236.0)

    # Tentacles (behind everything), waving with the pulse phase
    n_t = 9
    for i in range(n_t):
        x0 = 128 - rx * 0.86 + (2 * rx * 0.86) * i / (n_t - 1)
        length = 150 - abs(i - 4) * 9 - 10 * pulse
        pts = []
        for j in range(12):
            s = j / 11
            y = rim_y + s * length
            x = x0 + (x0 - 128) * 0.12 * s + 9.0 * s * math.sin(s * 5.0 + ph + i * 0.9)
            pts.append((x, min(y, 252)))
        c.chain(pts, -20.0 + (i % 2) * 4, 4.6, 2.2, tent, spec=0.6, shin=36.0, bevel_dark=0.35)

    # Bell underside (dark cavity)
    c.ellipsoid(128, rim_y, -6.0, rx * 0.94, 16.0, 6.0, (70.0, 22.0, 104.0), spec=0.2, bevel_dark=0.2)

    # Frilly oral arms
    for k, xo in enumerate((-22, 0, 22)):
        pts = []
        for j in range(10):
            s = j / 9
            pts.append((128 + xo + 0.5 * xo * s + 11 * s * math.sin(s * 4.2 + ph + k * 2.0), rim_y + 4 + s * (112 - 8 * pulse)))
        c.chain(pts, 4.0 + k, 12.0, 4.0, arm, spec=0.55, shin=30.0, bevel_dark=0.3, bevel_w=0.3)

    # Bell dome with radial ribs and gradient
    def bell(x, y, nx, ny, nz):
        tt = np.clip((y - (cy - ry)) / (ry + 6), 0, 1)
        base = mix(bell_top, bell_low, tt ** 1.3)
        ang = np.arctan2(x - 128.0, (cy + ry * 0.6) - y)
        rib = np.clip(1.0 - np.abs(np.sin(ang * 8.0)) / 0.18, 0, 1) * np.clip(tt * 1.5, 0, 1)
        return base * (1.0 - 0.22 * rib[:, None])
    c.ellipsoid(128, cy, 20.0, rx, ry, 46.0, bell, ymax=rim_y, spec=0.85, shin=46.0, bevel_dark=0.35)

    # Four horseshoe gonads glowing through the bell
    for gx in (-44, -15, 15, 44):
        gy = cy - 12 + abs(gx) * 0.18
        c.ellipsoid(128 + gx * (rx / 96), gy, 58.0, 12.0, 15.0, 6.0, lilac, spec=0.7, shin=40.0, bevel_dark=0.25)
        c.ellipsoid(128 + gx * (rx / 96), gy + 2, 63.0, 5.0, 8.0, 3.0, (150.0, 60.0, 200.0), spec=0.4, bevel_dark=0.1)

    # Scalloped frill around the rim
    n_s = 11
    for i in range(n_s):
        fx = 128 - rx + 8 + (2 * rx - 16) * i / (n_s - 1)
        c.ellipsoid(fx, rim_y + 2, 26.0, 11.0, 8.0 + 2 * (i % 2), 8.0, lilac, spec=0.6, shin=30.0, bevel_dark=0.4)
    return downsample(c.image())


# =================================================================================================
# 3. C18-HGUARD: yellow ice-resurfacing machine
# =================================================================================================
def zamboni_frame(step: int, left: bool) -> Image.Image:
    c = Canvas(flip=left, seed=1818)
    bob = (1.5 if step % 2 else 0.0)
    yellow = (246.0, 206.0, 40.0)
    yellow_d = (214.0, 160.0, 26.0)
    orange = (236.0, 112.0, 24.0)
    steel = (150.0, 158.0, 170.0)
    tyre = (34.0, 36.0, 42.0)
    glass = (60.0, 110.0, 150.0)
    ice = (196.0, 236.0, 252.0)

    # Ice sheen left behind the conditioner
    c.capsule(2, 247, 46, 247, -10.0, 4.0, None, ice, spec=0.9, shin=60.0, bevel_dark=0.2)
    # Rear conditioner / squeegee
    c.rect(8, 192 + bob, 44, 238, 6.0, steel, bevel=5.0, spec=0.6)
    c.rect(4, 236, 46, 246, 10.0, (52.0, 56.0, 64.0), bevel=3.0, spec=0.3)

    # Snow tank with slanted front, darker lid rim and side stripe
    def tank(x, y, nx, ny, nz):
        stripe = ((y > 118 + bob) & (y < 132 + bob)).astype(np.float32)
        return mix(yellow, orange, stripe)
    c.slab([(38, 30 + bob), (164, 30 + bob), (204, 160 + bob), (38, 160 + bob)], 10.0, tank,
           bevel=9.0, height=10.0, spec=0.55, shin=28.0)
    c.slab([(34, 24 + bob), (168, 24 + bob), (170, 38 + bob), (34, 38 + bob)], 22.0, yellow_d, bevel=5.0, spec=0.5)
    # Tank vents
    for vx in (60, 86, 112):
        c.rect(vx, 54 + bob, vx + 16, 100 + bob, 26.0, yellow_d, bevel=4.0, height=2.0, spec=0.3)

    # Snow being thrown into the tank
    rng = np.random.default_rng(step)
    for _ in range(5):
        sx, sy = rng.uniform(50, 150), 16 + bob - rng.uniform(0, 12)
        c.ellipsoid(sx, sy, 30.0, 5.0, 5.0, 5.0, (246, 250, 255), spec=0.5)

    # Chassis with orange stripe and headlight
    def chassis(x, y, nx, ny, nz):
        stripe = ((y > 180 + bob) & (y < 192 + bob)).astype(np.float32)
        return mix(yellow, orange, stripe)
    c.rect(26, 160 + bob, 234, 220 + bob, 28.0, chassis, bevel=9.0, height=10.0, spec=0.6, shin=30.0)
    c.ellipsoid(230, 176 + bob, 46.0, 7.0, 8.0, 5.0, (255, 250, 210), spec=1.0, shin=60.0, emissive=0.35, bevel_dark=0.2)

    # Driver: seat, body, head with red beanie, steering wheel
    c.rect(186, 120 + bob, 200, 166 + bob, 18.0, (60, 60, 70), bevel=4.0)
    c.capsule(204, 158 + bob, 208, 124 + bob, 30.0, 13.0, 12.0, (40.0, 90.0, 180.0), spec=0.4)
    c.ellipsoid(210, 104 + bob, 40.0, 13.0, 14.0, 12.0, (236.0, 190.0, 160.0), spec=0.3)
    c.ellipsoid(210, 96 + bob, 46.0, 14.0, 9.0, 10.0, (210.0, 40.0, 40.0), ymax=99 + bob, spec=0.5)
    c.capsule(232, 160 + bob, 236, 130 + bob, 24.0, 3.0, None, (52, 56, 64))
    c.capsule(212, 132 + bob, 234, 134 + bob, 44.0, 5.0, None, (40.0, 90.0, 180.0))
    c.ellipsoid(236, 130 + bob, 48.0, 4.0, 10.0, 4.0, (30, 32, 36), spec=0.6)
    # Windscreen post
    c.capsule(226, 160 + bob, 220, 86 + bob, 12.0, 3.0, None, steel, spec=0.6)
    c.slab([(222, 88 + bob), (240, 88 + bob), (240, 120 + bob), (226, 120 + bob)], 8.0, glass, bevel=3.0,
           spec=0.9, shin=60.0)

    # Wheels with rotating spokes
    ang = step * (math.pi / 6)
    for wx in (78.0, 186.0):
        c.ellipsoid(wx, 222, 50.0, 30.0, 30.0, 14.0, tyre, spec=0.25)
        c.ellipsoid(wx, 222, 62.0, 17.0, 17.0, 6.0, steel, spec=0.8, shin=44.0)
        for s in range(3):
            a = ang + s * math.pi / 3
            c.capsule(wx - math.cos(a) * 14, 222 - math.sin(a) * 14, wx + math.cos(a) * 14, 222 + math.sin(a) * 14,
                      68.0, 2.6, None, (70, 76, 88), spec=0.3)
        c.ellipsoid(wx, 222, 74.0, 5.0, 5.0, 4.0, orange, spec=0.9)
    return downsample(c.image())


# =================================================================================================
# 4. C15-HGUARD: green scorpion
# =================================================================================================
def _resample(pts, step):
    """Resample a polyline at roughly equal arc-length spacing; returns points and unit tangents."""
    out, tans = [], []
    seg = [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    lens = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in seg]
    total = sum(lens)
    n = max(2, int(round(total / step)))
    for k in range(n + 1):
        d = total * k / n
        for (a, b), L in zip(seg, lens):
            if d <= L or (a, b) == seg[-1]:
                t = min(1.0, d / max(L, 1e-6))
                out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
                tans.append(((b[0] - a[0]) / L, (b[1] - a[1]) / L))
                break
            d -= L
    return out, tans


def scorpion_frame(step: int, left: bool) -> Image.Image:
    c = Canvas(flip=left, seed=1515)
    ph = step * math.pi / 2
    green = (74.0, 192.0, 62.0)
    green_d = (34.0, 110.0, 34.0)
    green_l = (156.0, 232.0, 100.0)
    barb = (58.0, 38.0, 22.0)

    def checker(x, y, nx, ny, nz):
        k = ((np.floor(x / 8) + np.floor(y / 8)) % 2).astype(np.float32)
        return mix(green_l, (44.0, 146.0, 44.0), k)

    ox = -6.0  # shift whole body left so the claws stay on-canvas
    body_y = 198.0
    hips = (118.0, 136.0, 154.0, 170.0)
    knee_dx = (-18.0, -8.0, 6.0, 16.0)
    foot_dx = (-42.0, -20.0, 10.0, 34.0)

    def leg(i, near):
        sw = 9.0 * math.sin(ph + i * math.pi / 2 + (0.0 if near else math.pi))
        hx = hips[i] + ox + (0.0 if near else 8.0)
        hy = body_y + (8.0 if near else -2.0)
        knee = (hx + knee_dx[i] + sw * 0.3, 166.0 + (0 if near else 6))
        foot = (hx + foot_dx[i] + sw, 250.0 if near else 244.0)
        col = green if near else green_d
        z = 46.0 if near else -14.0
        c.chain([(hx, hy), knee], z, 8.0, 6.5, col, spec=0.55, bevel_dark=0.5)
        c.chain([knee, foot], z, 6.5, 3.2, col, spec=0.55, bevel_dark=0.5)

    def pincer(near):
        dz = 48.0 if near else -10.0
        dy = 0.0 if near else -14.0
        col = green if near else green_d
        lite = green_l if near else green
        sh = (196.0 + ox, 200.0 + dy)
        el = (204.0 + ox, 176.0 + dy)
        wr = (214.0 + ox, 166.0 + dy)
        c.chain([sh, el], dz, 8.0, 7.0, col, spec=0.55)
        c.chain([el, wr], dz, 7.0, 7.0, col, spec=0.55)
        c.ellipsoid(wr[0] + 10, wr[1] - 4, dz + 4, 20.0, 15.0, 13.0, lite, tilt=-0.35, spec=0.7, shin=36.0,
                    bevel_dark=0.6)
        op = 0.22 + 0.18 * math.sin(ph + (0 if near else 1.2))
        bx, by = wr[0] + 20, wr[1] - 10
        for a, r0 in ((-0.6 - op, 8.0), (-0.05 + op, 7.0)):
            c.capsule(bx, by, bx + 19 * math.cos(a), by + 19 * math.sin(a), dz + 8, r0, 2.4, lite, spec=0.6,
                      bevel_dark=0.6)

    # Far side legs & pincer
    for i in range(4):
        leg(i, near=False)
    pincer(near=False)

    # Abdomen (overlapping plates) and cephalothorax
    for i in range(5):
        sx = 74.0 + ox + i * 18.0
        c.ellipsoid(sx, body_y - 2, 10.0 + i, 20.0, 29.0, 20.0, green, power=2.2, spec=0.65, shin=34.0, bevel_dark=0.6)
    c.ellipsoid(182 + ox, body_y - 4, 20.0, 30.0, 24.0, 20.0, green, power=2.4, spec=0.7, shin=38.0, bevel_dark=0.5)
    for ex in (190, 200):
        c.ellipsoid(ex + ox, body_y - 24, 42.0, 4.0, 4.0, 3.0, (16, 26, 16), spec=1.0, shin=90.0, bevel_dark=0.0)

    # Tail: thick segmented curl rising over the back, swaying slightly while walking
    sway = 0.07 * math.sin(ph)
    bx0, by0 = 70.0 + ox, 188.0
    key = [(70, 188), (48, 162), (38, 128), (42, 94), (58, 64), (84, 42), (114, 30)]
    rot_pts = []
    for x, y in key:
        x += ox
        dx, dy = x - bx0, y - by0
        rot_pts.append((bx0 + dx * math.cos(sway) - dy * math.sin(sway), by0 + dx * math.sin(sway) + dy * math.cos(sway)))
    pts, tans = _resample(rot_pts, 20.0)
    n = len(pts)
    for k, ((x, y), (tx, ty)) in enumerate(zip(pts, tans)):
        r = 22.0 - 7.0 * k / max(1, n - 1)
        tilt = math.atan2(ty, tx)
        c.ellipsoid(x, y, 22.0 + k, 14.0, r, 15.0, green, tilt=tilt, spec=0.7, shin=40.0, bevel_dark=0.6)
    (ex_, ey_), (tx, ty) = pts[-1], tans[-1]
    # Chequered stinger bulb + curved barb
    sbx, sby = ex_ + tx * 22 + 4, ey_ + ty * 22 + 10
    c.ellipsoid(sbx, sby, 40.0, 25.0, 19.0, 17.0, checker, tilt=0.45, spec=0.7, shin=40.0)
    c.chain([(sbx + 18, sby + 12), (sbx + 28, sby + 26), (sbx + 25, sby + 42)], 44.0, 8.0, 2.2, barb,
            spec=0.8, shin=50.0)

    # Near side legs & pincer
    for i in range(4):
        leg(i, near=True)
    pincer(near=True)
    return downsample(c.image())


# =================================================================================================
# 5. C03-HGUARD: seal balancing a spinning beach ball
# =================================================================================================
def beach_ball(p: np.ndarray) -> np.ndarray:
    ang = np.arctan2(p[:, 2], p[:, 0])
    seg = np.floor((ang + math.pi) / (math.pi / 3)).astype(int) % 3
    pal = np.array([[226, 40, 40], [246, 246, 246], [250, 206, 40]], dtype=np.float32)
    col = pal[seg]
    cap = np.abs(p[:, 1]) > 0.88
    col[cap] = (246, 246, 246)
    return col


def seal_frame(step: int, left: bool) -> Image.Image:
    c = Canvas(flip=left, seed=303)
    ph = step * math.pi / 2
    grey = (98.0, 110.0, 126.0)
    grey_d = (66.0, 74.0, 88.0)
    belly = (156.0, 164.0, 176.0)

    def spotted(x, y, nx, ny, nz):
        sp = (np.sin(x * 0.21) * np.sin(y * 0.17 + x * 0.05) > 0.82).astype(np.float32)
        return mix(grey, grey_d, sp * 0.8)

    sway = 3.0 * math.sin(ph)
    hop = 3.0 * abs(math.sin(ph))

    # Rear flippers (tail) on the ground
    c.ellipsoid(44, 238 - hop, 0.0, 26.0, 9.0, 8.0, grey_d, tilt=0.35, spec=0.4)
    c.ellipsoid(56, 246 - hop, 10.0, 26.0, 8.0, 8.0, grey, tilt=-0.15, spec=0.5)
    # Lower body
    c.ellipsoid(108, 214 - hop, 20.0, 64.0, 36.0, 30.0, spotted, tilt=-0.15, spec=0.55, shin=30.0)
    c.ellipsoid(112, 218 - hop, 40.0, 50.0, 22.0, 14.0, belly, tilt=-0.1, spec=0.4, bevel_dark=0.3)
    # Chest & neck rising to the head
    c.ellipsoid(146 + sway * 0.4, 166 - hop, 30.0, 34.0, 50.0, 28.0, spotted, tilt=0.35, spec=0.55)
    c.ellipsoid(154 + sway * 0.4, 168 - hop, 48.0, 20.0, 36.0, 12.0, belly, tilt=0.35, spec=0.4, bevel_dark=0.3)
    hx, hy = 166 + sway * 0.8, 112 - hop
    c.ellipsoid(hx, hy, 36.0, 27.0, 25.0, 22.0, grey, tilt=0.6, spec=0.6, shin=34.0)
    # Snout pointing up, black nose
    nx_, ny_ = hx + 18 + sway * 0.2, hy - 32
    c.capsule(hx + 8, hy - 8, nx_, ny_, 46.0, 13.0, 9.0, grey, spec=0.6)
    c.ellipsoid(nx_ + 1, ny_ - 2, 56.0, 7.0, 6.0, 5.0, (24, 24, 28), spec=1.0, shin=70.0, bevel_dark=0.1)
    # Eye & whisker pads
    c.ellipsoid(hx - 4, hy - 8, 58.0, 5.0, 5.5, 4.0, (16, 16, 20), spec=1.0, shin=90.0, bevel_dark=0.0)
    c.ellipsoid(hx + 16, hy - 18, 60.0, 5.0, 5.0, 3.0, (130, 140, 154), spec=0.4)
    # Fore flipper (flapping)
    fa = 0.6 + 0.35 * math.sin(ph)
    c.ellipsoid(176 + sway * 0.3, 200 - hop, 58.0, 30.0, 10.0, 7.0, grey_d, tilt=fa, spec=0.5)

    # Spinning beach ball balanced on the nose
    bx, by, br = nx_ + 2 - sway * 0.6, ny_ - 36, 31.0
    rot = rot_x(0.42) @ rot_y(step * math.pi / 4)
    c.sphere_tex(bx, by, 80.0, br, rot, beach_ball, spec=0.9, shin=50.0, bevel_dark=0.45)
    return downsample(c.image())


# =================================================================================================
# 6. C18-VGUARD: rotating yellow / orange segmented ball
# =================================================================================================
def solar_ball(p: np.ndarray) -> np.ndarray:
    yellow = np.array([255.0, 214.0, 40.0])
    orange = np.array([242.0, 132.0, 20.0])
    seam = np.array([120.0, 52.0, 10.0])
    ang = np.arctan2(p[:, 2], p[:, 0])
    sector = (np.floor((ang + math.pi) / (math.pi / 4)).astype(int) + (p[:, 1] > 0)) % 2
    col = np.where(sector[:, None] == 0, yellow, orange)
    rho = np.sqrt(p[:, 0] ** 2 + p[:, 2] ** 2)
    meridian = np.abs(np.sin(ang * 4.0)) * rho < 0.07
    equator = np.abs(p[:, 1]) < 0.045
    rings = np.abs(np.abs(p[:, 1]) - 0.62) < 0.04
    lines = meridian | equator | rings
    col = np.where(lines[:, None], seam, col)
    return col


def ball_frame(step: int) -> Image.Image:
    c = Canvas(seed=1819)
    rot = rot_z(0.35) @ rot_x(0.5) @ rot_y(step * math.pi / 8)
    c.sphere_tex(128, 128, 0.0, 122.0, rot, solar_ball, spec=0.8, shin=40.0, bevel_dark=0.55, bevel_w=0.08)
    return downsample(c.image())


# =================================================================================================
# 7. C17-HGUARD: big glossy green rolling / bouncing ball
# =================================================================================================
def green_ball(p: np.ndarray) -> np.ndarray:
    lime = np.array([120.0, 236.0, 80.0])
    green = np.array([40.0, 188.0, 56.0])
    deep = np.array([16.0, 104.0, 36.0])
    # Two crossing stripes (4-fold symmetric about the roll axis) + a soft two-tone gradient
    t = np.clip(0.5 + 0.5 * p[:, 2], 0, 1)[:, None]
    col = green * (1 - t) + lime * t
    stripe = (np.abs(p[:, 0]) < 0.16) | (np.abs(p[:, 1]) < 0.16)
    edge = (np.abs(np.abs(p[:, 0]) - 0.16) < 0.035) | (np.abs(np.abs(p[:, 1]) - 0.16) < 0.035)
    col = np.where(stripe[:, None], deep * 0.7 + lime * 0.3, col)
    col = np.where(edge[:, None], np.array([230.0, 255.0, 200.0]), col)
    return col


def green_ball_frame(step: int, left: bool) -> Image.Image:
    c = Canvas(seed=1717)
    roll = (-1.0 if left else 1.0) * step * math.pi / 8   # 4 frames x 22.5 deg = one stripe period
    bounce = (0.0, -6.0, -9.0, -6.0)[step]
    squash = (0.94, 1.0, 1.02, 1.0)[step]
    r = 120.0
    rx, ry = r / math.sqrt(squash), r * squash
    cy = 254.0 - ry + bounce
    rot = rot_x(0.35) @ rot_z(roll)

    def col(fx, fy, nx, ny, nz):
        n = np.stack([nx, ny, nz], axis=1)
        return green_ball(n @ rot)

    c.ellipsoid(128, cy, 0.0, rx, ry, r, col, spec=0.95, shin=48.0, bevel_dark=0.55, bevel_w=0.08)
    return downsample(c.image())


# =================================================================================================
def main() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    base_dir = os.path.dirname(here) if os.path.basename(here) == "Generate" else here
    hi_dir = os.path.join(base_dir, "assets", "sprites_hires")
    preview_dir = os.path.join(base_dir, "Preview")
    os.makedirs(hi_dir, exist_ok=True)
    os.makedirs(preview_dir, exist_ok=True)

    rows: list[list[Image.Image]] = []

    sky = skylab_frames()
    for i, im in enumerate(sky):
        im.save(os.path.join(hi_dir, f"C13-SKYLAB-{i}.png"))
    rows.append(sky)
    print("Saved C13-SKYLAB-0..7 (silver Skylab + shatter sequence)")

    jelly = [jellyfish_frame(f) for f in range(4)]
    for i, im in enumerate(jelly):
        im.save(os.path.join(hi_dir, f"C17-VGUARD-{i}.png"))
    print("Saved C17-VGUARD-0..3 (purple jellyfish)")

    balls = [ball_frame(f) for f in range(4)]
    for i, im in enumerate(balls):
        im.save(os.path.join(hi_dir, f"C18-VGUARD-{i}.png"))
    rows.append(jelly + balls)
    print("Saved C18-VGUARD-0..3 (yellow/orange ball)")

    for name, fn, cav in (("ice resurfacer", zamboni_frame, 18), ("scorpion", scorpion_frame, 15),
                          ("seal + beach ball", seal_frame, 3), ("green ball", green_ball_frame, 17)):
        frames = [fn(f & 3, f >= 4) for f in range(8)]
        for i, im in enumerate(frames):
            im.save(os.path.join(hi_dir, f"C{cav:02d}-HGUARD-{i}.png"))
        rows.append(frames)
        print(f"Saved C{cav:02d}-HGUARD-0..7 ({name})")

    strip = Image.new("RGBA", (128 * 8, 128 * len(rows)), (18, 22, 36, 255))
    for r, frames in enumerate(rows):
        for i, im in enumerate(frames):
            up = im.resize((128, 128), Image.Resampling.NEAREST)
            strip.alpha_composite(up, (i * 128, r * 128))
    path = os.path.join(preview_dir, "skylab_jelly_zamboni_scorpion_seal_preview.png")
    strip.save(path)
    print(f"Saved preview strip: {path}")


if __name__ == "__main__":
    main()
