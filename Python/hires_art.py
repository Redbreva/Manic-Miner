"""Native HD (1024x512 playfield: 32x32 tiles, 64x64 sprites) art generator for HI-RES mode."""

from __future__ import annotations

import math
import os
import sys
import pygame
from spectrum import SPECTRUM_PALETTE

_TILE_NAMES = ["", "FLOOR", "CRUMB", "WALL", "CONV", "NAST1", "NAST2", "EXTRA"]


def _sprites_hires_dir() -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "assets", "sprites_hires")


def _load_png(
    name: str,
    target_size: tuple[int, int] | None = None,
    sprites_dir: str | None = None,
) -> pygame.Surface | None:
    path = os.path.join(sprites_dir or _sprites_hires_dir(), f"{name}.png")
    if not os.path.exists(path):
        return None
    try:
        surf = pygame.image.load(path)
        if pygame.display.get_surface() is not None:
            surf = surf.convert_alpha()
        if target_size is not None and surf.get_size() != target_size:
            surf = pygame.transform.smoothscale(surf, target_size)
        return surf
    except pygame.error:
        return None


def _spec_rgb(attr: int, use_paper: bool = False) -> tuple[int, int, int]:
    bright = 8 if (attr & 0x40) else 0
    idx = (((attr >> 3) & 7) if use_paper else (attr & 7)) | bright
    c = SPECTRUM_PALETTE[idx]
    return int(c[0]), int(c[1]), int(c[2])


def _shade(rgb: tuple[int, int, int], factor: float) -> tuple[int, int, int]:
    return (
        max(0, min(255, int(rgb[0] * factor))),
        max(0, min(255, int(rgb[1] * factor))),
        max(0, min(255, int(rgb[2] * factor))),
    )


