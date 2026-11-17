"""ZX Spectrum 48K display, attribute, and sprite rendering layer."""

from __future__ import annotations

import numpy as np
import pygame

from font import FONT_8X8

# Authentic ZX Spectrum 48K 16-color palette (0-7 normal, 8-15 bright)
SPECTRUM_PALETTE = np.array(
    [
        [0x00, 0x00, 0x00],  # 0: Black
        [0x00, 0x00, 0xD7],  # 1: Blue
        [0xD7, 0x00, 0x00],  # 2: Red
        [0xD7, 0x00, 0xD7],  # 3: Magenta
        [0x00, 0xD7, 0x00],  # 4: Green
        [0x00, 0xD7, 0xD7],  # 5: Cyan
        [0xD7, 0xD7, 0x00],  # 6: Yellow
        [0xD7, 0xD7, 0xD7],  # 7: White
        [0x00, 0x00, 0x00],  # 8: Bright Black
        [0x00, 0x00, 0xFF],  # 9: Bright Blue
        [0xFF, 0x00, 0x00],  # 10: Bright Red
        [0xFF, 0x00, 0xFF],  # 11: Bright Magenta
        [0x00, 0xFF, 0x00],  # 12: Bright Green
        [0x00, 0xFF, 0xFF],  # 13: Bright Cyan
        [0xFF, 0xFF, 0x00],  # 14: Bright Yellow
        [0xFF, 0xFF, 0xFF],  # 15: Bright White
    ],
    dtype=np.uint8,
)

# Precompute mapping from Spectrum screen y (0..191) to display-file row base (0..6143 step 32)
_Y_TO_OFFSET = np.array(
    [((y & 0xC0) << 5) | ((y & 0x07) << 8) | ((y & 0x38) << 2) for y in range(192)],
    dtype=np.int32,
)

# Precompute bit masks for 8 pixels per byte
_BIT_MASKS = np.array([0x80, 0x40, 0x20, 0x10, 0x08, 0x04, 0x02, 0x01], dtype=np.uint8)


def screen_offset(x_byte: int, y: int) -> int:
    """Return byte offset in ZX Spectrum display memory (0..6143) for (x_byte 0..31, y 0..191)."""
    return int(_Y_TO_OFFSET[y]) + (x_byte & 0x1F)


def attr_addr_to_rc(addr: int) -> tuple[int, int]:
    """Convert an attribute buffer address ($5C00-$5DFF) to (row 0..15, col 0..31)."""
    off = addr - 0x5C00
    return (off >> 5) & 0x0F, off & 0x1F


def screen_buf_addr_to_rc(addr: int) -> tuple[int, int]:
    """Convert a screen buffer address ($6000-$6FFF or $7000-$7FFF) to (row 0..15, col 0..31)."""
    off = addr & 0x0FFF
    third = (off >> 11) & 1
    char_row = (off >> 5) & 7
    col = off & 31
    return third * 8 + char_row, col


