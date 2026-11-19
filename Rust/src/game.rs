//! Core Manic Miner game engine (100% feature-complete with Python v0.2).

use std::collections::HashMap;

use crate::audio::SpectrumAudio;
use crate::data;
use crate::hires_art::{blit_rgba, load_lores_bits, HiResArtBank};
use crate::spectrum::{attr_addr_to_rc, screen_buf_addr_to_rc, screen_offset, SpectrumDisplay, SPECTRUM_PALETTE};

const DIR_MOV_TABLE: [u8; 16] = [
    0, 1, 0, 1, // no input
    1, 3, 1, 3, // left
    2, 0, 2, 0, // right
    0, 1, 2, 3, // both
];

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum GameState {
    TitleTune,
    TitleBanner,
    Playing,
    Paused,
    Dying,
    CavernCompleteFanfare,
    CavernCompleteCycle,
    CavernCompleteAir,
    GameOverBoot,
    GameOverGlisten,
}

#[derive(Default, Clone, Copy)]
pub struct InputState {
    pub left: bool,
    pub right: bool,
    pub jump: bool,
    pub enter_or_space: bool,
    pub any_key_pressed: bool,
    pub any_non_fkey_pressed: bool,
    pub quit_pressed: bool,
    pub pause_toggle: bool,
    pub music_toggle: bool,
    pub digit_pressed: Option<u8>,
    pub key_6: bool,
    pub key_1: bool,
    pub key_2: bool,
    pub key_3: bool,
    pub key_4: bool,
    pub key_5: bool,
}

#[derive(Clone, Copy)]
struct ItemDef {
    attr: u8,
    attr_off: usize,
    row: usize,
    col: usize,
}

#[derive(Clone, Copy)]
struct HGuardian {
    attr_speed: u8,
    attr_off: usize,
    frame: u8,
    left_col: u8,
    right_col: u8,
}

#[derive(Clone, Copy)]
struct VGuardian {
    attr: u8,
    frame: u8,
    y_px: i32,
    col: usize,
    dy: i32,
    min_y: i32,
    max_y: i32,
}

pub struct ManicMinerGame {
    pub display: SpectrumDisplay,
    pub audio: SpectrumAudio,
    pub hires_art: HiResArtBank,
    pub hires_canvas: Vec<u8>, // 1024 * 512 * 4 RGBA

    pub state: GameState,
    pub high_score: u32,
    pub score: u32,
    pub lives: u8,
    pub cavern_idx: usize,
    pub is_demo: bool,
    pub demo_timer: i32,
    pub music_enabled: bool,
    pub music_note_idx: u8,
    pub screen_flash_counter: u8,
    pub cheat_progress: usize,
    pub cheat_active: bool,

    // Title screen
    title_tune: Vec<(u8, u8, u8)>,
    tune_idx: usize,
    tune_timer: f32,
    active_piano_keys: Vec<usize>,
    banner_idx: usize,
    pub title_willy_frame: usize,
    banner_timer: f32,

    // Cavern buffers
    pub empty_attr: [u8; 512],
    pub empty_screen: [u8; 4096],
    pub attr_buf: [u8; 512],
    pub screen_buf: [u8; 4096],

    pub cavern_name: String,
    pub tile_attrs: [u8; 8],
    pub tile_pixels: [[u8; 8]; 8],

    pub willy_y2: u8,
    pub willy_frame: u8,
    pub willy_flags: u8,
    pub airborne: u8,
    pub willy_attr_off: usize,
    pub jump_counter: u8,

    pub conveyor_dir: u8,
    pub conveyor_row: usize,
    pub conveyor_col: usize,
    pub conveyor_len: usize,

    pub border_color: u8,
    pub attr_last_item: u8,
    items: Vec<ItemDef>,
    item_graphic: [u8; 8],

    pub portal_attr: u8,
    portal_graphic: [u8; 32],
    portal_attr_off: usize,
    pub portal_col: usize,
    pub portal_y: usize,

    pub remaining_air: u8,
    pub game_clock: u8,

    h_guardians: Vec<HGuardian>,
    pub eugene_or_kong_status: u8,
    pub multi_use_coord: u8,
    v_guardians: Vec<VGuardian>,
    eugene_sprite: [u8; 32],
    guardian_graphics: [u8; 256],

    left_switch_flipped: bool,
    right_switch_flipped: bool,
    wall_open_rows: usize,

    pub seq_counter: i32,
    seq_timer: f32,
    game_tick_accum: f32,
    base_tick_interval: f32,
    pub speed_mult: f32,
    pub hires_mode: bool,
    pub fullscreen: bool,

    prev_music_toggle: bool,
    prev_pause_toggle: bool,
    flash_accum: f32,
}

impl ManicMinerGame {
    pub fn new(hires_mode: bool) -> Self {
        let mut g = Self {
            display: SpectrumDisplay::new(hires_mode),
            audio: SpectrumAudio::new(true, hires_mode),
            hires_art: HiResArtBank::new(),
            hires_canvas: vec![0; 1024 * 512 * 4],
            state: GameState::TitleTune,
            high_score: 0,
            score: 0,
            lives: 2,
            cavern_idx: 0,
            is_demo: false,
            demo_timer: 0,
            music_enabled: true,
            music_note_idx: 0,
            screen_flash_counter: 0,
            cheat_progress: 0,
            cheat_active: false,
            title_tune: data::title_screen_tune(),
            tune_idx: 0,
            tune_timer: 0.0,
            active_piano_keys: Vec::new(),
            banner_idx: 0,
            title_willy_frame: 1,
            banner_timer: 0.0,
            empty_attr: [0; 512],
            empty_screen: [0; 4096],
            attr_buf: [0; 512],
            screen_buf: [0; 4096],
            cavern_name: String::new(),
            tile_attrs: [0; 8],
            tile_pixels: [[0; 8]; 8],
            willy_y2: 0,
            willy_frame: 0,
            willy_flags: 0,
            airborne: 0,
            willy_attr_off: 0,
            jump_counter: 0,
            conveyor_dir: 0,
            conveyor_row: 0,
            conveyor_col: 0,
            conveyor_len: 0,
            border_color: 0,
            attr_last_item: 0,
            items: Vec::new(),
            item_graphic: [0; 8],
            portal_attr: 0,
            portal_graphic: [0; 32],
            portal_attr_off: 0,
            portal_col: 0,
            portal_y: 0,
            remaining_air: 63,
            game_clock: 0,
            h_guardians: Vec::new(),
            eugene_or_kong_status: 0,
            multi_use_coord: 0,
            v_guardians: Vec::new(),
            eugene_sprite: [0; 32],
            guardian_graphics: [0; 256],
            left_switch_flipped: false,
            right_switch_flipped: false,
            wall_open_rows: 8,
            seq_counter: 0,
            seq_timer: 0.0,
            game_tick_accum: 0.0,
            base_tick_interval: 1.0 / 18.0,
            speed_mult: 1.0,
            hires_mode,
            fullscreen: false,
            prev_music_toggle: false,
            prev_pause_toggle: false,
            flash_accum: 0.0,
        };
        g.enter_title_screen();
        g
    }

    pub fn enter_title_screen(&mut self) {
        self.state = GameState::TitleTune;
        self.cavern_idx = 0;
        self.is_demo = false;
        self.demo_timer = 0;
        self.music_note_idx = 0;
        self.screen_flash_counter = 0;
        self.lives = 2;
        self.cheat_progress = 0;
        self.cheat_active = false;

        self.display.clear(0);
        self.display.pixels[0..4096].copy_from_slice(data::title_screen_top());
        SpectrumDisplay::draw_sprite(
            &mut self.display.pixels,
            29,
            72,
            data::willy_sprite(1),
            false,
            false,
        );
        self.display.attrs[0..256].copy_from_slice(&data::cavern(19)[0..256]);
        self.display.attrs[256..768].copy_from_slice(data::bottom_attributes());
        self.display.border_color = 0;

        self.tune_idx = 0;
        self.tune_timer = 0.0;
        self.active_piano_keys.clear();
        self.banner_idx = 0;
        self.banner_timer = 0.0;
        self.title_willy_frame = 1;
    }

