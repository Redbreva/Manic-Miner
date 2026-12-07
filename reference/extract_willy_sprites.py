#!/usr/bin/env python3
"""Extracts, Vision-mattes, cleans, and normalizes HiRes Miner Willy sprites from video."""

import shutil
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance
from scipy import ndimage

VIDEO_PATH = Path(
    "/Users/mark/.gemini/antigravity/brain/1b87d3e9-6f25-4542-b98c-cfbca0dc08d8"
    "/.user_uploaded/media_1796633063710_55aa76f9.mp4"
)
OUT_DIR = Path("/Users/mark/Documents/Programming Projects/Games/Manic Miner/assets/sprites_hires")

RAW_DIR = Path("/tmp/willy_raw")
MAT_DIR = Path("/tmp/willy_matted")
QA_DIR = Path("/tmp/willy_qa")

CANVAS_SIZE = 64
ROI_X0, ROI_X1 = 340, 940
ROI_Y0, ROI_Y1 = 10, 710

# Keyframes selected across complete bipedal walk cycles (right, left), standing idles, and front turn
FRAME_MAP: dict[str, int] = {
    "WILLY-R-0": 66,
    "WILLY-R-1": 71,
    "WILLY-R-2": 75,
    "WILLY-R-3": 80,
    "WILLY-R-4": 85,
    "WILLY-R-5": 89,
    "WILLY-R-6": 94,
    "WILLY-R-7": 62,
    "WILLY-L-0": 179,
    "WILLY-L-1": 184,
    "WILLY-L-2": 189,
    "WILLY-L-3": 194,
    "WILLY-L-4": 199,
    "WILLY-L-5": 203,
    "WILLY-L-6": 207,
    "WILLY-L-7": 175,
    "WILLY-IDLE-R": 104,
    "WILLY-IDLE-L": 150,
    "WILLY-TURN": 128,
}

CLASSIC_ALIAS: dict[str, str] = {
    "WILLY-0": "WILLY-R-0",
    "WILLY-1": "WILLY-R-2",
    "WILLY-2": "WILLY-R-4",
    "WILLY-3": "WILLY-R-6",
    "WILLY-4": "WILLY-L-0",
    "WILLY-5": "WILLY-L-2",
    "WILLY-6": "WILLY-L-4",
    "WILLY-7": "WILLY-L-6",
}


def extract_raw_frames() -> None:
    if RAW_DIR.exists():
        shutil.rmtree(RAW_DIR)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(str(VIDEO_PATH))
    if not cap.isOpened():
        raise RuntimeError(f"Failed to open video: {VIDEO_PATH}")

    for name, frame_idx in FRAME_MAP.items():
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
        ok, bgr = cap.read()
        if not ok:
            raise RuntimeError(f"Failed to read frame {frame_idx} for {name}")
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        roi = rgb[ROI_Y0:ROI_Y1, ROI_X0:ROI_X1]
        Image.fromarray(roi).save(RAW_DIR / f"{name}.png")

    cap.release()
    print(f"Extracted {len(FRAME_MAP)} raw Willy frames -> {RAW_DIR}")


def keep_largest_component(arr: np.ndarray, alpha_thresh: int = 24) -> np.ndarray:
    """Keep only the largest connected foreground figure to strip stray dust/beam specks."""
    mask = arr[:, :, 3] >= alpha_thresh
    lbl, n = ndimage.label(mask)
    if n <= 1:
        return arr
    counts = np.bincount(lbl.ravel())
    counts[0] = 0
    best = int(np.argmax(counts))
    out = arr.copy()
    out[lbl != best, 3] = 0
    return out


def clean_fringe_and_studio_lift(arr: np.ndarray, raw_rgb: np.ndarray) -> np.ndarray:
    """Remove dark mine-tunnel fringe halos and apply gentle studio visibility lift for 64x64 sprites."""
    out = arr.copy().astype(np.float32)
    # Restore crisp un-premultiplied RGB from raw video so Vision/NSBitmap premultiplication never darkens edges
    out[:, :, :3] = raw_rgb.astype(np.float32)

    # Trim low-alpha wispy halo and sharpen soft semi-transparent tunnel edges
    alpha = out[:, :, 3]
    out[alpha < 28, 3] = 0.0
    semi = (out[:, :, 3] >= 28) & (out[:, :, 3] < 220)
    if semi.any():
        # Suppress muddy warm brown tunnel bleed on partially transparent boundary pixels
        t = (out[semi, 3] - 28.0) / (220.0 - 28.0)
        out[semi, 3] = np.clip(t * 220.0, 0.0, 255.0)
        # Neutralize faint dark-brown perimeter contamination
        out[semi, :3] = np.clip(out[semi, :3] * (0.88 + 0.12 * t[:, None]), 0.0, 255.0)

    cleaned = keep_largest_component(np.clip(out, 0, 255).astype(np.uint8), alpha_thresh=28)

    # Mild studio lighting lift so yellow helmet, red sweater, cobalt overalls & boots read crisply on pitch black
    rgb_im = Image.fromarray(cleaned[:, :, :3], mode="RGB")
    rgb_im = ImageEnhance.Brightness(rgb_im).enhance(1.18)
    rgb_im = ImageEnhance.Contrast(rgb_im).enhance(1.10)
    rgb_im = ImageEnhance.Color(rgb_im).enhance(1.12)
    lifted = cleaned.copy()
    lifted[:, :, :3] = np.array(rgb_im, dtype=np.uint8)
    lifted[lifted[:, :, 3] == 0, :3] = 0
    return lifted


