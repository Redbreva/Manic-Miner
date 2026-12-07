#!/usr/bin/env python3
"""Generates a 1024x1024 macOS AppIcon featuring the full-res video-extracted Miner Willy."""

from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
from scipy import ndimage

MAT_PATH = Path("/tmp/willy_matted/WILLY-R-0.png")
RAW_PATH = Path("/tmp/willy_raw/WILLY-R-0.png")
ICON_PNG = Path("/Users/mark/Documents/Programming Projects/Games/Manic Miner/assets/AppIcon.png")
QA_PNG = Path("/tmp/willy_qa/icon_dock_qa.png")

SIZE = 1024
MARGIN = 64
INNER = SIZE - MARGIN * 2  # 896
RADIUS = 200


def clean_hero_willy() -> tuple[Image.Image, tuple[int, int]]:
    """Clean full-res WILLY-R-0 cutout and detect the bright headlamp lens center."""
    mat_arr = np.array(Image.open(MAT_PATH).convert("RGBA"), dtype=np.float32)
    raw_rgb = np.array(Image.open(RAW_PATH).convert("RGB"), dtype=np.float32)
    mat_arr[:, :, :3] = raw_rgb

    # Strip soft edge halo
    a = mat_arr[:, :, 3]
    mat_arr[a < 28, 3] = 0.0
    semi = (mat_arr[:, :, 3] >= 28) & (mat_arr[:, :, 3] < 224)
    if semi.any():
        t = (mat_arr[semi, 3] - 28.0) / (224.0 - 28.0)
        mat_arr[semi, 3] = np.clip(t * 224.0, 0.0, 255.0)
        mat_arr[semi, :3] = np.clip(mat_arr[semi, :3] * (0.90 + 0.10 * t[:, None]), 0.0, 255.0)

    mask = mat_arr[:, :, 3] >= 28
    lbl, n = ndimage.label(mask)
    if n > 1:
        counts = np.bincount(lbl.ravel())
        counts[0] = 0
        best = int(np.argmax(counts))
        mat_arr[lbl != best, 3] = 0

    ys, xs = np.where(mat_arr[:, :, 3] > 24)
    crop = np.clip(mat_arr[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1], 0, 255).astype(np.uint8)

    # Studio brightness/contrast/color lift so Dock icon pops crisply
    rgb_im = Image.fromarray(crop[:, :, :3], mode="RGB")
    rgb_im = ImageEnhance.Brightness(rgb_im).enhance(1.22)
    rgb_im = ImageEnhance.Contrast(rgb_im).enhance(1.12)
    rgb_im = ImageEnhance.Color(rgb_im).enhance(1.15)
    crop[:, :, :3] = np.array(rgb_im, dtype=np.uint8)
    crop[crop[:, :, 3] == 0, :3] = 0

    # Locate glowing headlamp bulb in upper-right helmet band (top 22%, right 40%)
    ch, cw = crop.shape[:2]
    band_a = crop[: int(ch * 0.22), int(cw * 0.45) :, 3] > 180
    lum = crop[: int(ch * 0.22), int(cw * 0.45) :, :3].mean(axis=2)
    lum = np.where(band_a, lum, 0.0)
    ly, lx = np.unravel_index(np.argmax(lum), lum.shape)
    lamp_xy = (int(lx + cw * 0.45), int(ly))
    return Image.fromarray(crop, mode="RGBA"), lamp_xy


def draw_cavern_backdrop() -> Image.Image:
    """Rich deep-indigo cavern sky with radial subtle glow behind Willy."""
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
    cx, cy = 480.0, 520.0
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / 520.0
    rad = np.clip(1.0 - dist, 0.0, 1.0) ** 1.7

    r = 10.0 + 24.0 * rad
    g = 15.0 + 34.0 * rad
    b = 31.0 + 52.0 * rad
    arr = np.stack([r, g, b, np.full_like(r, 255.0)], axis=2)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGBA")