    pub fn start_new_game(&mut self, demo: bool) {
        self.score = 0;
        self.lives = 2;
        self.cavern_idx = 0;
        self.is_demo = demo;
        self.demo_timer = if demo { 64 } else { 0 };
        self.cheat_progress = 0;
        self.cheat_active = false;
        self.load_cavern(0);
        self.state = GameState::Playing;
    }

    pub fn load_cavern(&mut self, idx: usize) {
        self.cavern_idx = idx % 20;
        let raw = data::cavern(self.cavern_idx);

        self.empty_attr.copy_from_slice(&raw[0x000..0x200]);
        self.cavern_name = String::from_utf8_lossy(&raw[0x200..0x220]).to_string();

        const TILE_NAMES: [&str; 8] = ["", "FLOOR", "CRUMB", "WALL", "CONV", "NAST1", "NAST2", "EXTRA"];
        let assets_dir = self.hires_art.assets_dir.clone();
        for t in 0..8 {
            let base = 0x220 + t * 9;
            self.tile_attrs[t] = raw[base];
            self.tile_pixels[t].copy_from_slice(&raw[base + 1..base + 9]);
            if t >= 1 {
                if let Some(ov) = load_lores_bits(assets_dir.as_deref(), &format!("C{:02}-{}", self.cavern_idx, TILE_NAMES[t]), 8, 8) {
                    self.tile_pixels[t].copy_from_slice(&ov[0..8]);
                }
            }
        }

        self.willy_y2 = raw[0x268];
        self.willy_frame = raw[0x269];
        self.willy_flags = raw[0x26A];
        self.airborne = raw[0x26B];
        let willy_attr_addr = u16::from_le_bytes([raw[0x26C], raw[0x26D]]);
        self.willy_attr_off = (willy_attr_addr.wrapping_sub(0x5C00) & 0x1FF) as usize;
        self.jump_counter = raw[0x26E];

        self.conveyor_dir = raw[0x26F];
        let conv_addr = u16::from_le_bytes([raw[0x270], raw[0x271]]);
        let (cr, cc) = screen_buf_addr_to_rc(conv_addr);
        self.conveyor_row = cr;
        self.conveyor_col = cc;
        self.conveyor_len = raw[0x272] as usize;

        self.border_color = raw[0x273];
        self.attr_last_item = raw[0x274];

        self.items.clear();
        for i in 0..5 {
            let off = 0x275 + i * 5;
            let i_attr = raw[off];
            if i_attr == 0xFF {
                break;
            }
            let i_addr = u16::from_le_bytes([raw[off + 1], raw[off + 2]]);
            let i_off = (i_addr.wrapping_sub(0x5C00) & 0x1FF) as usize;
            let (r, c) = attr_addr_to_rc(i_addr);
            self.items.push(ItemDef {
                attr: i_attr,
                attr_off: i_off,
                row: r,
                col: c,
            });
        }

        self.portal_attr = raw[0x28F];
        if let Some(ov) = load_lores_bits(assets_dir.as_deref(), &format!("C{:02}-PORTAL", self.cavern_idx), 16, 16) {
            self.portal_graphic.copy_from_slice(&ov[0..32]);
        } else {
            self.portal_graphic.copy_from_slice(&raw[0x290..0x2B0]);
        }
        let p_attr_addr = u16::from_le_bytes([raw[0x2B0], raw[0x2B1]]);
        self.portal_attr_off = (p_attr_addr.wrapping_sub(0x5C00) & 0x1FF) as usize;
        let p_scr_addr = u16::from_le_bytes([raw[0x2B2], raw[0x2B3]]);
        let (p_row, p_col) = screen_buf_addr_to_rc(p_scr_addr);
        self.portal_col = p_col;
        self.portal_y = p_row * 8;

        if let Some(ov) = load_lores_bits(assets_dir.as_deref(), &format!("C{:02}-ITEM", self.cavern_idx), 8, 8) {
            self.item_graphic.copy_from_slice(&ov[0..8]);
        } else {
            self.item_graphic.copy_from_slice(&raw[0x2B4..0x2BC]);
        }

        self.remaining_air = raw[0x2BC];
        self.game_clock = raw[0x2BD];

        self.h_guardians.clear();
        for i in 0..4 {
            let off = 0x2BE + i * 7;
            let g_attr = raw[off];
            if g_attr == 0xFF {
                break;
            }
            let g_addr = u16::from_le_bytes([raw[off + 1], raw[off + 2]]);
            let g_off = (g_addr.wrapping_sub(0x5C00) & 0x1FF) as usize;
            self.h_guardians.push(HGuardian {
                attr_speed: g_attr,
                attr_off: g_off,
                frame: raw[off + 4],
                left_col: raw[off + 5] & 0x1F,
                right_col: raw[off + 6] & 0x1F,
            });
        }
        if self.cavern_idx == 18 {
            // Solar Power Generator: the original data lets the three right-hand guardians patrol past the
            // left end of their ledges (cols 22/23); stop them at the ledge end (col 24) instead.
            for g in self.h_guardians.iter_mut().take(3) {
                g.left_col = g.left_col.max(24);
            }
        }

        self.eugene_or_kong_status = raw[0x2DB];
        self.multi_use_coord = raw[0x2DC];

        self.v_guardians.clear();
        for i in 0..4 {
            let off = 0x2DD + i * 7;
            let v_attr = raw[off];
            if v_attr == 0xFF {
                break;
            }
            let dy = (raw[off + 4] as i8) as i32;
            self.v_guardians.push(VGuardian {
                attr: v_attr,
                frame: raw[off + 1],
                y_px: raw[off + 2] as i32,
                col: raw[off + 3] as usize,
                dy,
                min_y: raw[off + 5] as i32,
                max_y: raw[off + 6] as i32,
            });
        }

        self.eugene_sprite.copy_from_slice(&raw[0x2E0..0x300]);
        self.guardian_graphics.copy_from_slice(&raw[0x300..0x400]);

        self.left_switch_flipped = false;
        self.right_switch_flipped = false;
        self.wall_open_rows = 8;

        self.build_empty_screen();

        self.display.clear_bottom_third();
        self.display.attrs[512..768].copy_from_slice(&data::bottom_attributes()[256..512]);
        let name = self.cavern_name.clone();
        self.display.print_message(0, 16, &name);
        self.display.print_message(0, 17, "AIR");
        self.draw_full_air_bar();
        self.display.print_message(0, 19, "High Score 000000   Score 000000");
        self.draw_scores();
        self.display.border_color = self.border_color;

        if self.is_demo {
            self.demo_timer = 64;
        }
    }

    fn build_empty_screen(&mut self) {
        self.empty_screen.fill(0);
        for idx in 0..512 {
            let attr = self.empty_attr[idx];
            let mut tile_pix = self.tile_pixels[0];
            for t in 0..8 {
                if self.tile_attrs[t] == attr {
                    tile_pix = self.tile_pixels[t];
                    break;
                }
            }
            let row = idx >> 5;
            let col = idx & 31;
            let base_y = row * 8;
            for py in 0..8 {
                self.empty_screen[screen_offset(col, base_y + py)] = tile_pix[py];
            }
        }
        if self.cavern_idx == 19 {
            self.empty_screen[0..2048].copy_from_slice(&data::title_screen_top()[0..2048]);
        }
    }

    fn update_hires_air(&mut self) {
        let units = (self.remaining_air.saturating_sub(0x24) as f32) * 8.0 + ((self.game_clock >> 5) as f32);
        self.display.hires_air_frac = Some((units / (27.0 * 8.0)).clamp(0.0, 1.0));
    }