def tight_crop(arr: np.ndarray) -> np.ndarray:
    ys, xs = np.where(arr[:, :, 3] > 24)
    if len(xs) == 0:
        raise RuntimeError("Empty foreground mask")
    return arr[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]


def center_anchor_x(cropped: np.ndarray) -> float:
    """Compute torso/helmet center X so swinging arms/legs don't wobble the sprite horizontally."""
    a = cropped[:, :, 3] > 128
    # Focus X-centroid on upper/mid 55% (helmet + torso)
    h = cropped.shape[0]
    upper = a[: max(1, int(h * 0.55)), :]
    _, xs = np.where(upper)
    if len(xs) > 0:
        return float(np.mean(xs))
    return cropped.shape[1] * 0.5


def build_qa_sheet(sprites: dict[str, Image.Image]) -> None:
    QA_DIR.mkdir(parents=True, exist_ok=True)
    names = list(FRAME_MAP.keys())
    cols = 8
    tile = 148
    rows = (len(names) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tile + 16, rows * 2 * (tile + 20) + 44), (20, 22, 26))
    dr = ImageDraw.Draw(sheet)
    dr.text((12, 10), "Extracted HiRes Miner Willy (Black #000000 & Magenta #DC28BE QA, 2x Zoom)", fill=(255, 240, 150))

    for i, name in enumerate(names):
        im = sprites[name].resize((128, 128), Image.Resampling.LANCZOS)
        r, c = divmod(i, cols)
        x0 = 8 + c * tile
        for p_idx, bg in enumerate([(0, 0, 0), (220, 40, 190)]):
            y0 = 36 + (r * 2 + p_idx) * (tile + 20)
            card = Image.new("RGBA", (140, 140), (*bg, 255))
            card.alpha_composite(im, (6, 6))
            sheet.paste(card.convert("RGB"), (x0 + 4, y0))
            dr.text((x0 + 6, y0 + 142), name, fill=(225, 230, 240))
    qa_path = QA_DIR / "willy_cutouts_qa.png"
    sheet.save(qa_path)
    print(f"Saved QA contact sheet -> {qa_path}")


def process_all() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cropped: dict[str, np.ndarray] = {}
    for name in FRAME_MAP:
        mat_path = MAT_DIR / f"{name}.png"
        raw_path = RAW_DIR / f"{name}.png"
        mat_arr = np.array(Image.open(mat_path).convert("RGBA"))
        raw_rgb = np.array(Image.open(raw_path).convert("RGB"))
        cleaned = clean_fringe_and_studio_lift(mat_arr, raw_rgb)
        cropped[name] = tight_crop(cleaned)

    # Uniform scale across all 19 frames based on median standing/walking natural height -> 63 px on 64x64 (y=1..63)
    median_h = float(np.median([arr.shape[0] for arr in cropped.values()]))
    max_w = max(arr.shape[1] for arr in cropped.values())
    target_h = 62.5
    uniform_scale = target_h / median_h
    # Guard against any wide stride overflowing left/right of 64px canvas
    if max_w * uniform_scale > 56.0:
        uniform_scale = min(uniform_scale, 56.0 / max_w)
    print(f"Median raw height={median_h:.1f}px, max width={max_w}px -> uniform scale={uniform_scale:.5f}")

    final_sprites: dict[str, Image.Image] = {}
    for name, arr in cropped.items():
        im = Image.fromarray(arr, mode="RGBA")
        nw = max(1, int(round(im.width * uniform_scale)))
        nh = min(63, max(1, int(round(im.height * uniform_scale))))
        resized = im.resize((nw, nh), Image.Resampling.LANCZOS)

        ax = center_anchor_x(arr) * uniform_scale
        px = int(round(32.0 - ax))
        px = max(2, min(CANVAS_SIZE - 2 - nw, px))
        # Ground boot soles firmly on y=63 (canvas bottom row), keeping top >= 1
        py = CANVAS_SIZE - nh

        canvas = Image.new("RGBA", (CANVAS_SIZE, CANVAS_SIZE), (0, 0, 0, 0))
        canvas.alpha_composite(resized, (px, py))

        ca = np.array(canvas)[:, :, 3]
        ys, xs = np.where(ca > 10)
        assert canvas.size == (64, 64) and canvas.mode == "RGBA"
        assert ys.max() >= 62, f"{name} feet floating at y={ys.max()}"
        assert xs.min() >= 2 and xs.max() <= 61, f"{name} clipped horizontally ({xs.min()}..{xs.max()})"

        out_path = OUT_DIR / f"{name}.png"
        canvas.save(out_path, format="PNG", compress_level=6)
        final_sprites[name] = canvas
        print(f"  {name:14s}: size={nw}x{nh}, x={xs.min()}..{xs.max()}, y={ys.min()}..{ys.max()}")

    # Also update classic WILLY-0..7 slots (used on title screen, extra lives row, and fallback)
    for dst_name, src_name in CLASSIC_ALIAS.items():
        final_sprites[src_name].save(OUT_DIR / f"{dst_name}.png", format="PNG", compress_level=6)

    build_qa_sheet(final_sprites)
    print(f"Saved {len(FRAME_MAP) + len(CLASSIC_ALIAS)} HiRes Willy PNGs -> {OUT_DIR}")


if __name__ == "__main__":
    import sys

    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    if mode in ("extract", "all"):
        extract_raw_frames()
    if mode in ("process", "all"):
        process_all()
