//! Entry point for ZX Spectrum Manic Miner (Standalone Rust Edition).

#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod audio;
mod data;
mod font;
mod game;
mod hires_art;
mod key_strip;
mod spectrum;

use std::time::Instant;

use eframe::egui;

use game::{GameState, InputState, ManicMinerGame};
use key_strip::STRIP_HEIGHT;
use spectrum::{BORDER, HEIGHT, SPECTRUM_PALETTE, TOTAL_HEIGHT, TOTAL_WIDTH, WIDTH};

static ICON_PNG: &[u8] = include_bytes!("../../Python/assets/manic_miner.png");

struct ManicMinerApp {
    game: ManicMinerGame,
    last_frame: Instant,
    spec_rgba: Vec<u8>,
    spec_tex: Option<egui::TextureHandle>,
    hires_tex: Option<egui::TextureHandle>,
    title_tex: Option<egui::TextureHandle>,
    logo_tex: Option<egui::TextureHandle>,
    title_willy_tex: Option<(usize, egui::TextureHandle)>,
    life_tex: Option<(usize, egui::TextureHandle)>,
}

impl ManicMinerApp {
    fn new(hires_mode: bool) -> Self {
        Self {
            game: ManicMinerGame::new(hires_mode),
            last_frame: Instant::now(),
            spec_rgba: vec![0; WIDTH * HEIGHT * 4],
            spec_tex: None,
            hires_tex: None,
            title_tex: None,
            logo_tex: None,
            title_willy_tex: None,
            life_tex: None,
        }
    }

    fn read_input(ctx: &egui::Context) -> (InputState, Vec<usize>) {
        let mut inp = InputState::default();
        let mut fkeys = Vec::new();

        ctx.input(|i| {
            let k = &i.keys_down;
            let down = |key: egui::Key| k.contains(&key);

            inp.left = down(egui::Key::ArrowLeft)
                || down(egui::Key::Q)
                || down(egui::Key::E)
                || down(egui::Key::T)
                || down(egui::Key::U)
                || down(egui::Key::O)
                || down(egui::Key::Num5);
            inp.right = down(egui::Key::ArrowRight)
                || down(egui::Key::W)
                || down(egui::Key::R)
                || down(egui::Key::Y)
                || down(egui::Key::I)
                || down(egui::Key::P)
                || down(egui::Key::Num8);
            inp.jump = down(egui::Key::Space)
                || down(egui::Key::ArrowUp)
                || down(egui::Key::Z)
                || down(egui::Key::X)
                || down(egui::Key::C)
                || down(egui::Key::V)
                || down(egui::Key::B)
                || down(egui::Key::N)
                || down(egui::Key::M)
                || down(egui::Key::Num0)
                || down(egui::Key::Num7)
                || i.modifiers.shift;
            inp.enter_or_space = down(egui::Key::Enter) || down(egui::Key::Space);
            inp.quit_pressed = down(egui::Key::Escape) || (i.modifiers.shift && down(egui::Key::Space));
            inp.pause_toggle = down(egui::Key::P)
                || down(egui::Key::A)
                || down(egui::Key::S)
                || down(egui::Key::D)
                || down(egui::Key::F)
                || down(egui::Key::G);
            inp.music_toggle = down(egui::Key::H)
                || down(egui::Key::J)
                || down(egui::Key::K)
                || down(egui::Key::L);

            inp.key_1 = down(egui::Key::Num1);
            inp.key_2 = down(egui::Key::Num2);
            inp.key_3 = down(egui::Key::Num3);
            inp.key_4 = down(egui::Key::Num4);
            inp.key_5 = down(egui::Key::Num5);
            inp.key_6 = down(egui::Key::Num6);

            let f_map = [
                (egui::Key::F1, 1),
                (egui::Key::F2, 2),
                (egui::Key::F3, 3),
                (egui::Key::F4, 4),
                (egui::Key::F5, 5),
                (egui::Key::F6, 6),
                (egui::Key::F7, 7),
                (egui::Key::F8, 8),
                (egui::Key::F9, 9),
                (egui::Key::F10, 10),
                (egui::Key::F11, 11),
                (egui::Key::F12, 12),
            ];
            for ev in &i.events {
                if let egui::Event::Key {
                    key,
                    pressed: true,
                    repeat: false,
                    ..
                } = ev
                {
                    inp.any_key_pressed = true;
                    if let Some((_, f)) = f_map.iter().find(|(fk, _)| fk == key) {
                        fkeys.push(*f);
                    } else {
                        inp.any_non_fkey_pressed = true;
                    }
                    let d = match key {
                        egui::Key::Num0 => Some(0),
                        egui::Key::Num1 => Some(1),
                        egui::Key::Num2 => Some(2),
                        egui::Key::Num3 => Some(3),
                        egui::Key::Num4 => Some(4),
                        egui::Key::Num5 => Some(5),
                        egui::Key::Num6 => Some(6),
                        egui::Key::Num7 => Some(7),
                        egui::Key::Num8 => Some(8),
                        egui::Key::Num9 => Some(9),
                        _ => None,
                    };
                    if d.is_some() {
                        inp.digit_pressed = d;
                    }
                }
            }
        });

        (inp, fkeys)
    }
}