    fn draw_full_air_bar(&mut self) {
        let bar_len = self.remaining_air.saturating_sub(0x24) as usize;
        for py in 138..142 {
            for col in 4..(4 + bar_len).min(32) {
                self.display.pixels[screen_offset(col, py)] = 0xFF;
            }
        }
        self.update_hires_air();
    }

    fn draw_scores(&mut self) {
        self.display.print_message(11, 19, &format!("{:06}", self.high_score));
        self.display.print_message(26, 19, &format!("{:06}", self.score));
    }

    fn add_score(&mut self, points: u32) {
        let old_10k = self.score / 10000;
        self.score = (self.score + points) % 1_000_000;
        let new_10k = self.score / 10000;
        if new_10k > old_10k {
            self.screen_flash_counter = 8;
            self.lives = self.lives.saturating_add((new_10k - old_10k) as u8);
        }
    }

    pub fn update(&mut self, dt: f32, input: &InputState) {
        self.flash_accum += dt;
        while self.flash_accum >= 0.02 {
            self.flash_accum -= 0.02;
            self.display.tick_flash();
        }

        match self.state {
            GameState::TitleTune => self.update_title_tune(dt, input),
            GameState::TitleBanner => self.update_title_banner(dt, input),
            GameState::Playing => self.update_playing(dt, input),
            GameState::Paused => {
                if input.pause_toggle && !self.prev_pause_toggle {
                    self.prev_pause_toggle = true;
                    self.state = GameState::Playing;
                    return;
                }
                self.prev_pause_toggle = input.pause_toggle;
                if input.left || input.right || input.jump {
                    self.state = GameState::Playing;
                }
            }
            GameState::Dying => self.update_dying(dt),
            GameState::CavernCompleteFanfare => {
                self.seq_timer -= dt;
                if self.seq_timer <= 0.0 {
                    self.state = GameState::CavernCompleteCycle;
                    self.seq_counter = 63;
                    self.seq_timer = 0.0;
                }
            }
            GameState::CavernCompleteCycle => self.update_complete_cycle(dt),
            GameState::CavernCompleteAir => self.update_complete_air(dt),
            GameState::GameOverBoot => self.update_game_over_boot(dt),
            GameState::GameOverGlisten => self.update_game_over_glisten(dt),
        }
    }

    fn update_title_tune(&mut self, dt: f32, input: &InputState) {
        if input.enter_or_space {
            self.start_new_game(false);
            return;
        }
        self.tune_timer -= dt;
        while self.tune_timer <= 0.0 {
            for &k in &self.active_piano_keys {
                self.display.attrs[0x1E0 + k] = 56;
            }
            self.active_piano_keys.clear();

            if self.tune_idx >= self.title_tune.len() {
                self.state = GameState::TitleBanner;
                self.banner_idx = 0;
                self.banner_timer = 0.0;
                return;
            }
            let (c_dur, d_val, e_val) = self.title_tune[self.tune_idx];
            self.tune_idx += 1;

            let k1 = 31_usize.saturating_sub((d_val.wrapping_sub(8) >> 3) as usize);
            let k2 = 31_usize.saturating_sub((e_val.wrapping_sub(8) >> 3) as usize);
            if k1 < 32 {
                self.display.attrs[0x1E0 + k1] = 80;
                self.active_piano_keys.push(k1);
            }
            if k2 < 32 {
                self.display.attrs[0x1E0 + k2] = 40;
                self.active_piano_keys.push(k2);
            }
            self.tune_timer += self.audio.play_title_note(c_dur, d_val, e_val);
        }
    }

    fn update_title_banner(&mut self, dt: f32, input: &InputState) {
        if input.enter_or_space {
            self.start_new_game(false);
            return;
        }
        self.banner_timer -= dt;
        if self.banner_timer <= 0.0 {
            self.banner_timer = 0.1;
            let banner = data::title_screen_banner();
            let end = (self.banner_idx + 32).min(banner.len());
            let msg = String::from_utf8_lossy(&banner[self.banner_idx..end]).to_string();
            self.display.print_message(0, 19, &msg);
            let frame = (self.banner_idx & 0x06) >> 1;
            self.title_willy_frame = frame;
            SpectrumDisplay::draw_sprite(
                &mut self.display.pixels,
                29,
                72,
                data::willy_sprite(frame),
                false,
                false,
            );
            self.banner_idx += 1;
            if self.banner_idx >= 224 {
                self.start_new_game(true);
            }
        }
    }

    fn update_playing(&mut self, dt: f32, input: &InputState) {
        if self.is_demo && input.any_non_fkey_pressed {
            self.enter_title_screen();
            return;
        }
        if input.quit_pressed {
            self.enter_title_screen();
            return;
        }
        if input.music_toggle && !self.prev_music_toggle {
            self.music_enabled = !self.music_enabled;
        }
        self.prev_music_toggle = input.music_toggle;

        if input.pause_toggle && !self.prev_pause_toggle {
            self.prev_pause_toggle = true;
            self.state = GameState::Paused;
            return;
        }
        self.prev_pause_toggle = input.pause_toggle;

        self.check_cheat_and_teleport(input);

        self.game_tick_accum += dt;
        let interval = self.base_tick_interval / self.speed_mult;
        if self.game_tick_accum < interval {
            return;
        }
        self.game_tick_accum -= interval;
        self.step_game_frame(input);
    }

    fn check_cheat_and_teleport(&mut self, input: &InputState) {
        const CHEAT_DIGITS: [u8; 7] = [6, 0, 3, 1, 7, 6, 9];
        if self.cheat_active {
            if input.key_6 {
                let mut bits = 0_usize;
                if input.key_1 { bits |= 1; }
                if input.key_2 { bits |= 2; }
                if input.key_3 { bits |= 4; }
                if input.key_4 { bits |= 8; }
                if input.key_5 { bits |= 16; }
                if (bits > 0 && bits < 20)
                    || (bits == 0 && (input.key_1 || input.key_2 || input.key_3 || input.key_4 || input.key_5))
                {
                    if bits < 20 {
                        self.load_cavern(bits);
                    }
                }
            }
        } else if let Some(d) = input.digit_pressed {
            if d == CHEAT_DIGITS[self.cheat_progress] {
                self.cheat_progress += 1;
                if self.cheat_progress == CHEAT_DIGITS.len() {
                    self.cheat_active = true;
                }
            } else {
                self.cheat_progress = usize::from(d == CHEAT_DIGITS[0]);
            }
        }
    }

