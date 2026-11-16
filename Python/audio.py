"""ZX Spectrum 1-bit beeper audio synthesizer for Manic Miner."""

from __future__ import annotations

import numpy as np
import pygame

SAMPLE_RATE = 44100
BEEPER_AMPLITUDE = 6000  # int16 amplitude (gentle square wave)


class SpectrumAudio:
    """Synthesizes authentic ZX Spectrum 1-bit beeper music and sound effects."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self.available = False
        self._in_game_cache: dict[int, pygame.mixer.Sound] = {}
        self._title_cache: dict[tuple[int, int, int], pygame.mixer.Sound] = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=1, buffer=1024)
            self.available = True
        except pygame.error:
            self.available = False

    def _make_sound(self, samples: np.ndarray) -> pygame.mixer.Sound | None:
        if not self.available or not self.enabled or len(samples) == 0:
            return None
        pcm = samples.astype(np.int16)
        init = pygame.mixer.get_init()
        if init is not None and init[2] == 2 and pcm.ndim == 1:
            pcm = np.column_stack((pcm, pcm))
        return pygame.sndarray.make_sound(pcm)

    def _square_tone(self, freq_hz: float, duration_s: float, volume: float = 1.0) -> np.ndarray:
        n = max(1, int(SAMPLE_RATE * duration_s))
        if freq_hz <= 0:
            return np.zeros(n, dtype=np.int16)
        t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
        wave = np.where(np.sin(2.0 * np.pi * freq_hz * t) >= 0, 1.0, -1.0)
        return (wave * (BEEPER_AMPLITUDE * volume)).astype(np.int16)

    def _beeper_halfcycles(self, half_cycles: int, delay_loop: int, tstates_per_loop: float = 13.0) -> np.ndarray:
        """Simulate a simple Z80 OUT (254) / XOR 24 / DJNZ loop."""
        half_period_s = max(1e-5, (delay_loop * tstates_per_loop + 30.0) / 3_500_000.0)
        samples_per_half = max(1, int(round(half_period_s * SAMPLE_RATE)))
        total = half_cycles * samples_per_half
        out = np.empty(total, dtype=np.int16)
        for i in range(half_cycles):
            val = BEEPER_AMPLITUDE if (i & 1) == 0 else -BEEPER_AMPLITUDE
            out[i * samples_per_half : (i + 1) * samples_per_half] = val
        return out

    def play_title_note(self, c_dur: int, d_val: int, e_val: int) -> float:
        """Synthesize and play one note of the title screen theme. Returns duration in seconds."""
        # Approximate Z80 loop rate: ~56,450 iterations/sec, 256 iterations per C unit
        ticks = c_dur * 256
        tick_rate = 56450.0
        duration_s = ticks / tick_rate
        if not self.available or not self.enabled:
            return duration_s

        key = (c_dur, d_val, e_val)
        snd = self._title_cache.get(key)
        if snd is None:
            n_samples = max(1, int(SAMPLE_RATE * duration_s))
            # Map each output sample to a Z80 loop tick index
            idx = np.linspace(0, ticks - 1, n_samples, dtype=np.int64)
            d_period = d_val if d_val > 0 else 256
            e_period = e_val if e_val > 0 else 256
            d_toggles = (idx // d_period) & 1
            e_toggles = (idx // e_period) & 1
            speaker = d_toggles ^ e_toggles
            samples = np.where(speaker == 1, BEEPER_AMPLITUDE, -BEEPER_AMPLITUDE).astype(np.int16)
            snd = self._make_sound(samples)
            if snd is not None:
                self._title_cache[key] = snd
        if snd is not None:
            snd.play()
        return duration_s

    def play_ingame_note(self, pitch_e: int) -> None:
        """Play one frame's note of In the Hall of the Mountain King."""
        if not self.available or not self.enabled:
            return
        snd = self._in_game_cache.get(pitch_e)
        if snd is None:
            # MainLoop12: 3 * 256 = 768 ticks at ~62,000 ticks/sec (~12.4 ms)
            ticks = 768
            duration_s = ticks / 62000.0
            n_samples = max(1, int(SAMPLE_RATE * duration_s))
            idx = np.linspace(0, ticks - 1, n_samples, dtype=np.int64)
            period = pitch_e if pitch_e > 0 else 256
            speaker = (idx // period) & 1
            samples = np.where(speaker == 1, int(BEEPER_AMPLITUDE * 0.55), -int(BEEPER_AMPLITUDE * 0.55)).astype(
                np.int16
            )
            snd = self._make_sound(samples)
            if snd is not None:
                self._in_game_cache[pitch_e] = snd
        if snd is not None:
            snd.play()

    def play_jump_fall_step(self, d_val: int) -> None:
        """Play a short jump/fall pitch step (C=32 half-cycles, delay D)."""
        if not self.available or not self.enabled:
            return
        samples = self._beeper_halfcycles(32, max(8, d_val), 13.0)
        snd = self._make_sound(samples)
        if snd is not None:
            snd.play()

    def play_death_step(self, attr_val: int) -> None:
        """Play one step of the death sound effect (attr_val 71 down to 64)."""
        if not self.available or not self.enabled:
            return
        d_val = ((attr_val ^ 0xFF) & 0x07) * 8 | 0x07
        c_val = 8 + 32 * (attr_val & 0x07)
        samples = self._beeper_halfcycles(c_val, d_val, 13.0)
        snd = self._make_sound(samples)
        if snd is not None:
            snd.play()

    def play_air_tick(self, remaining_air: int) -> None:
        """Play one tick of the end-of-cavern air-to-score bonus."""
        if not self.available or not self.enabled:
            return
        d_val = 2 * (63 - (remaining_air & 0x3F))
        samples = self._beeper_halfcycles(8, max(4, d_val), 13.0)
        snd = self._make_sound(samples)
        if snd is not None:
            snd.play()

    def play_boot_step(self, dist: int) -> None:
        """Play one step of the Game Over boot descent sound."""
        if not self.available or not self.enabled:
            return
        e_val = 255 - (dist & 0xFF)
        samples = self._beeper_halfcycles(64, max(8, e_val), 13.0)
        snd = self._make_sound(samples)
        if snd is not None:
            snd.play()

    def play_kong_fall_step(self, y_px: int) -> None:
        """Play one step of the Kong Beast falling sound."""
        if not self.available or not self.enabled:
            return
        samples = self._beeper_halfcycles(16, max(4, y_px), 13.0)
        snd = self._make_sound(samples)
        if snd is not None:
            snd.play()

    def play_final_fanfare(self) -> None:
        """Play the celebratory sound effect when completing The Final Barrier."""
        if not self.available or not self.enabled:
            return
        chunks = []
        for d in range(50, 0, -2):
            chunks.append(self._beeper_halfcycles(32, max(8, d * 3), 13.0))
        if chunks:
            snd = self._make_sound(np.concatenate(chunks))
            if snd is not None:
                snd.play()
