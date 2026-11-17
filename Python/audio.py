"""Dual-mode audio synthesizer for Manic Miner (Modern Hi-Res Synth + Authentic 1983 1-Bit Beeper)."""

from __future__ import annotations

import numpy as np
import pygame

SAMPLE_RATE = 44100
BEEPER_AMPLITUDE = 5500


class SpectrumAudio:
    """Synthesizes both Modern Hi-Res Synth and Authentic 1983 ZX Spectrum 1-bit beeper audio."""

    def __init__(self, enabled: bool = True, modern_mode: bool = True) -> None:
        self.enabled = enabled
        self.modern_mode = modern_mode
        self.available = False
        self._in_game_cache: dict[tuple[bool, int], pygame.mixer.Sound] = {}
        self._title_cache: dict[tuple[bool, int, int, int], pygame.mixer.Sound] = {}
        self._item_chime: pygame.mixer.Sound | None = None
        self._jump_sound: pygame.mixer.Sound | None = None
        self._fall_sound: pygame.mixer.Sound | None = None
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=2, buffer=1024)
            pygame.mixer.set_num_channels(16)
            self.available = True
        except pygame.error:
            self.available = False

    def _make_sound(self, samples: np.ndarray) -> pygame.mixer.Sound | None:
        if not self.available or not self.enabled or len(samples) == 0:
            return None
        pcm = np.clip(samples, -32767, 32767).astype(np.int16)
        init = pygame.mixer.get_init()
        if init is not None and init[2] == 2 and pcm.ndim == 1:
            pcm = np.column_stack((pcm, pcm))
        return pygame.sndarray.make_sound(pcm)

    def _adsr_envelope(self, n: int, attack_s: float = 0.008, release_s: float = 0.03) -> np.ndarray:
        env = np.ones(n, dtype=np.float32)
        att = min(n // 2, max(1, int(SAMPLE_RATE * attack_s)))
        rel = min(n // 2, max(1, int(SAMPLE_RATE * release_s)))
        if att > 0:
            env[:att] = np.linspace(0.0, 1.0, att, dtype=np.float32)
        if rel > 0:
            env[-rel:] = np.linspace(1.0, 0.0, rel, dtype=np.float32)
        return env

    def _warm_voice(self, freq_hz: float, t: np.ndarray, stereo_detune: float = 1.003) -> np.ndarray:
        """Warm retro-synth voice (fundamental sine + soft triangle + subtle 2nd harmonic)."""
        if freq_hz <= 20.0 or freq_hz >= 12000.0:
            return np.zeros((len(t), 2), dtype=np.float32)
        p1 = 2.0 * np.pi * freq_hz * t
        p2 = 2.0 * np.pi * (freq_hz * stereo_detune) * t
        # Soft-clipped triangle + sine blend
        left = 0.65 * np.sin(p1) + 0.25 * np.sin(2.0 * p1) * 0.5 + 0.15 * (2.0 / np.pi) * np.arcsin(np.sin(p1))
        right = 0.65 * np.sin(p2) + 0.25 * np.sin(2.0 * p2) * 0.5 + 0.15 * (2.0 / np.pi) * np.arcsin(np.sin(p2))
        return np.column_stack((left, right)).astype(np.float32)

    def _beeper_halfcycles(self, half_cycles: int, delay_loop: int, tstates_per_loop: float = 13.0) -> np.ndarray:
        half_period_s = max(1e-5, (delay_loop * tstates_per_loop + 30.0) / 3_500_000.0)
        samples_per_half = max(1, int(round(half_period_s * SAMPLE_RATE)))
        total = half_cycles * samples_per_half
        out = np.empty(total, dtype=np.int16)
        for i in range(half_cycles):
            val = BEEPER_AMPLITUDE if (i & 1) == 0 else -BEEPER_AMPLITUDE
            out[i * samples_per_half : (i + 1) * samples_per_half] = val
        return out

    # ------------------------------------------------------------------
    # Music & Sound Effects
    # ------------------------------------------------------------------

    def play_title_note(self, c_dur: int, d_val: int, e_val: int) -> float:
        ticks = c_dur * 256
        tick_rate = 56450.0
        duration_s = ticks / tick_rate
        if not self.available or not self.enabled:
            return duration_s

        key = (self.modern_mode, c_dur, d_val, e_val)
        snd = self._title_cache.get(key)
        if snd is None:
            n_samples = max(1, int(SAMPLE_RATE * duration_s))
            if self.modern_mode:
                t = np.arange(n_samples, dtype=np.float32) / SAMPLE_RATE
                f1 = tick_rate / (2.0 * (d_val if d_val > 0 else 256))
                f2 = tick_rate / (2.0 * (e_val if e_val > 0 else 256))
                v1 = self._warm_voice(f1, t, 1.004)
                v2 = self._warm_voice(f2 * 0.5, t, 0.996) * 0.55
                env = self._adsr_envelope(n_samples, attack_s=0.012, release_s=0.045)[:, None]
                stereo = (v1 + v2) * env * 6500.0
                snd = self._make_sound(stereo)
            else:
                idx = np.linspace(0, ticks - 1, n_samples, dtype=np.int64)
                d_period = d_val if d_val > 0 else 256
                e_period = e_val if e_val > 0 else 256
                speaker = ((idx // d_period) & 1) ^ ((idx // e_period) & 1)
                samples = np.where(speaker == 1, BEEPER_AMPLITUDE, -BEEPER_AMPLITUDE).astype(np.int16)
                snd = self._make_sound(samples)
            if snd is not None:
                self._title_cache[key] = snd
        if snd is not None:
            snd.play()
        return duration_s

    def play_ingame_note(self, pitch_e: int) -> None:
        if not self.available or not self.enabled:
            return
        key = (self.modern_mode, pitch_e)
        snd = self._in_game_cache.get(key)
        if snd is None:
            ticks = 768
            tick_rate = 62000.0
            if self.modern_mode:
                # Plucked marimba/synth note (~115ms with exponential decay)
                duration_s = 0.115
                n_samples = int(SAMPLE_RATE * duration_s)
                t = np.arange(n_samples, dtype=np.float32) / SAMPLE_RATE
                freq = tick_rate / (2.0 * (pitch_e if pitch_e > 0 else 256))
                voice = self._warm_voice(freq, t, 1.003)
                decay = np.exp(-t * 24.0)[:, None]
                att = np.minimum(1.0, t / 0.005)[:, None]
                stereo = voice * decay * att * 4000.0
                snd = self._make_sound(stereo)
            else:
                duration_s = ticks / tick_rate
                n_samples = max(1, int(SAMPLE_RATE * duration_s))
                idx = np.linspace(0, ticks - 1, n_samples, dtype=np.int64)
                period = pitch_e if pitch_e > 0 else 256
                speaker = (idx // period) & 1
                samples = np.where(speaker == 1, int(BEEPER_AMPLITUDE * 0.55), -int(BEEPER_AMPLITUDE * 0.55)).astype(
                    np.int16
                )
                snd = self._make_sound(samples)
            if snd is not None:
                self._in_game_cache[key] = snd
        if snd is not None:
            snd.play()

    def play_modern_jump(self) -> None:
        """Play a smooth, continuous retro-arcade jump glide (Hi-Res mode)."""
        if not self.available or not self.enabled or not self.modern_mode:
            return
        if self._jump_sound is None:
            dur = 0.24
            n = int(SAMPLE_RATE * dur)
            t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
            # Smooth arch: 260 Hz -> 580 Hz -> 340 Hz
            u = t / dur
            freq = 260.0 + 320.0 * np.sin(np.pi * np.minimum(1.0, u * 1.15))
            phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
            wave = 0.75 * np.sin(phase) + 0.25 * (2.0 / np.pi) * np.arcsin(np.sin(phase))
            env = self._adsr_envelope(n, attack_s=0.008, release_s=0.06)
            self._jump_sound = self._make_sound(wave * env * 4600.0)
        if self._jump_sound is not None:
            self._jump_sound.play()

    def play_modern_fall(self) -> None:
        """Play a gentle downward synth whoosh when stepping off a ledge (Hi-Res mode)."""
        if not self.available or not self.enabled or not self.modern_mode:
            return
        if self._fall_sound is None:
            dur = 0.16
            n = int(SAMPLE_RATE * dur)
            t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
            freq = 360.0 * np.exp(-t * 6.5)
            phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
            wave = np.sin(phase)
            env = self._adsr_envelope(n, attack_s=0.01, release_s=0.07)
            self._fall_sound = self._make_sound(wave * env * 3200.0)
        if self._fall_sound is not None:
            self._fall_sound.play()

    def play_jump_fall_step(self, d_val: int) -> None:
        if not self.available or not self.enabled or self.modern_mode:
            return
        snd = self._make_sound(self._beeper_halfcycles(32, max(8, d_val), 13.0))
        if snd is not None:
            snd.play()

    def play_item_collect(self) -> None:
        """Sparkling crystal chime when collecting an item (Hi-Res mode)."""
        if not self.available or not self.enabled or not self.modern_mode:
            return
        if self._item_chime is None:
            n = int(SAMPLE_RATE * 0.16)
            t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
            c1 = np.sin(2.0 * np.pi * 1046.5 * t) * np.exp(-t * 22.0)  # C6
            t2 = np.maximum(0.0, t - 0.045)
            c2 = np.where(t >= 0.045, np.sin(2.0 * np.pi * 1567.98 * t2) * np.exp(-t2 * 18.0), 0.0)  # G6
            stereo = np.column_stack((c1 + c2 * 0.85, c1 * 0.85 + c2)) * 5200.0
            self._item_chime = self._make_sound(stereo)
        if self._item_chime is not None:
            self._item_chime.play()

    def play_death_step(self, attr_val: int) -> None:
        if not self.available or not self.enabled:
            return
        if self.modern_mode:
            step = 71 - attr_val  # 0..7
            freq = 440.0 * (0.84 ** step)
            n = int(SAMPLE_RATE * 0.055)
            t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
            voice = self._warm_voice(freq, t, 1.01) + self._warm_voice(freq * 0.5, t, 0.99) * 0.6
            env = self._adsr_envelope(n, 0.003, 0.03)[:, None]
            snd = self._make_sound(voice * env * 5800.0)
        else:
            d_val = ((attr_val ^ 0xFF) & 0x07) * 8 | 0x07
            c_val = 8 + 32 * (attr_val & 0x07)
            snd = self._make_sound(self._beeper_halfcycles(c_val, d_val, 13.0))
        if snd is not None:
            snd.play()

    def play_air_tick(self, remaining_air: int) -> None:
        if not self.available or not self.enabled:
            return
        if self.modern_mode:
            freq = 520.0 + (remaining_air & 0x3F) * 14.0
            n = int(SAMPLE_RATE * 0.025)
            t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
            wave = np.sin(2.0 * np.pi * freq * t) * np.exp(-t * 90.0)
            snd = self._make_sound(wave * 4200.0)
        else:
            d_val = 2 * (63 - (remaining_air & 0x3F))
            snd = self._make_sound(self._beeper_halfcycles(8, max(4, d_val), 13.0))
        if snd is not None:
            snd.play()

    def play_boot_step(self, dist: int) -> None:
        if not self.available or not self.enabled:
            return
        if self.modern_mode:
            freq = 120.0 + (dist / 196.0) * 320.0
            n = int(SAMPLE_RATE * 0.032)
            t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
            voice = self._warm_voice(freq, t, 1.005)
            env = self._adsr_envelope(n, 0.002, 0.015)[:, None]
            snd = self._make_sound(voice * env * 4500.0)
        else:
            e_val = 255 - (dist & 0xFF)
            snd = self._make_sound(self._beeper_halfcycles(64, max(8, e_val), 13.0))
        if snd is not None:
            snd.play()

    def play_kong_fall_step(self, y_px: int) -> None:
        if not self.available or not self.enabled:
            return
        if self.modern_mode:
            freq = max(85.0, 380.0 - y_px * 2.5)
            n = int(SAMPLE_RATE * 0.035)
            t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
            voice = self._warm_voice(freq, t, 1.008)
            env = self._adsr_envelope(n, 0.002, 0.015)[:, None]
            snd = self._make_sound(voice * env * 4800.0)
        else:
            snd = self._make_sound(self._beeper_halfcycles(16, max(4, y_px), 13.0))
        if snd is not None:
            snd.play()

    def play_final_fanfare(self) -> None:
        if not self.available or not self.enabled:
            return
        if self.modern_mode:
            notes = [(523.25, 0.14), (659.25, 0.14), (783.99, 0.14), (1046.50, 0.45)]
            chunks = []
            for freq, dur in notes:
                n = int(SAMPLE_RATE * dur)
                t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
                v = self._warm_voice(freq, t, 1.004) + self._warm_voice(freq * 0.5, t, 0.996) * 0.6
                env = self._adsr_envelope(n, 0.01, 0.08)[:, None]
                chunks.append(v * env * 6000.0)
            snd = self._make_sound(np.vstack(chunks))
        else:
            chunks = [self._beeper_halfcycles(32, max(8, d * 3), 13.0) for d in range(50, 0, -2)]
            snd = self._make_sound(np.concatenate(chunks)) if chunks else None
        if snd is not None:
            snd.play()
