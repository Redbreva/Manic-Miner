"""Interactive 12-Button Function Key Strip (F1 - F12) along the bottom of the window."""

from __future__ import annotations

from dataclasses import dataclass
import pygame

STRIP_HEIGHT = 54


@dataclass
class KeyButton:
    f_index: int
    f_label: str
    title: str
    status_key: str
    rect: pygame.Rect


class FunctionKeyStrip:
    """Renders and hit-tests the 12-button red function key strip (F1-F12)."""

    BUTTON_SPECS = [
        (1,  "F1",  "START",     "start"),
        (2,  "F2",  "PAUSE",     "pause"),
        (3,  "F3",  "MUSIC",     "music"),
        (4,  "F4",  "SOUND",     "sound"),
        (5,  "F5",  "CAVERN -",  "cav_prev"),
        (6,  "F6",  "CAVERN +",  "cav_next"),
        (7,  "F7",  "CHEAT",     "cheat"),
        (8,  "F8",  "SPEED",     "speed"),
        (9,  "F9",  "RETRY",     "retry"),
        (10, "F10", "FULLSCRN",  "fullscreen"),
        (11, "F11", "DEMO",      "demo"),
        (12, "F12", "HI-RES",    "hires"),
    ]

    def __init__(self, window_width: int, strip_y: int) -> None:
        self.window_width = window_width
        self.strip_y = strip_y
        self.buttons: list[KeyButton] = []
        self._font_key = pygame.font.SysFont("Menlo,Monaco,Courier New,monospace", 11, bold=True)
        self._font_lbl = pygame.font.SysFont("Menlo,Monaco,Courier New,monospace", 9, bold=True)
        self._font_stat = pygame.font.SysFont("Menlo,Monaco,Courier New,monospace", 9, bold=False)
        self.resize(window_width, strip_y)

    def resize(self, window_width: int, strip_y: int) -> None:
        self.window_width = window_width
        self.strip_y = strip_y
        self.buttons.clear()
        margin_x = 8
        gap = 4
        total_w = max(240, window_width - 2 * margin_x)
        btn_w = (total_w - gap * 11) // 12
        btn_h = STRIP_HEIGHT - 10
        for idx, (f_num, f_lbl, title, s_key) in enumerate(self.BUTTON_SPECS):
            bx = margin_x + idx * (btn_w + gap)
            by = strip_y + 5
            self.buttons.append(
                KeyButton(
                    f_index=f_num,
                    f_label=f_lbl,
                    title=title,
                    status_key=s_key,
                    rect=pygame.Rect(bx, by, btn_w, btn_h),
                )
            )

    def hit_test(self, pos: tuple[int, int]) -> int | None:
        for btn in self.buttons:
            if btn.rect.collidepoint(pos):
                return btn.f_index
        return None

    def draw(
        self,
        surface: pygame.Surface,
        status_map: dict[str, str],
        mouse_pos: tuple[int, int] | None = None,
    ) -> None:
        strip_rect = pygame.Rect(0, self.strip_y, self.window_width, STRIP_HEIGHT)
        pygame.draw.rect(surface, (24, 24, 28), strip_rect)
        pygame.draw.line(surface, (95, 90, 82), (0, self.strip_y), (self.window_width, self.strip_y), 2)

        for btn in self.buttons:
            hovered = mouse_pos is not None and btn.rect.collidepoint(mouse_pos)
            is_hires = btn.f_index == 12
            if is_hires and status_map.get("hires") == "HI-RES":
                base_col = (44, 132, 200) if not hovered else (64, 158, 228)
                top_bevel = (110, 195, 255)
                bot_bevel = (20, 68, 115)
            else:
                base_col = (212, 52, 34) if hovered else (178, 34, 22)
                top_bevel = (246, 108, 86) if hovered else (222, 74, 54)
                bot_bevel = (108, 16, 10)

            pygame.draw.rect(surface, (10, 10, 12), btn.rect.inflate(2, 2), border_radius=4)
            pygame.draw.rect(surface, base_col, btn.rect, border_radius=4)
            pygame.draw.line(
                surface, top_bevel, (btn.rect.left + 2, btn.rect.top + 1), (btn.rect.right - 2, btn.rect.top + 1), 2
            )
            pygame.draw.line(
                surface, bot_bevel, (btn.rect.left + 2, btn.rect.bottom - 2), (btn.rect.right - 2, btn.rect.bottom - 2), 2
            )

            cx = btn.rect.centerx
            f_surf = self._font_key.render(btn.f_label, True, (255, 255, 255))
            surface.blit(f_surf, f_surf.get_rect(centerx=cx, top=btn.rect.top + 3))

            t_surf = self._font_lbl.render(btn.title, True, (255, 232, 190))
            surface.blit(t_surf, t_surf.get_rect(centerx=cx, top=btn.rect.top + 17))

            badge = status_map.get(btn.status_key, "")
            if badge:
                b_col = (160, 255, 175) if badge in ("ON", "HI-RES", "RUN", "FULL") else (220, 220, 230)
                s_surf = self._font_stat.render(badge, True, b_col)
                surface.blit(s_surf, s_surf.get_rect(centerx=cx, bottom=btn.rect.bottom - 3))
