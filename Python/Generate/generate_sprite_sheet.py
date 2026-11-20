"""Generate three visual comparison sheets for Manic Miner Hi-Res assets:
1. Python/sprite_comparison.png — All 64x64 Sprites (Lo-Res | Archived | Hi-Res), grouped by sprite category.
2. Python/blocks_comparison.png — All 32x32 Blocks & Items (Lo-Res | Archived | Hi-Res), grouped by type.
3. Python/levels_comparison.png — All 20 Caverns (C00..C19), one row per level with Archived Hi-Res (left) vs New Hi-Res (right).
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
from game import GameState, ManicMinerGame
from hires_art import HiResArtBank
from spectrum import SPECTRUM_PALETTE, SpectrumDisplay


class _NullAudio:
    """Silent audio stub for headless level screen-grab rendering."""

    def __getattr__(self, _name: str):
        return lambda *a, **kw: None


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
    sections: list[tuple[str, list[tuple[str, pygame.Surface, pygame.Surface, pygame.Surface]]]],
    out_path: str,
    cols: int = 6,
    cell_w: int = 270,
    cell_h: int = 98,
) -> None:
    font = pygame.font.SysFont("Menlo,Monaco,Courier New,monospace", 12, bold=True)
    sub_font = pygame.font.SysFont("Menlo,Monaco,Courier New,monospace", 9, bold=True)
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

    lbl_lo = sub_font.render("LO-RES", True, (145, 158, 188))
    lbl_arc = sub_font.render("ARCHIVE", True, (180, 170, 130))
    lbl_new = sub_font.render("HI-RES", True, (130, 225, 170))
    arrow = font.render(">", True, (110, 122, 150))

    slot_centers = (42, 131, 220)
    slot_labels = (lbl_lo, lbl_arc, lbl_new)

    cur_y = 50
    for sec_title, items in sections:
        if not items:
            continue
        banner_rect = pygame.Rect(10, cur_y, cols * cell_w - 8, 26)
        pygame.draw.rect(sheet, (32, 38, 58), banner_rect, border_radius=5)
        pygame.draw.rect(sheet, (78, 92, 134), banner_rect, 1, border_radius=5)
        sec_lbl = sec_font.render(f"{sec_title} ({len(items)})", True, (255, 214, 102))
        sheet.blit(sec_lbl, (20, cur_y + 5))
        cur_y += sec_hdr_h

        for i, (uid, orig_s, arch_s, hi_s) in enumerate(items):
            r = i // cols
            c = i % cols
            x = 10 + c * cell_w
            y = cur_y + r * cell_h
            card = pygame.Rect(x, y, cell_w - 8, cell_h - 8)
            pygame.draw.rect(sheet, (24, 28, 42), card, border_radius=6)
            pygame.draw.rect(sheet, (55, 62, 88), card, 1, border_radius=6)

            lbl = font.render(uid, True, (180, 225, 255))
            sheet.blit(lbl, (x + 8, y + 4))

            for cx, surf, sub_lbl in zip(slot_centers, (orig_s, arch_s, hi_s), slot_labels):
                box = pygame.Rect(x + cx - 26, y + 21, 52, 52)
                pygame.draw.rect(sheet, (12, 14, 22), box, border_radius=4)
                pygame.draw.rect(sheet, (40, 46, 68), box, 1, border_radius=4)
                sw, sh = surf.get_size()
                sheet.blit(surf, (x + cx - sw // 2, y + 47 - sh // 2))
                sheet.blit(sub_lbl, (x + cx - sub_lbl.get_width() // 2, y + 75))

            sheet.blit(arrow, (x + 83, y + 40))
            sheet.blit(arrow, (x + 172, y + 40))

        rows = (len(items) + cols - 1) // cols
        cur_y += rows * cell_h + 10

    pygame.image.save(sheet, out_path)
    print(f"Saved {out_path} ({sheet.get_width()}x{sheet.get_height()}, {total_entries} entries)")


def _render_levels_comparison(
    arch_art: HiResArtBank,
    new_art: HiResArtBank,
    out_path: str,
) -> None:
    """Render all 20 caverns (C00..C19) side by side: Archived Hi-Res (left) vs New Hi-Res (right)."""
    disp = SpectrumDisplay()
    game = ManicMinerGame(disp, _NullAudio())
    game.hires_mode = True
    game.start_new_game(demo=False)

    pw, ph = 512, 256
    pad_x = 16
    gap_x = 16
    row_hdr_h = 26
    row_gap = 12
    row_h = row_hdr_h + ph + row_gap
    top_h = 62

    sheet_w = pad_x * 2 + pw * 2 + gap_x
    sheet_h = top_h + len(data.CAVERNS) * row_h + 10
    sheet = pygame.Surface((sheet_w, sheet_h))
    sheet.fill((14, 16, 26))

    hdr_font = pygame.font.SysFont("Menlo,Monaco,Courier New,monospace", 17, bold=True)
    col_font = pygame.font.SysFont("Menlo,Monaco,Courier New,monospace", 13, bold=True)
    row_font = pygame.font.SysFont("Menlo,Monaco,Courier New,monospace", 13, bold=True)

    title = hdr_font.render(
        "Manic Miner — In-Situ Level Comparison (Archived Hi-Res vs New Hi-Res, 20 Caverns)",
        True,
        (255, 235, 140),
    )
    sheet.blit(title, (pad_x, 12))

    col_left = col_font.render("ARCHIVED HI-RES (sprites_hires_archive)", True, (220, 200, 130))
    col_right = col_font.render("NEW HI-RES (sprites_hires)", True, (130, 235, 175))
    sheet.blit(col_left, (pad_x + (pw - col_left.get_width()) // 2, 38))
    sheet.blit(col_right, (pad_x + pw + gap_x + (pw - col_right.get_width()) // 2, 38))

    keys = pygame.key.get_pressed()
    dummy_disp = pygame.Surface((256, 192))
    play_rect = pygame.Rect(0, 0, pw, int(ph * 1.5))

    for c_idx in range(len(data.CAVERNS)):
        game.load_cavern(c_idx)
        game.state = GameState.PLAYING
        # Advance 1 game frame so guardians, items, and live tiles are all drawn on screen
        game._step_game_frame(keys)
        disp.render_to(dummy_disp)

        cavern_name = data.CAVERNS[c_idx][0x200:0x220].decode("ascii", errors="ignore").strip()
        ry = top_h + c_idx * row_h

        banner = pygame.Rect(pad_x, ry, pw * 2 + gap_x, row_hdr_h - 4)
        pygame.draw.rect(sheet, (32, 38, 58), banner, border_radius=4)
        pygame.draw.rect(sheet, (78, 92, 134), banner, 1, border_radius=4)
        lbl = row_font.render(f"C{c_idx:02d} — {cavern_name}", True, (255, 214, 102))
        sheet.blit(lbl, (pad_x + 10, ry + 3))

        img_y = ry + row_hdr_h

        # Left: Archived Hi-Res
        game.hires_art = arch_art
        arch_surf = pygame.Surface((pw, ph))
        game.render_hires_playfield(arch_surf, play_rect)
        sheet.blit(arch_surf, (pad_x, img_y))
        pygame.draw.rect(sheet, (80, 86, 112), (pad_x - 1, img_y - 1, pw + 2, ph + 2), 1)

        # Right: New Hi-Res (exact same frame/state)
        game.hires_art = new_art
        new_surf = pygame.Surface((pw, ph))
        game.render_hires_playfield(new_surf, play_rect)
        sheet.blit(new_surf, (pad_x + pw + gap_x, img_y))
        pygame.draw.rect(
            sheet, (80, 126, 102), (pad_x + pw + gap_x - 1, img_y - 1, pw + 2, ph + 2), 1
        )

    pygame.image.save(sheet, out_path)
    print(f"Saved {out_path} ({sheet.get_width()}x{sheet.get_height()}, {len(data.CAVERNS)} levels)")


def main() -> None:
    pygame.init()
    archive_dir = os.path.join(_PYTHON_DIR, "assets", "sprites_hires_archive")
    arch_art = HiResArtBank(sprites_dir=archive_dir)
    new_art = HiResArtBank()

    # ------------------------------------------------------------------
    # Sheet 1: 64x64 Sprites (Willy, H-Guardians, V-Guardians, Bosses/Special, Portals)
    # ------------------------------------------------------------------
    willy_entries: list[tuple[str, pygame.Surface, pygame.Surface, pygame.Surface]] = []
    hguard_entries: list[tuple[str, pygame.Surface, pygame.Surface, pygame.Surface]] = []
    vguard_entries: list[tuple[str, pygame.Surface, pygame.Surface, pygame.Surface]] = []
    special_entries: list[tuple[str, pygame.Surface, pygame.Surface, pygame.Surface]] = []
    portal_entries: list[tuple[str, pygame.Surface, pygame.Surface, pygame.Surface]] = []

    for f in range(8):
        willy_entries.append((
            f"WILLY-{f}",
            _render_orig_16(data.WILLY_SPRITES[f], 0x47, 48),
            pygame.transform.smoothscale(arch_art.get_willy_sprite(f, data.WILLY_SPRITES[f]), (48, 48)),
            pygame.transform.smoothscale(new_art.get_willy_sprite(f, data.WILLY_SPRITES[f]), (48, 48)),
        ))

    # ------------------------------------------------------------------
    # Sheet 2: 32x32 Blocks & Items grouped by Type (ITEM, FLOOR, CRUMB, WALL, CONV, NAST1, NAST2, EXTRA)
    # ------------------------------------------------------------------
    tile_names = ["", "FLOOR", "CRUMB", "WALL", "CONV", "NAST1", "NAST2", "EXTRA"]
    block_groups: dict[str, list[tuple[str, pygame.Surface, pygame.Surface, pygame.Surface]]] = {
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
                pygame.transform.smoothscale(arch_art.get_item_sprite(c_idx, item_attr), (40, 40)),
                pygame.transform.smoothscale(new_art.get_item_sprite(c_idx, item_attr), (40, 40)),
            ))

        # 2. Portal (64x64)
        p_attr = raw[0x28F]
        p_raw = raw[0x290:0x2B0]
        portal_entries.append((
            f"C{c_idx:02d}-PORTAL",
            _render_orig_16(p_raw, p_attr, 48),
            pygame.transform.smoothscale(arch_art.get_portal_sprite(p_attr, True, p_raw, 0, c_idx), (48, 48)),
            pygame.transform.smoothscale(new_art.get_portal_sprite(p_attr, True, p_raw, 0, c_idx), (48, 48)),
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
                    pygame.transform.smoothscale(arch_art.get_tile(t, t_attr, t_pix, c_idx), (40, 40)),
                    pygame.transform.smoothscale(new_art.get_tile(t, t_attr, t_pix, c_idx), (40, 40)),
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
                pygame.transform.smoothscale(arch_art.get_guardian_sprite(c_idx, h_attr, 0), (48, 48)),
                pygame.transform.smoothscale(new_art.get_guardian_sprite(c_idx, h_attr, 0), (48, 48)),
            ))
        if c_idx == 4:
            special_entries.append((
                "C04-EUGENE",
                _render_orig_16(raw[0x2E0:0x300], 0x47, 48),
                pygame.transform.smoothscale(arch_art.get_guardian_sprite(4, 0x47, 0, is_eugene=True), (48, 48)),
                pygame.transform.smoothscale(new_art.get_guardian_sprite(4, 0x47, 0, is_eugene=True), (48, 48)),
            ))
        elif c_idx in (7, 11):
            special_entries.append((
                f"C{c_idx:02d}-KONG",
                _render_orig_16(g_gfx[0:32], 0x44, 48),
                pygame.transform.smoothscale(arch_art.get_guardian_sprite(c_idx, 0x44, 0, is_kong=True), (48, 48)),
                pygame.transform.smoothscale(new_art.get_guardian_sprite(c_idx, 0x44, 0, is_kong=True), (48, 48)),
            ))
        if c_idx == 13:
            v_attr = raw[0x2DD]
            special_entries.append((
                "C13-SKYLAB",
                _render_orig_16(g_gfx[0:32], v_attr, 48),
                pygame.transform.smoothscale(arch_art.get_guardian_sprite(13, v_attr, 0, is_skylab=True), (48, 48)),
                pygame.transform.smoothscale(new_art.get_guardian_sprite(13, v_attr, 0, is_skylab=True), (48, 48)),
            ))
        elif c_idx >= 8 and raw[0x2DD] != 0xFF:
            v_attr = raw[0x2DD]
            vguard_entries.append((
                f"C{c_idx:02d}-VGUARD",
                _render_orig_16(g_gfx[0:32], v_attr, 48),
                pygame.transform.smoothscale(arch_art.get_guardian_sprite(c_idx, v_attr, 0, is_vguard=True), (48, 48)),
                pygame.transform.smoothscale(new_art.get_guardian_sprite(c_idx, v_attr, 0, is_vguard=True), (48, 48)),
            ))

    sprite_sections = [
        ("MINER WILLY (64x64)", willy_entries),
        ("HORIZONTAL GUARDIANS — C00..C19 HGUARD (64x64)", hguard_entries),
        ("VERTICAL GUARDIANS — VGUARD (64x64)", vguard_entries),
        ("SPECIAL GUARDIANS — EUGENE, KONG BEAST & SKYLAB (64x64)", special_entries),
        ("CAVERN PORTALS — C00..C19 PORTAL (64x64)", portal_entries),
    ]
    _render_grouped_sheet(
        "Manic Miner — 64x64 Sprites Reference (Lo-Res | Archived | Hi-Res)",
        sprite_sections,
        os.path.join(_PYTHON_DIR, "sprite_comparison.png"),
        cols=6,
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
        "Manic Miner — 32x32 Blocks & Items Reference (Lo-Res | Archived | Hi-Res)",
        block_sections,
        os.path.join(_PYTHON_DIR, "blocks_comparison.png"),
        cols=6,
    )

    # ------------------------------------------------------------------
    # Sheet 3: In-Situ Level Comparison (C00..C19: Archived Hi-Res vs New Hi-Res)
    # ------------------------------------------------------------------
    _render_levels_comparison(
        arch_art,
        new_art,
        os.path.join(_PYTHON_DIR, "levels_comparison.png"),
    )

    pygame.quit()


if __name__ == "__main__":
    main()
