"""Core Manic Miner game engine, translated from Original_Source/ManicMiner.asm."""

from __future__ import annotations

from enum import Enum, auto
import os
import sys
import pygame

import data
from audio import SpectrumAudio
from hires_art import HiResArtBank
from spectrum import (
    SpectrumDisplay,
    attr_addr_to_rc,
    screen_buf_addr_to_rc,
    screen_offset,
)

# Left-right movement state transition table (WillyNotMoving0..WillyMovingBoth3)
# Index = (move_bits << 2) | current_flags
# move_bits: 0=none, 1=left, 2=right, 3=both
# flags: bit 0 = facing (0=right, 1=left), bit 1 = moving (0=no, 1=yes)
_DIR_MOV_TABLE = [
    0, 1, 0, 1,  # no input
    1, 3, 1, 3,  # moving left
    2, 0, 2, 0,  # moving right
    0, 1, 2, 3,  # both
]

# 6031769 cheat code key sequence: digits '6', '0', '3', '1', '7', '6', '9'
_CHEAT_DIGITS = [pygame.K_6, pygame.K_0, pygame.K_3, pygame.K_1, pygame.K_7, pygame.K_6, pygame.K_9]


class GameState(Enum):
    TITLE_TUNE = auto()
    TITLE_BANNER = auto()
    PLAYING = auto()
    PAUSED = auto()
    DYING = auto()
    CAVERN_COMPLETE_FANFARE = auto()
    CAVERN_COMPLETE_CYCLE = auto()
    CAVERN_COMPLETE_AIR = auto()
    GAME_OVER_BOOT = auto()
    GAME_OVER_GLISTEN = auto()


