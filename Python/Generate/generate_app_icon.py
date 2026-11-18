"""Generate the macOS App & Taskbar icon (manic_miner.png & manic_miner.icns) using the 3D Hi-Res Miner Willy sprite."""

from __future__ import annotations

import os
import subprocess
import tempfile
import numpy as np
from PIL import Image, ImageDraw

from generate_realistic_willy import _render_willy_frame


def build_hires_icon() -> Image.Image:
    S = 512
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)

    # 1. Rounded-rectangle macOS squircle mask (margin 32..480, corner radius 96)
    mask_img = Image.new("L", (S, S), 0)
    mdraw = ImageDraw.Draw(mask_img)
    mdraw.rounded_rectangle((32, 32, 480, 480), radius=96, fill=255)
    mask_arr = np.array(mask_img, dtype=np.float32) / 255.0

    # 2. Deep atmospheric cavern background gradient with subtle golden headlamp spotlight glow
    rgb = np.zeros((S, S, 3), dtype=np.float32)
    t_y = np.clip((yy - 32.0) / 448.0, 0.0, 1.0)
    rgb[..., 0] = 10.0 + 14.0 * t_y
    rgb[..., 1] = 14.0 + 20.0 * t_y
    rgb[..., 2] = 28.0 + 38.0 * t_y

    # Subtle cyan/warm headlamp beam cone radiating from Willy's helmet lamp (265, 118) toward top-right
    dx_b = xx - 265.0
    dy_b = yy - 118.0
    beam_dist = np.sqrt(dx_b * dx_b + dy_b * dy_b + 1e-6)
    beam_ang = np.arctan2(dy_b, dx_b)
    beam_cone = np.exp(-((beam_ang + 0.12) ** 2) / 0.18) * np.exp(-beam_dist / 240.0) * (dx_b > -10.0)
    rgb[..., 0] += beam_cone * 95.0
    rgb[..., 1] += beam_cone * 145.0
    rgb[..., 2] += beam_cone * 165.0

    rgba = np.zeros((S, S, 4), dtype=np.uint8)
    rgba[..., 0:3] = np.clip(rgb, 0.0, 255.0).astype(np.uint8)
    rgba[..., 3] = np.clip(mask_arr * 255.0, 0.0, 255.0).astype(np.uint8)
    canvas = Image.fromarray(rgba, mode="RGBA")
    draw = ImageDraw.Draw(canvas)

    # 3. Classic ZX Spectrum 4-colour rainbow stripes in top-right corner of the badge
    stripe_img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(stripe_img)
    stripe_cols = [
        (235, 36, 42, 255),    # Red
        (248, 214, 38, 255),   # Yellow
        (42, 224, 68, 255),    # Green
        (38, 218, 248, 255),   # Cyan
    ]
    for i, scol in enumerate(stripe_cols):
        ox = 306 + i * 28
        pts = [(ox, 98), (ox + 20, 98), (ox + 72, 42), (ox + 52, 42)]
        sdraw.polygon(pts, fill=scol)
    canvas = Image.alpha_composite(canvas, stripe_img)

    # 4. 3D Shaded Crimson Cavern Brick Platform across the bottom (y = 404..476)
    plat_img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(plat_img)
    pdraw.rectangle((32, 404, 480, 480), fill=(188, 24, 28, 255))
    pdraw.line((32, 406, 480, 406), fill=(255, 96, 88, 235), width=4)
    pdraw.line((32, 442, 480, 442), fill=(48, 6, 8, 255), width=6)
    for bx in range(84, 460, 56):
        pdraw.line((bx, 404, bx, 442), fill=(48, 6, 8, 255), width=6)
        pdraw.line((bx + 28, 442, bx + 28, 480), fill=(48, 6, 8, 255), width=6)
    canvas = Image.alpha_composite(canvas, plat_img)

    # 5. Render 3D Hi-Res Miner Willy directly from the 256x256 3D raycaster at 336x336
    #    standing on top of the crimson brick ledge (y = 72..408)!
    willy_big = _render_willy_frame(walk_step=0, facing_left=False, out_size=336)
    canvas.paste(willy_big, (82, 72), willy_big)

    # 6. Clip the entire composite cleanly to the rounded-rectangle squircle mask, then draw the metallic border
    canvas.putalpha(mask_img)
    bdraw = ImageDraw.Draw(canvas)
    bdraw.rounded_rectangle((32, 32, 480, 480), radius=96, outline=(62, 70, 96, 255), width=6)

    return canvas


def main() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    base_dir = os.path.dirname(here) if os.path.basename(here) == "Generate" else here
    assets_dir = os.path.join(base_dir, "assets")
    preview_dir = os.path.join(base_dir, "Preview")
    os.makedirs(assets_dir, exist_ok=True)
    os.makedirs(preview_dir, exist_ok=True)

    icon_img = build_hires_icon()
    png_path = os.path.join(assets_dir, "manic_miner.png")
    icns_path = os.path.join(assets_dir, "manic_miner.icns")
    icon_img.save(png_path)
    icon_img.save(os.path.join(preview_dir, "icon_preview.png"))
    print(f"Saved {png_path} ({icon_img.size})")

    # Build macOS .icns bundle directly via Pillow (saves multi-resolution ICNS natively)
    icon_1024 = icon_img.resize((1024, 1024), Image.Resampling.LANCZOS)
    icon_1024.save(icns_path, format="ICNS")
    print(f"Saved {icns_path}")


if __name__ == "__main__":
    main()