    pub fn step_game_frame(&mut self, input: &InputState) {
        for py in 168..184 {
            let off = screen_offset(0, py);
            self.display.pixels[off..off + 32].fill(0);
        }
        let life_frame = ((self.music_note_idx >> 1) & 0x03) as usize;
        let mut col = 0;
        for _ in 0..(self.lives as usize).min(14) {
            SpectrumDisplay::draw_sprite(
                &mut self.display.pixels,
                col,
                168,
                data::willy_sprite(life_frame),
                false,
                false,
            );
            col += 2;
        }
        if self.cheat_active && col <= 30 {
            SpectrumDisplay::draw_sprite(
                &mut self.display.pixels,
                col,
                168,
                data::boot_sprite(),
                false,
                false,
            );
        }

        self.attr_buf.copy_from_slice(&self.empty_attr);
        self.screen_buf.copy_from_slice(&self.empty_screen);

        self.move_horz_guardians();

        let mut willy_died = false;
        if !self.is_demo {
            if self.move_willy(input) || self.check_set_willy_attrs() {
                willy_died = true;
            } else {
                self.draw_willy();
            }
        }

        if !willy_died && self.draw_horz_guardians() {
            willy_died = true;
        }
        if !willy_died {
            self.move_conveyor();
            self.draw_collect_items();
            if self.cavern_idx == 4 && self.move_draw_eugene() {
                willy_died = true;
            }
            if !willy_died && self.cavern_idx == 13 {
                if self.move_draw_skylabs() {
                    willy_died = true;
                }
            } else if !willy_died && self.cavern_idx >= 8 && self.move_draw_vertical_guardians() {
                willy_died = true;
            }
            if !willy_died && (self.cavern_idx == 7 || self.cavern_idx == 11) && self.move_draw_kong_beast() {
                willy_died = true;
            }
            if !willy_died && self.cavern_idx == 18 {
                self.move_draw_light_beam();
            }
        }

        if !willy_died && self.draw_portal() {
            return;
        }

        self.display.pixels[0..4096].copy_from_slice(&self.screen_buf);
        if self.screen_flash_counter > 0 {
            self.screen_flash_counter -= 1;
            let flash_attr = (self.screen_flash_counter & 0x07) << 3;
            self.attr_buf.fill(flash_attr);
        }
        self.display.attrs[0..512].copy_from_slice(&self.attr_buf);
        self.draw_scores();

        if !self.decrease_air() {
            willy_died = true;
        }

        if willy_died {
            if self.is_demo {
                self.start_next_cavern();
            } else {
                self.state = GameState::Dying;
                self.seq_counter = 71;
                self.seq_timer = 0.0;
            }
            return;
        }

        if self.music_enabled {
            self.music_note_idx = self.music_note_idx.wrapping_add(1);
            if !self.audio.modern_mode || (self.music_note_idx & 1) == 0 {
                let note = data::in_game_tune()[((self.music_note_idx & 126) >> 1) as usize];
                self.audio.play_ingame_note(note);
            }
        }

        if self.is_demo {
            self.demo_timer -= 1;
            if self.demo_timer <= 0 {
                self.start_next_cavern();
            }
        }
    }

    fn update_willy_attr_off(&mut self) {
        let row = ((self.willy_y2 >> 4) & 0x0F) as usize;
        let col = self.willy_attr_off & 0x1F;
        self.willy_attr_off = (row << 5) | col;
    }

    fn move_willy(&mut self, input: &InputState) -> bool {
        let wall_attr = self.tile_attrs[3];
        let crumble_attr = self.tile_attrs[2];
        let nasty1_attr = self.tile_attrs[5];
        let nasty2_attr = self.tile_attrs[6];
        let bg_attr = self.tile_attrs[0];
        let conv_attr = self.tile_attrs[4];

        if self.airborne == 1 {
            let delta = ((self.jump_counter & 0xFE) as i16) - 8;
            self.willy_y2 = ((self.willy_y2 as i16 + delta) & 0xFF) as u8;
            self.update_willy_attr_off();

            if self.empty_attr[self.willy_attr_off] == wall_attr
                || self.empty_attr[(self.willy_attr_off + 1) & 0x1FF] == wall_attr
            {
                self.willy_y2 = self.willy_y2.wrapping_add(16) & 0xF0;
                self.update_willy_attr_off();
                self.airborne = 2;
                self.willy_flags &= !0x02;
                return false;
            }

            self.jump_counter += 1;
            let d_val = ((1 + (self.jump_counter as i16 - 8).abs()) << 3) as u8;
            self.audio.play_jump_fall_step(d_val);

            if self.jump_counter == 18 {
                self.airborne = 6;
                return false;
            }
            if self.jump_counter != 13 && self.jump_counter != 16 {
                return self.move_willy_horizontal_only();
            }
        }

        if (self.willy_y2 & 15) == 0 {
            let below_left = (self.willy_attr_off + 64) & 0x1FF;
            let below_right = (below_left + 1) & 0x1FF;

            if self.empty_attr[below_left] == crumble_attr {
                self.animate_crumbling_floor(below_left);
            }
            let left_nasty = self.empty_attr[below_left] == nasty1_attr || self.empty_attr[below_left] == nasty2_attr;
            if !left_nasty {
                if self.empty_attr[below_right] == crumble_attr {
                    self.animate_crumbling_floor(below_right);
                }
                let right_nasty =
                    self.empty_attr[below_right] == nasty1_attr || self.empty_attr[below_right] == nasty2_attr;
                if !right_nasty
                    && (self.empty_attr[below_right] != bg_attr || self.empty_attr[below_left] != bg_attr)
                {
                    if self.airborne >= 12 {
                        return true;
                    }
                    self.airborne = 0;
                    return self.handle_ground_controls(input, below_left, below_right, conv_attr);
                }
            }
        }

        if self.airborne == 1 {
            return self.move_willy_horizontal_only();
        }

        self.willy_flags &= !0x02;
        if self.airborne == 0 {
            self.airborne = 2;
            self.audio.play_modern_fall();
            return false;
        }
        self.airborne += 1;
        self.audio.play_jump_fall_step(self.airborne << 4);
        self.willy_y2 = self.willy_y2.wrapping_add(8);
        self.update_willy_attr_off();
        false
    }

    fn animate_crumbling_floor(&mut self, attr_off: usize) {
        let row = attr_off >> 5;
        let col = attr_off & 31;
        let base_y = row * 8;
        for py in (1..8).rev() {
            self.empty_screen[screen_offset(col, base_y + py)] =
                self.empty_screen[screen_offset(col, base_y + py - 1)];
        }
        self.empty_screen[screen_offset(col, base_y)] = 0;
        if self.empty_screen[screen_offset(col, base_y + 7)] == 0 {
            self.empty_attr[attr_off] = self.tile_attrs[0];
        }
    }

    fn handle_ground_controls(
        &mut self,
        input: &InputState,
        below_left: usize,
        below_right: usize,
        conv_attr: u8,
    ) -> bool {
        let mut move_left = input.left;
        let mut move_right = input.right;
        if self.empty_attr[below_left] == conv_attr || self.empty_attr[below_right] == conv_attr {
            if self.conveyor_dir == 0 {
                move_left = true;
            } else {
                move_right = true;
            }
        }
        let move_bits = (usize::from(move_left)) | (usize::from(move_right) << 1);
        self.willy_flags = DIR_MOV_TABLE[(move_bits << 2) | (self.willy_flags as usize & 3)];
        if input.jump {
            self.jump_counter = 0;
            self.airborne = 1;
            self.audio.play_modern_jump();
        }
        self.move_willy_horizontal_only()
    }

    fn move_willy_horizontal_only(&mut self) -> bool {
        if (self.willy_flags & 0x02) == 0 {
            return false;
        }
        let wall_attr = self.tile_attrs[3];
        if (self.willy_flags & 0x01) != 0 {
            if self.willy_frame > 0 {
                self.willy_frame -= 1;
            } else {
                let off = self.willy_attr_off;
                if self.empty_attr[(off + 31) & 0x1FF] == wall_attr {
                    return false;
                }
                if (self.willy_y2 & 0x0F) != 0 && self.empty_attr[(off + 63) & 0x1FF] == wall_attr {
                    return false;
                }
                if self.empty_attr[(off.wrapping_sub(1)) & 0x1FF] == wall_attr {
                    return false;
                }
                self.willy_attr_off = off.wrapping_sub(1) & 0x1FF;
                self.willy_frame = 3;
            }
        } else if self.willy_frame < 3 {
            self.willy_frame += 1;
        } else {
            let off = self.willy_attr_off;
            if self.empty_attr[(off + 34) & 0x1FF] == wall_attr {
                return false;
            }
            if (self.willy_y2 & 0x0F) != 0 && self.empty_attr[(off + 66) & 0x1FF] == wall_attr {
                return false;
            }
            if self.empty_attr[(off + 2) & 0x1FF] == wall_attr {
                return false;
            }
            self.willy_attr_off = (off + 1) & 0x1FF;
            self.willy_frame = 0;
        }
        false
    }

