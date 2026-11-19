"""Generate two side-by-side Original 48K vs Hi-Res HD comparison sheets:
1. Python/sprite_comparison.png — All 64x64 Sprites (Miner Willy, Horizontal Guardians, Vertical Guardians, Eugene, Kong, Skylabs, and Portals), grouped by sprite category.
2. Python/blocks_comparison.png — All 32x32 Blocks & Items, grouped by type (ITEM, FLOOR, CRUMB, WALL, CONV, NAST1, NAST2, EXTRA).
"""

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


def _render_grouped_sheet(
    title_text: str,
    sections: list[tuple[str, list[tuple[str, pygame.Surface, pygame.Surface]]]],
    out_path: str,
    cols: int = 8,
    cell_w: int = 210,
    cell_h: int = 86,
) -> None:
    font = pygame.font.SysFont("Menlo,Monaco,Courier New,monospace", 12, bold=True)
    sec_font = pygame.font.SysFont("Menlo,Monaco,Courier New,monospace", 14, bold=True)
    hdr_font = pygame.font.SysFont("Menlo,Monaco,Courier New,monospace", 16, bold=True)

    sec_hdr_h = 34
    total_entries = sum(len(items) for _, items in sections)
    total_h = 56
    for _, items in sections:
        if not items:
            continue
        rows = (len(items) + cols - 1) // cols
        total_h += sec_hdr_h + rows * cell_h + 10

    sheet = pygame.Surface((cols * cell_w + 20, total_h))
    sheet.fill((14, 16, 26))

    title = hdr_font.render(f"{title_text} ({total_entries} entries)", True, (255, 235, 140))
    sheet.blit(title, (16, 16))

    cur_y = 50
    for sec_title, items in sections:
        if not items:
            continue
        # Section banner bar
        banner_rect = pygame.Rect(10, cur_y, cols * cell_w - 8, 26)
        pygame.draw.rect(sheet, (32, 38, 58), banner_rect, border_radius=5)
        pygame.draw.rect(sheet, (78, 92, 134), banner_rect, 1, border_radius=5)
        sec_lbl = sec_font.render(f"{sec_title} ({len(items)})", True, (255, 214, 102))
        sheet.blit(sec_lbl, (20, cur_y + 5))
        cur_y += sec_hdr_h

        for i, (uid, orig_s, hi_s) in enumerate(items):
            r = i // cols
            c = i % cols
            x = 10 + c * cell_w
            y = cur_y + r * cell_h
            card = pygame.Rect(x, y, cell_w - 8, cell_h - 8)
            pygame.draw.rect(sheet, (24, 28, 42), card, border_radius=6)
            pygame.draw.rect(sheet, (55, 62, 88), card, 1, border_radius=6)

            lbl = font.render(uid, True, (180, 225, 255))
            sheet.blit(lbl, (x + 8, y + 5))

            sheet.blit(orig_s, (x + 14, y + 24))
            arrow = font.render("->", True, (130, 140, 165))
            sheet.blit(arrow, (x + 76, y + 40))
            sheet.blit(hi_s, (x + 108, y + 24))

        rows = (len(items) + cols - 1) // cols
        cur_y += rows * cell_h + 10

    pygame.image.save(sheet, out_path)
    print(f"Saved {out_path} ({sheet.get_width()}x{sheet.get_height()}, {total_entries} entries)")


