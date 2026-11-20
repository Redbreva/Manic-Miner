"""Entry point for ZX Spectrum Manic Miner (Python port)."""

from __future__ import annotations

import argparse
import os
import sys
import pygame

from audio import SpectrumAudio
from game import GameState, ManicMinerGame
from key_strip import STRIP_HEIGHT, FunctionKeyStrip
from spectrum import SpectrumDisplay

_FKEY_MAP = {
    pygame.K_F1: 1,
    pygame.K_F2: 2,
    pygame.K_F3: 3,
    pygame.K_F4: 4,
    pygame.K_F5: 5,
    pygame.K_F6: 6,
    pygame.K_F7: 7,
    pygame.K_F8: 8,
    pygame.K_F9: 9,
    pygame.K_F10: 10,
    pygame.K_F11: 11,
    pygame.K_F12: 12,
}


def _resource_path(rel_path: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="ZX Spectrum Manic Miner (Python)")
    parser.add_argument("--mute", action="store_true", help="Disable audio")
    parser.add_argument("--orig", action="store_true", help="Start in Original 48K mode instead of Hi-Res")
    parser.add_argument("--scale", type=int, default=3, help="Initial window scale factor (default: 3)")
    parser.add_argument("--cavern", type=int, default=None, help="Start directly in cavern 0..19")
    args = parser.parse_args()

    pygame.init()

    icon_path = _resource_path(os.path.join("assets", "manic_miner.png"))
    if os.path.exists(icon_path):
        try:
            pygame.display.set_icon(pygame.image.load(icon_path))
        except pygame.error:
            pass

    scale = max(1, args.scale)
    win_w = SpectrumDisplay.TOTAL_WIDTH * scale
    win_h = SpectrumDisplay.TOTAL_HEIGHT * scale + STRIP_HEIGHT
    windowed_size = (win_w, win_h)
    screen = pygame.display.set_mode(windowed_size, pygame.RESIZABLE)
    pygame.display.set_caption("Manic Miner v0.6 — Hi-Res Edition")

    hires = not args.orig
    display = SpectrumDisplay(hires_mode=hires)
    audio = SpectrumAudio(enabled=not args.mute, modern_mode=hires)
    game = ManicMinerGame(display, audio)
    game.hires_mode = hires
    key_strip = FunctionKeyStrip(win_w, win_h - STRIP_HEIGHT)

    if args.cavern is not None:
        game.start_new_game(demo=False)
        game.load_cavern(args.cavern)

    fullscreen_cooldown = 0.0

    def apply_fullscreen() -> None:
        nonlocal screen, windowed_size, fullscreen_cooldown
        win = pygame.Window.from_display_module()
        if game.fullscreen:
            windowed_size = screen.get_size()
            win.set_fullscreen(True)
        else:
            win.set_windowed()
            win.size = windowed_size
            win.position = pygame.WINDOWPOS_CENTERED
        pygame.event.pump()
        screen = pygame.display.get_surface()
        sw, sh = screen.get_size()
        key_strip.resize(sw, sh - STRIP_HEIGHT)
        fullscreen_cooldown = 0.4

    clock = pygame.time.Clock()
    running = True
    while running:
        dt = min(clock.tick(50) / 1000.0, 0.1)
        if fullscreen_cooldown > 0.0:
            fullscreen_cooldown = max(0.0, fullscreen_cooldown - dt)
        events = pygame.event.get()
        for ev in events:
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.VIDEORESIZE:
                if not game.fullscreen and fullscreen_cooldown <= 0.0:
                    windowed_size = (ev.w, ev.h)
                key_strip.resize(ev.w, ev.h - STRIP_HEIGHT)
            elif ev.type == pygame.KEYDOWN and ev.key in _FKEY_MAP:
                if game.handle_function_key(_FKEY_MAP[ev.key]) == "toggle_fullscreen":
                    apply_fullscreen()
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                f_num = key_strip.hit_test(ev.pos)
                if f_num is not None:
                    if game.handle_function_key(f_num) == "toggle_fullscreen":
                        apply_fullscreen()

        keys = pygame.key.get_pressed()
        game.update(dt, keys, events)

        sw, sh = screen.get_size()
        viewport = pygame.Rect(0, 0, sw, max(1, sh - STRIP_HEIGHT))
        display.render_to(screen, viewport=viewport)
        if game.hires_mode:
            game.render_hires_playfield(screen, display.get_playfield_rect(viewport))
        key_strip.draw(screen, game.get_status_map(), mouse_pos=pygame.mouse.get_pos())

        mode_str = "Hi-Res Edition" if game.hires_mode else "ZX Spectrum 48K"
        if game.state == GameState.PAUSED:
            pygame.display.set_caption(f"Manic Miner ({mode_str}) — PAUSED")
        else:
            pygame.display.set_caption(f"Manic Miner — {mode_str}")
        pygame.display.flip()

    pygame.quit()
    sys.exit(0)


if __name__ == "__main__":
    main()
