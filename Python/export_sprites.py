"""Export all Hi-Res (32x32 / 64x64) and Lo-Res (8x8 / 16x16) sprites & tiles to PNG folders."""

from __future__ import annotations

import os
import sys
import pygame

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import data
from hires_art import HiResArtBank
from spectrum import SPECTRUM_PALETTE


def _spec_rgb(attr: int) -> tuple[int, int, int]:
    bright = 8 if (attr & 0x40) else 0
    c = SPECTRUM_PALETTE[(attr & 7) | bright]
    return int(c[0]), int(c[1]), int(c[2])


def _lores_16(raw_32: bytes, attr: int) -> pygame.Surface:
    s = pygame.Surface((16, 16), pygame.SRCALPHA)
    col = _spec_rgb(attr | 0x40)
    if not any(col):
        col = (220, 220, 220)
    for py in range(16):
        bits = (raw_32[py * 2] << 8) | raw_32[py * 2 + 1]
        for px in range(16):
            if (bits >> (15 - px)) & 1:
                s.set_at((px, py), (*col, 255))
    return s


def _lores_8(pix_8: bytes, attr: int) -> pygame.Surface:
    s = pygame.Surface((8, 8), pygame.SRCALPHA)
    col = _spec_rgb(attr | 0x40)
    if not any(col):
        col = (220, 220, 220)
    for py in range(8):
        b = pix_8[py]
        for px in range(8):
            if (b >> (7 - px)) & 1:
                s.set_at((px, py), (*col, 255))
    return s


def main() -> None:
    pygame.init()
    art = HiResArtBank()
    base_dir = os.path.dirname(os.path.abspath(__file__))
    hi_dir = os.path.join(base_dir, "assets", "sprites_hires")
    lo_dir = os.path.join(base_dir, "assets", "sprites_lores")
    os.makedirs(hi_dir, exist_ok=True)
    os.makedirs(lo_dir, exist_ok=True)

    count = 0

    def save_pair(uid: str, lo_surf: pygame.Surface, hi_surf: pygame.Surface) -> None:
        nonlocal count
        pygame.image.save(lo_surf, os.path.join(lo_dir, f"{uid}.png"))
        pygame.image.save(hi_surf, os.path.join(hi_dir, f"{uid}.png"))
        count += 1

    # 1. Willy frames 0..7
    for f in range(8):
        save_pair(
            f"WILLY-{f}",
            _lores_16(data.WILLY_SPRITES[f], 0x47),
            art.get_willy_sprite(f, data.WILLY_SPRITES[f]),
        )

    tile_names = ["", "FLOOR", "CRUMB", "WALL", "CONV", "NAST1", "NAST2", "EXTRA"]
    for c_idx, raw in enumerate(data.CAVERNS):
        # 2. Item
        item_attr = raw[0x275]
        item_pix = raw[0x2B4:0x2BC]
        if item_attr != 0xFF:
            save_pair(
                f"C{c_idx:02d}-ITEM",
                _lores_8(item_pix, item_attr),
                art.get_item_sprite(c_idx, item_attr),
            )

        # 3. Portal (closed + open)
        p_attr = raw[0x28F]
        p_raw = raw[0x290:0x2B0]
        save_pair(
            f"C{c_idx:02d}-PORTAL",
            _lores_16(p_raw, p_attr),
            art.get_portal_sprite(p_attr, False, p_raw, 0),
        )
        save_pair(
            f"C{c_idx:02d}-PORTAL-OPEN",
            _lores_16(p_raw, p_attr | 0x40),
            art.get_portal_sprite(p_attr, True, p_raw, 0),
        )

        # 4. Tiles 1..7
        for t in range(1, 8):
            base = 0x220 + t * 9
            t_attr = raw[base]
            t_pix = raw[base + 1 : base + 9]
            if any(t_pix):
                save_pair(
                    f"C{c_idx:02d}-{tile_names[t]}",
                    _lores_8(t_pix, t_attr),
                    art.get_tile(t, t_attr, t_pix, c_idx),
                )

        # 5. Guardians
        g_gfx = raw[0x300:0x400]
        h_attr = raw[0x2BE]
        if h_attr != 0xFF and h_attr != 0:
            for f in range(8):
                save_pair(
                    f"C{c_idx:02d}-HGUARD-{f}",
                    _lores_16(g_gfx[f * 32 : (f + 1) * 32], h_attr & 0x7F),
                    art.get_guardian_sprite(c_idx, h_attr, f),
                )
        if c_idx == 4:
            save_pair(
                "C04-EUGENE",
                _lores_16(raw[0x2E0:0x300], 0x47),
                art.get_guardian_sprite(4, 0x47, 0, is_eugene=True),
            )
        elif c_idx in (7, 11):
            for f in range(4):
                save_pair(
                    f"C{c_idx:02d}-KONG-{f}",
                    _lores_16(g_gfx[f * 32 : (f + 1) * 32], 0x44),
                    art.get_guardian_sprite(c_idx, 0x44, f, is_kong=True),
                )
        elif c_idx == 13:
            v_attr = raw[0x2DD]
            for f in range(8):
                save_pair(
                    f"C13-SKYLAB-{f}",
                    _lores_16(g_gfx[f * 32 : (f + 1) * 32], v_attr),
                    art.get_guardian_sprite(13, v_attr, f, is_skylab=True),
                )
        elif c_idx >= 8 and raw[0x2DD] != 0xFF:
            v_attr = raw[0x2DD]
            for f in range(4):
                save_pair(
                    f"C{c_idx:02d}-VGUARD-{f}",
                    _lores_16(g_gfx[f * 32 : (f + 1) * 32], v_attr),
                    art.get_guardian_sprite(c_idx, v_attr, f),
                )

    print(f"Exported {count} sprite/tile pairs to:\n  {hi_dir}\n  {lo_dir}")
    pygame.quit()


if __name__ == "__main__":
    main()