def draw_headlamp_beam(lamp_pos: tuple[int, int]) -> Image.Image:
    """Volumetric warm-cyan/white conical beam radiating from Willy's helmet lamp."""
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
    lx, ly = float(lamp_pos[0]), float(lamp_pos[1])
    dx = xx - lx
    dy = yy - ly

    # Aim slightly upward-right (+5 deg) widening into top-right cavern air
    ang = np.arctan2(dy, dx)
    target_ang = np.deg2rad(-4.5)
    ang_diff = np.abs(ang - target_ang)
    half_cone = np.deg2rad(16.5)

    in_front = dx >= -6.0
    cone = np.clip(1.0 - (ang_diff / half_cone) ** 1.6, 0.0, 1.0)
    cone = np.where(in_front, cone ** 1.4, 0.0)

    r_dist = np.sqrt(dx ** 2 + dy ** 2)
    falloff = np.exp(-r_dist / 390.0) * (1.0 - np.exp(-r_dist / 12.0) * 0.1)
    core = np.clip(1.0 - (r_dist / 58.0), 0.0, 1.0) ** 2.0

    alpha = np.clip(cone * falloff * 145.0 + core * 185.0, 0.0, 235.0)
    rr = np.clip(210.0 + 45.0 * core, 0, 255)
    gg = np.clip(236.0 + 19.0 * core, 0, 255)
    bb = np.clip(252.0 + 3.0 * core, 0, 255)
    beam = np.stack([rr, gg, bb, alpha], axis=2).astype(np.uint8)
    return Image.fromarray(beam, mode="RGBA").filter(ImageFilter.GaussianBlur(radius=3.5))


def draw_spectrum_stripes(canvas: Image.Image) -> None:
    """45-degree ZX Spectrum rainbow ribbon in the top-right corner."""
    overlay = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    dr = ImageDraw.Draw(overlay)
    colors = [
        (236, 28, 36, 255),   # Red
        (246, 210, 28, 255),  # Yellow
        (36, 198, 58, 255),   # Green
        (28, 202, 245, 255),  # Cyan
    ]
    y_top = MARGIN - 8
    y_bot = 212
    dy = y_bot - y_top
    start_x = 636
    stripe_w = 50
    step_x = 58
    for i, col in enumerate(colors):
        bx = start_x + i * step_x
        poly = [
            (bx + dy, y_top),
            (bx + dy + stripe_w, y_top),
            (bx + stripe_w, y_bot),
            (bx, y_bot),
        ]
        dr.polygon(poly, fill=col)
    canvas.alpha_composite(overlay)