    fn check_set_willy_attrs(&mut self) -> bool {
        let bg_attr = self.tile_attrs[0];
        let nasty1_attr = self.tile_attrs[5];
        let nasty2_attr = self.tile_attrs[6];
        let off = self.willy_attr_off;
        let cells = [
            (off, 15_u8),
            ((off + 1) & 0x1FF, 15),
            ((off + 32) & 0x1FF, 15),
            ((off + 33) & 0x1FF, 15),
            ((off + 64) & 0x1FF, self.willy_y2),
            ((off + 65) & 0x1FF, self.willy_y2),
        ];
        for (c_off, c_flag) in cells {
            let cur = self.attr_buf[c_off];
            if cur == bg_attr && (c_flag & 0x0F) != 0 {
                self.attr_buf[c_off] = bg_attr | 0x07;
            }
            if cur == nasty1_attr || cur == nasty2_attr {
                return true;
            }
        }
        false
    }

    fn draw_willy(&mut self) {
        let sprite_idx = (if (self.willy_flags & 1) != 0 { 4 } else { 0 }) + (self.willy_frame as usize & 3);
        let col = self.willy_attr_off & 0x1F;
        let y_px = ((self.willy_y2 >> 1) & 0x7F) as usize;
        SpectrumDisplay::draw_sprite(
            &mut self.screen_buf,
            col,
            y_px,
            data::willy_sprite(sprite_idx),
            false,
            true,
        );
    }

    fn move_horz_guardians(&mut self) {
        let clock_slow = (self.game_clock & 0x04) != 0;
        for g in &mut self.h_guardians {
            if g.attr_speed == 0 {
                continue;
            }
            if (g.attr_speed & 0x80) != 0 && clock_slow {
                continue;
            }
            let col = (g.attr_off & 0x1F) as u8;
            let row_base = g.attr_off & 0x1E0;
            if g.frame == 3 {
                if col == g.right_col {
                    g.frame = 7;
                } else {
                    g.frame = 0;
                    g.attr_off = row_base | (((col + 1) & 0x1F) as usize);
                }
            } else if g.frame == 4 {
                if col == g.left_col {
                    g.frame = 0;
                } else {
                    g.frame = 7;
                    g.attr_off = row_base | ((col.wrapping_sub(1) & 0x1F) as usize);
                }
            } else if g.frame > 4 {
                g.frame -= 1;
            } else {
                g.frame += 1;
            }
        }
    }

    fn draw_horz_guardians(&mut self) -> bool {
        let use_4_7 = !matches!(self.cavern_idx, 0..=6 | 9 | 15);
        for g in &self.h_guardians {
            if g.attr_speed == 0 {
                continue;
            }
            let attr = g.attr_speed & 0x7F;
            let off = g.attr_off;
            self.attr_buf[off] = attr;
            self.attr_buf[(off + 1) & 0x1FF] = attr;
            self.attr_buf[(off + 32) & 0x1FF] = attr;
            self.attr_buf[(off + 33) & 0x1FF] = attr;

            let frame = (g.frame as usize) | (if use_4_7 { 4 } else { 0 });
            let spr = &self.guardian_graphics[frame * 32..(frame + 1) * 32];
            let col = off & 0x1F;
            let y_px = (off >> 5) * 8;
            if SpectrumDisplay::draw_sprite(&mut self.screen_buf, col, y_px, spr, true, false) {
                return true;
            }
        }
        false
    }

    fn move_conveyor(&mut self) {
        if self.conveyor_len == 0 {
            return;
        }
        let y0 = self.conveyor_row * 8;
        let y2 = y0 + 2;
        let mut b0 = self.empty_screen[screen_offset(self.conveyor_col, y0)];
        let mut b2 = self.empty_screen[screen_offset(self.conveyor_col, y2)];
        if self.conveyor_dir == 0 {
            b0 = b0.rotate_left(2);
            b2 = b2.rotate_right(2);
        } else {
            b0 = b0.rotate_right(2);
            b2 = b2.rotate_left(2);
        }
        for i in 0..self.conveyor_len {
            let c = (self.conveyor_col + i) & 0x1F;
            self.empty_screen[screen_offset(c, y0)] = b0;
            self.empty_screen[screen_offset(c, y2)] = b2;
        }
    }

    fn draw_collect_items(&mut self) {
        self.attr_last_item = 0;
        let mut collected_points = 0_u32;
        for item in &mut self.items {
            if item.attr == 0 {
                continue;
            }
            if (self.attr_buf[item.attr_off] & 0x07) == 0x07 {
                collected_points += 100;
                item.attr = 0;
                continue;
            }
            let new_attr = ((item.attr & 0xF8) | 0x03).wrapping_add(item.attr & 0x03);
            item.attr = new_attr;
            self.attr_buf[item.attr_off] = new_attr;
            self.attr_last_item = new_attr;
            let base_y = item.row * 8;
            for py in 0..8 {
                self.screen_buf[screen_offset(item.col, base_y + py)] = self.item_graphic[py];
            }
        }
        if collected_points > 0 {
            self.add_score(collected_points);
            self.audio.play_item_collect();
        }
        if self.attr_last_item == 0 {
            self.portal_attr |= 0x80;
        }
    }

    fn set_attr_multi(&mut self, base_off: usize, ink: u8) {
        let attr = (self.tile_attrs[0] & 0xF8) | (ink & 0x07);
        for d in [0, 1, 32, 33, 64, 65] {
            self.attr_buf[(base_off + d) & 0x1FF] = attr;
        }
    }

    fn move_draw_eugene(&mut self) -> bool {
        if self.attr_last_item != 0 && self.eugene_or_kong_status != 0 {
            self.multi_use_coord = self.multi_use_coord.saturating_sub(1);
            if self.multi_use_coord == 0 {
                self.eugene_or_kong_status ^= 1;
            }
        } else {
            if self.multi_use_coord < 0x58 {
                self.multi_use_coord += 1;
            }
            if self.multi_use_coord == 0x58 {
                self.eugene_or_kong_status ^= 1;
            }
        }
        let y_px = (self.multi_use_coord & 0x7F) as usize;
        if SpectrumDisplay::draw_sprite(&mut self.screen_buf, 15, y_px, &self.eugene_sprite, true, false) {
            return true;
        }
        let row = y_px >> 3;
        let ink = if self.attr_last_item != 0 {
            7
        } else {
            (self.game_clock >> 2) & 0x07
        };
        self.set_attr_multi((row << 5) | 15, ink);
        false
    }

    fn move_draw_skylabs(&mut self) -> bool {
        let len = self.v_guardians.len();
        for i in 0..len {
            let v = &mut self.v_guardians[i];
            if v.y_px < v.max_y {
                v.y_px += v.dy;
            } else {
                v.frame += 1;
                if v.frame == 8 {
                    v.y_px = v.min_y;
                    v.col = (v.col + 8) & 0x1F;
                    v.frame = 0;
                }
            }
            let frame = (v.frame & 7) as usize;
            let col = v.col;
            let y_px = v.y_px.max(0) as usize;
            let attr = v.attr;
            let spr = &self.guardian_graphics[frame * 32..(frame + 1) * 32];
            if SpectrumDisplay::draw_sprite(&mut self.screen_buf, col, y_px, spr, true, false) {
                return true;
            }
            self.set_attr_multi(((y_px >> 3) << 5) | col, attr);
        }
        false
    }

    fn move_draw_vertical_guardians(&mut self) -> bool {
        let len = self.v_guardians.len();
        for i in 0..len {
            let v = &mut self.v_guardians[i];
            v.frame = (v.frame + 1) & 0x03;
            let ny = v.y_px + v.dy;
            if ny < v.min_y || ny >= v.max_y {
                v.dy = -v.dy;
            } else {
                v.y_px = ny;
            }
            let frame = (v.frame & 3) as usize;
            let col = v.col;
            let y_px = (v.y_px & 0x7F) as usize;
            let attr = v.attr;
            let spr = &self.guardian_graphics[frame * 32..(frame + 1) * 32];
            if SpectrumDisplay::draw_sprite(&mut self.screen_buf, col, y_px, spr, true, false) {
                return true;
            }
            self.set_attr_multi(((y_px >> 3) << 5) | col, attr);
        }
        false
    }