def main() -> None:
    pygame.init()
    art = HiResArtBank()

    # ------------------------------------------------------------------
    # Sheet 1: 64x64 Sprites (Willy, H-Guardians, V-Guardians, Bosses/Special, Portals)
    # ------------------------------------------------------------------
    willy_entries: list[tuple[str, pygame.Surface, pygame.Surface]] = []
    hguard_entries: list[tuple[str, pygame.Surface, pygame.Surface]] = []
    vguard_entries: list[tuple[str, pygame.Surface, pygame.Surface]] = []
    special_entries: list[tuple[str, pygame.Surface, pygame.Surface]] = []
    portal_entries: list[tuple[str, pygame.Surface, pygame.Surface]] = []

    for f in range(8):
        willy_entries.append((
            f"WILLY-{f}",
            _render_orig_16(data.WILLY_SPRITES[f], 0x47, 48),
            pygame.transform.smoothscale(art.get_willy_sprite(f, data.WILLY_SPRITES[f]), (48, 48)),
        ))

    # ------------------------------------------------------------------
    # Sheet 2: 32x32 Blocks & Items grouped by Type (ITEM, FLOOR, CRUMB, WALL, CONV, NAST1, NAST2, EXTRA)
    # ------------------------------------------------------------------
    tile_names = ["", "FLOOR", "CRUMB", "WALL", "CONV", "NAST1", "NAST2", "EXTRA"]
    block_groups: dict[str, list[tuple[str, pygame.Surface, pygame.Surface]]] = {
        "ITEM": [],
        "FLOOR": [],
        "CRUMB": [],
        "WALL": [],
        "CONV": [],
        "NAST1": [],
        "NAST2": [],
        "EXTRA": [],
    }

    for c_idx, raw in enumerate(data.CAVERNS):
        # 1. Item (32x32)
        item_attr = raw[0x275]
        item_pix = raw[0x2B4:0x2BC]
        if item_attr != 0xFF:
            block_groups["ITEM"].append((
                f"C{c_idx:02d}-ITEM",
                _render_orig_8(item_pix, item_attr, 40),
                pygame.transform.smoothscale(art.get_item_sprite(c_idx, item_attr), (40, 40)),
            ))

        # 2. Portal (64x64)
        p_attr = raw[0x28F]
        p_raw = raw[0x290:0x2B0]
        portal_entries.append((
            f"C{c_idx:02d}-PORTAL",
            _render_orig_16(p_raw, p_attr, 48),
            pygame.transform.smoothscale(art.get_portal_sprite(p_attr, True, p_raw, 0, c_idx), (48, 48)),
        ))

        # 3. Tiles 1..7 (32x32)
        for t in range(1, 8):
            base = 0x220 + t * 9
            t_attr = raw[base]
            t_pix = raw[base + 1 : base + 9]
            if any(t_pix):
                t_name = tile_names[t]
                block_groups[t_name].append((
                    f"C{c_idx:02d}-{t_name}",
                    _render_orig_8(t_pix, t_attr, 40),
                    pygame.transform.smoothscale(art.get_tile(t, t_attr, t_pix, c_idx), (40, 40)),
                ))

        # 4. Guardians (64x64)
        g_gfx = raw[0x300:0x400]
        h_attr = raw[0x2BE]
        use_4_7 = c_idx not in (0, 1, 2, 3, 4, 5, 6, 9, 15)
        h_orig_off = 128 if use_4_7 else 0
        if h_attr != 0xFF and h_attr != 0:
            hguard_entries.append((
                f"C{c_idx:02d}-HGUARD",
                _render_orig_16(g_gfx[h_orig_off : h_orig_off + 32], h_attr & 0x7F, 48),
                pygame.transform.smoothscale(art.get_guardian_sprite(c_idx, h_attr, 0), (48, 48)),
            ))
        if c_idx == 4:
            special_entries.append((
                "C04-EUGENE",
                _render_orig_16(raw[0x2E0:0x300], 0x47, 48),
                pygame.transform.smoothscale(art.get_guardian_sprite(4, 0x47, 0, is_eugene=True), (48, 48)),
            ))
        elif c_idx in (7, 11):
            special_entries.append((
                f"C{c_idx:02d}-KONG",
                _render_orig_16(g_gfx[0:32], 0x44, 48),
                pygame.transform.smoothscale(art.get_guardian_sprite(c_idx, 0x44, 0, is_kong=True), (48, 48)),
            ))
        if c_idx == 13:
            v_attr = raw[0x2DD]
            special_entries.append((
                "C13-SKYLAB",
                _render_orig_16(g_gfx[0:32], v_attr, 48),
                pygame.transform.smoothscale(art.get_guardian_sprite(13, v_attr, 0, is_skylab=True), (48, 48)),
            ))
        elif c_idx >= 8 and raw[0x2DD] != 0xFF:
            v_attr = raw[0x2DD]
            vguard_entries.append((
                f"C{c_idx:02d}-VGUARD",
                _render_orig_16(g_gfx[0:32], v_attr, 48),
                pygame.transform.smoothscale(art.get_guardian_sprite(c_idx, v_attr, 0, is_vguard=True), (48, 48)),
            ))

    sprite_sections = [
        ("MINER WILLY (64x64)", willy_entries),
        ("HORIZONTAL GUARDIANS — C00..C19 HGUARD (64x64)", hguard_entries),
        ("VERTICAL GUARDIANS — VGUARD (64x64)", vguard_entries),
        ("SPECIAL GUARDIANS — EUGENE, KONG BEAST & SKYLAB (64x64)", special_entries),
        ("CAVERN PORTALS — C00..C19 PORTAL (64x64)", portal_entries),
    ]
    _render_grouped_sheet(
        "Manic Miner — 64x64 Sprites Reference (Original 48K vs Hi-Res HD)",
        sprite_sections,
        os.path.join(_PYTHON_DIR, "sprite_comparison.png"),
    )

    block_sections = [
        ("COLLECTIBLE ITEMS — C00..C19 ITEM (32x32)", block_groups["ITEM"]),
        ("SOLID FLOOR BLOCKS — C00..C19 FLOOR (32x32)", block_groups["FLOOR"]),
        ("CRUMBLING FLOOR BLOCKS — C00..C19 CRUMB (32x32)", block_groups["CRUMB"]),
        ("WALL BLOCKS — C00..C19 WALL (32x32)", block_groups["WALL"]),
        ("CONVEYOR BELTS — C00..C19 CONV (32x32)", block_groups["CONV"]),
        ("HAZARD BLOCKS 1 (SPIKY BUSHES) — C00..C19 NAST1 (32x32)", block_groups["NAST1"]),
        ("HAZARD BLOCKS 2 — C00..C19 NAST2 (32x32)", block_groups["NAST2"]),
        ("EXTRA / SWITCH BLOCKS — EXTRA (32x32)", block_groups["EXTRA"]),
    ]
    _render_grouped_sheet(
        "Manic Miner — 32x32 Blocks & Items Reference (Original 48K vs Hi-Res HD)",
        block_sections,
        os.path.join(_PYTHON_DIR, "blocks_comparison.png"),
        cols=8,
    )
    pygame.quit()


if __name__ == "__main__":
    main()
