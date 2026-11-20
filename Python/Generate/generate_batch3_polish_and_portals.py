"""Batch 3 — Contrast, Polish & 3D Bevelled Portals:
1. C02-HGUARD-0..7 (Emu):         Lift warm plumage midtones + crisp golden-cream rim-light for dark-cavern pop.
2. C07/C11-KONG-0..3 (Kong):      Lift fur midtones + silverback shoulder sheen + cool silver rim-light.
3. C06-NAST2 (Vat Spider):        Add crisp dark drop-shadow outline behind legs/body to separate from brick walls.
4. C12/C19 Blinking Eyes (0, 4):  Deepen & curve the closed eyelid seam so closed frames read unmistakably as eyes.
5. C13-SKYLAB-0..7 (Skylab):      Add subtle cyan/amber thruster glow on frame 0 + glowing sparks on crash frames 1..7.
6. C00..C19-PORTAL & PORTAL-OPEN: Upgrade all 20 portals to sharp 3D bevelled metallic frames with deeply recessed
                                  panels, razor-sharp embossed 3D emblems, gold corner rivets, and vibrant open glow.

Reads baseline sprites from Python/assets/sprites_hires_archive/ so re-running is 100% idempotent.
Run with system python3 (numpy, Pillow, scipy).
"""

from __future__ import annotations

import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE) if os.path.basename(HERE) == "Generate" else HERE
sys.path.insert(0, BASE)
sys.path.insert(0, HERE)

import data  # noqa: E402
import generate_tiles_portals_switches as G  # noqa: E402
from generate_skylab_jelly_zamboni_scorpion_seal import Canvas  # noqa: E402


# =================================================================================================
# 1. C02 EMU — Natural Warm Plumage Midtone Lift (No Artificial Backlit Rim)
# =================================================================================================
def polish_emu(img: Image.Image) -> Image.Image:
    a = np.asarray(img).astype(np.float32)
    al = a[..., 3] / 255.0
    m = al > 0.15

    # Natural front-lit midtone lift so warm brown feathers read cleanly without any backlit outline
    rgb = np.clip(a[..., :3] / 255.0, 0.0, 1.0)
    rgb = np.power(rgb, 0.76) * 255.0
    rgb[..., 0] = np.clip(rgb[..., 0] * 1.12 + 8.0, 0, 255)
    rgb[..., 1] = np.clip(rgb[..., 1] * 1.06 + 5.0, 0, 255)
    rgb[..., 2] = np.clip(rgb[..., 2] * 0.96 + 2.0, 0, 255)

    out = a.copy()
    out[m, :3] = np.clip(rgb[m], 0, 255)
    return Image.fromarray(out.astype(np.uint8), "RGBA")


# =================================================================================================
# 2. C07 / C11 KONG — Natural Fur Lift + Subtle Silverback Shoulder Sheen (No Artificial Backlit Rim)
# =================================================================================================
def polish_kong(img: Image.Image, upside_down: bool) -> Image.Image:
    a = np.asarray(img).astype(np.float32)
    al = a[..., 3] / 255.0
    m = al > 0.15
    h, w = al.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

    rgb = np.clip(a[..., :3] / 255.0, 0.0, 1.0)
    # Natural midtone lift so muscles, chest, and face stand out cleanly against black caverns
    rgb = np.power(rgb, 0.74) * 255.0
    rgb = np.clip(rgb * 1.06 + 6.0, 0, 255)

    # Natural silverback shoulder & upper-chest highlight band (interior only, never an outer halo)
    sy = (44.0 if upside_down else 22.0)
    shoulder_w = np.exp(-((yy - sy) / 9.5) ** 2) * np.exp(-((xx - 32.0) / 16.0) ** 2) * m
    silver = np.array([178.0, 184.0, 196.0], dtype=np.float32)
    rgb = rgb * (1.0 - 0.30 * shoulder_w[..., None]) + silver[None, None] * (0.30 * shoulder_w[..., None])

    out = a.copy()
    out[m, :3] = np.clip(rgb[m], 0, 255)
    return Image.fromarray(out.astype(np.uint8), "RGBA")