    fn move_draw_kong_beast(&mut self) -> bool {
        if !self.left_switch_flipped && (self.willy_attr_off & 0x1FE) == 6 {
            self.left_switch_flipped = true;
            self.flip_switch_visual(6);
        }
        if self.eugene_or_kong_status == 2 {
            return false;
        }
        if self.left_switch_flipped && self.wall_open_rows > 0 {
            self.wall_open_rows -= 1;
            let py = self.wall_open_rows;
            self.empty_screen[screen_offset(17, 11 * 8 + py)] = 0;
            self.empty_screen[screen_offset(17, 12 * 8 + (7 - py))] = 0;
            if self.wall_open_rows == 0 {
                let bg = self.tile_attrs[0];
                self.empty_attr[11 * 32 + 17] = bg;
                self.empty_attr[12 * 32 + 17] = bg;
                if self.h_guardians.len() > 1 {
                    self.h_guardians[1].right_col = 18;
                }
            }
        }
        if !self.right_switch_flipped && (self.willy_attr_off & 0x1FE) == 18 {
            self.right_switch_flipped = true;
            self.flip_switch_visual(18);
            self.multi_use_coord = 0;
            self.eugene_or_kong_status = 1;
            let bg = self.tile_attrs[0];
            self.empty_attr[2 * 32 + 15] = bg;
            self.empty_attr[2 * 32 + 16] = bg;
            for py in 16..24 {
                self.empty_screen[screen_offset(15, py)] = 0;
                self.empty_screen[screen_offset(16, py)] = 0;
            }
        }
        if self.eugene_or_kong_status == 0 {
            let frame = usize::from((self.game_clock & 32) != 0);
            let spr = &self.guardian_graphics[frame * 32..(frame + 1) * 32];
            if SpectrumDisplay::draw_sprite(&mut self.screen_buf, 15, 0, spr, true, false) {
                return true;
            }
            for off in [15, 16, 47, 48] {
                self.attr_buf[off] = 0x44;
            }
        } else {
            if self.multi_use_coord == 100 {
                self.eugene_or_kong_status = 2;
                return false;
            }
            self.multi_use_coord += 4;
            self.audio.play_kong_fall_step(self.multi_use_coord);
            let frame = 2 + usize::from((self.game_clock & 32) != 0);
            let spr = &self.guardian_graphics[frame * 32..(frame + 1) * 32];
            SpectrumDisplay::draw_sprite(&mut self.screen_buf, 15, self.multi_use_coord as usize, spr, false, false);
            self.add_score(100);
            let row = (self.multi_use_coord >> 3) as usize;
            self.set_attr_multi((row << 5) | 15, 6);
        }
        false
    }

    fn flip_switch_visual(&mut self, col: usize) {
        self.empty_screen[screen_offset(col, 5)] = 0x08;
        self.empty_screen[screen_offset(col, 6)] = 0x06;
        self.empty_screen[screen_offset(col, 7)] = 0x06;
    }

    fn move_draw_light_beam(&mut self) {
        let mut off: i32 = 23;
        let mut delta: i32 = 32;
        let floor_attr = self.tile_attrs[1];
        let wall_attr = self.tile_attrs[3];
        let bg_attr = self.tile_attrs[0];
        while (0..512).contains(&off) {
            let cur = self.attr_buf[off as usize];
            if cur == floor_attr || cur == wall_attr {
                return;
            }
            if cur == 0x27 {
                for _ in 0..4 {
                    self.decrease_air();
                }
            } else if cur != bg_attr {
                delta = if delta == 32 { -1 } else { 32 };
            }
            self.attr_buf[off as usize] = 0x77;
            off += delta;
        }
    }

    fn draw_portal(&mut self) -> bool {
        if self.willy_attr_off == self.portal_attr_off && (self.portal_attr & 0x80) != 0 {
            self.start_next_cavern();
            return true;
        }
        let off = self.portal_attr_off;
        self.attr_buf[off] = self.portal_attr;
        self.attr_buf[(off + 1) & 0x1FF] = self.portal_attr;
        self.attr_buf[(off + 32) & 0x1FF] = self.portal_attr;
        self.attr_buf[(off + 33) & 0x1FF] = self.portal_attr;
        SpectrumDisplay::draw_sprite(
            &mut self.screen_buf,
            self.portal_col,
            self.portal_y,
            &self.portal_graphic,
            false,
            false,
        );
        false
    }

    fn decrease_air(&mut self) -> bool {
        self.game_clock = self.game_clock.wrapping_sub(4);
        if self.game_clock == 0xFC {
            if self.remaining_air == 0x24 {
                return false;
            }
            self.remaining_air -= 1;
        }
        let pixels_right = (self.game_clock & 0xE0) >> 5;
        let mask = if pixels_right > 0 {
            (0xFF_u16 << (8 - pixels_right)) as u8
        } else {
            0
        };
        let col = (self.remaining_air - 0x20) as usize;
        if col < 32 {
            for py in 138..142 {
                self.display.pixels[screen_offset(col, py)] = mask;
            }
        }
        self.update_hires_air();
        true
    }

    fn update_dying(&mut self, dt: f32) {
        self.seq_timer -= dt;
        if self.seq_timer > 0.0 {
            return;
        }
        if self.seq_counter >= 64 {
            self.display.set_top_attrs(self.seq_counter as u8);
            self.audio.play_death_step(self.seq_counter as u8);
            self.seq_counter -= 1;
            self.seq_timer = 0.045;
        } else if self.lives == 0 {
            self.start_game_over();
        } else {
            self.lives -= 1;
            self.load_cavern(self.cavern_idx);
            self.state = GameState::Playing;
        }
    }

    fn start_next_cavern(&mut self) {
        if self.cavern_idx == 19 && !self.is_demo && !self.cheat_active {
            SpectrumDisplay::draw_sprite(&mut self.display.pixels, 19, 16, data::willy_sprite(2), false, false);
            SpectrumDisplay::draw_sprite(&mut self.display.pixels, 19, 40, data::swordfish_sprite(), false, false);
            self.display.attrs[2 * 32 + 19] = 47;
            self.display.attrs[2 * 32 + 20] = 47;
            self.display.attrs[3 * 32 + 19] = 39;
            self.display.attrs[3 * 32 + 20] = 39;
            self.display.attrs[5 * 32 + 19] = 69;
            self.display.attrs[5 * 32 + 20] = 69;
            self.display.attrs[6 * 32 + 19] = 70;
            self.display.attrs[6 * 32 + 20] = 71;
            self.display.attrs[7 * 32 + 19] = 0;
            self.display.attrs[7 * 32 + 20] = 0;
            self.audio.play_final_fanfare();
            self.state = GameState::CavernCompleteFanfare;
            self.seq_timer = 1.8;
            return;
        }
        self.state = GameState::CavernCompleteCycle;
        self.seq_counter = 63;
        self.seq_timer = 0.0;
    }

    fn update_complete_cycle(&mut self, dt: f32) {
        self.seq_timer -= dt;
        if self.seq_timer > 0.0 {
            return;
        }
        if self.seq_counter > 0 {
            self.display.set_top_attrs(self.seq_counter as u8);
            self.seq_counter -= 1;
            self.seq_timer = 0.008;
        } else if self.is_demo {
            self.cavern_idx = (self.cavern_idx + 1) % 20;
            self.load_cavern(self.cavern_idx);
            self.state = GameState::Playing;
        } else {
            self.state = GameState::CavernCompleteAir;
            self.seq_timer = 0.0;
        }
    }

