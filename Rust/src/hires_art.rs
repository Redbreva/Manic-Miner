//! File-backed Hi-Res (32x32 tiles, 64x64 sprites) and Lo-Res asset loader.

use std::collections::HashMap;
use std::path::{Path, PathBuf};

use image::imageops::FilterType;

#[derive(Clone)]
pub struct RgbaSprite {
    pub w: usize,
    pub h: usize,
    pub data: Vec<u8>, // RGBA
}

impl RgbaSprite {
    pub fn new(w: usize, h: usize) -> Self {
        Self {
            w,
            h,
            data: vec![0; w * h * 4],
        }
    }

    pub fn from_png(path: &Path, target_w: usize, target_h: usize) -> Option<Self> {
        let img = image::open(path).ok()?.into_rgba8();
        let resized = if img.width() as usize != target_w || img.height() as usize != target_h {
            image::imageops::resize(&img, target_w as u32, target_h as u32, FilterType::Lanczos3)
        } else {
            img
        };
        Some(Self {
            w: target_w,
            h: target_h,
            data: resized.into_raw(),
        })
    }
}

pub fn find_assets_dir() -> Option<PathBuf> {
    let mut candidates = Vec::new();
    if let Ok(exe) = std::env::current_exe() {
        if let Some(dir) = exe.parent() {
            candidates.push(dir.join("assets"));
            candidates.push(dir.join("../Resources/assets"));
            candidates.push(dir.join("../../Python/assets"));
            candidates.push(dir.join("../../../Python/assets"));
        }
    }
    candidates.push(PathBuf::from("assets"));
    candidates.push(PathBuf::from("Python/assets"));
    candidates.push(PathBuf::from("../Python/assets"));
    candidates.into_iter().find(|p| p.join("sprites_hires").is_dir())
}

pub fn load_lores_bits(assets_dir: Option<&Path>, name: &str, w: usize, h: usize) -> Option<Vec<u8>> {
    let dir = assets_dir?.join("sprites_lores");
    let path = dir.join(format!("{name}.png"));
    if !path.is_file() {
        return None;
    }
    let img = image::open(&path).ok()?.into_rgba8();
    let resized = if img.width() as usize != w || img.height() as usize != h {
        image::imageops::resize(&img, w as u32, h as u32, FilterType::Nearest)
    } else {
        img
    };
    let mut out = Vec::with_capacity((w / 8) * h);
    for py in 0..h {
        for bx in 0..(w / 8) {
            let mut byte_val = 0_u8;
            for bit in 0..8 {
                let px = bx * 8 + bit;
                let p = resized.get_pixel(px as u32, py as u32);
                if p[3] > 128 {
                    byte_val |= 1 << (7 - bit);
                }
            }
            out.push(byte_val);
        }
    }
    Some(out)
}

pub struct HiResArtBank {
    pub assets_dir: Option<PathBuf>,
    raw_cache: HashMap<String, Option<RgbaSprite>>,
    tile_dyn_cache: HashMap<(usize, usize, [u8; 8]), RgbaSprite>,
}

impl HiResArtBank {
    pub fn new() -> Self {
        Self {
            assets_dir: find_assets_dir(),
            raw_cache: HashMap::new(),
            tile_dyn_cache: HashMap::new(),
        }
    }

    fn load_cached(&mut self, name: &str, w: usize, h: usize) -> Option<&RgbaSprite> {
        if !self.raw_cache.contains_key(name) {
            let loaded = self
                .assets_dir
                .as_ref()
                .and_then(|d| RgbaSprite::from_png(&d.join("sprites_hires").join(format!("{name}.png")), w, h));
            self.raw_cache.insert(name.to_string(), loaded);
        }
        self.raw_cache.get(name).and_then(|o| o.as_ref())
    }

    pub fn get_willy(&mut self, frame_idx: usize) -> Option<RgbaSprite> {
        self.load_cached(&format!("WILLY-{}", frame_idx & 7), 64, 64).cloned()
    }

    /// 1024x256 Hi-Res title picture (also the top third of The Final Barrier); black areas transparent.
    pub fn get_title_picture(&mut self) -> Option<RgbaSprite> {
        self.load_cached("TITLE-PICTURE", 1024, 256).cloned()
    }

    /// Title-screen version of the picture with the cavern openings filled in (falls back to TITLE-PICTURE).
    pub fn get_title_screen_picture(&mut self) -> Option<RgbaSprite> {
        if let Some(p) = self.load_cached("TITLE-PICTURE-FULL", 1024, 256) {
            return Some(p.clone());
        }
        self.get_title_picture()
    }

    /// 1024x256 Hi-Res middle third of the title screen (logo, PRESS ENTER, piano keyboard).
    pub fn get_title_logo(&mut self) -> Option<RgbaSprite> {
        self.load_cached("TITLE-LOGO", 1024, 256).cloned()
    }

    pub fn get_item(&mut self, cavern_idx: usize) -> Option<RgbaSprite> {
        self.load_cached(&format!("C{cavern_idx:02}-ITEM"), 32, 32).cloned()
    }

