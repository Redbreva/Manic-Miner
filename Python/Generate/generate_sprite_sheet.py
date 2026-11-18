"""Generate a side-by-side comparison sheet of all Original 48K vs Hi-Res HD graphics with unique IDs."""

from __future__ import annotations

import os
import sys
import pygame

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
_HERE = os.path.dirname(os.path.abspath(__file__))
_PYTHON_DIR = os.path.dirname(_HERE) if os.path.basename(_HERE) == "Generate" else _HERE
sys.path.insert(0, _PYTHON_DIR)

import data
from hires_art import HiResArtBank
from spectrum import SPECTRUM_PALETTE


def _spec_rgb(attr: int) -> tuple[int, int, int]:
    bright = 8 if (attr & 0x40) else 0
    c = SPECTRUM_PALETTE[(attr & 7) | bright]
    return int(c[0]), int(c[1]), int(c[2])


def _render_orig_16(raw_32: bytes, attr: int, size: int = 48) -> pygame.Surface:
    s = pygame.Surface((16, 16), pygame.SRCALPHA)
    col = _spec_rgb(attr | 0x40)
    if not any(col):
        col = (220, 220, 220)
    for py in range(16):
        bits = (raw_32[py * 2] << 8) | raw_32[py * 2 + 1]
        for px in range(16):
            if (bits >> (15 - px)) & 1:
                s.set_at((px, py), (*col, 255))
    return pygame.transform.scale(s, (size, size))


def _render_orig_8(pix_8: bytes, attr: int, size: int = 32) -> pygame.Surface:
    s = pygame.Surface((8, 8), pygame.SRCALPHA)
    col = _spec_rgb(attr | 0x40)
    if not any(col):
        col = (220, 220, 220)
    for py in range(8):
        b = pix_8[py]
        for px in range(8):
            if (b >> (7 - px)) & 1:
                s.set_at((px, py), (*col, 255))
    return pygame.transform.scale(s, (size, size))


def main() -> None:
    pygame.init()
    art = HiResArtBank()
    font = pygame.font.SysFont("Menlo,Monaco,Courier New,monospace", 12, bold=True)
    hdr_font = pygame.font.SysFont("Menlo,Monaco,Courier New,monospace", 16, bold=True)

    # Collect entries: (uid, orig_surf, hires_surf)
    entries: list[tuple[str, pygame.Surface, pygame.Surface]] = []

    # 1. Willy frames
    for f in range(8):
        entries.append((
            f"WILLY-{f}",
            _render_orig_16(data.WILLY_SPRITES[f], 0x47, 48),
            pygame.transform.smoothscale(art.get_willy_sprite(f, data.WILLY_SPRITES[f]), (48, 48)),
        ))

    # 2. Per-cavern items, portals, tiles, and guardians
    tile_names = ["", "FLOOR", "CRUMB", "WALL", "CONV", "NAST1", "NAST2", "EXTRA"]
    for c_idx, raw in enumerate(data.CAVERNS):
        # Item
        item_attr = raw[0x275]
        item_pix = raw[0x2B4:0x2BC]
        if item_attr != 0xFF:
            entries.append((
                f"C{c_idx:02d}-ITEM",
                _render_orig_8(item_pix, item_attr, 40),
                pygame.transform.smoothscale(art.get_item_sprite(c_idx, item_attr), (40, 40)),
            ))

        # Portal
        p_attr = raw[0x28F]
        p_raw = raw[0x290:0x2B0]
        entries.append((
            f"C{c_idx:02d}-PORTAL",
            _render_orig_16(p_raw, p_attr, 48),
            pygame.transform.smoothscale(art.get_portal_sprite(p_attr, True, p_raw, 0), (48, 48)),
        ))

        # Tiles 1..7
        for t in range(1, 8):
            base = 0x220 + t * 9
            t_attr = raw[base]
            t_pix = raw[base + 1 : base + 9]
            if any(t_pix):
                entries.append((
                    f"C{c_idx:02d}-{tile_names[t]}",
                    _render_orig_8(t_pix, t_attr, 40),
                    pygame.transform.smoothscale(art.get_tile(t, t_attr, t_pix, c_idx), (40, 40)),
                ))

        # Guardians (first H-guardian frame 0 & 4, V-guardian frame 0, special)
        g_gfx = raw[0x300:0x400]
        h_attr = raw[0x2BE]
        if h_attr != 0xFF and h_attr != 0:
            entries.append((
                f"C{c_idx:02d}-HGUARD",
                _render_orig_16(g_gfx[0:32], h_attr & 0x7F, 48),
                pygame.transform.smoothscale(art.get_guardian_sprite(c_idx, h_attr, 0), (48, 48)),
            ))
        if c_idx == 4:
            entries.append((
                "C04-EUGENE",
                _render_orig_16(raw[0x2E0:0x300], 0x47, 48),
                pygame.transform.smoothscale(art.get_guardian_sprite(4, 0x47, 0, is_eugene=True), (48, 48)),
            ))
        elif c_idx in (7, 11):
            entries.append((
                f"C{c_idx:02d}-KONG",
                _render_orig_16(g_gfx[0:32], 0x44, 48),
                pygame.transform.smoothscale(art.get_guardian_sprite(c_idx, 0x44, 0, is_kong=True), (48, 48)),
            ))
        elif c_idx == 13:
            v_attr = raw[0x2DD]
            entries.append((
                "C13-SKYLAB",
                _render_orig_16(g_gfx[0:32], v_attr, 48),
                pygame.transform.smoothscale(art.get_guardian_sprite(13, v_attr, 0, is_skylab=True), (48, 48)),
            ))
        elif c_idx >= 8 and raw[0x2DD] != 0xFF:
            v_attr = raw[0x2DD]
            entries.append((
                f"C{c_idx:02d}-VGUARD",
                _render_orig_16(g_gfx[0:32], v_attr, 48),
                pygame.transform.smoothscale(art.get_guardian_sprite(c_idx, v_attr, 0), (48, 48)),
            ))

    cols = 6
    cell_w = 210
    cell_h = 86
    rows = (len(entries) + cols - 1) // cols
    sheet = pygame.Surface((cols * cell_w + 20, rows * cell_h + 60))
    sheet.fill((14, 16, 26))

    title = hdr_font.render(
        f"Manic Miner — Original 48K vs Hi-Res HD Sprite & Tile Reference ({len(entries)} items)",
        True,
        (255, 235, 140),
    )
    sheet.blit(title, (16, 16))

    for i, (uid, orig_s, hi_s) in enumerate(entries):
        r = i // cols
        c = i % cols
        x = 10 + c * cell_w
        y = 50 + r * cell_h
        card = pygame.Rect(x, y, cell_w - 8, cell_h - 8)
        pygame.draw.rect(sheet, (24, 28, 42), card, border_radius=6)
        pygame.draw.rect(sheet, (55, 62, 88), card, 1, border_radius=6)

        lbl = font.render(uid, True, (180, 225, 255))
        sheet.blit(lbl, (x + 8, y + 5))

        sheet.blit(orig_s, (x + 14, y + 24))
        arrow = font.render("->", True, (130, 140, 165))
        sheet.blit(arrow, (x + 76, y + 40))
        sheet.blit(hi_s, (x + 108, y + 24))

    out_path = os.path.join(_PYTHON_DIR, "sprite_comparison.png")
    pygame.image.save(sheet, out_path)
    print(f"Saved {out_path} ({sheet.get_width()}x{sheet.get_height()}, {len(entries)} entries)")
    pygame.quit()


if __name__ == "__main__":
    main()
