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
    BORDER = 24
    TOTAL_WIDTH = WIDTH + BORDER * 2
    TOTAL_HEIGHT = HEIGHT + BORDER * 2

    def __init__(self) -> None:
        self.pixels = bytearray(6144)
        self.attrs = bytearray(768)
        self.border_color = 0
        self.flash_counter = 0
        self.flash_invert = False
        self._rgb_buf = np.zeros((192, 256, 3), dtype=np.uint8)
        self._surface = pygame.Surface((256, 192))

    def clear(self, attr: int = 0) -> None:
        self.pixels[:] = b"\x00" * 6144
        self.attrs[:] = bytes([attr]) * 768

    def clear_bottom_third(self) -> None:
        self.pixels[4096:6144] = b"\x00" * 2048

    def clear_top_two_thirds(self) -> None:
        self.pixels[0:4096] = b"\x00" * 4096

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
            codes = [ord(c) for c in text]
        else:
            codes = list(text)
        for i, code in enumerate(codes):
            c = (col + i) & 0x1F
            r = row + ((col + i) >> 5)
            if 0 <= r < 24:
                self.draw_char(c, r, code)

    def draw_sprite(
        self,
        buf: bytearray,
        x_byte: int,
        y: int,
        sprite: bytes,
        blend_collide: bool = False,
    ) -> bool:
        """Draw a 16x16 sprite (32 bytes) into a Spectrum-layout buffer (pixels or screen_buf).

        If blend_collide is True, ORs with existing pixels and returns True if any
        set pixel in the sprite collided with an already-set pixel in buf.
        """
        for py in range(16):
            yy = y + py
            if yy >= 192:
                break
            off = int(_Y_TO_OFFSET[yy]) + (x_byte & 0x1F)
            b0 = sprite[py * 2]
            b1 = sprite[py * 2 + 1]
            if blend_collide:
                if (b0 & buf[off]) or (b1 & buf[off + 1]):
                    return True
                buf[off] |= b0
                buf[off + 1] |= b1
            else:
                buf[off] = b0
                buf[off + 1] = b1
        return False

    def render_to(self, target: pygame.Surface) -> None:
        """Render the 256x192 screen + border into target pygame.Surface."""
        # Fill border
        border_rgb = tuple(int(c) for c in SPECTRUM_PALETTE[self.border_color & 7])
        target.fill(border_rgb)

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

        tw, th = target.get_size()
        scale = min(tw / self.TOTAL_WIDTH, th / self.TOTAL_HEIGHT)
        sw = int(self.WIDTH * scale)
        sh = int(self.HEIGHT * scale)
        ox = (tw - sw) // 2
        oy = (th - sh) // 2
        scaled = pygame.transform.scale(self._surface, (sw, sh))
        target.blit(scaled, (ox, oy))
