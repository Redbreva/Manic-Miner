//! Interactive 12-button Function Key Strip (F1 - F12) along the bottom of the window.

use std::collections::HashMap;

use eframe::egui;

pub const STRIP_HEIGHT: f32 = 54.0;

struct ButtonSpec {
    f_index: usize,
    f_label: &'static str,
    title: &'static str,
    status_key: &'static str,
}

const BUTTON_SPECS: [ButtonSpec; 12] = [
    ButtonSpec { f_index: 1,  f_label: "F1",  title: "START",    status_key: "start" },
    ButtonSpec { f_index: 2,  f_label: "F2",  title: "PAUSE",    status_key: "pause" },
    ButtonSpec { f_index: 3,  f_label: "F3",  title: "MUSIC",    status_key: "music" },
    ButtonSpec { f_index: 4,  f_label: "F4",  title: "SOUND",    status_key: "sound" },
    ButtonSpec { f_index: 5,  f_label: "F5",  title: "CAVERN -", status_key: "cav_prev" },
    ButtonSpec { f_index: 6,  f_label: "F6",  title: "CAVERN +", status_key: "cav_next" },
    ButtonSpec { f_index: 7,  f_label: "F7",  title: "CHEAT",    status_key: "cheat" },
    ButtonSpec { f_index: 8,  f_label: "F8",  title: "SPEED",    status_key: "speed" },
    ButtonSpec { f_index: 9,  f_label: "F9",  title: "RETRY",    status_key: "retry" },
    ButtonSpec { f_index: 10, f_label: "F10", title: "FULLSCRN", status_key: "fullscreen" },
    ButtonSpec { f_index: 11, f_label: "F11", title: "DEMO",     status_key: "demo" },
    ButtonSpec { f_index: 12, f_label: "F12", title: "HI-RES",   status_key: "hires" },
];

pub fn draw_and_interact(
    ui: &mut egui::Ui,
    rect: egui::Rect,
    status_map: &HashMap<&'static str, String>,
) -> Option<usize> {
    let painter = ui.painter();
    painter.rect_filled(rect, 0.0, egui::Color32::from_rgb(24, 24, 28));
    painter.line_segment(
        [rect.left_top(), rect.right_top()],
        egui::Stroke::new(2.0, egui::Color32::from_rgb(95, 90, 82)),
    );

    let margin_x = 8.0_f32;
    let gap = 4.0_f32;
    let total_w = (rect.width() - 2.0 * margin_x).max(240.0);
    let btn_w = (total_w - gap * 11.0) / 12.0;
    let btn_h = STRIP_HEIGHT - 10.0;

    let mut clicked = None;

    for (idx, spec) in BUTTON_SPECS.iter().enumerate() {
        let bx = rect.left() + margin_x + (idx as f32) * (btn_w + gap);
        let by = rect.top() + 5.0;
        let btn_rect = egui::Rect::from_min_size(egui::pos2(bx, by), egui::vec2(btn_w, btn_h));

        let resp = ui.interact(
            btn_rect,
            egui::Id::new(("fkey_btn", spec.f_index)),
            egui::Sense::click(),
        );
        if resp.clicked() {
            clicked = Some(spec.f_index);
        }
        let hovered = resp.hovered();
        let is_hires = spec.f_index == 12 && status_map.get("hires").map(|s| s == "HI-RES").unwrap_or(false);

        let (base_col, top_col, bot_col) = if is_hires {
            if hovered {
                (
                    egui::Color32::from_rgb(64, 158, 228),
                    egui::Color32::from_rgb(110, 195, 255),
                    egui::Color32::from_rgb(20, 68, 115),
                )
            } else {
                (
                    egui::Color32::from_rgb(44, 132, 200),
                    egui::Color32::from_rgb(110, 195, 255),
                    egui::Color32::from_rgb(20, 68, 115),
                )
            }
        } else if hovered {
            (
                egui::Color32::from_rgb(212, 52, 34),
                egui::Color32::from_rgb(246, 108, 86),
                egui::Color32::from_rgb(108, 16, 10),
            )
        } else {
            (
                egui::Color32::from_rgb(178, 34, 22),
                egui::Color32::from_rgb(222, 74, 54),
                egui::Color32::from_rgb(108, 16, 10),
            )
        };

        painter.rect_filled(btn_rect.expand(1.0), 4.0, egui::Color32::from_rgb(10, 10, 12));
        painter.rect_filled(btn_rect, 4.0, base_col);
        painter.line_segment(
            [
                egui::pos2(btn_rect.left() + 2.0, btn_rect.top() + 1.0),
                egui::pos2(btn_rect.right() - 2.0, btn_rect.top() + 1.0),
            ],
            egui::Stroke::new(2.0, top_col),
        );
        painter.line_segment(
            [
                egui::pos2(btn_rect.left() + 2.0, btn_rect.bottom() - 2.0),
                egui::pos2(btn_rect.right() - 2.0, btn_rect.bottom() - 2.0),
            ],
            egui::Stroke::new(2.0, bot_col),
        );

        let cx = btn_rect.center().x;
        painter.text(
            egui::pos2(cx, btn_rect.top() + 3.0),
            egui::Align2::CENTER_TOP,
            spec.f_label,
            egui::FontId::monospace(11.0),
            egui::Color32::WHITE,
        );
        painter.text(
            egui::pos2(cx, btn_rect.top() + 17.0),
            egui::Align2::CENTER_TOP,
            spec.title,
            egui::FontId::monospace(9.5),
            egui::Color32::from_rgb(255, 232, 190),
        );
        if let Some(badge) = status_map.get(spec.status_key) {
            let b_col = if matches!(badge.as_str(), "ON" | "HI-RES" | "RUN" | "FULL") {
                egui::Color32::from_rgb(160, 255, 175)
            } else {
                egui::Color32::from_rgb(220, 220, 230)
            };
            painter.text(
                egui::pos2(cx, btn_rect.bottom() - 3.0),
                egui::Align2::CENTER_BOTTOM,
                badge,
                egui::FontId::monospace(9.0),
                b_col,
            );
        }
    }

    clicked
}
