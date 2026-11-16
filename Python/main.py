"""Entry point for ZX Spectrum Manic Miner (Python port)."""

from __future__ import annotations

import argparse
import os
import sys
import pygame

from audio import SpectrumAudio
from game import GameState, ManicMinerGame
from spectrum import SpectrumDisplay


def _resource_path(rel_path: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="ZX Spectrum Manic Miner (Python)")
    parser.add_argument("--mute", action="store_true", help="Disable beeper audio")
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
    win_h = SpectrumDisplay.TOTAL_HEIGHT * scale
    screen = pygame.display.set_mode((win_w, win_h), pygame.RESIZABLE)
    pygame.display.set_caption("Manic Miner — ZX Spectrum 48K")

    display = SpectrumDisplay()
    audio = SpectrumAudio(enabled=not args.mute)
    game = ManicMinerGame(display, audio)

    if args.cavern is not None:
        game.start_new_game(demo=False)
        game.load_cavern(args.cavern)

    clock = pygame.time.Clock()
    running = True
    while running:
        dt = min(clock.tick(50) / 1000.0, 0.1)
        events = pygame.event.get()
        for ev in events:
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.VIDEORESIZE:
                screen = pygame.display.set_mode((ev.w, ev.h), pygame.RESIZABLE)

        keys = pygame.key.get_pressed()
        game.update(dt, keys, events)

        display.render_to(screen)
        if game.state == GameState.PAUSED:
            pygame.display.set_caption("Manic Miner — PAUSED (press any movement/jump key or P)")
        else:
            pygame.display.set_caption("Manic Miner — ZX Spectrum 48K")
        pygame.display.flip()

    pygame.quit()
    sys.exit(0)


if __name__ == "__main__":
    main()