    fn update_complete_air(&mut self, dt: f32) {
        self.seq_timer -= dt;
        if self.seq_timer > 0.0 {
            return;
        }
        if self.decrease_air() {
            self.add_score(1);
            self.draw_scores();
            self.audio.play_air_tick(self.remaining_air);
            self.seq_timer = 0.006;
        } else {
            self.cavern_idx = (self.cavern_idx + 1) % 20;
            self.load_cavern(self.cavern_idx);
            self.state = GameState::Playing;
        }
    }

    fn start_game_over(&mut self) {
        if self.score > self.high_score {
            self.high_score = self.score;
        }
        self.draw_scores();
        self.display.clear_top_two_thirds();
        self.display.border_color = 0;
        SpectrumDisplay::draw_sprite(&mut self.display.pixels, 15, 96, data::willy_sprite(1), false, false);
        SpectrumDisplay::draw_sprite(&mut self.display.pixels, 15, 112, data::plinth_sprite(), false, false);
        self.seq_counter = 0;
        self.seq_timer = 0.0;
        self.state = GameState::GameOverBoot;
    }

    fn update_game_over_boot(&mut self, dt: f32) {
        self.seq_timer -= dt;
        if self.seq_timer > 0.0 {
            return;
        }
        if self.seq_counter < 196 {
            let y_px = ((self.seq_counter >> 1) & 0x7F) as usize;
            SpectrumDisplay::draw_sprite(&mut self.display.pixels, 15, y_px, data::boot_sprite(), false, false);
            let paper = ((self.seq_counter & 0x0C) << 1) as u8;
            self.display.set_top_attrs(paper | 71);
            self.audio.play_boot_step(self.seq_counter as u8);
            self.seq_counter += 4;
            self.seq_timer = 0.025;
        } else {
            self.display.print_message(10, 6, "Game");
            self.display.print_message(18, 6, "Over");
            self.seq_counter = 0;
            self.seq_timer = 0.0;
            self.state = GameState::GameOverGlisten;
        }
    }

    fn update_game_over_glisten(&mut self, dt: f32) {
        self.seq_timer -= dt;
        if self.seq_timer > 0.0 {
            return;
        }
        if self.seq_counter < 80 {
            let cols = [10, 11, 12, 13, 18, 19, 20, 21];
            for (i, col) in cols.iter().enumerate() {
                self.display.attrs[6 * 32 + col] = 0x40 | (((self.seq_counter + i as i32) & 0x07) as u8);
            }
            self.seq_counter += 1;
            self.seq_timer = 0.02;
        } else {
            self.enter_title_screen();
        }
    }

    pub fn toggle_hires(&mut self) {
        self.hires_mode = !self.hires_mode;
        self.display.hires_mode = self.hires_mode;
        self.audio.modern_mode = self.hires_mode;
    }