# =================================================================================================
# 3. C06-NAST2 (VAT SPIDER) — Crisp Dark Drop-Shadow Outline
# =================================================================================================
def polish_vat_spider(img: Image.Image) -> Image.Image:
    """Add a crisp 1-2px dark charcoal outline behind the yellow spider so it separates cleanly from
    the busy red/brown crumbling-brick background in The Vat."""
    a = np.asarray(img).astype(np.float32)
    al = a[..., 3] / 255.0
    # 3x3 cross dilation for a clean 1px dark outline
    struct = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], dtype=bool)
    dil = ndi.grey_dilation(al, footprint=struct)
    outline_a = np.clip(dil * 0.92, 0.0, 1.0)

    # Composite original spider over dark outline
    bg_rgb = np.broadcast_to(np.array([14.0, 10.0, 12.0], dtype=np.float32), a[..., :3].shape)
    out_a = al + outline_a * (1.0 - al)
    out_rgb = np.where(
        out_a[..., None] > 1e-4,
        (a[..., :3] * al[..., None] + bg_rgb * (outline_a * (1.0 - al))[..., None]) / np.maximum(out_a[..., None], 1e-4),
        0.0,
    )
    # Slight brightness boost on the yellow spider itself so it shines over the dark rim
    m = al > 0.3
    out_rgb[m] = np.clip(out_rgb[m] * 1.08 + 6.0, 0, 255)

    out = np.dstack([np.clip(out_rgb, 0, 255), np.clip(out_a * 255.0, 0, 255)]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


# =================================================================================================
# 4. C12 / C19 BLINKING EYES (CLOSED FRAMES 0 & 4) — Unmistakable Curved Eyelid Seam
# =================================================================================================
def polish_closed_eye(img: Image.Image) -> Image.Image:
    """Deepen and curve the closed eyelid crease across the eye dome so closed frames read
    unmistakably as a sleeping/blinking eye rather than a spiky orb."""
    big = img.resize((256, 256), Image.Resampling.BICUBIC)
    a = np.asarray(big).astype(np.float32)
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    al = a[..., 3] / 255.0

    # Curved sleeping-eye crease spanning x = 62..194, peaking downward around y = 148 at x = 128
    t = (xx - 128.0) / 68.0
    in_span = np.abs(t) <= 1.0
    curve_y = 132.0 + 22.0 * (1.0 - t * t)  # gentle U-curve smile/sleeping eyelid
    dist = yy - curve_y

    # Taper seam width to sharp corners at inner/outer eye edges
    taper = np.sqrt(np.clip(1.0 - t * t, 0.0, 1.0))
    seam_w = 5.5 * taper + 1.2

    # Dark eyelid crease line
    crease = np.exp(-((dist) / np.maximum(seam_w, 0.5)) ** 2) * in_span * (al > 0.5)
    # Subtle soft lower-lid shadow just below the crease
    low_sh = np.exp(-((dist - 7.5 * taper) / 6.0) ** 2) * (dist > 0) * in_span * (al > 0.5)
    # Subtle upper-lid catch-light just above the crease
    up_hi = np.exp(-((dist + 8.5 * taper) / 5.5) ** 2) * (dist < 0) * in_span * (al > 0.5)

    # Tiny curved downward lash ticks along the closed crease
    lashes = np.zeros((h, w), dtype=np.float32)
    for lx_t in (-0.55, -0.28, 0.0, 0.28, 0.55):
        lx0 = 128.0 + lx_t * 64.0
        ly0 = 132.0 + 22.0 * (1.0 - lx_t * lx_t)
        lx1 = lx0 + lx_t * 10.0
        ly1 = ly0 + 13.0
        vx, vy = lx1 - lx0, ly1 - ly0
        tp = np.clip(((xx - lx0) * vx + (yy - ly0) * vy) / (vx * vx + vy * vy + 1e-5), 0.0, 1.0)
        dl = np.hypot(xx - (lx0 + tp * vx), yy - (ly0 + tp * vy))
        lashes = np.maximum(lashes, np.exp(-(dl / 2.2) ** 2))
    lashes *= (al > 0.5)

    dark_col = np.array([14.0, 12.0, 20.0], dtype=np.float32)
    rgb = a[..., :3].copy()
    rgb = rgb * (1.0 - 0.35 * low_sh[..., None])
    rgb = np.clip(rgb + 38.0 * up_hi[..., None], 0, 255)
    dark_mask = np.clip(crease * 0.92 + lashes * 0.72, 0.0, 0.95)
    rgb = rgb * (1.0 - dark_mask[..., None]) + dark_col[None, None] * dark_mask[..., None]

    out = np.dstack([np.clip(rgb, 0, 255), a[..., 3]]).astype(np.uint8)
    return Image.fromarray(out, "RGBA").resize((64, 64), Image.Resampling.LANCZOS)


# =================================================================================================
# 5. C13-SKYLAB — Thruster Glow (Frame 0) + Crash Sparks (Frames 1..7)
# =================================================================================================
def polish_skylab(img: Image.Image, frame: int) -> Image.Image:
    a = np.asarray(img).astype(np.float32)
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

    if frame == 0:
        # Descending intact: add a crisp cyan-white/amber retro-thruster glow under the docking port
        glow = np.zeros((h, w, 4), dtype=np.float32)
        # Outer cyan plasma cone (centered at x=32, y=50..63)
        dx = (xx - 31.5) / 6.5
        dy = (yy - 52.0) / 8.5
        cone = np.exp(-(dx * dx + dy * dy)) * (yy >= 46.0)
        # Inner hot white-amber core right beneath the nozzle
        dx2 = (xx - 31.5) / 3.0
        dy2 = (yy - 50.0) / 4.2
        core = np.exp(-(dx2 * dx2 + dy2 * dy2)) * (yy >= 46.0)

        g_rgb = (
            np.array([75.0, 225.0, 255.0], dtype=np.float32)[None, None] * cone[..., None]
            + np.array([255.0, 235.0, 165.0], dtype=np.float32)[None, None] * core[..., None]
        )
        g_al = np.clip(cone * 0.72 + core * 0.85, 0.0, 0.95)
        # Composite glow BEHIND the Skylab hull so hull stays razor sharp
        al = a[..., 3] / 255.0
        out_a = al + g_al * (1.0 - al)
        out_rgb = np.where(
            out_a[..., None] > 1e-4,
            (a[..., :3] * al[..., None] + np.clip(g_rgb, 0, 255) * (g_al * (1.0 - al))[..., None])
            / np.maximum(out_a[..., None], 1e-4),
            0.0,
        )
        out = np.dstack([np.clip(out_rgb, 0, 255), np.clip(out_a * 255.0, 0, 255)]).astype(np.uint8)
        return Image.fromarray(out, "RGBA")
    else:
        # Disintegration frames 1..7: add bright metallic impact sparks (orange-gold & cyan-white)
        rng = np.random.default_rng(7130 + frame)
        al = a[..., 3] / 255.0
        ys, xs = np.nonzero(al > 0.35)
        out = a.copy()
        if len(xs) > 0:
            intensity = max(0.35, 1.0 - (frame - 1) * 0.11)
            n_sparks = max(4, int(14 * intensity))
            for s in range(n_sparks):
                idx = int(rng.integers(0, len(xs)))
                sx = float(xs[idx]) + rng.uniform(-3.5, 3.5)
                sy = float(ys[idx]) + rng.uniform(-3.5, 3.5)
                sr = rng.uniform(1.1, 2.3) * intensity
                d2 = ((xx - sx) ** 2 + (yy - sy) ** 2) / max(sr * sr, 0.6)
                sp = np.exp(-d2) * intensity
                col = (
                    np.array([255.0, 210.0, 90.0], dtype=np.float32)
                    if (s % 3 != 0)
                    else np.array([140.0, 240.0, 255.0], dtype=np.float32)
                )
                # Additive spark glow
                out[..., :3] = np.clip(out[..., :3] + col[None, None] * sp[..., None], 0, 255)
                out[..., 3] = np.clip(out[..., 3] + sp * 220.0, 0, 255)
        return Image.fromarray(out.astype(np.uint8), "RGBA")


# =================================================================================================
# 6. ALL 20 CAVERN PORTALS (C00..C19-PORTAL & -PORTAL-OPEN) — High-Contrast 3D Bevelled Archways
# =================================================================================================
def _render_c12_skull_emblem(opened: bool) -> Image.Image:
    """Bespoke 3D sculpted Skull & Crossbones for C12 (Ore Refinery) portal interior."""
    c = Canvas(seed=8312)
    ivory = (252.0, 248.0, 236.0) if opened else (238.0, 236.0, 228.0)
    bone_d = (192.0, 190.0, 184.0)
    socket = (14.0, 14.0, 22.0)
    eye_glow = (120.0, 235.0, 255.0)

    # 1) Crossed 3D femurs behind the skull (from (58,150)-(198,214) and (198,150)-(58,214))
    bones = [
        ((58.0, 152.0), (198.0, 212.0)),
        ((198.0, 152.0), (58.0, 212.0)),
    ]
    for (x0, y0), (x1, y1) in bones:
        c.capsule(x0, y0, x1, y1, 20.0, 11.0, 11.0, bone_d, spec=0.65, shin=32.0, bevel_dark=0.55)
        # Rounded double-knuckle bone ends
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        nx, ny = -dy / ln, dx / ln
        for (bx, by) in ((x0, y0), (x1, y1)):
            c.ellipsoid(bx + nx * 7.5, by + ny * 7.5, 22.0, 11.0, 11.0, 10.0, ivory, spec=0.75, shin=38.0, bevel_dark=0.5)
            c.ellipsoid(bx - nx * 7.5, by - ny * 7.5, 22.0, 11.0, 11.0, 10.0, ivory, spec=0.75, shin=38.0, bevel_dark=0.5)

    # 2) Sculpted 3D Skull Cranium & Cheekbones (centered at x=128, y=98)
    c.ellipsoid(128.0, 92.0, 42.0, 50.0, 44.0, 38.0, ivory, spec=0.75, shin=36.0, bevel_dark=0.55)
    # Prominent cheekbones
    c.ellipsoid(94.0, 118.0, 48.0, 20.0, 16.0, 18.0, ivory, spec=0.70, shin=32.0, bevel_dark=0.50)
    c.ellipsoid(162.0, 118.0, 48.0, 20.0, 16.0, 18.0, ivory, spec=0.70, shin=32.0, bevel_dark=0.50)
    # Upper jaw / maxilla
    c.slab(
        [(98.0, 126.0), (158.0, 126.0), (152.0, 158.0), (104.0, 158.0)],
        44.0,
        ivory,
        bevel=10.0,
        height=18.0,
        spec=0.70,
        shin=32.0,
        bevel_dark=0.50,
    )

    # 3) Deep dark sunken eye sockets (with subtle eerie cyan pinpoint when portal is open)
    for ex in (106.0, 150.0):
        c.ellipsoid(ex, 102.0, 74.0, 15.5, 14.5, 8.0, socket, spec=0.15, bevel_dark=0.2)
        if opened:
            c.ellipsoid(ex, 102.0, 82.0, 4.5, 4.5, 4.0, eye_glow, spec=1.0, shin=64.0)

    # 4) Inverted-heart dark nasal cavity
    c.ellipsoid(124.0, 124.0, 74.0, 5.5, 8.5, 5.0, socket, spec=0.1)
    c.ellipsoid(132.0, 124.0, 74.0, 5.5, 8.5, 5.0, socket, spec=0.1)

    # 5) Crisp dark vertical tooth grooves along the jaw
    for tx in (110.0, 122.0, 134.0, 146.0):
        c.capsule(tx, 138.0, tx, 156.0, 72.0, 2.6, None, socket, spec=0.1)
    # Horizontal gum shadow line
    c.capsule(104.0, 147.0, 152.0, 147.0, 70.0, 2.0, None, bone_d, spec=0.2)

    return c.image()


def render_portal_v2(cav: int, attr: int, raw32: bytes, opened: bool) -> Image.Image:
    """High-contrast 3D bevelled metallic portal archway with a deeply recessed dark chamber and
    razor-sharp 3D embossed metallic emblem faithful to each cavern's Lo-Res motif."""
    R = 256
    ink, paper, br = G.attr_cols(attr)
    ink_c = G.mat(ink, True).astype(np.float32)
    paper_c = G.mat(paper, br).astype(np.float32)
    if paper == 0:
        paper_c = np.array([22.0, 26.0, 48.0], dtype=np.float32)
    if ink == 0:
        ink_c = np.array([225.0, 232.0, 245.0], dtype=np.float32)

    bm = G.bits16(raw32)
    yy, xx = np.mgrid[0:R, 0:R].astype(np.float32)

    # Inner recessed panel bounds (28..228 -> 200x200 interior inside a chunky 28px stepped bevel frame)
    inner0, inner1 = 28, 228
    span = inner1 - inner0
    d_edge = np.minimum(np.minimum(xx, R - 1 - xx), np.minimum(yy, R - 1 - yy))
    in_panel = d_edge >= inner0
    panel_r = np.hypot(xx - 128.0, yy - 128.0) / 112.0
    ang = np.arctan2(yy - 128.0, xx - 128.0)

    # Recessed interior chamber backdrop — kept DEEP and DARK in the center so emblems pop with high contrast!
    if opened:
        # Open portal: rich dark-tinted chamber center with a vibrant glowing energy aura around the inner rim
        rim_glow = np.clip((panel_r - 0.32) / 0.72, 0.0, 1.0) ** 1.3
        swirl = 0.5 + 0.5 * np.sin(ang * 8.0 + panel_r * 9.0)
        center_dark = paper_c * 0.20 + np.array([8.0, 8.0, 14.0], dtype=np.float32)
        aura_col = np.clip(ink_c * 0.75 + np.array([80.0, 75.0, 50.0], dtype=np.float32), 0, 255)
        panel_rgb = (
            center_dark[None, None] * (1.0 - 0.65 * rim_glow[..., None])
            + aura_col[None, None] * (0.65 * rim_glow[..., None]) * (0.72 + 0.28 * swirl[..., None])
        )
    else:
        # Closed portal: deep charcoal-tinted cavern chamber for maximum figure-ground contrast
        vign = np.clip(1.0 - 0.52 * panel_r * panel_r, 0.16, 1.0)
        brushed = G.noise((R, R), 1.0, 8100 + cav) * 0.06
        panel_rgb = (paper_c * 0.18 + np.array([6.0, 6.0, 10.0], dtype=np.float32))[None, None] * (vign + brushed)[..., None]

    # Deep inner-frame shadow along the chamber walls
    inner_sh = np.clip(1.0 - (d_edge - inner0) / 18.0, 0.0, 1.0) * in_panel
    panel_rgb *= (1.0 - (0.35 if opened else 0.72) * inner_sh[..., None])

    if cav == 12:
        # Bespoke 3D sculpted Skull & Crossbones for C12 (Ore Refinery)
        skull_im = _render_c12_skull_emblem(opened=opened)
        sa = np.asarray(skull_im).astype(np.float32)
        sal = sa[..., 3] / 255.0
        # Crisp dark ambient-occlusion halo around the skull & bones
        sh_mask = ndi.gaussian_filter(ndi.shift(sal, (4.0, 4.0), order=1, mode="constant", cval=0.0), sigma=3.5)
        panel_rgb *= (1.0 - 0.78 * np.clip(sh_mask, 0.0, 1.0)[..., None])
        rgb = panel_rgb * (1.0 - sal[..., None]) + sa[..., :3] * sal[..., None]
    else:
        # Crisp 3D relief for the 16x16 Lo-Res emblem using Euclidean distance transform
        up = np.asarray(
            Image.fromarray((bm * 255).astype(np.uint8)).resize((span, span), Image.Resampling.NEAREST)
        ) > 127
        emblem_mask = np.zeros((R, R), dtype=bool)
        emblem_mask[inner0:inner1, inner0:inner1] = up
        d_in = ndi.distance_transform_edt(emblem_mask)
        h_emb = np.clip(d_in / 5.5, 0.0, 1.0)
        h_emb = h_emb * h_emb * (3.0 - 2.0 * h_emb)
        gy_e, gx_e = np.gradient(h_emb)
        enx, eny = -gx_e * 5.8, -gy_e * 5.8
        en = np.sqrt(enx * enx + eny * eny + 1.0)
        enx, eny, enz = enx / en, eny / en, 1.0 / en

        # Strong dark AO halo + drop shadow directly around the emblem so it separates sharply from the chamber
        ao_halo = ndi.gaussian_filter(emblem_mask.astype(np.float32), sigma=3.2) * (~emblem_mask)
        drop_sh = ndi.gaussian_filter(
            ndi.shift(emblem_mask.astype(np.float32), (4.5, 4.5), order=1, mode="constant", cval=0.0),
            sigma=2.5,
        ) * (~emblem_mask)
        panel_rgb *= (1.0 - 0.82 * np.clip(ao_halo * 1.4 + drop_sh, 0.0, 1.0)[..., None])

        # Bright, high-contrast 3D metallic emblem
        if opened:
            emb_base = np.clip(ink_c * 0.85 + np.array([75.0, 72.0, 52.0], dtype=np.float32), 0, 255)
            emb_rgb = G.phong(enx, eny, enz, np.broadcast_to(emb_base, (R, R, 3)), spec=1.0, shin=42.0, amb=0.58)
        else:
            emb_base = np.clip(ink_c * 1.12 + 18.0, 0, 255)
            emb_rgb = G.phong(enx, eny, enz, np.broadcast_to(emb_base, (R, R, 3)), spec=0.95, shin=48.0, amb=0.44)
        rgb = np.where(emblem_mask[..., None], emb_rgb, panel_rgb)

    # Sculpted 3D stepped bevel metallic outer archway frame (d_edge < inner0)
    frame_m = d_edge < inner0
    frame_h = np.where(
        d_edge < 8.0,
        d_edge / 8.0,
        np.where(d_edge < 20.0, 1.0, 1.0 - (d_edge - 20.0) / 8.0 * 0.55),
    )
    frame_h = np.where(frame_m, frame_h, 0.0)
    gy_f, gx_f = np.gradient(frame_h)
    fnx, fny = -gx_f * 7.0, -gy_f * 7.0
    fn = np.sqrt(fnx * fnx + fny * fny + 1.0)
    fnx, fny, fnz = fnx / fn, fny / fn, 1.0 / fn

    steel = np.array([68.0, 74.0, 90.0], dtype=np.float32)
    outer_col = steel * 0.62 + ink_c * 0.38
    trim_col = np.clip(ink_c * 1.25 + 65.0, 0, 255) if opened else np.clip(ink_c * 0.85 + 25.0, 0, 255)
    is_trim = (d_edge >= 20.0) & frame_m
    f_base = np.where(is_trim[..., None], trim_col[None, None], outer_col[None, None])
    f_grain = G.noise((R, R), 1.2, 8200 + cav) * 0.07
    f_base = f_base * (1.0 + f_grain[..., None])
    frgb = G.phong(fnx, fny, fnz, f_base, spec=0.82, shin=40.0, amb=0.40)

    rgb = np.where(frame_m[..., None], frgb, rgb)

    # Crisp dark outer outline
    border = d_edge < 2.5
    rgb[border] *= 0.40

    out = G.to_img(rgb, np.ones((R, R), dtype=np.float32), 256)

    # 4 gleaming 3D gold corner rivets on the bevelled archway
    c = Canvas(seed=8300 + cav)
    rivet_col = (255.0, 224.0, 98.0) if opened else (232.0, 190.0, 68.0)
    for rx_, ry_ in ((14.0, 14.0), (242.0, 14.0), (14.0, 242.0), (242.0, 242.0)):
        c.ellipsoid(rx_, ry_, 12.0, 9.0, 9.0, 7.0, rivet_col, spec=0.95, shin=56.0, bevel_dark=0.45)
    out.alpha_composite(c.image())
    return out.resize((64, 64), Image.Resampling.LANCZOS)


# =================================================================================================
def main() -> None:
    arch_dir = os.path.join(BASE, "assets", "sprites_hires_archive")
    hi_dir = os.path.join(BASE, "assets", "sprites_hires")

    # 1. C02 Emu (8 frames)
    for f in range(8):
        src = Image.open(os.path.join(arch_dir, f"C02-HGUARD-{f}.png")).convert("RGBA")
        polish_emu(src).save(os.path.join(hi_dir, f"C02-HGUARD-{f}.png"))

    # 2. C07 & C11 Kong (4 frames each)
    for cav in (7, 11):
        for f in range(4):
            src = Image.open(os.path.join(arch_dir, f"C{cav:02d}-KONG-{f}.png")).convert("RGBA")
            polish_kong(src, upside_down=(f >= 2)).save(os.path.join(hi_dir, f"C{cav:02d}-KONG-{f}.png"))

    # 3. C06-NAST2 (Vat Spider)
    src = Image.open(os.path.join(arch_dir, "C06-NAST2.png")).convert("RGBA")
    polish_vat_spider(src).save(os.path.join(hi_dir, "C06-NAST2.png"))

    # 4. C12 & C19 Blinking Eyes — closed frames (HGUARD 0 & 4, VGUARD 0)
    for cav in (12, 19):
        for f in (0, 4):
            src = Image.open(os.path.join(arch_dir, f"C{cav:02d}-HGUARD-{f}.png")).convert("RGBA")
            polish_closed_eye(src).save(os.path.join(hi_dir, f"C{cav:02d}-HGUARD-{f}.png"))
        src = Image.open(os.path.join(arch_dir, f"C{cav:02d}-VGUARD-0.png")).convert("RGBA")
        polish_closed_eye(src).save(os.path.join(hi_dir, f"C{cav:02d}-VGUARD-0.png"))

    # 5. C13-SKYLAB (8 frames)
    for f in range(8):
        src = Image.open(os.path.join(arch_dir, f"C13-SKYLAB-{f}.png")).convert("RGBA")
        polish_skylab(src, f).save(os.path.join(hi_dir, f"C13-SKYLAB-{f}.png"))

    # 6. All 20 Portals (PORTAL + PORTAL-OPEN)
    for cav, raw in enumerate(data.CAVERNS):
        p_attr = raw[0x28F]
        p_raw = raw[0x290:0x2B0]
        render_portal_v2(cav, p_attr, p_raw, opened=False).save(os.path.join(hi_dir, f"C{cav:02d}-PORTAL.png"))
        render_portal_v2(cav, p_attr, p_raw, opened=True).save(os.path.join(hi_dir, f"C{cav:02d}-PORTAL-OPEN.png"))

    print(
        f"Batch 3 complete: polished C02 Emu (8), C07/C11 Kong (8), C06 Spider (1), "
        f"C12/C19 closed eyes (6), C13 Skylab (8), and all 20 Portals (40) in {hi_dir}"
    )


if __name__ == "__main__":
    main()
