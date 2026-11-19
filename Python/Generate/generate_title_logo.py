"""Generate assets/sprites_hires/TITLE-LOGO.png (1024x256): the Hi-Res middle third of the title screen.

Built from the original bitmap (TITLE_SCREEN_TOP rows 64..127 + BOTTOM_ATTRIBUTES) so everything sits where the
original does, but rendered as:

* a deep red lacquered panel with a gold ornamental fringe along the top;
* "MANIC MINER" in bevelled chrome lettering with a drop shadow, "STARRING" in polished black and
  "MINER WILLY" in gold;
* "PRESS ENTER TO START" in embossed black / gold;
* a realistic piano keyboard (ivory white keys, glossy black keys, red felt strip).

The game draws the parts that change on top of this image: piano keys lighting up red / cyan as the tune
plays (lower half of key column k = x k*32..k*32+31, y 224..255) and the HD Miner Willy at (928, 32).

Run with the system python3 (numpy + Pillow).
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
from generate_title_picture import blur, screen_offset  # noqa: E402

K = 4
W, H = 1024, 256
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)
RNG = np.random.default_rng(64)
LIGHT = np.array([-0.45, -0.65, 0.62], np.float32)
LIGHT /= np.linalg.norm(LIGHT)
HALF = (LIGHT + np.array([0, 0, 1], np.float32))
HALF /= np.linalg.norm(HALF)


def C(*c):
    return np.array(c, np.float32)


def lerp(a, b, t):
    t = np.asarray(t, np.float32)[..., None]
    return a * (1 - t) + b * t


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def ink_mask() -> tuple[np.ndarray, np.ndarray]:
    """Lo-res (64x256) ink bitmap of rows 64..127 and per-pixel ink colour index."""
    pix = data.TITLE_SCREEN_TOP
    attrs = data.BOTTOM_ATTRIBUTES[0:256]
    ink = np.zeros((64, 256), np.float32)
    inkcol = np.zeros((64, 256), np.int32)
    for y in range(64):
        for col in range(32):
            b = pix[screen_offset(col, y + 64)]
            a = attrs[(y >> 3) * 32 + col]
            for bit in range(8):
                ink[y, col * 8 + bit] = (b >> (7 - bit)) & 1
                inkcol[y, col * 8 + bit] = a & 7
    return ink, inkcol


def lo_box(x0, x1, y0, y1):
    return (XX >= x0 * K) & (XX < x1 * K) & (YY >= y0 * K) & (YY < y1 * K)


def glyphs(mask_lo: np.ndarray, sigma: float = 1.5) -> np.ndarray:
    up = np.kron(mask_lo, np.ones((K, K), np.float32))
    return smoothstep(0.38, 0.62, blur(up, sigma))


def emboss(rgb, m, ramp, spec=0.8, depth=7.0, shadow=0.6, shadow_off=(5, 5)):
    """Composite bevelled lettering (coverage m) with a vertical colour ramp and drop shadow."""
    if shadow > 0:
        sh = np.roll(np.roll(blur(m, 3.0), shadow_off[1], 0), shadow_off[0], 1)
        rgb *= (1 - shadow * np.clip(sh, 0, 1))[..., None]
    h = blur(m, 2.0) * depth
    gy, gx = np.gradient(h)
    nx, ny, nz = -gx, -gy, np.ones_like(h)
    n = np.sqrt(nx * nx + ny * ny + nz * nz)
    ndl = np.clip((nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2]) / n, 0, 1)
    ndh = np.clip((nx * HALF[0] + ny * HALF[1] + nz * HALF[2]) / n, 0, 1)
    base = ramp
    col = base * (0.45 + 0.65 * ndl)[..., None] + 255 * (spec * ndh ** 40)[..., None]
    rgb[:] = rgb * (1 - m[..., None]) + np.clip(col, 0, 255) * m[..., None]


def band_ramp(y0, y1, stops):
    """Vertical colour ramp between pixel rows y0..y1 through (t, colour) stops."""
    t = np.clip((YY - y0) / max(1, (y1 - y0)), 0, 1)
    out = np.zeros((H, W, 3), np.float32)
    for (ta, ca), (tb, cb) in zip(stops[:-1], stops[1:]):
        m = (t >= ta) & (t <= tb)
        out[m] = lerp(C(*ca), C(*cb), (t[m] - ta) / max(1e-6, tb - ta))
    return out


def main() -> None:
    ink, inkcol = ink_mask()
    rgb = np.zeros((H, W, 3), np.float32)

    # ---------------------------------------------------------------- red lacquer panel (rows 0..47)
    panel = YY < 48 * K
    t = YY / (48 * K)
    red = lerp(C(150, 18, 20), C(206, 34, 30), np.clip(np.sin(np.clip(t, 0, 1) * math.pi), 0, 1) ** 0.8)
    lacquer = blur(RNG.normal(0, 1, (H, W)), 40.0, 6.0)
    sheen = 0.04 * np.sin(XX / 53.0) + 0.06 * lacquer / (np.abs(lacquer).max() + 1e-6)
    red *= (1 + sheen)[..., None]
    vign = 1 - 0.25 * ((XX - 512) / 512) ** 2
    red *= vign[..., None]
    rgb[panel] = red[panel]

    # Gold ornamental fringe (row 8 of the screen)
    trim = glyphs(ink[0:8] * 1.0, 1.0)
    trim_full = np.zeros((H, W), np.float32)
    trim_full[0:32] = trim
    emboss(rgb, trim_full, band_ramp(0, 16, [(0, (255, 242, 170)), (0.5, (226, 166, 40)), (1, (150, 96, 20))]),
           spec=0.9, depth=6.0, shadow=0.5, shadow_off=(2, 3))

    # "MANIC MINER" chrome script (+ underline), cols 0..20, rows 8..23
    m_logo = np.zeros((H, W), np.float32)
    lm = np.zeros_like(ink)
    lm[8:24, 0:168] = ink[8:24, 0:168]
    m_logo = glyphs(lm, 1.3)
    chrome = band_ramp(34, 88, [(0, (255, 255, 255)), (0.42, (206, 214, 228)), (0.5, (120, 128, 146)),
                                (0.62, (232, 236, 244)), (1, (255, 255, 255))])
    emboss(rgb, m_logo, chrome, spec=1.0, depth=9.0, shadow=0.65, shadow_off=(6, 6))

    # "STARRING" (black) and "MINER WILLY" (gold), cols 21..28
    st = np.zeros_like(ink)
    st[8:16, 168:232] = ink[8:16, 168:232]
    emboss(rgb, glyphs(st, 1.1), band_ramp(36, 60, [(0, (90, 92, 104)), (0.5, (30, 30, 36)), (1, (10, 10, 12))]),
           spec=0.7, depth=5.0, shadow=0.35, shadow_off=(3, 3))
    mw = np.zeros_like(ink)
    mw[16:24, 168:232] = ink[16:24, 168:232]
    emboss(rgb, glyphs(mw, 1.1), band_ramp(64, 94, [(0, (255, 250, 190)), (0.45, (255, 210, 60)), (1, (214, 140, 26))]),
           spec=0.9, depth=6.0, shadow=0.5, shadow_off=(3, 3))

    # "PRESS ENTER TO START" (row 12): black words, gold "ENTER"
    pe = np.zeros_like(ink)
    pe[32:40] = ink[32:40]
    pe_m = glyphs(pe, 1.2)
    is_gold = np.kron((inkcol[32:40] == 6).astype(np.float32), np.ones((K, K)))
    gold_m = np.zeros((H, W), np.float32)
    gold_m[128:160] = is_gold
    emboss(rgb, pe_m * (1 - gold_m), band_ramp(128, 160, [(0, (88, 90, 100)), (0.5, (26, 26, 30)), (1, (8, 8, 10))]),
           spec=0.7, depth=5.0, shadow=0.4, shadow_off=(3, 3))
    emboss(rgb, pe_m * gold_m, band_ramp(128, 160, [(0, (255, 246, 170)), (0.5, (236, 176, 40)), (1, (176, 110, 20))]),
           spec=0.9, depth=6.0, shadow=0.0)

    # ---------------------------------------------------------------- piano keyboard (rows 48..63 -> y 192..255)
    ky0, ky1 = 192, 256
    kb = YY >= ky0
    # Red felt strip at the top of the keys
    felt = (YY >= ky0) & (YY < ky0 + 4)
    # Ivory white keys: 32 keys, 32 px wide, with a gap and a rounded front edge
    u = XX % 32
    v = (YY - ky0) / (ky1 - ky0)
    ivory = lerp(C(255, 253, 246), C(222, 216, 200), np.clip(v, 0, 1) ** 2)
    grain = blur(RNG.normal(0, 1, (H, W)), 3.0, 0.8)
    ivory *= (1 + 0.025 * grain / (np.abs(grain).max() + 1e-6))[..., None]
    side = np.clip(np.minimum(u - 0.5, 29.5 - u) / 3.0, 0, 1)
    ivory *= (0.72 + 0.28 * side)[..., None]
    front = np.clip((ky1 - 1 - YY) / 5.0, 0, 1)
    ivory *= (0.7 + 0.3 * front)[..., None]
    gap = u >= 30
    rgb[kb] = ivory[kb]
    rgb[kb & gap] = C(44, 40, 38)
    # Black keys from the original bitmap (rows 48..55 -> y 192..223), with a shadow on the ivory below them
    bk_lo = np.zeros_like(ink)
    bk_lo[48:56] = ink[48:56]
    # keep only real black keys (runs >= 3 px), not the 1-px key separators
    row = ink[48]
    keep = np.zeros(256, np.float32)
    x = 0
    while x < 256:
        if row[x]:
            e = x
            while e < 256 and row[e]:
                e += 1
            if e - x >= 3:
                keep[x:e] = 1
            x = e
        else:
            x += 1
    bk_lo[48:56] *= keep[None, :]
    bk = np.kron(bk_lo, np.ones((K, K), np.float32)) > 0.5
    bk[ky0 + 30:] = False
    shadow = np.roll(blur(bk.astype(np.float32), 3.0), 4, 0)
    rgb[kb & ~bk] *= (1 - 0.45 * np.clip(shadow[kb & ~bk], 0, 1))[:, None]
    # Glossy black key bodies with a lit top bevel
    bh = blur(bk.astype(np.float32), 1.6) * 6
    gy, gx = np.gradient(bh)
    nx, ny, nz = -gx, -gy, np.ones_like(bh)
    n = np.sqrt(nx * nx + ny * ny + nz * nz)
    ndh = np.clip((nx * HALF[0] + ny * HALF[1] + nz * HALF[2]) / n, 0, 1)
    kv = np.clip((YY - ky0) / 30.0, 0, 1)
    bcol = lerp(C(58, 58, 64), C(14, 14, 18), kv) + 255 * (0.6 * ndh ** 30)[..., None]
    bcol += (C(120, 120, 130) * np.clip(1 - np.abs(kv - 0.85) / 0.08, 0, 1)[..., None])  # front lip highlight
    rgb[bk] = np.clip(bcol[bk], 0, 255)
    rgb[felt] = C(150, 20, 24)

    out = np.dstack([np.clip(rgb, 0, 255), np.full((H, W), 255.0)]).astype(np.uint8)
    img = Image.fromarray(out, "RGBA")
    path = os.path.join(BASE, "assets", "sprites_hires", "TITLE-LOGO.png")
    img.save(path)
    print(f"Saved {path} {img.size}")

    # Preview: original above Hi-Res
    pal = np.array([[0, 0, 0], [0, 0, 215], [215, 0, 0], [215, 0, 215], [0, 215, 0], [0, 215, 215],
                    [215, 215, 0], [215, 215, 215]], dtype=np.uint8)
    attrs = data.BOTTOM_ATTRIBUTES[0:256]
    lo = np.zeros((64, 256, 3), np.uint8)
    for y in range(64):
        for x in range(256):
            a = attrs[(y >> 3) * 32 + (x >> 3)]
            lo[y, x] = pal[a & 7] if ink[y, x] else pal[(a >> 3) & 7]
    prev = Image.new("RGB", (W, H * 2 + 8), (14, 16, 30))
    prev.paste(Image.fromarray(lo).resize((W, H), Image.Resampling.NEAREST), (0, 0))
    prev.paste(img, (0, H + 8))
    ppath = os.path.join(BASE, "Preview", "title_logo_preview.png")
    prev.save(ppath)
    print(f"Saved preview: {ppath}")


if __name__ == "__main__":
    main()