class SpectrumDisplay:
    """Emulates the ZX Spectrum 48K 256x192 display + 32x24 attributes + border."""

    WIDTH = 256
    HEIGHT = 192
    BORDER = 8
    TOTAL_WIDTH = WIDTH + BORDER * 2
    TOTAL_HEIGHT = HEIGHT + BORDER * 2

    def __init__(self, hires_mode: bool = True) -> None:
        self.hires_mode = hires_mode
        self.pixels = bytearray(6144)
        self.attrs = bytearray(768)
        self.border_color = 0
        self.flash_counter = 0
        self.flash_invert = False
        self._rgb_buf = np.zeros((192, 256, 3), dtype=np.uint8)
        self._surface = pygame.Surface((256, 192))
        self._hires_texts: dict[tuple[int, int], str] = {}
        self._hires_air_frac: float | None = None
        self._font_cache: dict[int, pygame.font.Font] = {}

    def clear(self, attr: int = 0) -> None:
        self.pixels[:] = b"\x00" * 6144
        self.attrs[:] = bytes([attr]) * 768
        self._hires_texts.clear()
        self._hires_air_frac = None

    def clear_bottom_third(self) -> None:
        self.pixels[4096:6144] = b"\x00" * 2048
        self._hires_texts = {k: v for k, v in self._hires_texts.items() if k[1] < 16}
        self._hires_air_frac = None

    def clear_top_two_thirds(self) -> None:
        self.pixels[0:4096] = b"\x00" * 4096
        self._hires_texts = {k: v for k, v in self._hires_texts.items() if k[1] >= 16}

    def set_top_attrs(self, value: int) -> None:
        self.attrs[0:512] = bytes([value & 0xFF]) * 512

    def tick_flash(self) -> None:
        self.flash_counter = (self.flash_counter + 1) & 0x1F
        self.flash_invert = (self.flash_counter & 0x10) != 0

    def draw_char(self, col: int, row: int, ch: int) -> None:
        """Draw an 8x8 ROM character at character cell (col 0..31, row 0..23)."""
        glyph = FONT_8X8.get(ch, FONT_8X8[32])
        base_y = row * 8
        for py in range(8):
            self.pixels[screen_offset(col, base_y + py)] = glyph[py]

    def print_message(self, col: int, row: int, text: str | bytes) -> None:
        """Print a string starting at (col, row)."""
        if isinstance(text, str):
            text_str = text
            codes = [ord(c) for c in text]
        else:
            text_str = text.decode("ascii", errors="replace")
            codes = list(text)
        self._hires_texts[(col, row)] = text_str
        for i, code in enumerate(codes):
            c = (col + i) & 0x1F
            r = row + ((col + i) >> 5)
            if 0 <= r < 24:
                self.draw_char(c, r, code)

    def set_hires_air(self, frac: float | None) -> None:
        """Set fractional air remaining (0.0..1.0) for Hi-Res smooth air bar."""
        self._hires_air_frac = frac

    def draw_sprite(
        self,
        buf: bytearray,
        x_byte: int,
        y: int,
        sprite: bytes,
        blend_collide: bool = False,
        or_only: bool = False,
    ) -> bool:
        """Draw a 16x16 sprite (32 bytes) into a Spectrum-layout buffer (pixels or screen_buf).

        If blend_collide is True, ORs with existing pixels and returns True if any
        set pixel in the sprite collided with an already-set pixel in buf.
        If or_only is True, ORs all 16 rows without collision checking.
        """
        for py in range(16):
            yy = y + py
            if yy >= 192:
                break
            off = int(_Y_TO_OFFSET[yy]) + (x_byte & 0x1F)
            b0 = sprite[py * 2]
            b1 = sprite[py * 2 + 1]
            if or_only:
                buf[off] |= b0
                buf[off + 1] |= b1
            elif blend_collide:
                if (b0 & buf[off]) or (b1 & buf[off + 1]):
                    return True
                buf[off] |= b0
                buf[off + 1] |= b1
            else:
                buf[off] = b0
                buf[off + 1] = b1
        return False

    def get_playfield_rect(self, viewport: pygame.Rect) -> pygame.Rect:
        """Return the (ox, oy, sw, sh) rect of the 256x192 screen inside viewport."""
        scale = min(viewport.width / self.TOTAL_WIDTH, viewport.height / self.TOTAL_HEIGHT)
        sw = max(1, int(self.WIDTH * scale))
        sh = max(1, int(self.HEIGHT * scale))
        ox = viewport.left + (viewport.width - sw) // 2
        oy = viewport.top + (viewport.height - sh) // 2
        return pygame.Rect(ox, oy, sw, sh)

    def _get_hires_font(self, cell_h: int) -> pygame.font.Font:
        px = max(10, int(cell_h * 0.85))
        f = self._font_cache.get(px)
        if f is None:
            f = pygame.font.SysFont("Menlo,Monaco,Courier New,monospace", px, bold=True)
            self._font_cache[px] = f
        return f

    def _attr_colors(self, attr_byte: int) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
        bright = 8 if (attr_byte & 0x40) else 0
        ink_idx = (attr_byte & 7) | bright
        paper_idx = ((attr_byte >> 3) & 7) | bright
        if self.flash_invert and (attr_byte & 0x80):
            ink_idx, paper_idx = paper_idx, ink_idx
        return (
            tuple(int(c) for c in SPECTRUM_PALETTE[ink_idx]),
            tuple(int(c) for c in SPECTRUM_PALETTE[paper_idx]),
        )

    def render_to(self, target: pygame.Surface, viewport: pygame.Rect | None = None) -> None:
        """Render the 256x192 screen + border into target pygame.Surface (optionally within viewport)."""
        vp = viewport if viewport is not None else target.get_rect()
        border_rgb = tuple(int(c) for c in SPECTRUM_PALETTE[self.border_color & 7])
        target.fill(border_rgb, vp)

        # Decode pixels: shape (192, 32) -> unpackbits -> (192, 256)
        pix_arr = np.frombuffer(self.pixels, dtype=np.uint8)
        rows = pix_arr[_Y_TO_OFFSET[:, None] + np.arange(32, dtype=np.int32)]  # (192, 32)
        bits = np.unpackbits(rows, axis=1)  # (192, 256) values 0 or 1

        # Decode attributes: shape (24, 32) -> repeat 8x8 -> (192, 256)
        attr_arr = np.frombuffer(self.attrs, dtype=np.uint8).reshape(24, 32)
        bright = ((attr_arr >> 6) & 1) * 8
        ink = (attr_arr & 7) | bright
        paper = ((attr_arr >> 3) & 7) | bright
        if self.flash_invert:
            flash_mask = (attr_arr & 0x80) != 0
            ink_swapped = np.where(flash_mask, paper, ink)
            paper_swapped = np.where(flash_mask, ink, paper)
            ink, paper = ink_swapped, paper_swapped

        ink_full = np.repeat(np.repeat(ink, 8, axis=0), 8, axis=1)
        paper_full = np.repeat(np.repeat(paper, 8, axis=0), 8, axis=1)

        color_idx = np.where(bits != 0, ink_full, paper_full)
        self._rgb_buf[:] = SPECTRUM_PALETTE[color_idx]

        # pygame.surfarray.blit_array expects (width, height, 3)
        pygame.surfarray.blit_array(self._surface, self._rgb_buf.transpose(1, 0, 2))

        scale = min(vp.width / self.TOTAL_WIDTH, vp.height / self.TOTAL_HEIGHT)
        sw = max(1, int(self.WIDTH * scale))
        sh = max(1, int(self.HEIGHT * scale))
        ox = vp.left + (vp.width - sw) // 2
        oy = vp.top + (vp.height - sh) // 2

        # Always keep pixel-art razor-sharp (nearest-neighbor, zero blur)
        scaled = pygame.transform.scale(self._surface, (sw, sh))
        target.blit(scaled, (ox, oy))

        if self.hires_mode:
            self.draw_hires_hud(target, ox, oy, sw, sh)

    def draw_hires_hud(self, target: pygame.Surface, ox: int, oy: int, sw: int, sh: int) -> None:
        """Draw crisp native TrueType HUD text and smooth Hi-Res Air Bar."""
        cell_w = sw / 32.0
        cell_h = sh / 24.0
        font = self._get_hires_font(int(round(cell_h)))

        for (col, row), text_str in list(self._hires_texts.items()):
            for i, ch in enumerate(text_str):
                c = (col + i) & 0x1F
                r = row + ((col + i) >> 5)
                if not (0 <= r < 24):
                    continue
                ink_rgb, paper_rgb = self._attr_colors(self.attrs[r * 32 + c])
                rx = int(round(ox + c * cell_w))
                ry = int(round(oy + r * cell_h))
                rw = int(round(ox + (c + 1) * cell_w)) - rx
                rh = int(round(oy + (r + 1) * cell_h)) - ry
                pygame.draw.rect(target, paper_rgb, (rx, ry, rw, rh))
                if ch != " ":
                    g_surf = font.render(ch, True, ink_rgb)
                    target.blit(g_surf, g_surf.get_rect(center=(rx + rw // 2, ry + rh // 2)))

        if self._hires_air_frac is not None:
            bx = int(round(ox + 4 * cell_w))
            by = int(round(oy + 17 * cell_h + cell_h * 0.22))
            bw = int(round(28 * cell_w))
            bh = max(4, int(round(cell_h * 0.56)))
            _, air_paper = self._attr_colors(self.attrs[17 * 32 + 4])
            pygame.draw.rect(target, air_paper, (bx, int(round(oy + 17 * cell_h)), bw, int(round(cell_h)) + 1))
            pygame.draw.rect(target, (40, 0, 0), (bx, by, bw, bh), border_radius=max(2, bh // 3))
            fill_w = max(0, int(round(bw * max(0.0, min(1.0, self._hires_air_frac)))))
            if fill_w > 0:
                fill_col = (255, 255, 255) if self._hires_air_frac > 0.25 else (255, 220, 60)
                pygame.draw.rect(target, fill_col, (bx, by, fill_w, bh), border_radius=max(2, bh // 3))