    pub fn get_portal(&mut self, cavern_idx: usize, flashing: bool) -> Option<RgbaSprite> {
        let name = if flashing {
            format!("C{cavern_idx:02}-PORTAL-OPEN")
        } else {
            format!("C{cavern_idx:02}-PORTAL")
        };
        self.load_cached(&name, 64, 64).cloned()
    }

    pub fn get_tile(&mut self, kind: usize, cavern_idx: usize, pix_8: &[u8; 8]) -> Option<RgbaSprite> {
        const NAMES: [&str; 8] = ["", "FLOOR", "CRUMB", "WALL", "CONV", "NAST1", "NAST2", "EXTRA"];
        let t_name = *NAMES.get(kind)?;
        if t_name.is_empty() {
            return None;
        }
        if kind == 2 || kind == 4 {
            let key = (kind, cavern_idx, *pix_8);
            if let Some(s) = self.tile_dyn_cache.get(&key) {
                return Some(s.clone());
            }
            let base = self.load_cached(&format!("C{cavern_idx:02}-{t_name}"), 32, 32)?.clone();
            let mut out = RgbaSprite::new(32, 32);
            if kind == 2 {
                // Crumbling floor: each crumble step moves the bitmap down one row (empty rows appear at the
                // top), so shift the HD tile down by 4 px per empty leading row and clip it at the cell bottom.
                if let Some(drop) = pix_8.iter().position(|&b| b != 0) {
                    if drop == 0 {
                        out = base;
                    } else {
                        let shift = drop * 4;
                        for y in 0..(32 - shift) {
                            let src_row = &base.data[y * 32 * 4..(y + 1) * 32 * 4];
                            let dst_off = (y + shift) * 32 * 4;
                            out.data[dst_off..dst_off + 32 * 4].copy_from_slice(src_row);
                        }
                    }
                }
            } else {
                // Conveyor scroll
                let mut phase = 0;
                for bit in 0..8 {
                    if (pix_8[0] >> (7 - bit)) & 1 != 0 {
                        phase = bit;
                        break;
                    }
                }
                let shift = (phase * 4) % 32;
                for y in 0..32 {
                    for x in 0..32 {
                        let sx = (x + 32 - shift) % 32;
                        let s_off = (y * 32 + sx) * 4;
                        let d_off = (y * 32 + x) * 4;
                        out.data[d_off..d_off + 4].copy_from_slice(&base.data[s_off..s_off + 4]);
                    }
                }
            }
            self.tile_dyn_cache.insert(key, out.clone());
            return Some(out);
        }
        if kind == 7 && pix_8[5] == 0x08 && pix_8[6] == 0x06 && pix_8[7] == 0x06 {
            // Kong Beast switch hit by Willy (bottom rows rewritten): lever swung to the right
            if let Some(s) = self.load_cached(&format!("C{cavern_idx:02}-EXTRA-ON"), 32, 32) {
                return Some(s.clone());
            }
        }
        self.load_cached(&format!("C{cavern_idx:02}-{t_name}"), 32, 32).cloned()
    }

    pub fn get_guardian(
        &mut self,
        cavern_idx: usize,
        frame: usize,
        is_kong: bool,
        is_eugene: bool,
        is_skylab: bool,
        is_vguard: bool,
    ) -> Option<RgbaSprite> {
        let name = if is_eugene {
            "C04-EUGENE".to_string()
        } else if is_kong {
            format!("C{cavern_idx:02}-KONG-{}", frame & 3)
        } else if is_skylab {
            format!("C13-SKYLAB-{}", frame & 7)
        } else if is_vguard {
            format!("C{cavern_idx:02}-VGUARD-{}", frame & 3)
        } else {
            format!("C{cavern_idx:02}-HGUARD-{}", frame & 7)
        };
        self.load_cached(&name, 64, 64).cloned()
    }
}

pub fn blit_rgba(dst: &mut [u8], dst_w: usize, dst_h: usize, src: &RgbaSprite, dx: i32, dy: i32) {
    for sy in 0..src.h as i32 {
        let ty = dy + sy;
        if ty < 0 || ty >= dst_h as i32 {
            continue;
        }
        for sx in 0..src.w as i32 {
            let tx = dx + sx;
            if tx < 0 || tx >= dst_w as i32 {
                continue;
            }
            let s_off = ((sy as usize) * src.w + (sx as usize)) * 4;
            let a = src.data[s_off + 3] as u32;
            if a == 0 {
                continue;
            }
            let d_off = ((ty as usize) * dst_w + (tx as usize)) * 4;
            if a == 255 {
                dst[d_off..d_off + 4].copy_from_slice(&src.data[s_off..s_off + 4]);
            } else {
                let inv = 255 - a;
                dst[d_off] = ((src.data[s_off] as u32 * a + dst[d_off] as u32 * inv) / 255) as u8;
                dst[d_off + 1] = ((src.data[s_off + 1] as u32 * a + dst[d_off + 1] as u32 * inv) / 255) as u8;
                dst[d_off + 2] = ((src.data[s_off + 2] as u32 * a + dst[d_off + 2] as u32 * inv) / 255) as u8;
                dst[d_off + 3] = 255;
            }
        }
    }
}