def draw_brick_floor(canvas: Image.Image, top_y: int) -> None:
    """Beveled red Central Cavern brickwork across the bottom of the squircle."""
    floor = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    dr = ImageDraw.Draw(floor)
    mortar = (28, 6, 6, 255)
    dr.rectangle([0, top_y, SIZE, SIZE], fill=mortar)

    brick_h = 74
    brick_w = 132
    gap = 6
    for row in range(3):
        y0 = top_y + gap + row * (brick_h + gap)
        y1 = y0 + brick_h
        offset = (brick_w // 2) if (row % 2 == 1) else 0
        for col in range(-1, SIZE // brick_w + 2):
            x0 = col * (brick_w + gap) - offset
            x1 = x0 + brick_w
            dr.rectangle([x0, y0, x1, y1], fill=(198, 24, 24, 255))
            # Crisp top highlight & bottom shadow bevel
            dr.rectangle([x0, y0, x1, y0 + 7], fill=(248, 72, 68, 255))
            dr.rectangle([x0, y0, x0 + 6, y1], fill=(228, 48, 44, 255))
            dr.rectangle([x0, y1 - 8, x1, y1], fill=(118, 12, 12, 255))
    canvas.alpha_composite(floor)


def make_squircle_masks() -> tuple[Image.Image, Image.Image]:
    """4x supersampled anti-aliased squircle interior mask + crisp slate outer border."""
    ss = 4
    w = SIZE * ss
    m_fill = Image.new("L", (w, w), 0)
    dr_f = ImageDraw.Draw(m_fill)
    dr_f.rounded_rectangle(
        [MARGIN * ss, MARGIN * ss, (SIZE - MARGIN) * ss - 1, (SIZE - MARGIN) * ss - 1],
        radius=RADIUS * ss,
        fill=255,
    )
    mask_down = m_fill.resize((SIZE, SIZE), Image.Resampling.LANCZOS)

    # Subtle outer slate border ring matching macOS Manic Miner icon silhouette
    border_ss = Image.new("RGBA", (w, w), (0, 0, 0, 0))
    dr_b = ImageDraw.Draw(border_ss)
    dr_b.rounded_rectangle(
        [MARGIN * ss, MARGIN * ss, (SIZE - MARGIN) * ss - 1, (SIZE - MARGIN) * ss - 1],
        radius=RADIUS * ss,
        outline=(64, 72, 98, 255),
        width=9 * ss,
    )
    border_down = border_ss.resize((SIZE, SIZE), Image.Resampling.LANCZOS)
    return mask_down, border_down


def main() -> None:
    willy, lamp_local = clean_hero_willy()
    target_h = 682
    scale = target_h / willy.height
    nw = int(round(willy.width * scale))
    willy_scaled = willy.resize((nw, target_h), Image.Resampling.LANCZOS)

    floor_top_y = 808
    # Position Willy centered around x=470 so stride + headlamp beam fill squircle cleanly
    px = int(round(470 - nw * 0.50))
    py = floor_top_y - target_h + 6  # plant boots firmly onto brick top edge

    lamp_world = (px + int(round(lamp_local[0] * scale)), py + int(round(lamp_local[1] * scale)))

    comp = draw_cavern_backdrop()
    comp.alpha_composite(draw_headlamp_beam(lamp_world))
    draw_spectrum_stripes(comp)
    draw_brick_floor(comp, floor_top_y)

    # Subtle grounded contact shadow beneath both boots
    shadow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    sdr = ImageDraw.Draw(shadow)
    sdr.ellipse([px + 20, floor_top_y - 10, px + nw - 14, floor_top_y + 18], fill=(0, 0, 0, 155))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=9))
    comp.alpha_composite(shadow)

    comp.alpha_composite(willy_scaled, (px, py))

    # Clip to supersampled macOS squircle and overlay crisp rim
    sq_mask, rim = make_squircle_masks()
    final_icon = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    final_icon.paste(comp, (0, 0), mask=sq_mask)
    final_icon.alpha_composite(rim)

    final_icon.save(ICON_PNG, format="PNG")
    print(f"Saved {SIZE}x{SIZE} AppIcon -> {ICON_PNG}")

    # Build multi-size Dock QA sheet on dark & light macOS Dock panels
    QA_PNG.parent.mkdir(parents=True, exist_ok=True)
    qa = Image.new("RGB", (980, 560), (26, 28, 34))
    qdr = ImageDraw.Draw(qa)
    qdr.text((20, 14), "Manic Miner AppIcon QA (512, 128, 64, 32 on Dark & Light Dock)", fill=(255, 240, 150))

    sizes = [256, 128, 64, 32]
    for row, bg in enumerate([(24, 26, 32), (228, 232, 238)]):
        y0 = 48 + row * 256
        panel = Image.new("RGBA", (940, 236), (*bg, 255))
        x_cur = 24
        for sz in sizes:
            thumb = final_icon.resize((sz, sz), Image.Resampling.LANCZOS)
            panel.alpha_composite(thumb, (x_cur, (236 - sz) // 2))
            x_cur += sz + 44
        qa.paste(panel.convert("RGB"), (20, y0))
    qa.save(QA_PNG)
    print(f"Saved Dock QA sheet -> {QA_PNG}")


if __name__ == "__main__":
    main()