    pub fn get_status_map(&self) -> HashMap<&'static str, String> {
        let mut m = HashMap::new();
        m.insert(
            "start",
            if matches!(self.state, GameState::TitleTune | GameState::TitleBanner) {
                "TITLE"
            } else {
                "GAME"
            }
            .to_string(),
        );
        m.insert("pause", if self.state == GameState::Paused { "PAUSED" } else { "RUN" }.to_string());
        m.insert("music", if self.music_enabled { "ON" } else { "OFF" }.to_string());
        m.insert("sound", if self.audio.enabled { "ON" } else { "MUTE" }.to_string());
        m.insert("cav_prev", format!("{:02}/20", self.cavern_idx + 1));
        m.insert("cav_next", format!("{:02}/20", self.cavern_idx + 1));
        m.insert("cheat", if self.cheat_active { "6031769" } else { "OFF" }.to_string());
        m.insert("speed", format!("{:.1}x", self.speed_mult));
        m.insert("retry", "CAVERN".to_string());
        m.insert("fullscreen", if self.fullscreen { "FULL" } else { "WIN" }.to_string());
        m.insert("demo", if self.is_demo { "DEMO" } else { "PLAY" }.to_string());
        m.insert("hires", if self.hires_mode { "HI-RES" } else { "ORIG 48K" }.to_string());
        m
    }

    pub fn handle_function_key(&mut self, f_num: usize) -> bool {
        match f_num {
            1 => {
                if matches!(self.state, GameState::TitleTune | GameState::TitleBanner) {
                    self.start_new_game(false);
                } else {
                    self.enter_title_screen();
                }
            }
            2 => {
                if self.state == GameState::Playing {
                    self.state = GameState::Paused;
                } else if self.state == GameState::Paused {
                    self.state = GameState::Playing;
                }
            }
            3 => self.music_enabled = !self.music_enabled,
            4 => self.audio.enabled = !self.audio.enabled,
            5 => {
                if !matches!(self.state, GameState::Playing | GameState::Paused) {
                    self.start_new_game(false);
                }
                self.load_cavern((self.cavern_idx + 19) % 20);
                self.state = GameState::Playing;
            }
            6 => {
                if !matches!(self.state, GameState::Playing | GameState::Paused) {
                    self.start_new_game(false);
                }
                self.load_cavern((self.cavern_idx + 1) % 20);
                self.state = GameState::Playing;
            }
            7 => {
                self.cheat_active = !self.cheat_active;
                self.cheat_progress = if self.cheat_active { 7 } else { 0 };
            }
            8 => {
                self.speed_mult = if (self.speed_mult - 1.0).abs() < 0.05 {
                    1.2
                } else if (self.speed_mult - 1.2).abs() < 0.05 {
                    0.8
                } else {
                    1.0
                };
            }
            9 => {
                if matches!(self.state, GameState::Playing | GameState::Paused) {
                    self.load_cavern(self.cavern_idx);
                    self.state = GameState::Playing;
                }
            }
            10 => {
                self.fullscreen = !self.fullscreen;
                return true;
            }
            11 => self.start_new_game(true),
            12 => self.toggle_hires(),
            _ => {}
        }
        false
    }

    pub fn is_hires_playfield_active(&self) -> bool {
        self.hires_mode
            && matches!(
                self.state,
                GameState::Playing | GameState::Paused | GameState::Dying | GameState::CavernCompleteCycle
            )
    }

    pub fn is_title_screen(&self) -> bool {
        matches!(self.state, GameState::TitleTune | GameState::TitleBanner)
    }

    pub fn render_hires_playfield(&mut self) {
        let bg_attr = self.tile_attrs[0];
        let bg_paper = (bg_attr >> 3) & 7;
        let (br, bg, bb) = if bg_paper == 0 {
            (8_u8, 10_u8, 22_u8)
        } else {
            (
                if (bg_paper & 2) != 0 { 18 } else { 6 },
                if (bg_paper & 4) != 0 { 18 } else { 6 },
                if (bg_paper & 1) != 0 { 24 } else { 8 },
            )
        };
        for y in 0..512 {
            let t = y as f32 / 511.0;
            let r = (br as f32 + 16.0 * t).min(255.0) as u8;
            let g = (bg as f32 + 18.0 * t).min(255.0) as u8;
            let b = (bb as f32 + 28.0 * t).min(255.0) as u8;
            for x in 0..1024 {
                let off = (y * 1024 + x) * 4;
                self.hires_canvas[off] = r;
                self.hires_canvas[off + 1] = g;
                self.hires_canvas[off + 2] = b;
                self.hires_canvas[off + 3] = 255;
            }
        }

        // Cavern 19 (The Final Barrier): the top third is the title-screen picture - the Hi-Res
        // TITLE-PICTURE.png if present, otherwise drawn 4x from the cavern's own pixel/attribute buffers
        let title_pic = if self.cavern_idx == 19 { self.hires_art.get_title_picture() } else { None };
        if let Some(pic) = title_pic {
            blit_rgba(&mut self.hires_canvas, 1024, 512, &pic, 0, 0);
        } else if self.cavern_idx == 19 {
            for y in 0..64 {
                for col in 0..32 {
                    let attr = self.empty_attr[(y >> 3) * 32 + col];
                    let (ink, paper) = self.display.attr_colors(attr);
                    let byte = self.empty_screen[screen_offset(col, y)];
                    for bit in 0..8 {
                        let c = if (byte >> (7 - bit)) & 1 != 0 { ink } else { paper };
                        let x0 = (col * 8 + bit) * 4;
                        for dy in 0..4 {
                            for dx in 0..4 {
                                let off = ((y * 4 + dy) * 1024 + x0 + dx) * 4;
                                self.hires_canvas[off..off + 3].copy_from_slice(&c);
                                self.hires_canvas[off + 3] = 255;
                            }
                        }
                    }
                }
            }
        }

        // Tiles
        for idx in 0..512 {
            let attr = self.empty_attr[idx];
            if attr == bg_attr {
                continue;
            }
            let mut kind = 0;
            for k in 1..8 {
                if self.tile_attrs[k] == attr {
                    kind = k;
                    break;
                }
            }
            let row = idx >> 5;
            let col = idx & 31;
            if self.cavern_idx == 19 && idx < 256 {
                // Only draw an HD tile where the picture cell really holds that tile's graphic,
                // otherwise let the picture show through
                let mut live = [0_u8; 8];
                for py in 0..8 {
                    live[py] = self.empty_screen[screen_offset(col, row * 8 + py)];
                }
                if kind == 0 || live != self.tile_pixels[kind] {
                    continue;
                }
            }
            if kind == 0 {
                kind = 1;
            }
            // Crumbling floors, conveyors and switches change on screen, so read their live pixels
            let pix_8 = if kind == 2 || kind == 4 || kind == 7 {
                let mut arr = [0_u8; 8];
                for py in 0..8 {
                    arr[py] = self.empty_screen[screen_offset(col, row * 8 + py)];
                }
                arr
            } else {
                self.tile_pixels[kind]
            };
            if let Some(tile) = self.hires_art.get_tile(kind, self.cavern_idx, &pix_8) {
                blit_rgba(&mut self.hires_canvas, 1024, 512, &tile, (col * 32) as i32, (row * 32) as i32);
            }
        }

        // Solar Power Generator light beam (Cavern 18)
        if self.cavern_idx == 18 {
            for idx in 0..512 {
                if self.attr_buf[idx] == 0x77 {
                    let cx = (idx & 31) * 32;
                    let cy = (idx >> 5) * 32;
                    for dy in 0..32 {
                        for dx in 0..32 {
                            let off = ((cy + dy) * 1024 + (cx + dx)) * 4;
                            self.hires_canvas[off] = ((self.hires_canvas[off] as u16 + 255) / 2) as u8;
                            self.hires_canvas[off + 1] = ((self.hires_canvas[off + 1] as u16 + 245) / 2) as u8;
                            self.hires_canvas[off + 2] = ((self.hires_canvas[off + 2] as u16 + 110) / 2) as u8;
                        }
                    }
                }
            }
        }

        // Portal
        let flashing = (self.portal_attr & 0x80) != 0;
        if let Some(p) = self.hires_art.get_portal(self.cavern_idx, flashing) {
            blit_rgba(
                &mut self.hires_canvas,
                1024,
                512,
                &p,
                (self.portal_col * 32) as i32,
                (self.portal_y * 4) as i32,
            );
        }

        // Items
        for item in &self.items {
            if item.attr == 0 {
                continue;
            }
            if let Some(i_spr) = self.hires_art.get_item(self.cavern_idx) {
                blit_rgba(
                    &mut self.hires_canvas,
                    1024,
                    512,
                    &i_spr,
                    (item.col * 32) as i32,
                    (item.row * 32) as i32,
                );
            }
        }

        // Horizontal guardians (smooth directional animation without 14 Hz strobing)
        for g in &self.h_guardians {
            if g.attr_speed == 0 {
                continue;
            }
            let pos_frame = g.frame as usize;
            let facing_left = pos_frame >= 4;
            let col = g.attr_off & 0x1F;
            let sub = pos_frame & 3;
            let total_sub = col * 4 + sub;
            let anim_frame = if facing_left {
                4 + (((128 - total_sub) >> 1) & 3)
            } else {
                (total_sub >> 1) & 3
            };
            if let Some(gs) = self.hires_art.get_guardian(self.cavern_idx, anim_frame, false, false, false, false) {
                let sub_x = sub * 8;
                blit_rgba(
                    &mut self.hires_canvas,
                    1024,
                    512,
                    &gs,
                    (col * 32 + sub_x) as i32,
                    ((g.attr_off >> 5) * 32) as i32,
                );
            }
        }

        // Vertical guardians / Skylabs
        if self.cavern_idx == 13 {
            for v in &self.v_guardians {
                if let Some(vs) = self.hires_art.get_guardian(13, v.frame as usize & 7, false, false, true, false) {
                    blit_rgba(&mut self.hires_canvas, 1024, 512, &vs, (v.col * 32) as i32, v.y_px * 4);
                }
            }
        } else if self.cavern_idx >= 8 {
            let v_anim = ((self.game_clock >> 3) & 3) as usize;
            for v in &self.v_guardians {
                if let Some(vs) =
                    self.hires_art
                        .get_guardian(self.cavern_idx, v_anim, false, false, false, true)
                {
                    blit_rgba(
                        &mut self.hires_canvas,
                        1024,
                        512,
                        &vs,
                        (v.col * 32) as i32,
                        (v.y_px & 0x7F) * 4,
                    );
                }
            }
        }

        // Eugene
        if self.cavern_idx == 4 {
            if let Some(es) = self.hires_art.get_guardian(4, 0, false, true, false, false) {
                blit_rgba(
                    &mut self.hires_canvas,
                    1024,
                    512,
                    &es,
                    15 * 32,
                    ((self.multi_use_coord & 0x7F) as i32) * 4,
                );
            }
        }

        // Kong Beast
        if (self.cavern_idx == 7 || self.cavern_idx == 11) && self.eugene_or_kong_status != 2 {
            let (frame, ky) = if self.eugene_or_kong_status == 0 {
                (usize::from((self.game_clock & 32) != 0), 0)
            } else {
                (2 + usize::from((self.game_clock & 32) != 0), (self.multi_use_coord as i32) * 4)
            };
            if let Some(ks) = self.hires_art.get_guardian(self.cavern_idx, frame, true, false, false, false) {
                blit_rgba(&mut self.hires_canvas, 1024, 512, &ks, 15 * 32, ky);
            }
        }

        // Miner Willy
        if !self.is_demo {
            let facing_left = (self.willy_flags & 1) != 0;
            let w_col = self.willy_attr_off & 31;
            let w_sub = (self.willy_frame as usize) & 3;
            let w_total = w_col * 4 + w_sub;
            let w_step = if facing_left {
                ((128 - w_total) >> 1) & 3
            } else {
                (w_total >> 1) & 3
            };
            let sprite_idx = (if facing_left { 4 } else { 0 }) + w_step;
            if let Some(ws) = self.hires_art.get_willy(sprite_idx) {
                let wx = (w_col * 32 + w_sub * 8) as i32 - 8;
                let wy = (((self.willy_y2 >> 1) & 0x7F) as i32) * 4;
                blit_rgba(&mut self.hires_canvas, 1024, 512, &ws, wx, wy);
            }
        }

        // Death / Cavern Complete colour flash tint
        if matches!(self.state, GameState::Dying | GameState::CavernCompleteCycle) {
            let c_idx = ((self.seq_counter & 7) | (if (self.seq_counter & 0x40) != 0 { 8 } else { 0 })) as usize;
            let rgb = SPECTRUM_PALETTE[c_idx];
            for px in self.hires_canvas.chunks_exact_mut(4) {
                px[0] = ((px[0] as u16 + rgb[0] as u16) / 2) as u8;
                px[1] = ((px[1] as u16 + rgb[1] as u16) / 2) as u8;
                px[2] = ((px[2] as u16 + rgb[2] as u16) / 2) as u8;
            }
        }
    }
}