class ManicMinerGame:
    """Faithful Python implementation of ZX Spectrum Manic Miner."""

    def __init__(self, display: SpectrumDisplay, audio: SpectrumAudio) -> None:
        self.display = display
        self.audio = audio
        self.hires_art = HiResArtBank()
        self._hires_canvas = pygame.Surface((1024, 512))

        self.state = GameState.TITLE_TUNE
        self.high_score = 0
        self.score = 0
        self.lives = 2
        self.cavern_idx = 0
        self.is_demo = False
        self.demo_timer = 0
        self.music_enabled = True
        self.music_note_idx = 0
        self.screen_flash_counter = 0
        self.cheat_progress = 0
        self.cheat_active = False

        # Title screen state
        self.tune_idx = 0
        self.tune_timer = 0.0
        self.active_piano_keys: list[int] = []
        self.title_willy_frame = 1
        self.banner_idx = 0
        self.banner_timer = 0.0

        # Cavern buffers (mirroring $5C00-$5DFF and $6000-$7FFF)
        self.empty_attr = bytearray(512)
        self.empty_screen = bytearray(4096)
        self.attr_buf = bytearray(512)
        self.screen_buf = bytearray(4096)

        # Current cavern state
        self.cavern_name = ""
        self.tile_attrs = [0] * 8  # bg, floor, crumble, wall, conveyor, nasty1, nasty2, extra
        self.tile_pixels = [b"\x00" * 8] * 8
        self.extra_tile_pixels = b"\x00" * 8

        self.willy_y2 = 0
        self.willy_frame = 0
        self.willy_flags = 0
        self.airborne = 0
        self.willy_attr_off = 0  # offset 0..511 in attr_buf
        self.jump_counter = 0

        self.conveyor_dir = 0
        self.conveyor_row = 0
        self.conveyor_col = 0
        self.conveyor_len = 0

        self.border_color = 0
        self.attr_last_item = 0
        self.items: list[list[int]] = []  # [attr, attr_off, row, col]
        self.item_graphic = b"\x00" * 8

        self.portal_attr = 0
        self.portal_graphic = b"\x00" * 32
        self.portal_attr_off = 0
        self.portal_col = 0
        self.portal_y = 0

        self.remaining_air = 63
        self.game_clock = 0

        self.h_guardians: list[list[int]] = []  # [attr_speed, attr_off, frame, left_col, right_col]
        self.eugene_or_kong_status = 0
        self.multi_use_coord = 0
        self.v_guardians: list[list[int]] = []  # [attr, frame, y_px, col, dy, min_y, max_y]
        self.eugene_sprite = b"\x00" * 32
        self.guardian_graphics = b"\x00" * 256

        # Kong Beast switch & wall state
        self.left_switch_flipped = False
        self.right_switch_flipped = False
        self.wall_open_rows = 8  # counts down from 8 to 0

        # Sequence timers/counters
        self.seq_counter = 0
        self.seq_timer = 0.0
        self.game_tick_accum = 0.0
        self.base_tick_interval = 1.0 / 18.0  # ~18 Hz authentic Spectrum speed
        self.speed_mult = 1.0
        self.hires_mode = True
        self.fullscreen = False

        # Edge-triggered key tracking
        self._prev_music_toggle = False
        self._prev_pause_toggle = False
        self._prev_cheat_keys: set[int] = set()

        self.enter_title_screen()

    # ------------------------------------------------------------------
    # State Transitions
    # ------------------------------------------------------------------

    def enter_title_screen(self) -> None:
        self.state = GameState.TITLE_TUNE
        self.cavern_idx = 0
        self.is_demo = False
        self.demo_timer = 0
        self.music_note_idx = 0
        self.screen_flash_counter = 0
        self.lives = 2
        self.cheat_progress = 0
        self.cheat_active = False

        self.display.clear(0)
        self.display.pixels[0:4096] = data.TITLE_SCREEN_TOP
        self.display.draw_sprite(self.display.pixels, 29, 72, data.WILLY_SPRITES[1], False)
        self.title_willy_frame = 1
        # Top third attributes come from The Final Barrier's layout
        self.display.attrs[0:256] = data.CAVERNS[19][0:256]
        self.display.attrs[256:768] = data.BOTTOM_ATTRIBUTES
        self.display.border_color = 0

        self.tune_idx = 0
        self.tune_timer = 0.0
        self.active_piano_keys = []
        self.banner_idx = 0
        self.banner_timer = 0.0

    def start_new_game(self, demo: bool = False) -> None:
        self.score = 0
        self.lives = 2
        self.cavern_idx = 0
        self.is_demo = demo
        self.demo_timer = 64 if demo else 0
        self.cheat_progress = 0
        self.cheat_active = False
        self.load_cavern(self.cavern_idx)
        self.state = GameState.PLAYING

    def load_cavern(self, idx: int) -> None:
        self.cavern_idx = idx % 20
        raw = data.CAVERNS[self.cavern_idx]

        self.empty_attr[:] = raw[0x000:0x200]
        self.cavern_name = raw[0x200:0x220].decode("ascii", errors="replace")

        self.tile_attrs = []
        self.tile_pixels = []
        tile_names = ["", "FLOOR", "CRUMB", "WALL", "CONV", "NAST1", "NAST2", "EXTRA"]
        for t in range(8):
            base = 0x220 + t * 9
            self.tile_attrs.append(raw[base])
            pix = raw[base + 1 : base + 9]
            if t >= 1:
                ov = self._load_lores_bits(f"C{self.cavern_idx:02d}-{tile_names[t]}", 8, 8)
                if ov is not None:
                    pix = ov
            self.tile_pixels.append(pix)
        self.extra_tile_pixels = self.tile_pixels[7]

        self.willy_y2 = raw[0x268]
        self.willy_frame = raw[0x269]
        self.willy_flags = raw[0x26A]
        self.airborne = raw[0x26B]
        willy_attr_addr = raw[0x26C] | (raw[0x26D] << 8)
        self.willy_attr_off = (willy_attr_addr - 0x5C00) & 0x1FF
        self.jump_counter = raw[0x26E]

        self.conveyor_dir = raw[0x26F]
        conv_addr = raw[0x270] | (raw[0x271] << 8)
        self.conveyor_row, self.conveyor_col = screen_buf_addr_to_rc(conv_addr)
        self.conveyor_len = raw[0x272]

        self.border_color = raw[0x273]
        self.attr_last_item = raw[0x274]

        self.items = []
        for i in range(5):
            off = 0x275 + i * 5
            i_attr = raw[off]
            if i_attr == 0xFF:
                break
            i_addr = raw[off + 1] | (raw[off + 2] << 8)
            i_off = (i_addr - 0x5C00) & 0x1FF
            r, c = attr_addr_to_rc(i_addr)
            self.items.append([i_attr, i_off, r, c])

        self.portal_attr = raw[0x28F]
        self.portal_graphic = self._load_lores_bits(f"C{self.cavern_idx:02d}-PORTAL", 16, 16) or raw[0x290:0x2B0]
        p_attr_addr = raw[0x2B0] | (raw[0x2B1] << 8)
        self.portal_attr_off = (p_attr_addr - 0x5C00) & 0x1FF
        p_scr_addr = raw[0x2B2] | (raw[0x2B3] << 8)
        p_row, self.portal_col = screen_buf_addr_to_rc(p_scr_addr)
        self.portal_y = p_row * 8

        self.item_graphic = self._load_lores_bits(f"C{self.cavern_idx:02d}-ITEM", 8, 8) or raw[0x2B4:0x2BC]
        self.remaining_air = raw[0x2BC]
        self.game_clock = raw[0x2BD]

        self.h_guardians = []
        for i in range(4):
            off = 0x2BE + i * 7
            g_attr = raw[off]
            if g_attr == 0xFF:
                break
            g_attr_addr = raw[off + 1] | (raw[off + 2] << 8)
            g_off = (g_attr_addr - 0x5C00) & 0x1FF
            g_frame = raw[off + 4]
            left_col = raw[off + 5] & 0x1F
            right_col = raw[off + 6] & 0x1F
            self.h_guardians.append([g_attr, g_off, g_frame, left_col, right_col])
        if self.cavern_idx == 18:
            # Solar Power Generator: the original data lets the three right-hand guardians patrol past the
            # left end of their ledges (cols 22/23); stop them at the ledge end (col 24) instead.
            for g in self.h_guardians[:3]:
                g[3] = max(g[3], 24)

        self.eugene_or_kong_status = raw[0x2DB]
        self.multi_use_coord = raw[0x2DC]

        self.v_guardians = []
        for i in range(4):
            off = 0x2DD + i * 7
            v_attr = raw[off]
            if v_attr == 0xFF:
                break
            self.v_guardians.append([
                v_attr,
                raw[off + 1],
                raw[off + 2],
                raw[off + 3],
                raw[off + 4] if raw[off + 4] < 128 else raw[off + 4] - 256,
                raw[off + 5],
                raw[off + 6],
            ])
        self.eugene_sprite = raw[0x2E0:0x300]
        self.guardian_graphics = raw[0x300:0x400]

        self.left_switch_flipped = False
        self.right_switch_flipped = False
        self.wall_open_rows = 8

        # Build empty_screen from empty_attr
        self._build_empty_screen()

        # Draw bottom HUD
        self.display.clear_bottom_third()
        self.display.attrs[512:768] = data.BOTTOM_ATTRIBUTES[256:512]
        self.display.print_message(0, 16, self.cavern_name)
        self.display.print_message(0, 17, "AIR")
        self._draw_full_air_bar()
        self.display.print_message(0, 19, "High Score 000000   Score 000000")
        self._draw_scores()
        self.display.border_color = self.border_color

        if self.is_demo:
            self.demo_timer = 64

    def _build_empty_screen(self) -> None:
        self.empty_screen[:] = b"\x00" * 4096
        for idx in range(512):
            attr = self.empty_attr[idx]
            tile_pix = self.tile_pixels[0]
            for t_attr, t_pix in zip(self.tile_attrs, self.tile_pixels):
                if t_attr == attr:
                    tile_pix = t_pix
                    break
            row = idx >> 5
            col = idx & 31
            base_y = row * 8
            for py in range(8):
                self.empty_screen[screen_offset(col, base_y + py)] = tile_pix[py]

        if self.cavern_idx == 19:
            self.empty_screen[0:2048] = data.TITLE_SCREEN_TOP[0:2048]

    def _update_hires_air(self) -> None:
        units = max(0, (self.remaining_air - 0x24) * 8 + (self.game_clock >> 5))
        self.display.set_hires_air(units / (27 * 8))

    def _draw_full_air_bar(self) -> None:
        bar_len = max(0, self.remaining_air - 0x24)
        for py in range(138, 142):
            for col in range(4, 4 + bar_len):
                self.display.pixels[screen_offset(col, py)] = 0xFF
        self._update_hires_air()

    def _draw_scores(self) -> None:
        self.display.print_message(11, 19, f"{self.high_score:06d}")
        self.display.print_message(26, 19, f"{self.score:06d}")

    def add_score(self, points: int) -> None:
        old_10k = self.score // 10000
        self.score = (self.score + points) % 1000000
        new_10k = self.score // 10000
        if new_10k > old_10k:
            self.screen_flash_counter = 8
            self.lives = min(255, self.lives + (new_10k - old_10k))

    # ------------------------------------------------------------------
    # Update Loop
    # ------------------------------------------------------------------

    def update(self, dt: float, keys: pygame.key.ScancodeWrapper, events: list[pygame.event.Event]) -> None:
        self.display.tick_flash()

        if self.state == GameState.TITLE_TUNE:
            self._update_title_tune(dt, keys)
        elif self.state == GameState.TITLE_BANNER:
            self._update_title_banner(dt, keys)
        elif self.state == GameState.PLAYING:
            self._update_playing(dt, keys, events)
        elif self.state == GameState.PAUSED:
            self._update_paused(keys)
        elif self.state == GameState.DYING:
            self._update_dying(dt)
        elif self.state == GameState.CAVERN_COMPLETE_FANFARE:
            self._update_complete_fanfare(dt)
        elif self.state == GameState.CAVERN_COMPLETE_CYCLE:
            self._update_complete_cycle(dt)
        elif self.state == GameState.CAVERN_COMPLETE_AIR:
            self._update_complete_air(dt)
        elif self.state == GameState.GAME_OVER_BOOT:
            self._update_game_over_boot(dt)
        elif self.state == GameState.GAME_OVER_GLISTEN:
            self._update_game_over_glisten(dt)

    def _enter_or_space(self, keys: pygame.key.ScancodeWrapper) -> bool:
        return bool(keys[pygame.K_RETURN] or keys[pygame.K_KP_ENTER] or keys[pygame.K_SPACE])

    def _update_title_tune(self, dt: float, keys: pygame.key.ScancodeWrapper) -> None:
        if self._enter_or_space(keys):
            self.start_new_game(demo=False)
            return

        self.tune_timer -= dt
        while self.tune_timer <= 0.0:
            # Restore previous piano keys to white paper (56)
            for k in self.active_piano_keys:
                self.display.attrs[0x1E0 + k] = 56
            self.active_piano_keys.clear()

            if self.tune_idx >= len(data.TITLE_SCREEN_TUNE):
                self.state = GameState.TITLE_BANNER
                self.banner_idx = 0
                self.banner_timer = 0.0
                return

            c_dur, d_val, e_val = data.TITLE_SCREEN_TUNE[self.tune_idx]
            self.tune_idx += 1

            k1 = 31 - (((d_val - 8) & 0xFF) >> 3)
            k2 = 31 - (((e_val - 8) & 0xFF) >> 3)
            if 0 <= k1 < 32:
                self.display.attrs[0x1E0 + k1] = 80  # Bright Red paper
                self.active_piano_keys.append(k1)
            if 0 <= k2 < 32:
                self.display.attrs[0x1E0 + k2] = 40  # Cyan paper
                self.active_piano_keys.append(k2)

            self.tune_timer += self.audio.play_title_note(c_dur, d_val, e_val)

    def _update_title_banner(self, dt: float, keys: pygame.key.ScancodeWrapper) -> None:
        if self._enter_or_space(keys):
            self.start_new_game(demo=False)
            return

        self.banner_timer -= dt
        if self.banner_timer <= 0.0:
            self.banner_timer = 0.1
            msg = data.TITLE_SCREEN_BANNER[self.banner_idx : self.banner_idx + 32]
            self.display.print_message(0, 19, msg)
            frame = (self.banner_idx & 0x06) >> 1
            self.display.draw_sprite(self.display.pixels, 29, 72, data.WILLY_SPRITES[frame], False)
            self.title_willy_frame = frame
            self.banner_idx += 1
            if self.banner_idx >= 224:
                self.start_new_game(demo=True)

    def _update_paused(self, keys: pygame.key.ScancodeWrapper) -> None:
        # Resume on any non-pause key (or P again on edge)
        p_down = bool(keys[pygame.K_p])
        if p_down and not self._prev_pause_toggle:
            self._prev_pause_toggle = True
            self.state = GameState.PLAYING
            return
        self._prev_pause_toggle = p_down

        for k in (
            pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_SPACE,
            pygame.K_q, pygame.K_w, pygame.K_e, pygame.K_r, pygame.K_t,
            pygame.K_y, pygame.K_u, pygame.K_i, pygame.K_o, pygame.K_p,
            pygame.K_RETURN, pygame.K_z, pygame.K_x, pygame.K_c, pygame.K_v,
            pygame.K_b, pygame.K_n, pygame.K_m,
        ):
            if keys[k]:
                self.state = GameState.PLAYING
                return

    def _update_playing(
        self,
        dt: float,
        keys: pygame.key.ScancodeWrapper,
        events: list[pygame.event.Event],
    ) -> None:
        # Demo mode: any non-function key exits to title screen
        if self.is_demo:
            for ev in events:
                if ev.type == pygame.KEYDOWN and not (pygame.K_F1 <= ev.key <= pygame.K_F12):
                    self.enter_title_screen()
                    return

        # Quit: Shift+Space or Esc
        if keys[pygame.K_ESCAPE] or (
            (keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]) and keys[pygame.K_SPACE]
        ):
            self.enter_title_screen()
            return

        # Music toggle: H/J/K/L (edge triggered; F3 on the key strip also toggles)
        # Note: Enter and M are intentionally excluded so starting the game with Enter
        # or jumping with M does not accidentally mute the in-game music.
        m_down = bool(
            keys[pygame.K_h]
            or keys[pygame.K_j]
            or keys[pygame.K_k]
            or keys[pygame.K_l]
        )
        if m_down and not self._prev_music_toggle:
            self.music_enabled = not self.music_enabled
        self._prev_music_toggle = m_down

        # Pause: P or A/S/D/F/G (edge triggered)
        p_down = bool(
            keys[pygame.K_p]
            or keys[pygame.K_a]
            or keys[pygame.K_s]
            or keys[pygame.K_d]
            or keys[pygame.K_f]
            or keys[pygame.K_g]
        )
        if p_down and not self._prev_pause_toggle:
            self._prev_pause_toggle = True
            self.state = GameState.PAUSED
            return
        self._prev_pause_toggle = p_down

        # 6031769 cheat & teleport
        self._check_cheat_and_teleport(keys, events)

        self.game_tick_accum += dt
        tick_interval = self.base_tick_interval / self.speed_mult
        if self.game_tick_accum < tick_interval:
            return
        self.game_tick_accum -= tick_interval

        self._step_game_frame(keys)

    def _check_cheat_and_teleport(
        self,
        keys: pygame.key.ScancodeWrapper,
        events: list[pygame.event.Event],
    ) -> None:
        if self.cheat_active:
            if keys[pygame.K_6]:
                bits = 0
                if keys[pygame.K_1]:
                    bits |= 1
                if keys[pygame.K_2]:
                    bits |= 2
                if keys[pygame.K_3]:
                    bits |= 4
                if keys[pygame.K_4]:
                    bits |= 8
                if keys[pygame.K_5]:
                    bits |= 16
                if 0 < bits < 20 or (bits == 0 and any(keys[k] for k in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5))):
                    if bits < 20:
                        self.load_cavern(bits)
                        return
        else:
            for ev in events:
                if ev.type == pygame.KEYDOWN and pygame.K_0 <= ev.key <= pygame.K_9:
                    if ev.key == _CHEAT_DIGITS[self.cheat_progress]:
                        self.cheat_progress += 1
                        if self.cheat_progress == len(_CHEAT_DIGITS):
                            self.cheat_active = True
                    else:
                        self.cheat_progress = 1 if ev.key == _CHEAT_DIGITS[0] else 0

    def _step_game_frame(self, keys: pygame.key.ScancodeWrapper) -> None:
        # Draw remaining lives at bottom (row 21)
        self.display.pixels[screen_offset(0, 168) : screen_offset(0, 168) + 32] = b"\x00" * 32
        for py in range(168, 184):
            off = screen_offset(0, py)
            self.display.pixels[off : off + 32] = b"\x00" * 32

        life_frame = (self.music_note_idx >> 1) & 0x03
        col = 0
        for _ in range(min(self.lives, 14)):
            self.display.draw_sprite(self.display.pixels, col, 168, data.WILLY_SPRITES[life_frame], False)
            col += 2
        if self.cheat_active and col <= 30:
            self.display.draw_sprite(self.display.pixels, col, 168, data.BOOT_SPRITE, False)

        # Prepare working buffers
        self.attr_buf[:] = self.empty_attr
        self.screen_buf[:] = self.empty_screen

        self._move_horz_guardians()

        willy_died = False
        if not self.is_demo:
            if self._move_willy(keys):
                willy_died = True
            elif self._check_set_willy_attrs():
                willy_died = True
            else:
                self._draw_willy()

        if not willy_died and self._draw_horz_guardians():
            willy_died = True

        if not willy_died:
            self._move_conveyor()
            self._draw_collect_items()

            if self.cavern_idx == 4:
                if self._move_draw_eugene():
                    willy_died = True
            if not willy_died and self.cavern_idx == 13:
                if self._move_draw_skylabs():
                    willy_died = True
            elif not willy_died and self.cavern_idx >= 8:
                if self._move_draw_vertical_guardians():
                    willy_died = True

            if not willy_died and self.cavern_idx in (7, 11):
                if self._move_draw_kong_beast():
                    willy_died = True

            if not willy_died and self.cavern_idx == 18:
                self._move_draw_light_beam()

        if not willy_died:
            if self._draw_portal():
                return  # Entered portal -> cavern complete!

        # Copy screen_buf & attr_buf to display
        self.display.pixels[0:4096] = self.screen_buf
        if self.screen_flash_counter > 0:
            self.screen_flash_counter -= 1
            flash_attr = (self.screen_flash_counter & 0x07) << 3
            self.attr_buf[:] = bytes([flash_attr]) * 512
        self.display.attrs[0:512] = self.attr_buf
        self._draw_scores()

        # Air supply
        if not self._decrease_air():
            willy_died = True

        if willy_died:
            if self.is_demo:
                self._start_next_cavern()
            else:
                self.state = GameState.DYING
                self.seq_counter = 71
                self.seq_timer = 0.0
            return

        # In-game music
        if self.music_enabled:
            self.music_note_idx = (self.music_note_idx + 1) & 0xFF
            if not self.audio.modern_mode or (self.music_note_idx & 1) == 0:
                note = data.IN_GAME_TUNE[(self.music_note_idx & 126) >> 1]
                self.audio.play_ingame_note(note)

        if self.is_demo:
            self.demo_timer -= 1
            if self.demo_timer <= 0:
                self._start_next_cavern()

    # ------------------------------------------------------------------
    # Willy Physics & Drawing
    # ------------------------------------------------------------------

    def _update_willy_attr_off(self) -> None:
        row = (self.willy_y2 >> 4) & 0x0F
        col = self.willy_attr_off & 0x1F
        self.willy_attr_off = (row << 5) | col

    def _move_willy(self, keys: pygame.key.ScancodeWrapper) -> bool:
        """Move Willy. Returns True if Willy died (fell too far)."""
        wall_attr = self.tile_attrs[3]
        crumble_attr = self.tile_attrs[2]
        nasty1_attr = self.tile_attrs[5]
        nasty2_attr = self.tile_attrs[6]
        bg_attr = self.tile_attrs[0]
        conv_attr = self.tile_attrs[4]

        if self.airborne == 1:
            # Jumping
            delta = (self.jump_counter & 0xFE) - 8
            self.willy_y2 = (self.willy_y2 + delta) & 0xFF
            self._update_willy_attr_off()

            if (
                self.empty_attr[self.willy_attr_off] == wall_attr
                or self.empty_attr[(self.willy_attr_off + 1) & 0x1FF] == wall_attr
            ):
                # Hit head on wall
                self.willy_y2 = (self.willy_y2 + 16) & 0xF0
                self._update_willy_attr_off()
                self.airborne = 2
                self.willy_flags &= ~0x02
                return False

            self.jump_counter += 1
            d_val = (1 + abs(self.jump_counter - 8)) << 3
            self.audio.play_jump_fall_step(d_val)

            if self.jump_counter == 18:
                self.airborne = 6
                return False
            if self.jump_counter not in (13, 16):
                return self._move_willy_horizontal_only()

        # Check floor below Willy if aligned on cell row
        if (self.willy_y2 & 15) == 0:
            below_left = (self.willy_attr_off + 64) & 0x1FF
            below_right = (below_left + 1) & 0x1FF

            if self.empty_attr[below_left] == crumble_attr:
                self._animate_crumbling_floor(below_left)
            left_nasty = self.empty_attr[below_left] in (nasty1_attr, nasty2_attr)

            if not left_nasty:
                if self.empty_attr[below_right] == crumble_attr:
                    self._animate_crumbling_floor(below_right)
                right_nasty = self.empty_attr[below_right] in (nasty1_attr, nasty2_attr)

                if not right_nasty:
                    if self.empty_attr[below_right] != bg_attr or self.empty_attr[below_left] != bg_attr:
                        # Standing on solid floor/wall/conveyor/crumble
                        if self.airborne >= 12:
                            return True
                        self.airborne = 0
                        return self._handle_ground_controls(keys, below_left, below_right, conv_attr, wall_attr)

        if self.airborne == 1:
            return self._move_willy_horizontal_only()

        # Falling
        self.willy_flags &= ~0x02
        if self.airborne == 0:
            self.airborne = 2
            self.audio.play_modern_fall()
            return False

        self.airborne += 1
        self.audio.play_jump_fall_step((self.airborne << 4) & 0xFF)
        self.willy_y2 = (self.willy_y2 + 8) & 0xFF
        self._update_willy_attr_off()
        return False

    def _animate_crumbling_floor(self, attr_off: int) -> None:
        row = attr_off >> 5
        col = attr_off & 31
        base_y = row * 8
        for py in range(7, 0, -1):
            self.empty_screen[screen_offset(col, base_y + py)] = self.empty_screen[
                screen_offset(col, base_y + py - 1)
            ]
        self.empty_screen[screen_offset(col, base_y)] = 0
        if self.empty_screen[screen_offset(col, base_y + 7)] == 0:
            self.empty_attr[attr_off] = self.tile_attrs[0]

    def _handle_ground_controls(
        self,
        keys: pygame.key.ScancodeWrapper,
        below_left: int,
        below_right: int,
        conv_attr: int,
        wall_attr: int,
    ) -> bool:
        move_left = bool(
            keys[pygame.K_LEFT]
            or keys[pygame.K_q]
            or keys[pygame.K_e]
            or keys[pygame.K_t]
            or keys[pygame.K_u]
            or keys[pygame.K_o]
            or keys[pygame.K_5]
        )
        move_right = bool(
            keys[pygame.K_RIGHT]
            or keys[pygame.K_w]
            or keys[pygame.K_r]
            or keys[pygame.K_y]
            or keys[pygame.K_i]
            or keys[pygame.K_p]
            or keys[pygame.K_8]
        )

        # Conveyor overrides / adds to movement
        if self.empty_attr[below_left] == conv_attr or self.empty_attr[below_right] == conv_attr:
            if self.conveyor_dir == 0:
                move_left = True
            else:
                move_right = True

        move_bits = (1 if move_left else 0) | (2 if move_right else 0)
        self.willy_flags = _DIR_MOV_TABLE[(move_bits << 2) | (self.willy_flags & 3)]

        jump = bool(
            keys[pygame.K_SPACE]
            or keys[pygame.K_UP]
            or keys[pygame.K_z]
            or keys[pygame.K_x]
            or keys[pygame.K_c]
            or keys[pygame.K_v]
            or keys[pygame.K_b]
            or keys[pygame.K_n]
            or keys[pygame.K_m]
            or keys[pygame.K_0]
            or keys[pygame.K_7]
            or keys[pygame.K_LSHIFT]
            or keys[pygame.K_RSHIFT]
        )
        if jump:
            self.jump_counter = 0
            self.airborne = 1
            self.audio.play_modern_jump()

        return self._move_willy_horizontal_only()

    def _move_willy_horizontal_only(self) -> bool:
        if (self.willy_flags & 0x02) == 0:
            return False
        wall_attr = self.tile_attrs[3]
        if (self.willy_flags & 0x01) != 0:
            # Moving left
            if self.willy_frame > 0:
                self.willy_frame -= 1
            else:
                off = self.willy_attr_off
                if self.empty_attr[(off + 31) & 0x1FF] == wall_attr:
                    return False
                if (self.willy_y2 & 0x0F) != 0 and self.empty_attr[(off + 63) & 0x1FF] == wall_attr:
                    return False
                if self.empty_attr[(off - 1) & 0x1FF] == wall_attr:
                    return False
                self.willy_attr_off = (off - 1) & 0x1FF
                self.willy_frame = 3
        else:
            # Moving right
            if self.willy_frame < 3:
                self.willy_frame += 1
            else:
                off = self.willy_attr_off
                if self.empty_attr[(off + 34) & 0x1FF] == wall_attr:
                    return False
                if (self.willy_y2 & 0x0F) != 0 and self.empty_attr[(off + 66) & 0x1FF] == wall_attr:
                    return False
                if self.empty_attr[(off + 2) & 0x1FF] == wall_attr:
                    return False
                self.willy_attr_off = (off + 1) & 0x1FF
                self.willy_frame = 0
        return False

    def _check_set_willy_attrs(self) -> bool:
        bg_attr = self.tile_attrs[0]
        nasty1_attr = self.tile_attrs[5]
        nasty2_attr = self.tile_attrs[6]
        off = self.willy_attr_off
        cells = [
            (off, 15),
            ((off + 1) & 0x1FF, 15),
            ((off + 32) & 0x1FF, 15),
            ((off + 33) & 0x1FF, 15),
            ((off + 64) & 0x1FF, self.willy_y2),
            ((off + 65) & 0x1FF, self.willy_y2),
        ]
        for c_off, c_flag in cells:
            cur = self.attr_buf[c_off]
            if cur == bg_attr and (c_flag & 0x0F) != 0:
                self.attr_buf[c_off] = bg_attr | 0x07
            if cur in (nasty1_attr, nasty2_attr):
                return True
        return False

    def _draw_willy(self) -> None:
        sprite_idx = (4 if (self.willy_flags & 1) else 0) + (self.willy_frame & 3)
        col = self.willy_attr_off & 0x1F
        y_px = (self.willy_y2 >> 1) & 0x7F
        self.display.draw_sprite(self.screen_buf, col, y_px, data.WILLY_SPRITES[sprite_idx], or_only=True)

    # ------------------------------------------------------------------
    # Guardians, Conveyors, Items, Portal
    # ------------------------------------------------------------------

    def _move_horz_guardians(self) -> None:
        clock_slow = (self.game_clock & 0x04) != 0
        for g in self.h_guardians:
            attr_speed = g[0]
            if attr_speed == 0:
                continue
            if (attr_speed & 0x80) != 0 and clock_slow:
                continue
            frame = g[2]
            col = g[1] & 0x1F
            row_base = g[1] & 0x1E0
            if frame == 3:
                if col == g[4]:
                    g[2] = 7
                else:
                    g[2] = 0
                    g[1] = row_base | ((col + 1) & 0x1F)
            elif frame == 4:
                if col == g[3]:
                    g[2] = 0
                else:
                    g[2] = 7
                    g[1] = row_base | ((col - 1) & 0x1F)
            elif frame > 4:
                g[2] = frame - 1
            else:
                g[2] = frame + 1

    def _draw_horz_guardians(self) -> bool:
        use_frames_4_7 = self.cavern_idx not in (0, 1, 2, 3, 4, 5, 6, 9, 15)
        for g in self.h_guardians:
            attr_speed = g[0]
            if attr_speed == 0:
                continue
            attr = attr_speed & 0x7F
            off = g[1]
            self.attr_buf[off] = attr
            self.attr_buf[(off + 1) & 0x1FF] = attr
            self.attr_buf[(off + 32) & 0x1FF] = attr
            self.attr_buf[(off + 33) & 0x1FF] = attr

            frame = g[2] | (4 if use_frames_4_7 else 0)
            sprite = self.guardian_graphics[frame * 32 : (frame + 1) * 32]
            col = off & 0x1F
            y_px = (off >> 5) * 8
            if self.display.draw_sprite(self.screen_buf, col, y_px, sprite, True):
                return True
        return False

    def _move_conveyor(self) -> None:
        if self.conveyor_len == 0:
            return
        y0 = self.conveyor_row * 8
        y2 = y0 + 2
        b0 = self.empty_screen[screen_offset(self.conveyor_col, y0)]
        b2 = self.empty_screen[screen_offset(self.conveyor_col, y2)]
        if self.conveyor_dir == 0:
            b0 = ((b0 << 2) | (b0 >> 6)) & 0xFF
            b2 = ((b2 >> 2) | (b2 << 6)) & 0xFF
        else:
            b0 = ((b0 >> 2) | (b0 << 6)) & 0xFF
            b2 = ((b2 << 2) | (b2 >> 6)) & 0xFF
        for i in range(self.conveyor_len):
            c = (self.conveyor_col + i) & 0x1F
            self.empty_screen[screen_offset(c, y0)] = b0
            self.empty_screen[screen_offset(c, y2)] = b2

    def _draw_collect_items(self) -> None:
        self.attr_last_item = 0
        for item in self.items:
            if item[0] == 0:
                continue
            off = item[1]
            if (self.attr_buf[off] & 0x07) == 0x07:
                self.add_score(100)
                self.audio.play_item_collect()
                item[0] = 0
                continue
            new_attr = (item[0] & 0xF8) | 0x03
            new_attr = (new_attr + (item[0] & 0x03)) & 0xFF
            item[0] = new_attr
            self.attr_buf[off] = new_attr
            self.attr_last_item = new_attr
            base_y = item[2] * 8
            col = item[3]
            for py in range(8):
                self.screen_buf[screen_offset(col, base_y + py)] = self.item_graphic[py]

        if self.attr_last_item == 0:
            self.portal_attr |= 0x80

    def _set_attr_multi(self, base_off: int, ink: int) -> None:
        attr = (self.tile_attrs[0] & 0xF8) | (ink & 0x07)
        for d in (0, 1, 32, 33, 64, 65):
            self.attr_buf[(base_off + d) & 0x1FF] = attr

    def _move_draw_eugene(self) -> bool:
        if self.attr_last_item != 0 and self.eugene_or_kong_status != 0:
            self.multi_use_coord -= 1
            if self.multi_use_coord == 0:
                self.eugene_or_kong_status ^= 1
        else:
            if self.multi_use_coord < 0x58:
                self.multi_use_coord += 1
            if self.multi_use_coord == 0x58:
                self.eugene_or_kong_status ^= 1

        y_px = self.multi_use_coord & 0x7F
        if self.display.draw_sprite(self.screen_buf, 15, y_px, self.eugene_sprite, True):
            return True

        row = y_px >> 3
        base_off = (row << 5) | 15
        ink = 7 if self.attr_last_item != 0 else ((self.game_clock >> 2) & 0x07)
        self._set_attr_multi(base_off, ink)
        return False

    def _move_draw_skylabs(self) -> bool:
        for v in self.v_guardians:
            if v[2] < v[6]:
                v[2] += v[4]
            else:
                v[1] += 1
                if v[1] == 8:
                    v[2] = v[5]
                    v[3] = (v[3] + 8) & 0x1F
                    v[1] = 0
            frame = v[1] & 0x07
            sprite = self.guardian_graphics[frame * 32 : (frame + 1) * 32]
            if self.display.draw_sprite(self.screen_buf, v[3], v[2], sprite, True):
                return True
            row = v[2] >> 3
            self._set_attr_multi((row << 5) | v[3], v[0])
        return False

    def _move_draw_vertical_guardians(self) -> bool:
        for v in self.v_guardians:
            v[1] = (v[1] + 1) & 0x03
            ny = v[2] + v[4]
            if ny < v[5] or ny >= v[6]:
                v[4] = -v[4]
            else:
                v[2] = ny
            frame = v[1] & 0x03
            sprite = self.guardian_graphics[frame * 32 : (frame + 1) * 32]
            if self.display.draw_sprite(self.screen_buf, v[3], v[2] & 0x7F, sprite, True):
                return True
            row = (v[2] & 0x7F) >> 3
            self._set_attr_multi((row << 5) | v[3], v[0])
        return False

    def _move_draw_kong_beast(self) -> bool:
        # Left switch at (row=0, col=6 -> off=6)
        if not self.left_switch_flipped and (self.willy_attr_off & 0x1FE) == 6:
            self.left_switch_flipped = True
            self._flip_switch_visual(6)

        if self.eugene_or_kong_status == 2:
            return False

        if self.left_switch_flipped and self.wall_open_rows > 0:
            self.wall_open_rows -= 1
            py = self.wall_open_rows
            self.empty_screen[screen_offset(17, 11 * 8 + py)] = 0
            self.empty_screen[screen_offset(17, 12 * 8 + (7 - py))] = 0
            if self.wall_open_rows == 0:
                bg = self.tile_attrs[0]
                self.empty_attr[11 * 32 + 17] = bg
                self.empty_attr[12 * 32 + 17] = bg
                if len(self.h_guardians) > 1:
                    self.h_guardians[1][4] = 18

        # Right switch at (row=0, col=18 -> off=18)
        if not self.right_switch_flipped and (self.willy_attr_off & 0x1FE) == 18:
            self.right_switch_flipped = True
            self._flip_switch_visual(18)
            self.multi_use_coord = 0
            self.eugene_or_kong_status = 1
            bg = self.tile_attrs[0]
            self.empty_attr[2 * 32 + 15] = bg
            self.empty_attr[2 * 32 + 16] = bg
            for py in range(16, 24):
                self.empty_screen[screen_offset(15, py)] = 0
                self.empty_screen[screen_offset(16, py)] = 0

        if self.eugene_or_kong_status == 0:
            frame = 1 if (self.game_clock & 32) else 0
            sprite = self.guardian_graphics[frame * 32 : (frame + 1) * 32]
            if self.display.draw_sprite(self.screen_buf, 15, 0, sprite, True):
                return True
            for off in (15, 16, 47, 48):
                self.attr_buf[off] = 0x44
        else:
            if self.multi_use_coord == 100:
                self.eugene_or_kong_status = 2
                return False
            self.multi_use_coord += 4
            self.audio.play_kong_fall_step(self.multi_use_coord)
            frame = 2 + (1 if (self.game_clock & 32) else 0)
            sprite = self.guardian_graphics[frame * 32 : (frame + 1) * 32]
            self.display.draw_sprite(self.screen_buf, 15, self.multi_use_coord, sprite, False)
            self.add_score(100)
            row = self.multi_use_coord >> 3
            self._set_attr_multi((row << 5) | 15, 6)
        return False

    def _flip_switch_visual(self, col: int) -> None:
        self.empty_screen[screen_offset(col, 5)] = 0x08
        self.empty_screen[screen_offset(col, 6)] = 0x06
        self.empty_screen[screen_offset(col, 7)] = 0x06

    def _move_draw_light_beam(self) -> None:
        off = 23  # (row=0, col=23)
        delta = 32
        floor_attr = self.tile_attrs[1]
        wall_attr = self.tile_attrs[3]
        bg_attr = self.tile_attrs[0]
        while 0 <= off < 512:
            cur = self.attr_buf[off]
            if cur in (floor_attr, wall_attr):
                return
            if cur == 0x27:  # Willy's white-on-green attribute
                for _ in range(4):
                    self._decrease_air()
            elif cur != bg_attr:
                delta = -1 if delta == 32 else 32
            self.attr_buf[off] = 0x77
            off += delta

    def _draw_portal(self) -> bool:
        if self.willy_attr_off == self.portal_attr_off and (self.portal_attr & 0x80) != 0:
            self._start_next_cavern()
            return True

        off = self.portal_attr_off
        self.attr_buf[off] = self.portal_attr
        self.attr_buf[(off + 1) & 0x1FF] = self.portal_attr
        self.attr_buf[(off + 32) & 0x1FF] = self.portal_attr
        self.attr_buf[(off + 33) & 0x1FF] = self.portal_attr
        self.display.draw_sprite(self.screen_buf, self.portal_col, self.portal_y, self.portal_graphic, False)
        return False

    def _decrease_air(self) -> bool:
        self.game_clock = (self.game_clock - 4) & 0xFF
        if self.game_clock == 0xFC:
            if self.remaining_air == 0x24:
                return False
            self.remaining_air -= 1

        pixels_right = (self.game_clock & 0xE0) >> 5
        mask = (0xFF << (8 - pixels_right)) & 0xFF if pixels_right > 0 else 0
        col = self.remaining_air - 0x20
        for py in range(138, 142):
            self.display.pixels[screen_offset(col, py)] = mask
        self._update_hires_air()
        return True

    # ------------------------------------------------------------------
    # Death, Cavern Complete, Game Over Sequences
    # ------------------------------------------------------------------

    def _update_dying(self, dt: float) -> None:
        self.seq_timer -= dt
        if self.seq_timer > 0.0:
            return
        if self.seq_counter >= 64:
            self.display.set_top_attrs(self.seq_counter)
            self.audio.play_death_step(self.seq_counter)
            self.seq_counter -= 1
            self.seq_timer = 0.045
        else:
            if self.lives == 0:
                self._start_game_over()
            else:
                self.lives -= 1
                self.load_cavern(self.cavern_idx)
                self.state = GameState.PLAYING

    def _start_next_cavern(self) -> None:
        if self.cavern_idx == 19 and not self.is_demo and not self.cheat_active:
            # Willy escaped The Final Barrier! Draw Willy + Swordfish
            self.display.draw_sprite(self.display.pixels, 19, 16, data.WILLY_SPRITES[2], False)
            self.display.draw_sprite(self.display.pixels, 19, 40, data.SWORDFISH_SPRITE, False)
            self.display.attrs[2 * 32 + 19] = 47
            self.display.attrs[2 * 32 + 20] = 47
            self.display.attrs[3 * 32 + 19] = 39
            self.display.attrs[3 * 32 + 20] = 39
            self.display.attrs[5 * 32 + 19] = 69
            self.display.attrs[5 * 32 + 20] = 69
            self.display.attrs[6 * 32 + 19] = 70
            self.display.attrs[6 * 32 + 20] = 71
            self.display.attrs[7 * 32 + 19] = 0
            self.display.attrs[7 * 32 + 20] = 0
            self.audio.play_final_fanfare()
            self.state = GameState.CAVERN_COMPLETE_FANFARE
            self.seq_timer = 1.8
            return
        self.state = GameState.CAVERN_COMPLETE_CYCLE
        self.seq_counter = 63
        self.seq_timer = 0.0

    def _update_complete_fanfare(self, dt: float) -> None:
        self.seq_timer -= dt
        if self.seq_timer <= 0.0:
            self.state = GameState.CAVERN_COMPLETE_CYCLE
            self.seq_counter = 63
            self.seq_timer = 0.0

    def _update_complete_cycle(self, dt: float) -> None:
        self.seq_timer -= dt
        if self.seq_timer > 0.0:
            return
        if self.seq_counter > 0:
            self.display.set_top_attrs(self.seq_counter)
            self.seq_counter -= 1
            self.seq_timer = 0.008
        else:
            if self.is_demo:
                self.cavern_idx = (self.cavern_idx + 1) % 20
                self.load_cavern(self.cavern_idx)
                self.state = GameState.PLAYING
            else:
                self.state = GameState.CAVERN_COMPLETE_AIR
                self.seq_timer = 0.0

    def _update_complete_air(self, dt: float) -> None:
        self.seq_timer -= dt
        if self.seq_timer > 0.0:
            return
        if self._decrease_air():
            self.add_score(1)
            self._draw_scores()
            self.audio.play_air_tick(self.remaining_air)
            self.seq_timer = 0.006
        else:
            self.cavern_idx = (self.cavern_idx + 1) % 20
            self.load_cavern(self.cavern_idx)
            self.state = GameState.PLAYING

    def _start_game_over(self) -> None:
        if self.score > self.high_score:
            self.high_score = self.score
        self._draw_scores()
        self.display.clear_top_two_thirds()
        self.display.border_color = 0
        self.display.draw_sprite(self.display.pixels, 15, 96, data.WILLY_SPRITES[1], False)
        self.display.draw_sprite(self.display.pixels, 15, 112, data.PLINTH_SPRITE, False)
        self.seq_counter = 0
        self.seq_timer = 0.0
        self.state = GameState.GAME_OVER_BOOT

    def _update_game_over_boot(self, dt: float) -> None:
        self.seq_timer -= dt
        if self.seq_timer > 0.0:
            return
        if self.seq_counter < 196:
            y_px = (self.seq_counter >> 1) & 0x7F
            self.display.draw_sprite(self.display.pixels, 15, y_px, data.BOOT_SPRITE, False)
            paper = (self.seq_counter & 0x0C) << 1
            self.display.set_top_attrs(paper | 71)
            self.audio.play_boot_step(self.seq_counter)
            self.seq_counter += 4
            self.seq_timer = 0.025
        else:
            self.display.print_message(10, 6, "Game")
            self.display.print_message(18, 6, "Over")
            self.seq_counter = 0
            self.seq_timer = 0.0
            self.state = GameState.GAME_OVER_GLISTEN

    # ------------------------------------------------------------------
    # Function Key Strip Actions & Status
    # ------------------------------------------------------------------

    def toggle_hires(self) -> None:
        self.hires_mode = not self.hires_mode
        self.display.hires_mode = self.hires_mode
        self.audio.modern_mode = self.hires_mode

    def render_hires_playfield(self, target: pygame.Surface, rect: pygame.Rect) -> None:
        """Render the multi-colour Hi-Res playfield (top 16 rows) and extra lives."""
        if self.hires_mode and self.state in (GameState.TITLE_TUNE, GameState.TITLE_BANNER):
            # Title screen: Hi-Res picture over the top third (cavern openings filled in; C19 keeps them)
            third_h = int(round(rect.height * (64.0 / 192.0)))
            pic = self.hires_art.get_title_screen_picture()
            if pic is not None:
                target.blit(pygame.transform.smoothscale(pic, (rect.width, third_h)), (rect.left, rect.top))
            logo = self.hires_art.get_title_logo()
            if logo is not None:
                panel = logo.copy()
                # Piano keys lit by the tune: tint the lower half of each key whose paper colour changed
                from spectrum import SPECTRUM_PALETTE
                for k in range(32):
                    a = self.display.attrs[0x1E0 + k]
                    if a != 56:
                        c = SPECTRUM_PALETTE[((a >> 3) & 7) | (8 if a & 0x40 else 0)]
                        tint = pygame.Surface((30, 32))
                        tint.fill((int(c[0]), int(c[1]), int(c[2])))
                        panel.blit(tint, (k * 32, 224), special_flags=pygame.BLEND_MULT)
                # HD Miner Willy in place of the Lo-Res one (col 29, y 72)
                w_surf = self.hires_art.get_willy_sprite(self.title_willy_frame, data.WILLY_SPRITES[self.title_willy_frame])
                panel.blit(w_surf, (29 * 32, 32))
                target.blit(pygame.transform.smoothscale(panel, (rect.width, third_h)), (rect.left, rect.top + third_h))
            return
        if not self.hires_mode or self.state not in (
            GameState.PLAYING,
            GameState.PAUSED,
            GameState.DYING,
            GameState.CAVERN_COMPLETE_CYCLE,
        ):
            return

        canvas = self._hires_canvas
        # Subtle atmospheric cavern backdrop tinted by background paper colour
        bg_attr = self.tile_attrs[0]
        bg_paper = (bg_attr >> 3) & 7
        base_r, base_g, base_b = (8, 10, 22) if bg_paper == 0 else (
            18 if (bg_paper & 2) else 6,
            18 if (bg_paper & 4) else 6,
            24 if (bg_paper & 1) else 8,
        )
        for y in range(512):
            t = y / 511.0
            c = (
                min(255, int(base_r + 16 * t)),
                min(255, int(base_g + 18 * t)),
                min(255, int(base_b + 28 * t)),
            )
            pygame.draw.line(canvas, c, (0, y), (1023, y))

        # Cavern 19 (The Final Barrier): keep the sky/house backdrop in top third
        if self.cavern_idx == 19:
            pic = self.hires_art.get_title_picture()
            if pic is not None:
                canvas.blit(pic, (0, 0))
            else:
                top_surf = pygame.transform.scale(self.display._surface.subsurface((0, 0, 256, 64)), (1024, 256))
                canvas.blit(top_surf, (0, 0))

        # Draw 32x32 HD tiles
        for idx in range(512):
            attr = self.empty_attr[idx]
            if attr == bg_attr:
                continue
            kind = 0
            for k in range(1, 8):
                if self.tile_attrs[k] == attr:
                    kind = k
                    break
            row = idx >> 5
            col = idx & 31
            if self.cavern_idx == 19 and idx < 256:
                # The Final Barrier's top third is the title-screen picture: only draw an HD tile where the
                # cell really holds that tile's graphic, otherwise let the picture backdrop show through
                live = bytes(self.empty_screen[screen_offset(col, row * 8 + py)] for py in range(8))
                if kind == 0 or live != bytes(self.tile_pixels[kind]):
                    continue
            if kind == 0:
                kind = 1
            if kind in (2, 4, 7):
                # Crumbling floors, conveyors and switches change on screen, so read their live pixels
                pix_8 = bytes(self.empty_screen[screen_offset(col, row * 8 + py)] for py in range(8))
            else:
                pix_8 = self.tile_pixels[kind]
            tile_surf = self.hires_art.get_tile(kind, attr, pix_8, self.cavern_idx)
            canvas.blit(tile_surf, (col * 32, row * 32))

        # Solar Power Generator light beam (Cavern 18)
        if self.cavern_idx == 18:
            beam_surf = pygame.Surface((32, 32), pygame.SRCALPHA)
            beam_surf.fill((255, 245, 110, 115))
            for idx in range(512):
                if self.attr_buf[idx] == 0x77:
                    canvas.blit(beam_surf, ((idx & 31) * 32, (idx >> 5) * 32))

        # Portal (64x64 HD)
        flashing = (self.portal_attr & 0x80) != 0
        p_surf = self.hires_art.get_portal_sprite(
            self.portal_attr, flashing, self.portal_graphic, self.music_note_idx, self.cavern_idx
        )
        canvas.blit(p_surf, (self.portal_col * 32, self.portal_y * 4))

        # Collectible Items (32x32 HD)
        for item in self.items:
            if item[0] == 0:
                continue
            i_surf = self.hires_art.get_item_sprite(self.cavern_idx, item[0])
            canvas.blit(i_surf, (item[3] * 32, item[2] * 32))

        # Horizontal Guardians (64x64 HD with smooth sub-cell motion)
        for g_attr, g_off, sub_x, anim_frame in self.hires_guardian_iter():
            g_surf = self.hires_art.get_guardian_sprite(self.cavern_idx, g_attr, anim_frame)
            canvas.blit(g_surf, ((g_off & 31) * 32 + sub_x, (g_off >> 5) * 32))

        # Vertical Guardians / Skylabs (64x64 HD)
        if self.cavern_idx == 13:
            for v in self.v_guardians:
                frame = v[1] & 7
                v_surf = self.hires_art.get_guardian_sprite(self.cavern_idx, v[0], frame, is_skylab=True)
                canvas.blit(v_surf, (v[3] * 32, v[2] * 4))
        elif self.cavern_idx >= 8 and self.cavern_idx != 13:
            v_anim = (self.game_clock >> 3) & 3
            for v in self.v_guardians:
                v_surf = self.hires_art.get_guardian_sprite(self.cavern_idx, v[0], v_anim, is_vguard=True)
                canvas.blit(v_surf, (v[3] * 32, (v[2] & 0x7F) * 4))

        # Eugene (Cavern 4, 64x64 HD)
        if self.cavern_idx == 4:
            e_attr = 7 if self.attr_last_item != 0 else ((self.game_clock >> 2) & 0x07)
            e_surf = self.hires_art.get_guardian_sprite(4, e_attr, 0, is_eugene=True)
            canvas.blit(e_surf, (15 * 32, (self.multi_use_coord & 0x7F) * 4))

        # Kong Beast (Caverns 7 & 11, 64x64 HD)
        if self.cavern_idx in (7, 11) and self.eugene_or_kong_status != 2:
            if self.eugene_or_kong_status == 0:
                frame = 1 if (self.game_clock & 32) else 0
                ky = 0
                k_attr = 0x44
            else:
                frame = 2 + (1 if (self.game_clock & 32) else 0)
                ky = self.multi_use_coord * 4
                k_attr = 0x46
            k_surf = self.hires_art.get_guardian_sprite(self.cavern_idx, k_attr, frame, is_kong=True)
            canvas.blit(k_surf, (15 * 32, ky))

        # Miner Willy (64x64 HD with smooth sub-cell walking)
        if not self.is_demo:
            facing_left = (self.willy_flags & 1) != 0
            w_col = self.willy_attr_off & 31
            w_sub = self.willy_frame & 3
            w_total = w_col * 4 + w_sub
            w_step = (((128 - w_total) >> 1) & 3) if facing_left else ((w_total >> 1) & 3)
            sprite_idx = (4 if facing_left else 0) + w_step
            w_surf = self.hires_art.get_willy_sprite(sprite_idx, data.WILLY_SPRITES[sprite_idx])
            wx = w_col * 32 + w_sub * 8 - 8
            wy = ((self.willy_y2 >> 1) & 0x7F) * 4
            canvas.blit(w_surf, (wx, wy))

        # Blit smooth-scaled HD playfield (top 128/192 of rect)
        pf_h = int(round(rect.height * (128.0 / 192.0)))
        scaled_pf = pygame.transform.smoothscale(canvas, (rect.width, pf_h))
        target.blit(scaled_pf, (rect.left, rect.top))

        # Apply Hi-Res colour flash tint during death / cavern completion cycle
        if self.state in (GameState.DYING, GameState.CAVERN_COMPLETE_CYCLE):
            from spectrum import SPECTRUM_PALETTE
            c_idx = (self.seq_counter & 7) | (8 if (self.seq_counter & 0x40) else 0)
            rgb = SPECTRUM_PALETTE[c_idx]
            tint = pygame.Surface((rect.width, pf_h), pygame.SRCALPHA)
            tint.fill((int(rgb[0]), int(rgb[1]), int(rgb[2]), 135))
            target.blit(tint, (rect.left, rect.top))

        # Multi-colour HD extra lives in row 21
        life_frame = (self.music_note_idx >> 1) & 0x03
        life_surf = self.hires_art.get_willy_sprite(life_frame, data.WILLY_SPRITES[life_frame])
        cell_w = rect.width / 32.0
        cell_h = rect.height / 24.0
        lw = max(8, int(round(cell_w * 2)))
        lh = max(8, int(round(cell_h * 2)))
        life_scaled = pygame.transform.smoothscale(life_surf, (lw, lh))
        ly = int(round(rect.top + 21 * cell_h))
        # Clear row 21-22 background
        pygame.draw.rect(target, (0, 0, 0), (rect.left, ly, rect.width, lh + 2))
        for i in range(min(self.lives, 14)):
            lx = int(round(rect.left + (i * 2) * cell_w))
            target.blit(life_scaled, (lx, ly))

    @staticmethod
    def _load_lores_bits(name: str, w: int, h: int) -> bytes | None:
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        path = os.path.join(base, "assets", "sprites_lores", f"{name}.png")
        if not os.path.exists(path):
            return None
        try:
            s = pygame.image.load(path)
            if s.get_size() != (w, h):
                s = pygame.transform.scale(s, (w, h))
            out = bytearray()
            for py in range(h):
                for bx in range(w // 8):
                    byte_val = 0
                    for bit in range(8):
                        px = bx * 8 + bit
                        rgba = s.get_at((px, py))
                        if rgba.a > 128:
                            byte_val |= 1 << (7 - bit)
                    out.append(byte_val)
            return bytes(out)
        except pygame.error:
            return None

    def hires_guardian_iter(self):
        for g in self.h_guardians:
            if g[0] == 0:
                continue
            pos_frame = g[2]  # 0..3 when moving right, 7->6->5->4 when moving left
            facing_left = pos_frame >= 4
            col = g[1] & 0x1F
            # In Manic Miner, when moving right (0..3), sub-cell offset is (pos_frame & 3) -> 0, 1, 2, 3.
            # When moving left (7->6->5->4), the original 48K sprites in slots 7,6,5,4 are shifted
            # at sub-cell offsets 3, 2, 1, 0 respectively — which is ALREADY (pos_frame & 3)!
            sub = pos_frame & 3
            sub_x = sub * 8
            total_sub = col * 4 + sub
            if facing_left:
                # As the guardian moves left, total_sub decreases by 1 each step (e.g. 43 -> 42 -> 41 -> 40 -> 39...)
                step = ((128 - total_sub) >> 1) & 3
                anim_frame = 4 + step
            else:
                # As the guardian moves right, total_sub increases by 1 each step (e.g. 40 -> 41 -> 42 -> 43 -> 44...)
                step = (total_sub >> 1) & 3
                anim_frame = step
            yield (g[0] & 0x7F, g[1], sub_x, anim_frame)

    def get_status_map(self) -> dict[str, str]:
        return {
            "start": "TITLE" if self.state in (GameState.TITLE_TUNE, GameState.TITLE_BANNER) else "GAME",
            "pause": "PAUSED" if self.state == GameState.PAUSED else "RUN",
            "music": "ON" if self.music_enabled else "OFF",
            "sound": "ON" if self.audio.enabled else "MUTE",
            "cav_prev": f"{self.cavern_idx + 1:02d}/20",
            "cav_next": f"{self.cavern_idx + 1:02d}/20",
            "cheat": "6031769" if self.cheat_active else "OFF",
            "speed": f"{self.speed_mult:.1f}x",
            "retry": "CAVERN",
            "fullscreen": "FULL" if self.fullscreen else "WIN",
            "demo": "DEMO" if self.is_demo else "PLAY",
            "hires": "HI-RES" if self.hires_mode else "ORIG 48K",
        }

    def handle_function_key(self, f_num: int) -> str | None:
        """Handle F1-F12 press or strip click. Returns 'toggle_fullscreen' if F10 pressed."""
        if f_num == 1:
            if self.state in (GameState.TITLE_TUNE, GameState.TITLE_BANNER):
                self.start_new_game(demo=False)
            else:
                self.enter_title_screen()
        elif f_num == 2:
            if self.state == GameState.PLAYING:
                self.state = GameState.PAUSED
            elif self.state == GameState.PAUSED:
                self.state = GameState.PLAYING
        elif f_num == 3:
            self.music_enabled = not self.music_enabled
        elif f_num == 4:
            self.audio.enabled = not self.audio.enabled
            if not self.audio.enabled and self.audio.available:
                pygame.mixer.stop()
        elif f_num == 5:
            if self.state not in (GameState.PLAYING, GameState.PAUSED):
                self.start_new_game(demo=False)
            self.load_cavern((self.cavern_idx - 1) % 20)
            self.state = GameState.PLAYING
        elif f_num == 6:
            if self.state not in (GameState.PLAYING, GameState.PAUSED):
                self.start_new_game(demo=False)
            self.load_cavern((self.cavern_idx + 1) % 20)
            self.state = GameState.PLAYING
        elif f_num == 7:
            self.cheat_active = not self.cheat_active
            self.cheat_progress = 7 if self.cheat_active else 0
        elif f_num == 8:
            speeds = [1.0, 1.2, 0.8]
            idx = speeds.index(self.speed_mult) if self.speed_mult in speeds else 0
            self.speed_mult = speeds[(idx + 1) % len(speeds)]
        elif f_num == 9:
            if self.state in (GameState.PLAYING, GameState.PAUSED):
                self.load_cavern(self.cavern_idx)
                self.state = GameState.PLAYING
        elif f_num == 10:
            self.fullscreen = not self.fullscreen
            return "toggle_fullscreen"
        elif f_num == 11:
            self.start_new_game(demo=True)
        elif f_num == 12:
            self.toggle_hires()
        return None

    def _update_game_over_glisten(self, dt: float) -> None:
        self.seq_timer -= dt
        if self.seq_timer > 0.0:
            return
        if self.seq_counter < 80:
            cols = [10, 11, 12, 13, 18, 19, 20, 21]
            for i, col in enumerate(cols):
                self.display.attrs[6 * 32 + col] = 0x40 | ((self.seq_counter + i) & 0x07)
            self.seq_counter += 1
            self.seq_timer = 0.02
        else:
            self.enter_title_screen()