def _blend(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return (
        int(c1[0] * (1 - t) + c2[0] * t),
        int(c1[1] * (1 - t) + c2[1] * t),
        int(c1[2] * (1 - t) + c2[2] * t),
    )


def _switch_is_flipped(pix_8: bytes) -> bool:
    """A flipped switch has its bottom rows rewritten to 0x08, 0x06, 0x06 (lever swung to the right)."""
    return len(pix_8) == 8 and pix_8[5] == 0x08 and pix_8[6] == 0x06 and pix_8[7] == 0x06


def _bit_count(b: int) -> int:
    return bin(b & 0xFF).count("1")


class HiResArtBank:
    """Generates and caches native HD 32x32 tiles and 64x64 vector-illustrated sprites."""

    def __init__(self, sprites_dir: str | None = None) -> None:
        self._sprites_dir = sprites_dir or _sprites_hires_dir()
        self._willy_cache: dict[int, pygame.Surface] = {}
        self._tile_cache: dict[tuple[int, int, bytes], pygame.Surface] = {}
        self._guardian_cache: dict[tuple[int, int, bool, int, str], pygame.Surface] = {}
        self._item_cache: dict[tuple[int, int], pygame.Surface] = {}
        self._portal_cache: dict[tuple[int, bool, int], pygame.Surface] = {}

    def _load(self, name: str, target_size: tuple[int, int] | None = None) -> pygame.Surface | None:
        return _load_png(name, target_size, sprites_dir=self._sprites_dir)

    # ------------------------------------------------------------------
    # Miner Willy (64x64 Native HD Illustrated Character)
    # ------------------------------------------------------------------

    def get_willy_sprite(self, frame_idx: int, raw_16x16: bytes) -> pygame.Surface:
        surf = self._willy_cache.get(frame_idx)
        if surf is not None:
            return surf

        loaded = self._load(f"WILLY-{frame_idx}", (64, 64))
        if loaded is not None:
            self._willy_cache[frame_idx] = loaded
            return loaded

        hi = pygame.Surface((128, 128), pygame.SRCALPHA)
        facing_left = (frame_idx & 4) != 0
        walk_step = frame_idx & 3
        swing = (-12, -4, 12, 4)[walk_step]
        bob = 0 if (walk_step & 1) == 0 else -3

        outline = (18, 18, 30)
        skin = (255, 206, 164)
        skin_sh = (225, 165, 120)
        helmet = (245, 198, 25)
        helmet_hi = (255, 245, 130)
        shirt = (218, 48, 48)
        overalls = (44, 118, 238)
        overalls_sh = (26, 72, 165)
        boots = (140, 74, 30)

        leg_back_x = 64 - swing
        pygame.draw.line(hi, outline, (64, 84 + bob), (leg_back_x, 114), 18)
        pygame.draw.line(hi, overalls_sh, (64, 84 + bob), (leg_back_x, 110), 12)
        pygame.draw.ellipse(hi, outline, (leg_back_x - 13, 106, 26, 16))
        pygame.draw.ellipse(hi, boots, (leg_back_x - 10, 108, 20, 12))

        arm_back_x = 64 + swing
        pygame.draw.line(hi, outline, (64, 58 + bob), (arm_back_x, 82 + bob), 14)
        pygame.draw.line(hi, _shade(shirt, 0.78), (64, 58 + bob), (arm_back_x, 78 + bob), 9)
        pygame.draw.circle(hi, skin_sh, (arm_back_x, 83 + bob), 6)

        pygame.draw.rect(hi, outline, (42, 48 + bob, 44, 42), border_radius=12)
        pygame.draw.rect(hi, shirt, (45, 51 + bob, 38, 18), border_radius=8)
        pygame.draw.rect(hi, overalls, (45, 62 + bob, 38, 25), border_radius=8)
        pygame.draw.rect(hi, overalls, (49, 51 + bob, 7, 16))
        pygame.draw.rect(hi, overalls, (72, 51 + bob, 7, 16))
        pygame.draw.circle(hi, helmet_hi, (52, 65 + bob), 3)
        pygame.draw.circle(hi, helmet_hi, (75, 65 + bob), 3)

        leg_front_x = 64 + swing
        pygame.draw.line(hi, outline, (64, 84 + bob), (leg_front_x, 114), 18)
        pygame.draw.line(hi, overalls, (64, 84 + bob), (leg_front_x, 110), 12)
        boot_ox = -4 if facing_left else 4
        pygame.draw.ellipse(hi, outline, (leg_front_x - 13 + boot_ox, 106, 28, 16))
        pygame.draw.ellipse(hi, boots, (leg_front_x - 10 + boot_ox, 108, 22, 12))

        pygame.draw.circle(hi, outline, (64, 34 + bob), 21)
        pygame.draw.circle(hi, skin, (64, 34 + bob), 18)
        nose_x = 46 if facing_left else 82
        pygame.draw.circle(hi, outline, (nose_x, 36 + bob), 5)
        pygame.draw.circle(hi, skin, (nose_x, 36 + bob), 3)
        eye_x = 56 if facing_left else 72
        pygame.draw.circle(hi, (255, 255, 255), (eye_x, 31 + bob), 5)
        pygame.draw.circle(hi, (20, 24, 40), (eye_x + (-1 if facing_left else 1), 31 + bob), 3)

        pygame.draw.ellipse(hi, outline, (42, 10 + bob, 44, 24))
        pygame.draw.ellipse(hi, helmet, (44, 12 + bob, 40, 20))
        pygame.draw.ellipse(hi, helmet_hi, (50, 14 + bob, 24, 8))
        brim_x = 36 if facing_left else 46
        pygame.draw.rect(hi, outline, (brim_x, 22 + bob, 46, 8), border_radius=4)
        pygame.draw.rect(hi, helmet, (brim_x + 2, 24 + bob, 42, 4), border_radius=2)
        lamp_x = 44 if facing_left else 84
        pygame.draw.circle(hi, outline, (lamp_x, 18 + bob), 8)
        pygame.draw.circle(hi, (160, 255, 255), (lamp_x, 18 + bob), 5)
        pygame.draw.circle(hi, (255, 255, 255), (lamp_x, 17 + bob), 2)

        arm_front_x = 64 - swing
        pygame.draw.line(hi, outline, (64, 58 + bob), (arm_front_x, 82 + bob), 14)
        pygame.draw.line(hi, shirt, (64, 58 + bob), (arm_front_x, 78 + bob), 9)
        pygame.draw.circle(hi, outline, (arm_front_x, 83 + bob), 7)
        pygame.draw.circle(hi, skin, (arm_front_x, 83 + bob), 5)

        surf = pygame.transform.smoothscale(hi, (64, 64))
        self._willy_cache[frame_idx] = surf
        return surf

    # ------------------------------------------------------------------
    # Cavern Tiles (32x32 Native HD)
    # ------------------------------------------------------------------

    def get_tile(self, kind: int, attr: int, pix_8: bytes, cavern_idx: int = 0) -> pygame.Surface:
        key = (kind, attr, pix_8, cavern_idx if kind in (2, 4, 5, 6, 7) else cavern_idx)
        surf = self._tile_cache.get(key)
        if surf is not None:
            return surf

        t_name = _TILE_NAMES[kind] if 1 <= kind <= 7 else ""
        loaded = None
        if kind == 7 and _switch_is_flipped(pix_8):
            # Kong Beast switch hit by Willy: use the lever-swung-right artwork if present
            loaded = self._load(f"C{cavern_idx:02d}-EXTRA-ON", (32, 32))
        if loaded is None:
            loaded = self._load(f"C{cavern_idx:02d}-{t_name}", (32, 32)) if t_name else None
        if loaded is not None:
            if kind == 2:
                # Crumbling floor: each crumble step moves the bitmap down one row (empty rows appear at the
                # top), so shift the HD tile down by 4 px per empty leading row and clip it at the cell bottom.
                if not any(pix_8):
                    out = pygame.Surface((32, 32), pygame.SRCALPHA)
                    self._tile_cache[key] = out
                    return out
                drop = next(i for i, b in enumerate(pix_8) if b != 0)
                if drop > 0:
                    out = pygame.Surface((32, 32), pygame.SRCALPHA)
                    out.blit(loaded, (0, drop * 4), (0, 0, 32, 32 - drop * 4))
                    self._tile_cache[key] = out
                    return out
            elif kind == 4:
                # Conveyor: scroll horizontally by bit phase
                phase = 0
                b0 = pix_8[0]
                for bit in range(8):
                    if (b0 >> (7 - bit)) & 1:
                        phase = bit
                        break
                if phase != 0:
                    shift = (phase * 4) % 32
                    out = pygame.Surface((32, 32), pygame.SRCALPHA)
                    out.blit(loaded, (shift, 0), (0, 0, 32 - shift, 32))
                    out.blit(loaded, (0, 0), (32 - shift, 0, shift, 32))
                    self._tile_cache[key] = out
                    return out
            self._tile_cache[key] = loaded
            return loaded

        surf = pygame.Surface((32, 32), pygame.SRCALPHA)
        ink = _spec_rgb(attr, use_paper=False)
        paper = _spec_rgb(attr, use_paper=True)

        if kind == 3:
            mortar = _shade(paper, 0.5) if any(paper) else (24, 20, 30)
            surf.fill(mortar)
            brick = ink if any(ink) else (190, 165, 80)
            hi = _blend(brick, (255, 255, 255), 0.4)
            sh = _shade(brick, 0.55)
            for r_idx, by in enumerate((0, 8, 16, 24)):
                ox = 8 if (r_idx & 1) else 0
                for bx in range(-8 + ox, 32, 16):
                    rect = pygame.Rect(bx + 1, by + 1, 14, 6)
                    pygame.draw.rect(surf, brick, rect, border_radius=2)
                    pygame.draw.line(surf, hi, (rect.left + 1, rect.top), (rect.right - 2, rect.top))
                    pygame.draw.line(surf, sh, (rect.left + 1, rect.bottom - 1), (rect.right - 2, rect.bottom - 1))

        elif kind in (1, 2):
            base = ink if any(ink) else (205, 65, 65)
            hi = _blend(base, (255, 255, 255), 0.45)
            sh = _shade(base, 0.48)
            dark = _shade(base, 0.25)

            if kind == 1:
                pygame.draw.rect(surf, dark, (0, 4, 32, 20), border_radius=3)
                pygame.draw.rect(surf, base, (0, 2, 32, 14), border_radius=3)
                pygame.draw.line(surf, hi, (1, 2), (30, 2), 2)
                pygame.draw.line(surf, sh, (1, 16), (30, 16), 2)
                for rx in (5, 16, 27):
                    pygame.draw.circle(surf, hi, (rx, 8), 2)
                    pygame.draw.circle(surf, sh, (rx, 9), 1)
            else:
                active_rows = sum(1 for b in pix_8 if b != 0)
                h = max(0, active_rows * 4)
                if h > 0:
                    y_top = 32 - h
                    pygame.draw.rect(surf, sh, (1, y_top, 30, min(h, 20)), border_radius=3)
                    pygame.draw.rect(surf, base, (1, y_top, 30, min(h, 12)), border_radius=3)
                    pygame.draw.line(surf, hi, (2, y_top), (29, y_top), 2)
                    pygame.draw.line(surf, (40, 25, 20), (8, y_top + 2), (13, y_top + min(h - 2, 10)), 2)
                    pygame.draw.line(surf, (40, 25, 20), (22, y_top + 1), (19, y_top + min(h - 2, 9)), 2)

        elif kind == 4:
            metal = _blend(ink, (160, 220, 255), 0.35) if any(ink) else (80, 210, 120)
            track = _shade(metal, 0.35)
            hi = _blend(metal, (255, 255, 255), 0.5)
            pygame.draw.rect(surf, (30, 34, 42), (0, 2, 32, 20), border_radius=4)
            pygame.draw.rect(surf, track, (0, 4, 32, 16), border_radius=3)
            pygame.draw.line(surf, hi, (0, 4), (31, 4), 2)
            phase = 0
            b0 = pix_8[0]
            for bit in range(8):
                if (b0 >> (7 - bit)) & 1:
                    phase = bit
                    break
            for cx in range(-16 + phase * 4, 40, 12):
                pygame.draw.polygon(surf, metal, [(cx, 6), (cx + 5, 6), (cx + 8, 12), (cx + 5, 18), (cx, 18), (cx + 3, 12)])

        elif kind in (5, 6):
            if cavern_idx == 2 and kind == 6:
                # The Menagerie: Hanging Spider!
                outline = (16, 10, 24)
                body = ink if any(ink) else (230, 50, 230)
                hi = _blend(body, (255, 255, 255), 0.45)
                sh = _shade(body, 0.5)
                # Silk thread connecting from top
                pygame.draw.line(surf, (235, 190, 255), (16, 0), (16, 10), 2)
                # 6 jointed spider legs
                for ly, tip_y in ((10, 7), (15, 15), (20, 25)):
                    pygame.draw.line(surf, outline, (14, ly), (4, tip_y), 4)
                    pygame.draw.line(surf, body, (14, ly), (4, tip_y), 2)
                    pygame.draw.line(surf, outline, (18, ly), (28, tip_y), 4)
                    pygame.draw.line(surf, body, (18, ly), (28, tip_y), 2)
                # Pincers at bottom
                pygame.draw.line(surf, outline, (12, 22), (8, 30), 4)
                pygame.draw.line(surf, sh, (12, 22), (8, 30), 2)
                pygame.draw.line(surf, outline, (20, 22), (24, 30), 4)
                pygame.draw.line(surf, sh, (20, 22), (24, 30), 2)
                # Body & eyes
                pygame.draw.circle(surf, outline, (16, 14), 8)
                pygame.draw.circle(surf, body, (16, 14), 6)
                pygame.draw.circle(surf, hi, (14, 12), 2)
                pygame.draw.circle(surf, (255, 255, 140), (13, 18), 2)
                pygame.draw.circle(surf, (255, 255, 140), (19, 18), 2)
                self._tile_cache[key] = surf
                return surf

            # Inspect bitmap geometry: Stalactites (top-heavy), Bushes (rounded), or Floor Spikes (bottom-heavy)
            top_weight = _bit_count(pix_8[0]) + _bit_count(pix_8[1])
            mid_weight = _bit_count(pix_8[3]) + _bit_count(pix_8[4])
            bot_weight = _bit_count(pix_8[6]) + _bit_count(pix_8[7])
            base = ink if any(ink) else (225, 55, 55)
            hi = _blend(base, (255, 255, 240), 0.55)
            sh = _shade(base, 0.45)

            if top_weight > bot_weight + 2:
                # Stalactites / Icicles hanging DOWN from the ceiling!
                for sx, tip_y in ((0, 29), (16, 25)):
                    pygame.draw.polygon(surf, sh, [(sx + 1, 0), (sx + 15, 0), (sx + 8, tip_y)])
                    pygame.draw.polygon(surf, base, [(sx + 1, 0), (sx + 9, 0), (sx + 8, tip_y)])
                    pygame.draw.line(surf, hi, (sx + 3, 1), (sx + 8, tip_y - 2), 2)
            elif mid_weight >= top_weight and (attr & 7) == 4:
                # Thorny / Leafy Poison Bush (green rounded foliage + thorns)
                dark_g = (18, 95, 28)
                mid_g = (38, 175, 55)
                hi_g = (115, 235, 110)
                pygame.draw.circle(surf, dark_g, (16, 18), 13)
                pygame.draw.circle(surf, mid_g, (9, 17), 8)
                pygame.draw.circle(surf, mid_g, (23, 17), 8)
                pygame.draw.circle(surf, mid_g, (16, 11), 9)
                pygame.draw.circle(surf, hi_g, (14, 9), 4)
                pygame.draw.circle(surf, (255, 80, 120), (8, 15), 2)
                pygame.draw.circle(surf, (255, 80, 120), (22, 13), 2)
                pygame.draw.circle(surf, (255, 80, 120), (16, 22), 2)
            else:
                # Pointing-UP Spikes / Hazards
                for sx in (0, 16):
                    pygame.draw.polygon(surf, sh, [(sx + 2, 31), (sx + 8, 4), (sx + 14, 31)])
                    pygame.draw.polygon(surf, base, [(sx + 2, 31), (sx + 8, 4), (sx + 8, 31)])
                    pygame.draw.line(surf, hi, (sx + 8, 5), (sx + 4, 29), 2)

        else:
            # Extra tile: spider silk (thin vertical line) vs switch/platform
            is_vertical_thread = all(0 < _bit_count(b) <= 2 for b in pix_8)
            base = ink if any(ink) else (230, 230, 230)
            hi = _blend(base, (255, 255, 255), 0.5)
            if is_vertical_thread:
                pygame.draw.line(surf, _blend(base, (255, 255, 255), 0.35), (16, 0), (16, 31), 2)
            else:
                pygame.draw.rect(surf, (45, 48, 60), (4, 6, 24, 22), border_radius=4)
                pygame.draw.rect(surf, base, (6, 8, 20, 18), border_radius=3)
                pygame.draw.circle(surf, hi, (16, 16), 5)

        self._tile_cache[key] = surf
        return surf

    # ------------------------------------------------------------------
    # Collectible Items (32x32 HD — distinct per cavern!)
    # ------------------------------------------------------------------

    def get_title_picture(self) -> pygame.Surface | None:
        """1024x256 Hi-Res title picture (also the top third of The Final Barrier); black areas transparent."""
        if not hasattr(self, "_title_picture"):
            self._title_picture = self._load("TITLE-PICTURE", (1024, 256))
        return self._title_picture

    def get_title_screen_picture(self) -> pygame.Surface | None:
        """Title-screen version of the picture with the cavern openings filled in (falls back to TITLE-PICTURE)."""
        if not hasattr(self, "_title_screen_picture"):
            self._title_screen_picture = self._load("TITLE-PICTURE-FULL", (1024, 256))
        return self._title_screen_picture or self.get_title_picture()

    def get_title_logo(self) -> pygame.Surface | None:
        """1024x256 Hi-Res middle third of the title screen (logo, PRESS ENTER, piano keyboard)."""
        if not hasattr(self, "_title_logo"):
            self._title_logo = self._load("TITLE-LOGO", (1024, 256))
        return self._title_logo

    def get_item_sprite(self, cavern_idx: int, attr: int) -> pygame.Surface:
        color_idx = attr & 0x07
        key = (cavern_idx, color_idx)
        surf = self._item_cache.get(key)
        if surf is not None:
            return surf

        loaded = self._load(f"C{cavern_idx:02d}-ITEM", (32, 32))
        if loaded is not None:
            self._item_cache[key] = loaded
            return loaded

        hi_s = pygame.Surface((64, 64), pygame.SRCALPHA)
        base = _spec_rgb(attr | 0x40, use_paper=False)
        if not any(base):
            base = (255, 215, 40)
        hi = _blend(base, (255, 255, 255), 0.65)
        sh = _shade(base, 0.5)
        outline = (18, 18, 30)

        if cavern_idx in (7, 11):
            # Curved Yellow Banana
            pygame.draw.arc(hi_s, outline, (10, 12, 46, 42), 0.2, 2.5, 16)
            pygame.draw.arc(hi_s, (255, 225, 45), (12, 14, 42, 38), 0.25, 2.45, 10)
            pygame.draw.arc(hi_s, (255, 250, 170), (14, 15, 38, 34), 0.4, 2.1, 3)
        elif cavern_idx in (5, 16):
            # Brass-bound Crate / Supply Box
            pygame.draw.rect(hi_s, outline, (10, 10, 44, 44), border_radius=6)
            pygame.draw.rect(hi_s, (185, 125, 55), (13, 13, 38, 38), border_radius=4)
            pygame.draw.rect(hi_s, hi, (13, 13, 38, 6))
            pygame.draw.line(hi_s, (95, 55, 20), (15, 15), (49, 49), 4)
            pygame.draw.line(hi_s, (95, 55, 20), (49, 15), (15, 49), 4)
        elif cavern_idx in (1, 9):
            # Faceted Ice Crystal / Diamond
            pts = [(32, 8), (52, 28), (32, 56), (12, 28)]
            pygame.draw.polygon(hi_s, outline, [(32, 5), (56, 28), (32, 59), (8, 28)])
            pygame.draw.polygon(hi_s, base, pts)
            pygame.draw.polygon(hi_s, hi, [(32, 8), (44, 28), (32, 28)])
            pygame.draw.polygon(hi_s, sh, [(32, 28), (52, 28), (32, 56)])
        elif cavern_idx in (3, 12):
            # Glowing Uranium / Gold Ore Ingot
            pygame.draw.polygon(hi_s, outline, [(16, 20), (48, 20), (56, 46), (8, 46)])
            pygame.draw.polygon(hi_s, base, [(18, 23), (46, 23), (52, 43), (12, 43)])
            pygame.draw.polygon(hi_s, hi, [(18, 23), (46, 23), (42, 30), (22, 30)])
        elif cavern_idx in (4, 8, 17):
            # Pulsing Energy Atom / Orb
            pygame.draw.circle(hi_s, outline, (32, 32), 20)
            pygame.draw.circle(hi_s, base, (32, 32), 16)
            pygame.draw.circle(hi_s, hi, (26, 26), 6)
            pygame.draw.ellipse(hi_s, (255, 255, 255), (8, 22, 48, 20), 3)
        elif cavern_idx in (6, 18):
            # Lab Flask / Power Cell
            pygame.draw.rect(hi_s, outline, (22, 10, 20, 14), border_radius=3)
            pygame.draw.polygon(hi_s, outline, [(22, 22), (42, 22), (52, 52), (12, 52)])
            pygame.draw.polygon(hi_s, base, [(24, 26), (40, 26), (48, 49), (16, 49)])
            pygame.draw.circle(hi_s, hi, (28, 38), 4)
        elif cavern_idx in (13, 15):
            # Gleaming Gold Coin / Star Medallion
            pygame.draw.circle(hi_s, outline, (32, 32), 22)
            pygame.draw.circle(hi_s, base, (32, 32), 19)
            pygame.draw.circle(hi_s, hi, (32, 32), 14, 3)
            pygame.draw.circle(hi_s, (255, 255, 255), (24, 22), 3)
        else:
            # Classic Golden Key (Caverns 0, 2, 10, 14, 19)
            pygame.draw.circle(hi_s, outline, (22, 22), 14)
            pygame.draw.circle(hi_s, base, (22, 22), 11)
            pygame.draw.circle(hi_s, (0, 0, 0, 0), (22, 22), 5)
            pygame.draw.line(hi_s, outline, (29, 29), (50, 50), 11)
            pygame.draw.line(hi_s, base, (29, 29), (50, 50), 6)
            pygame.draw.line(hi_s, hi, (29, 28), (49, 48), 2)
            pygame.draw.line(hi_s, outline, (42, 42), (36, 48), 8)
            pygame.draw.line(hi_s, sh, (42, 42), (36, 48), 4)
            pygame.draw.line(hi_s, outline, (48, 48), (42, 54), 8)
            pygame.draw.line(hi_s, base, (48, 48), (42, 54), 4)
            pygame.draw.circle(hi_s, (255, 255, 255), (17, 16), 3)

        surf = pygame.transform.smoothscale(hi_s, (32, 32))
        self._item_cache[key] = surf
        return surf

    # ------------------------------------------------------------------
    # Portal (64x64 HD Archway + Energy Vortex)
    # ------------------------------------------------------------------

    def get_portal_sprite(
        self, attr: int, flashing: bool, raw_32: bytes, anim_tick: int = 0, cavern_idx: int = 0
    ) -> pygame.Surface:
        phase = (anim_tick >> 1) & 3 if flashing else 0
        key = (cavern_idx, attr & 0x7F, flashing, phase)
        surf = self._portal_cache.get(key)
        if surf is not None:
            return surf

        p_name = f"C{cavern_idx:02d}-PORTAL-OPEN" if flashing else f"C{cavern_idx:02d}-PORTAL"
        loaded = self._load(p_name, (64, 64))
        if loaded is not None:
            self._portal_cache[key] = loaded
            return loaded

        hi_s = pygame.Surface((128, 128), pygame.SRCALPHA)
        ink = _spec_rgb(attr, use_paper=False)
        frame_col = (220, 175, 55) if flashing else _blend(ink, (140, 150, 175), 0.5)
        frame_hi = (255, 245, 165)
        outline = (16, 16, 26)

        if flashing:
            pygame.draw.rect(hi_s, (15, 45, 95), (18, 18, 92, 108), border_top_left_radius=46, border_top_right_radius=46)
            colors = [(60, 235, 255), (255, 110, 245), (255, 255, 255), (120, 255, 200)]
            for r_i, rad in enumerate((38, 28, 18, 8)):
                col = colors[(r_i + phase) % len(colors)]
                pygame.draw.circle(hi_s, col, (64, 72), rad, 4 if rad > 8 else 0)
        else:
            pygame.draw.rect(hi_s, (22, 24, 34), (18, 18, 92, 108), border_top_left_radius=46, border_top_right_radius=46)
            pygame.draw.line(hi_s, (55, 60, 80), (64, 24), (64, 122), 3)

        pygame.draw.rect(hi_s, outline, (10, 10, 108, 116), 14, border_top_left_radius=54, border_top_right_radius=54)
        pygame.draw.rect(hi_s, frame_col, (13, 13, 102, 110), 8, border_top_left_radius=50, border_top_right_radius=50)
        pygame.draw.rect(hi_s, frame_hi, (15, 15, 98, 106), 2, border_top_left_radius=48, border_top_right_radius=48)

        surf = pygame.transform.smoothscale(hi_s, (64, 64))
        self._portal_cache[key] = surf
        return surf

    # ------------------------------------------------------------------
    # Guardians (64x64 Native HD Illustrated Characters — ALL archetypes!)
    # ------------------------------------------------------------------

    @staticmethod
    def _guardian_kind(cavern_idx: int, is_kong: bool, is_eugene: bool, is_skylab: bool) -> str:
        if is_kong:
            return "kong"
        if is_eugene:
            return "eugene"
        if is_skylab:
            return "skylab"
        mapping = {
            0: "robot",
            1: "penguin",
            2: "ostrich",
            3: "robot",
            4: "toilet",
            5: "toilet",
            6: "chomp",
            7: "robot",
            8: "amoeba",
            9: "snail",
            10: "phone",
            11: "robot",
            12: "drill",
            13: "skylab",
            14: "chomp",
            15: "hopper",
            16: "robot",
            17: "amoeba",
            18: "robot",
            19: "hopper",
        }
        return mapping.get(cavern_idx, "robot")

    def get_guardian_sprite(
        self,
        cavern_idx: int,
        attr: int,
        frame: int,
        is_kong: bool = False,
        is_eugene: bool = False,
        is_skylab: bool = False,
        is_vguard: bool = False,
    ) -> pygame.Surface:
        facing_left = frame >= 4
        anim = frame & 3
        kind = self._guardian_kind(cavern_idx, is_kong, is_eugene, is_skylab)
        key = (cavern_idx, attr & 0x7F, facing_left, anim, kind + ("v" if is_vguard else ""))
        surf = self._guardian_cache.get(key)
        if surf is not None:
            return surf

        if is_eugene:
            loaded = self._load("C04-EUGENE", (64, 64))
        elif is_kong:
            loaded = self._load(f"C{cavern_idx:02d}-KONG-{frame & 3}", (64, 64)) or self._load(
                f"C{cavern_idx:02d}-KONG", (64, 64)
            )
        elif is_skylab:
            loaded = self._load(f"C13-SKYLAB-{frame & 7}", (64, 64))
        elif is_vguard:
            loaded = self._load(f"C{cavern_idx:02d}-VGUARD-{frame & 3}", (64, 64)) or self._load(
                f"C{cavern_idx:02d}-VGUARD", (64, 64)
            )
        else:
            loaded = self._load(f"C{cavern_idx:02d}-HGUARD-{frame & 7}", (64, 64)) or self._load(
                f"C{cavern_idx:02d}-HGUARD", (64, 64)
            )
        if loaded is not None:
            self._guardian_cache[key] = loaded
            return loaded

        hi_s = pygame.Surface((128, 128), pygame.SRCALPHA)
        base = _spec_rgb(attr | 0x40, use_paper=False)
        if not any(base):
            base = (220, 220, 220)
        hi = _blend(base, (255, 255, 255), 0.5)
        sh = _shade(base, 0.55)
        outline = (14, 14, 24)
        stride = (-10, -3, 10, 3)[anim]

        if kind == "kong":
            pygame.draw.ellipse(hi_s, outline, (18, 36, 92, 82))
            pygame.draw.ellipse(hi_s, (65, 120, 55), (22, 40, 84, 74))
            pygame.draw.ellipse(hi_s, (185, 145, 95), (38, 56, 52, 48))
            pygame.draw.circle(hi_s, outline, (64, 34), 28)
            pygame.draw.circle(hi_s, (75, 135, 65), (64, 34), 24)
            pygame.draw.ellipse(hi_s, (210, 165, 115), (46, 26, 36, 26))
            pygame.draw.circle(hi_s, (255, 40, 40), (54, 32), 5)
            pygame.draw.circle(hi_s, (255, 40, 40), (74, 32), 5)
            pygame.draw.rect(hi_s, (255, 255, 255), (52, 44, 24, 6), border_radius=2)

        elif kind == "eugene":
            pygame.draw.circle(hi_s, outline, (64, 58), 44)
            pygame.draw.circle(hi_s, base, (64, 58), 40)
            pygame.draw.ellipse(hi_s, hi, (42, 24, 38, 20))
            pygame.draw.circle(hi_s, (160, 255, 255), (48, 56), 14)
            pygame.draw.circle(hi_s, (160, 255, 255), (80, 56), 14)
            pygame.draw.circle(hi_s, outline, (48, 56), 14, 4)
            pygame.draw.circle(hi_s, outline, (80, 56), 14, 4)
            pygame.draw.line(hi_s, outline, (62, 56), (66, 56), 4)
            pygame.draw.ellipse(hi_s, (255, 210, 60), (36, 72, 28, 12))
            pygame.draw.ellipse(hi_s, (255, 210, 60), (64, 72, 28, 12))

        elif kind == "skylab":
            pygame.draw.polygon(hi_s, outline, [(64, 10), (104, 48), (94, 96), (34, 96), (24, 48)])
            pygame.draw.polygon(hi_s, base, [(64, 14), (99, 48), (90, 92), (38, 92), (29, 48)])
            pygame.draw.circle(hi_s, (150, 245, 255), (64, 54), 16)
            pygame.draw.circle(hi_s, outline, (64, 54), 16, 4)
            pygame.draw.polygon(hi_s, (255, 165, 30), [(44, 96), (54, 122), (64, 96), (74, 122), (84, 96)])

        elif kind == "penguin":
            pygame.draw.ellipse(hi_s, outline, (30, 22, 68, 92))
            pygame.draw.ellipse(hi_s, (30, 52, 118), (34, 26, 60, 84))
            pygame.draw.ellipse(hi_s, (245, 248, 255), (44, 48, 40, 56))
            pygame.draw.circle(hi_s, (255, 255, 255), (52, 38), 6)
            pygame.draw.circle(hi_s, (255, 255, 255), (76, 38), 6)
            pygame.draw.circle(hi_s, (15, 15, 25), (53, 38), 3)
            pygame.draw.circle(hi_s, (15, 15, 25), (75, 38), 3)
            pygame.draw.polygon(hi_s, (255, 155, 25), [(56, 46), (72, 46), (64, 56)])
            pygame.draw.ellipse(hi_s, (255, 145, 25), (36 + stride // 2, 108, 22, 12))
            pygame.draw.ellipse(hi_s, (255, 145, 25), (70 - stride // 2, 108, 22, 12))

        elif kind == "chomp":
            # Animated Pac-Man Chomper on legs!
            mouth = (0.2, 0.55, 0.85, 0.45)[anim]
            pygame.draw.line(hi_s, outline, (52, 82), (52 - stride, 116), 12)
            pygame.draw.line(hi_s, outline, (76, 82), (76 + stride, 116), 12)
            pygame.draw.line(hi_s, sh, (52, 82), (52 - stride, 114), 7)
            pygame.draw.line(hi_s, sh, (76, 82), (76 + stride, 114), 7)
            pygame.draw.circle(hi_s, outline, (64, 52), 42)
            pygame.draw.circle(hi_s, base, (64, 52), 38)
            pygame.draw.circle(hi_s, hi, (54, 34), 14)
            # Mouth wedge
            dir_sign = -1 if facing_left else 1
            pts = [
                (64, 52),
                (64 + dir_sign * 44, 52 - int(36 * mouth)),
                (64 + dir_sign * 44, 52 + int(36 * mouth)),
            ]
            pygame.draw.polygon(hi_s, (10, 12, 24), pts)
            eye_x = 54 if facing_left else 74
            pygame.draw.circle(hi_s, outline, (eye_x, 30), 7)
            pygame.draw.circle(hi_s, (255, 255, 255), (eye_x, 30), 4)

        elif kind == "drill":
            # Wheeled/Legged Drill-Cannon Bot
            pygame.draw.line(hi_s, outline, (50, 84), (50 - stride, 116), 12)
            pygame.draw.line(hi_s, outline, (78, 84), (78 + stride, 116), 12)
            pygame.draw.line(hi_s, sh, (50, 84), (50 - stride, 114), 7)
            pygame.draw.line(hi_s, sh, (78, 84), (78 + stride, 114), 7)
            pygame.draw.circle(hi_s, outline, (64, 64), 28)
            pygame.draw.circle(hi_s, base, (64, 64), 24)
            pygame.draw.rect(hi_s, outline, (42, 22, 44, 24), border_radius=8)
            pygame.draw.rect(hi_s, hi, (45, 25, 38, 18), border_radius=6)
            # Drill nozzle
            dx = -1 if facing_left else 1
            pygame.draw.polygon(hi_s, outline, [(64 + dx * 20, 26), (64 + dx * 52, 34), (64 + dx * 20, 42)])
            pygame.draw.polygon(hi_s, (220, 235, 255), [(64 + dx * 20, 29), (64 + dx * 48, 34), (64 + dx * 20, 39)])
            pygame.draw.circle(hi_s, (255, 60, 60), (64 + dx * 8, 34), 5)

        elif kind == "ostrich":
            # Long-necked Bird / Ostrich
            dx = -1 if facing_left else 1
            pygame.draw.line(hi_s, outline, (56, 78), (56 - stride, 116), 10)
            pygame.draw.line(hi_s, outline, (72, 78), (72 + stride, 116), 10)
            pygame.draw.line(hi_s, (255, 175, 45), (56, 78), (56 - stride, 114), 6)
            pygame.draw.line(hi_s, (255, 175, 45), (72, 78), (72 + stride, 114), 6)
            pygame.draw.ellipse(hi_s, outline, (32, 52, 64, 38))
            pygame.draw.ellipse(hi_s, base, (36, 56, 56, 30))
            neck_x = 64 + dx * 18
            pygame.draw.line(hi_s, outline, (neck_x, 62), (neck_x, 26), 14)
            pygame.draw.line(hi_s, base, (neck_x, 62), (neck_x, 26), 9)
            pygame.draw.circle(hi_s, outline, (neck_x, 24), 14)
            pygame.draw.circle(hi_s, hi, (neck_x, 24), 11)
            pygame.draw.polygon(hi_s, (255, 190, 40), [(neck_x + dx * 8, 22), (neck_x + dx * 26, 26), (neck_x + dx * 8, 30)])
            pygame.draw.circle(hi_s, (20, 20, 30), (neck_x + dx * 4, 21), 3)

        elif kind == "snail":
            # Green Coiled Forest Creature / Snail
            dx = -1 if facing_left else 1
            pygame.draw.ellipse(hi_s, outline, (20, 82, 88, 34))
            pygame.draw.ellipse(hi_s, sh, (24, 86, 80, 26))
            pygame.draw.circle(hi_s, outline, (64 - dx * 10, 62), 30)
            pygame.draw.circle(hi_s, base, (64 - dx * 10, 62), 26)
            pygame.draw.circle(hi_s, hi, (64 - dx * 10, 62), 14, 4)
            head_x = 64 + dx * 26
            pygame.draw.circle(hi_s, outline, (head_x, 76), 16)
            pygame.draw.circle(hi_s, hi, (head_x, 76), 12)
            pygame.draw.circle(hi_s, (255, 255, 255), (head_x + dx * 4, 72), 5)
            pygame.draw.circle(hi_s, outline, (head_x + dx * 5, 72), 2)

        elif kind == "toilet":
            # Iconic Manic Miner Toilet!
            dx = -1 if facing_left else 1
            tank_x = 76 if not facing_left else 24
            pygame.draw.rect(hi_s, outline, (tank_x, 18, 28, 56), border_radius=6)
            pygame.draw.rect(hi_s, hi, (tank_x + 3, 21, 22, 50), border_radius=4)
            # Pedestal & bowl
            pygame.draw.rect(hi_s, outline, (38, 72, 52, 42), border_radius=8)
            pygame.draw.rect(hi_s, sh, (42, 76, 44, 34), border_radius=6)
            pygame.draw.ellipse(hi_s, outline, (24, 58, 80, 28))
            pygame.draw.ellipse(hi_s, base, (28, 62, 72, 20))
            # Lid flapping
            lid_angle = (0, -8, -16, -8)[anim]
            pygame.draw.line(hi_s, outline, (64 - dx * 12, 60), (64 + dx * 24, 46 + lid_angle), 12)
            pygame.draw.line(hi_s, (255, 255, 255), (64 - dx * 12, 60), (64 + dx * 24, 46 + lid_angle), 6)
            pygame.draw.circle(hi_s, (255, 50, 50), (tank_x + 14, 38), 4)

        elif kind == "phone":
            # Mutant Rotary Telephone!
            ring = (-4, 4, -4, 4)[anim]
            pygame.draw.polygon(hi_s, outline, [(24, 112), (40, 52), (88, 52), (104, 112)])
            pygame.draw.polygon(hi_s, base, [(28, 108), (43, 56), (85, 56), (100, 108)])
            # Rotary dial
            pygame.draw.circle(hi_s, outline, (64, 84), 20)
            pygame.draw.circle(hi_s, (245, 245, 255), (64, 84), 16)
            pygame.draw.circle(hi_s, sh, (64, 84), 7)
            # Handset on top (vibrating!)
            pygame.draw.rect(hi_s, outline, (20, 22 + ring, 88, 22), border_radius=11)
            pygame.draw.rect(hi_s, hi, (24, 26 + ring, 80, 14), border_radius=7)
            pygame.draw.circle(hi_s, (255, 240, 80), (52, 48), 5)
            pygame.draw.circle(hi_s, (255, 240, 80), (76, 48), 5)

        elif kind == "amoeba":
            # Glowing Amoebatron
            wobble = (0, 6, 0, -6)[anim]
            pygame.draw.ellipse(hi_s, outline, (20 - wobble, 18 + wobble, 88 + wobble * 2, 92 - wobble * 2))
            pygame.draw.ellipse(hi_s, base, (24 - wobble, 22 + wobble, 80 + wobble * 2, 84 - wobble * 2))
            pygame.draw.circle(hi_s, hi, (56, 52), 20)
            pygame.draw.circle(hi_s, (255, 255, 160), (48, 48), 6)
            pygame.draw.circle(hi_s, (255, 255, 160), (74, 48), 6)

        elif kind == "hopper":
            # Kangaroo / Alien Hopper
            dx = -1 if facing_left else 1
            pygame.draw.line(hi_s, outline, (64, 84), (64 - dx * 36, 110), 14)
            pygame.draw.line(hi_s, sh, (64, 84), (64 - dx * 36, 110), 8)
            pygame.draw.ellipse(hi_s, outline, (38, 44, 52, 56))
            pygame.draw.ellipse(hi_s, base, (42, 48, 44, 48))
            pygame.draw.circle(hi_s, outline, (64 + dx * 10, 30), 18)
            pygame.draw.circle(hi_s, hi, (64 + dx * 10, 30), 14)
            pygame.draw.line(hi_s, outline, (52, 94), (52 - stride, 118), 12)
            pygame.draw.line(hi_s, outline, (76, 94), (76 + stride, 118), 12)
            pygame.draw.circle(hi_s, (255, 255, 120), (64 + dx * 14, 28), 4)

        else:
            # Retro Mining Robot (Central Cavern, etc.)
            pygame.draw.line(hi_s, outline, (64, 6), (64, 22), 8)
            pygame.draw.circle(hi_s, (255, 60, 60), (64, 8), 7)
            pygame.draw.line(hi_s, outline, (50, 88), (50 - stride, 118), 14)
            pygame.draw.line(hi_s, outline, (78, 88), (78 + stride, 118), 14)
            pygame.draw.line(hi_s, sh, (50, 88), (50 - stride, 115), 8)
            pygame.draw.line(hi_s, sh, (78, 88), (78 + stride, 115), 8)
            pygame.draw.rect(hi_s, outline, (34, 46, 60, 46), border_radius=10)
            pygame.draw.rect(hi_s, base, (38, 50, 52, 38), border_radius=8)
            pygame.draw.rect(hi_s, outline, (40, 18, 48, 30), border_radius=8)
            pygame.draw.rect(hi_s, hi, (44, 22, 40, 22), border_radius=6)
            # Glowing visor
            pygame.draw.rect(hi_s, (40, 245, 255), (48, 28, 32, 10), border_radius=4)

        surf = pygame.transform.smoothscale(hi_s, (64, 64))
        self._guardian_cache[key] = surf
        return surf
