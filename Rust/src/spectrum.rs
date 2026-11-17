//! ZX Spectrum 48K 256x192 display, 32x24 attribute, and sprite rendering layer.

use std::collections::HashMap;

use crate::font;

pub const SPECTRUM_PALETTE: [[u8; 3]; 16] = [
    [0x00, 0x00, 0x00], // 0: Black
    [0x00, 0x00, 0xD7], // 1: Blue
    [0xD7, 0x00, 0x00], // 2: Red
    [0xD7, 0x00, 0xD7], // 3: Magenta
    [0x00, 0xD7, 0x00], // 4: Green
    [0x00, 0xD7, 0xD7], // 5: Cyan
    [0xD7, 0xD7, 0x00], // 6: Yellow
    [0xD7, 0xD7, 0xD7], // 7: White
    [0x00, 0x00, 0x00], // 8: Bright Black
    [0x00, 0x00, 0xFF], // 9: Bright Blue
    [0xFF, 0x00, 0x00], // 10: Bright Red
    [0xFF, 0x00, 0xFF], // 11: Bright Magenta
    [0x00, 0xFF, 0x00], // 12: Bright Green
    [0x00, 0xFF, 0xFF], // 13: Bright Cyan
    [0xFF, 0xFF, 0x00], // 14: Bright Yellow
    [0xFF, 0xFF, 0xFF], // 15: Bright White
];

pub const WIDTH: usize = 256;
pub const HEIGHT: usize = 192;
pub const BORDER: usize = 8;
pub const TOTAL_WIDTH: usize = WIDTH + BORDER * 2;
pub const TOTAL_HEIGHT: usize = HEIGHT + BORDER * 2;

#[inline]
pub fn y_row_offset(y: usize) -> usize {
    ((y & 0xC0) << 5) | ((y & 0x07) << 8) | ((y & 0x38) << 2)
}

#[inline]
pub fn screen_offset(x_byte: usize, y: usize) -> usize {
    y_row_offset(y) + (x_byte & 0x1F)
}

#[inline]
pub fn attr_addr_to_rc(addr: u16) -> (usize, usize) {
    let off = (addr.wrapping_sub(0x5C00)) as usize;
    ((off >> 5) & 0x0F, off & 0x1F)
}

#[inline]
pub fn screen_buf_addr_to_rc(addr: u16) -> (usize, usize) {
    let off = (addr & 0x0FFF) as usize;
    let third = (off >> 11) & 1;
    let char_row = (off >> 5) & 7;
    let col = off & 31;
    (third * 8 + char_row, col)
}

pub struct SpectrumDisplay {
    pub hires_mode: bool,
    pub pixels: [u8; 6144],
    pub attrs: [u8; 768],
    pub border_color: u8,
    pub flash_counter: u8,
    pub flash_invert: bool,
    pub hires_texts: HashMap<(usize, usize), String>,
    pub hires_air_frac: Option<f32>,
}

impl SpectrumDisplay {
    pub fn new(hires_mode: bool) -> Self {
        Self {
            hires_mode,
            pixels: [0; 6144],
            attrs: [0; 768],
            border_color: 0,
            flash_counter: 0,
            flash_invert: false,
            hires_texts: HashMap::new(),
            hires_air_frac: None,
        }
    }

    pub fn clear(&mut self, attr: u8) {
        self.pixels.fill(0);
        self.attrs.fill(attr);
        self.hires_texts.clear();
        self.hires_air_frac = None;
    }

    pub fn clear_bottom_third(&mut self) {
        self.pixels[4096..6144].fill(0);
        self.hires_texts.retain(|&(_, r), _| r < 16);
        self.hires_air_frac = None;
    }

    pub fn clear_top_two_thirds(&mut self) {
        self.pixels[0..4096].fill(0);
        self.hires_texts.retain(|&(_, r), _| r >= 16);
    }

    pub fn set_top_attrs(&mut self, value: u8) {
        self.attrs[0..512].fill(value);
    }

    pub fn tick_flash(&mut self) {
        self.flash_counter = (self.flash_counter + 1) & 0x1F;
        self.flash_invert = (self.flash_counter & 0x10) != 0;
    }

    pub fn draw_char(&mut self, col: usize, row: usize, ch: u8) {
        let g = font::glyph(ch);
        let base_y = row * 8;
        for py in 0..8 {
            self.pixels[screen_offset(col, base_y + py)] = g[py];
        }
    }

    pub fn print_message(&mut self, col: usize, row: usize, text: &str) {
        self.hires_texts.insert((col, row), text.to_string());
        for (i, b) in text.bytes().enumerate() {
            let c = (col + i) & 0x1F;
            let r = row + ((col + i) >> 5);
            if r < 24 {
                self.draw_char(c, r, b);
            }
        }
    }

    pub fn draw_sprite(
        buf: &mut [u8],
        x_byte: usize,
        y: usize,
        sprite: &[u8],
        blend_collide: bool,
        or_only: bool,
    ) -> bool {
        for py in 0..16 {
            let yy = y + py;
            if yy >= 192 {
                break;
            }
            let off = y_row_offset(yy) + (x_byte & 0x1F);
            let b0 = sprite[py * 2];
            let b1 = sprite[py * 2 + 1];
            if or_only {
                buf[off] |= b0;
                buf[off + 1] |= b1;
            } else if blend_collide {
                if (b0 & buf[off]) != 0 || (b1 & buf[off + 1]) != 0 {
                    return true;
                }
                buf[off] |= b0;
                buf[off + 1] |= b1;
            } else {
                buf[off] = b0;
                buf[off + 1] = b1;
            }
        }
        false
    }

    pub fn attr_colors(&self, attr_byte: u8) -> ([u8; 3], [u8; 3]) {
        let bright = if (attr_byte & 0x40) != 0 { 8 } else { 0 };
        let mut ink_idx = ((attr_byte & 7) | bright) as usize;
        let mut paper_idx = (((attr_byte >> 3) & 7) | bright) as usize;
        if self.flash_invert && (attr_byte & 0x80) != 0 {
            std::mem::swap(&mut ink_idx, &mut paper_idx);
        }
        (SPECTRUM_PALETTE[ink_idx], SPECTRUM_PALETTE[paper_idx])
    }

    pub fn render_rgba(&self, out: &mut [u8]) {
        for y in 0..HEIGHT {
            let row_base = y_row_offset(y);
            let attr_row = (y >> 3) * 32;
            for col in 0..32 {
                let b = self.pixels[row_base + col];
                let (ink, paper) = self.attr_colors(self.attrs[attr_row + col]);
                let dst_x = col * 8;
                for bit in 0..8 {
                    let c = if (b >> (7 - bit)) & 1 != 0 { ink } else { paper };
                    let idx = (y * WIDTH + dst_x + bit) * 4;
                    out[idx] = c[0];
                    out[idx + 1] = c[1];
                    out[idx + 2] = c[2];
                    out[idx + 3] = 255;
                }
            }
        }
    }
}