impl eframe::App for ManicMinerApp {
    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        let ctx = ui.ctx().clone();
        let now = Instant::now();
        let dt = (now - self.last_frame).as_secs_f32().min(0.1);
        self.last_frame = now;

        let (input, fkeys) = Self::read_input(&ctx);
        for f in fkeys {
            if self.game.handle_function_key(f) {
                ctx.send_viewport_cmd(egui::ViewportCommand::Fullscreen(self.game.fullscreen));
            }
        }

        self.game.update(dt, &input);

        let mode_str = if self.game.hires_mode {
            "Hi-Res Edition"
        } else {
            "ZX Spectrum 48K"
        };
        let title = if self.game.state == GameState::Paused {
            format!("Manic Miner ({mode_str}) — PAUSED")
        } else {
            format!("Manic Miner — {mode_str}")
        };
        ctx.send_viewport_cmd(egui::ViewportCommand::Title(title));

        egui::CentralPanel::default()
            .frame(egui::Frame::NONE)
            .show(ui, |ui| {
                let ctx = ui.ctx().clone();
                let avail = ui.available_rect_before_wrap();
                let vp_rect = egui::Rect::from_min_max(
                    avail.min,
                    egui::pos2(avail.right(), (avail.bottom() - STRIP_HEIGHT).max(avail.top() + 1.0)),
                );
                let strip_rect = egui::Rect::from_min_max(
                    egui::pos2(avail.left(), vp_rect.bottom()),
                    avail.max,
                );

                // Border fill
                let bc = SPECTRUM_PALETTE[(self.game.display.border_color & 7) as usize];
                ui.painter()
                    .rect_filled(vp_rect, 0.0, egui::Color32::from_rgb(bc[0], bc[1], bc[2]));

                let scale = (vp_rect.width() / TOTAL_WIDTH as f32).min(vp_rect.height() / TOTAL_HEIGHT as f32);
                let sw = (WIDTH as f32 * scale).max(1.0);
                let sh = (HEIGHT as f32 * scale).max(1.0);
                let ox = vp_rect.left() + (vp_rect.width() - sw) * 0.5;
                let oy = vp_rect.top() + (vp_rect.height() - sh) * 0.5;
                let scr_rect = egui::Rect::from_min_size(egui::pos2(ox, oy), egui::vec2(sw, sh));

                // Render Spectrum screen
                self.game.display.render_rgba(&mut self.spec_rgba);
                let spec_img = egui::ColorImage::from_rgba_unmultiplied([WIDTH, HEIGHT], &self.spec_rgba);
                let spec_tex = self.spec_tex.get_or_insert_with(|| {
                    ctx.load_texture("spec_screen", spec_img.clone(), egui::TextureOptions::NEAREST)
                });
                spec_tex.set(spec_img, egui::TextureOptions::NEAREST);
                ui.painter().image(
                    spec_tex.id(),
                    scr_rect,
                    egui::Rect::from_min_max(egui::pos2(0.0, 0.0), egui::pos2(1.0, 1.0)),
                    egui::Color32::WHITE,
                );

                // Hi-Res overlays
                if self.game.hires_mode {
                    let painter = ui.painter();
                    let cell_w = sw / 32.0;
                    let cell_h = sh / 24.0;
                    let font_px = (cell_h * 0.82).max(10.0);

                    // Hi-Res 1024x512 Playfield
                    if self.game.is_hires_playfield_active() {
                        self.game.render_hires_playfield();
                        let hi_img =
                            egui::ColorImage::from_rgba_unmultiplied([1024, 512], &self.game.hires_canvas);
                        let hi_tex = self.hires_tex.get_or_insert_with(|| {
                            ctx.load_texture("hires_pf", hi_img.clone(), egui::TextureOptions::LINEAR)
                        });
                        hi_tex.set(hi_img, egui::TextureOptions::LINEAR);
                        let pf_rect = egui::Rect::from_min_size(
                            egui::pos2(ox, oy),
                            egui::vec2(sw, sh * (128.0 / 192.0)),
                        );
                        painter.image(
                            hi_tex.id(),
                            pf_rect,
                            egui::Rect::from_min_max(egui::pos2(0.0, 0.0), egui::pos2(1.0, 1.0)),
                            egui::Color32::WHITE,
                        );

                        // Multi-colour HD extra lives in row 21
                        let life_frame = ((self.game.music_note_idx >> 1) & 0x03) as usize;
                        if let Some(ws) = self.game.hires_art.get_willy(life_frame) {
                            let need_reload = self.life_tex.as_ref().map(|(f, _)| *f != life_frame).unwrap_or(true);
                            if need_reload {
                                let img = egui::ColorImage::from_rgba_unmultiplied([64, 64], &ws.data);
                                let tex = ctx.load_texture("life_willy", img, egui::TextureOptions::LINEAR);
                                self.life_tex = Some((life_frame, tex));
                            }
                            if let Some((_, ref tex)) = self.life_tex {
                                let ly = oy + 21.0 * cell_h;
                                painter.rect_filled(
                                    egui::Rect::from_min_size(egui::pos2(ox, ly), egui::vec2(sw, cell_h * 2.0 + 2.0)),
                                    0.0,
                                    egui::Color32::BLACK,
                                );
                                for i in 0..(self.game.lives as usize).min(14) {
                                    let lx = ox + (i * 2) as f32 * cell_w;
                                    let lrect = egui::Rect::from_min_size(
                                        egui::pos2(lx, ly),
                                        egui::vec2(cell_w * 2.0, cell_h * 2.0),
                                    );
                                    painter.image(
                                        tex.id(),
                                        lrect,
                                        egui::Rect::from_min_max(egui::pos2(0.0, 0.0), egui::pos2(1.0, 1.0)),
                                        egui::Color32::WHITE,
                                    );
                                }
                            }
                        }
                    }

                    // Title screen: Hi-Res picture over the top third (cavern openings filled in; C19 keeps them)
                    if self.game.is_title_screen() {
                        if self.title_tex.is_none() {
                            if let Some(pic) = self.game.hires_art.get_title_screen_picture() {
                                let img = egui::ColorImage::from_rgba_unmultiplied([pic.w, pic.h], &pic.data);
                                self.title_tex =
                                    Some(ctx.load_texture("title_picture", img, egui::TextureOptions::LINEAR));
                            }
                        }
                        if let Some(ref tex) = self.title_tex {
                            let pic_rect =
                                egui::Rect::from_min_size(egui::pos2(ox, oy), egui::vec2(sw, sh * (64.0 / 192.0)));
                            painter.image(
                                tex.id(),
                                pic_rect,
                                egui::Rect::from_min_max(egui::pos2(0.0, 0.0), egui::pos2(1.0, 1.0)),
                                egui::Color32::WHITE,
                            );
                        }

                        // Middle third: Hi-Res logo, PRESS ENTER and piano keyboard
                        if self.logo_tex.is_none() {
                            if let Some(logo) = self.game.hires_art.get_title_logo() {
                                let img = egui::ColorImage::from_rgba_unmultiplied([logo.w, logo.h], &logo.data);
                                self.logo_tex = Some(ctx.load_texture("title_logo", img, egui::TextureOptions::LINEAR));
                            }
                        }
                        if let Some(ref tex) = self.logo_tex {
                            let third = sh * (64.0 / 192.0);
                            let logo_rect = egui::Rect::from_min_size(egui::pos2(ox, oy + third), egui::vec2(sw, third));
                            painter.image(
                                tex.id(),
                                logo_rect,
                                egui::Rect::from_min_max(egui::pos2(0.0, 0.0), egui::pos2(1.0, 1.0)),
                                egui::Color32::WHITE,
                            );
                            // Piano keys lit by the tune (lower half of each key whose paper colour changed)
                            for k in 0..32 {
                                let a = self.game.display.attrs[0x1E0 + k];
                                if a != 56 {
                                    let (_, paper) = self.game.display.attr_colors(a);
                                    let kr = egui::Rect::from_min_size(
                                        egui::pos2(ox + k as f32 * cell_w, oy + 15.0 * cell_h),
                                        egui::vec2(cell_w * 30.0 / 32.0, cell_h),
                                    );
                                    painter.rect_filled(
                                        kr,
                                        0.0,
                                        egui::Color32::from_rgba_unmultiplied(paper[0], paper[1], paper[2], 190),
                                    );
                                }
                            }
                            // HD Miner Willy in place of the Lo-Res one (col 29, y 72)
                            let wf = self.game.title_willy_frame & 7;
                            let need = self.title_willy_tex.as_ref().map(|(f, _)| *f != wf).unwrap_or(true);
                            if need {
                                if let Some(ws) = self.game.hires_art.get_willy(wf) {
                                    let img = egui::ColorImage::from_rgba_unmultiplied([64, 64], &ws.data);
                                    let t = ctx.load_texture("title_willy", img, egui::TextureOptions::LINEAR);
                                    self.title_willy_tex = Some((wf, t));
                                }
                            }
                            if let Some((_, ref wt)) = self.title_willy_tex {
                                let wr = egui::Rect::from_min_size(
                                    egui::pos2(ox + 29.0 * cell_w, oy + 9.0 * cell_h),
                                    egui::vec2(cell_w * 2.0, cell_h * 2.0),
                                );
                                painter.image(
                                    wt.id(),
                                    wr,
                                    egui::Rect::from_min_max(egui::pos2(0.0, 0.0), egui::pos2(1.0, 1.0)),
                                    egui::Color32::WHITE,
                                );
                            }
                        }
                    }

                    // Native Hi-Res HUD Text
                    for (&(col, row), text_str) in &self.game.display.hires_texts {
                        for (i, ch) in text_str.chars().enumerate() {
                            let c = (col + i) & 0x1F;
                            let r = row + ((col + i) >> 5);
                            if r >= 24 {
                                continue;
                            }
                            let (ink, paper) = self.game.display.attr_colors(self.game.display.attrs[r * 32 + c]);
                            let rx = ox + (c as f32) * cell_w;
                            let ry = oy + (r as f32) * cell_h;
                            let cell_rect = egui::Rect::from_min_size(egui::pos2(rx, ry), egui::vec2(cell_w + 0.5, cell_h + 0.5));
                            painter.rect_filled(cell_rect, 0.0, egui::Color32::from_rgb(paper[0], paper[1], paper[2]));
                            if ch != ' ' {
                                painter.text(
                                    cell_rect.center(),
                                    egui::Align2::CENTER_CENTER,
                                    ch,
                                    egui::FontId::monospace(font_px),
                                    egui::Color32::from_rgb(ink[0], ink[1], ink[2]),
                                );
                            }
                        }
                    }

                    // Smooth Hi-Res Air Bar
                    if let Some(frac) = self.game.display.hires_air_frac {
                        let bx = ox + 4.0 * cell_w;
                        let bw = 28.0 * cell_w;
                        let (_, air_paper) = self.game.display.attr_colors(self.game.display.attrs[17 * 32 + 4]);
                        painter.rect_filled(
                            egui::Rect::from_min_size(egui::pos2(bx, oy + 17.0 * cell_h), egui::vec2(bw, cell_h + 1.0)),
                            0.0,
                            egui::Color32::from_rgb(air_paper[0], air_paper[1], air_paper[2]),
                        );
                        let by = oy + 17.0 * cell_h + cell_h * 0.22;
                        let bh = (cell_h * 0.56).max(4.0);
                        let rad = (bh / 3.0).max(2.0);
                        painter.rect_filled(
                            egui::Rect::from_min_size(egui::pos2(bx, by), egui::vec2(bw, bh)),
                            rad,
                            egui::Color32::from_rgb(40, 0, 0),
                        );
                        let fill_w = bw * frac.clamp(0.0, 1.0);
                        if fill_w > 0.0 {
                            let col = if frac > 0.25 {
                                egui::Color32::WHITE
                            } else {
                                egui::Color32::from_rgb(255, 220, 60)
                            };
                            painter.rect_filled(
                                egui::Rect::from_min_size(egui::pos2(bx, by), egui::vec2(fill_w, bh)),
                                rad,
                                col,
                            );
                        }
                    }
                }

                // Function key strip
                let status_map = self.game.get_status_map();
                if let Some(f_clicked) = key_strip::draw_and_interact(ui, strip_rect, &status_map) {
                    if self.game.handle_function_key(f_clicked) {
                        ctx.send_viewport_cmd(egui::ViewportCommand::Fullscreen(self.game.fullscreen));
                    }
                }
            });

        ui.ctx().request_repaint();
    }
}

fn main() -> eframe::Result<()> {
    let icon = eframe::icon_data::from_png_bytes(ICON_PNG).ok();
    let win_w = (TOTAL_WIDTH * 3) as f32;
    let win_h = (TOTAL_HEIGHT * 3) as f32 + STRIP_HEIGHT;

    let mut viewport = egui::ViewportBuilder::default()
        .with_inner_size([win_w, win_h])
        .with_title("Manic Miner v0.5 — Hi-Res Edition");
    if let Some(ic) = icon {
        viewport = viewport.with_icon(std::sync::Arc::new(ic));
    }

    let options = eframe::NativeOptions {
        viewport,
        ..Default::default()
    };

    let _ = BORDER;
    eframe::run_native(
        "Manic Miner",
        options,
        Box::new(|_cc| Ok(Box::new(ManicMinerApp::new(true)))),
    )
}
