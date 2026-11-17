//! Dual-mode audio synthesizer (Modern Hi-Res Synth + Authentic 1983 1-bit Beeper).

use std::collections::HashMap;
use std::f32::consts::PI;

use rodio::buffer::SamplesBuffer;
use rodio::{OutputStream, OutputStreamHandle, Source};

const SAMPLE_RATE: u32 = 44100;
const BEEPER_AMP: f32 = 5500.0;

pub struct SpectrumAudio {
    pub enabled: bool,
    pub modern_mode: bool,
    pub available: bool,
    _stream: Option<OutputStream>,
    handle: Option<OutputStreamHandle>,
    title_cache: HashMap<(bool, u8, u8, u8), Vec<i16>>,
    ingame_cache: HashMap<(bool, u8), Vec<i16>>,
    item_chime: Option<Vec<i16>>,
    jump_sound: Option<Vec<i16>>,
    fall_sound: Option<Vec<i16>>,
}

impl SpectrumAudio {
    pub fn new(enabled: bool, modern_mode: bool) -> Self {
        let (stream, handle, available) = match OutputStream::try_default() {
            Ok((s, h)) => (Some(s), Some(h), true),
            Err(_) => (None, None, false),
        };
        Self {
            enabled,
            modern_mode,
            available,
            _stream: stream,
            handle,
            title_cache: HashMap::new(),
            ingame_cache: HashMap::new(),
            item_chime: None,
            jump_sound: None,
            fall_sound: None,
        }
    }

    fn play_stereo(&self, samples: &[i16]) {
        if !self.available || !self.enabled || samples.is_empty() {
            return;
        }
        if let Some(ref handle) = self.handle {
            let buf = SamplesBuffer::new(2, SAMPLE_RATE, samples.to_vec());
            let _ = handle.play_raw(buf.convert_samples());
        }
    }

    fn adsr(n: usize, attack_s: f32, release_s: f32) -> Vec<f32> {
        let mut env = vec![1.0_f32; n];
        let att = (n / 2).min((SAMPLE_RATE as f32 * attack_s).max(1.0) as usize);
        let rel = (n / 2).min((SAMPLE_RATE as f32 * release_s).max(1.0) as usize);
        for (i, v) in env.iter_mut().take(att).enumerate() {
            *v = i as f32 / att.max(1) as f32;
        }
        for i in 0..rel {
            let idx = n - rel + i;
            env[idx] *= (rel - i) as f32 / rel.max(1) as f32;
        }
        env
    }

    #[inline]
    fn warm_sample(freq_hz: f32, t: f32, detune: f32) -> (f32, f32) {
        if !(20.0..=12000.0).contains(&freq_hz) {
            return (0.0, 0.0);
        }
        let p1 = 2.0 * PI * freq_hz * t;
        let p2 = 2.0 * PI * (freq_hz * detune) * t;
        let l = 0.65 * p1.sin() + 0.125 * (2.0 * p1).sin() + 0.15 * (2.0 / PI) * p1.sin().asin();
        let r = 0.65 * p2.sin() + 0.125 * (2.0 * p2).sin() + 0.15 * (2.0 / PI) * p2.sin().asin();
        (l, r)
    }

    fn beeper_halfcycles(half_cycles: usize, delay_loop: u8, tstates_per_loop: f32) -> Vec<i16> {
        let half_period_s =
            ((delay_loop as f32 * tstates_per_loop + 30.0) / 3_500_000.0).max(1e-5);
        let samples_per_half = (half_period_s * SAMPLE_RATE as f32).round().max(1.0) as usize;
        let mut out = Vec::with_capacity(half_cycles * samples_per_half * 2);
        for i in 0..half_cycles {
            let v = if (i & 1) == 0 {
                BEEPER_AMP as i16
            } else {
                -(BEEPER_AMP as i16)
            };
            for _ in 0..samples_per_half {
                out.push(v);
                out.push(v);
            }
        }
        out
    }

    pub fn play_title_note(&mut self, c_dur: u8, d_val: u8, e_val: u8) -> f32 {
        let ticks = (c_dur as f32) * 256.0;
        let tick_rate = 56450.0_f32;
        let duration_s = ticks / tick_rate;
        if !self.available || !self.enabled {
            return duration_s;
        }
        let key = (self.modern_mode, c_dur, d_val, e_val);
        if !self.title_cache.contains_key(&key) {
            let n = (SAMPLE_RATE as f32 * duration_s).max(1.0) as usize;
            let mut out = Vec::with_capacity(n * 2);
            if self.modern_mode {
                let f1 = tick_rate / (2.0 * if d_val > 0 { d_val as f32 } else { 256.0 });
                let f2 = tick_rate / (2.0 * if e_val > 0 { e_val as f32 } else { 256.0 });
                let env = Self::adsr(n, 0.012, 0.045);
                for (i, &e) in env.iter().enumerate() {
                    let t = i as f32 / SAMPLE_RATE as f32;
                    let (l1, r1) = Self::warm_sample(f1, t, 1.004);
                    let (l2, r2) = Self::warm_sample(f2 * 0.5, t, 0.996);
                    let l = ((l1 + l2 * 0.55) * e * 6500.0).clamp(-32767.0, 32767.0) as i16;
                    let r = ((r1 + r2 * 0.55) * e * 6500.0).clamp(-32767.0, 32767.0) as i16;
                    out.push(l);
                    out.push(r);
                }
            } else {
                let d_p = if d_val > 0 { d_val as usize } else { 256 };
                let e_p = if e_val > 0 { e_val as usize } else { 256 };
                for i in 0..n {
                    let idx = if n > 1 {
                        (i as f32 * (ticks - 1.0) / (n - 1) as f32) as usize
                    } else {
                        0
                    };
                    let spk = ((idx / d_p) & 1) ^ ((idx / e_p) & 1);
                    let v = if spk == 1 {
                        BEEPER_AMP as i16
                    } else {
                        -(BEEPER_AMP as i16)
                    };
                    out.push(v);
                    out.push(v);
                }
            }
            self.title_cache.insert(key, out);
        }
        if let Some(samples) = self.title_cache.get(&key) {
            self.play_stereo(samples);
        }
        duration_s
    }

    pub fn play_ingame_note(&mut self, pitch_e: u8) {
        if !self.available || !self.enabled {
            return;
        }
        let key = (self.modern_mode, pitch_e);
        if !self.ingame_cache.contains_key(&key) {
            let ticks = 768.0_f32;
            let tick_rate = 62000.0_f32;
            let mut out = Vec::new();
            if self.modern_mode {
                let n = (SAMPLE_RATE as f32 * 0.115) as usize;
                let freq = tick_rate / (2.0 * if pitch_e > 0 { pitch_e as f32 } else { 256.0 });
                for i in 0..n {
                    let t = i as f32 / SAMPLE_RATE as f32;
                    let (l, r) = Self::warm_sample(freq, t, 1.003);
                    let env = (-t * 24.0).exp() * (t / 0.005).min(1.0);
                    out.push((l * env * 4000.0).clamp(-32767.0, 32767.0) as i16);
                    out.push((r * env * 4000.0).clamp(-32767.0, 32767.0) as i16);
                }
            } else {
                let n = ((SAMPLE_RATE as f32 * (ticks / tick_rate)).max(1.0)) as usize;
                let period = if pitch_e > 0 { pitch_e as usize } else { 256 };
                for i in 0..n {
                    let idx = if n > 1 {
                        (i as f32 * (ticks - 1.0) / (n - 1) as f32) as usize
                    } else {
                        0
                    };
                    let v = if ((idx / period) & 1) == 1 {
                        (BEEPER_AMP * 0.55) as i16
                    } else {
                        -(BEEPER_AMP * 0.55) as i16
                    };
                    out.push(v);
                    out.push(v);
                }
            }
            self.ingame_cache.insert(key, out);
        }
        if let Some(samples) = self.ingame_cache.get(&key) {
            self.play_stereo(samples);
        }
    }

    pub fn play_modern_jump(&mut self) {
        if !self.available || !self.enabled || !self.modern_mode {
            return;
        }
        if self.jump_sound.is_none() {
            let dur = 0.24_f32;
            let n = (SAMPLE_RATE as f32 * dur) as usize;
            let env = Self::adsr(n, 0.008, 0.06);
            let mut phase = 0.0_f32;
            let mut out = Vec::with_capacity(n * 2);
            for (i, &e) in env.iter().enumerate() {
                let u = (i as f32 / n as f32 * 1.15).min(1.0);
                let freq = 260.0 + 320.0 * (PI * u).sin();
                phase += 2.0 * PI * freq / SAMPLE_RATE as f32;
                let w = 0.75 * phase.sin() + 0.25 * (2.0 / PI) * phase.sin().asin();
                let v = (w * e * 4600.0).clamp(-32767.0, 32767.0) as i16;
                out.push(v);
                out.push(v);
            }
            self.jump_sound = Some(out);
        }
        if let Some(ref s) = self.jump_sound {
            self.play_stereo(s);
        }
    }

    pub fn play_modern_fall(&mut self) {
        if !self.available || !self.enabled || !self.modern_mode {
            return;
        }
        if self.fall_sound.is_none() {
            let dur = 0.16_f32;
            let n = (SAMPLE_RATE as f32 * dur) as usize;
            let env = Self::adsr(n, 0.01, 0.07);
            let mut phase = 0.0_f32;
            let mut out = Vec::with_capacity(n * 2);
            for (i, &e) in env.iter().enumerate() {
                let t = i as f32 / SAMPLE_RATE as f32;
                let freq = 360.0 * (-t * 6.5).exp();
                phase += 2.0 * PI * freq / SAMPLE_RATE as f32;
                let v = (phase.sin() * e * 3200.0).clamp(-32767.0, 32767.0) as i16;
                out.push(v);
                out.push(v);
            }
            self.fall_sound = Some(out);
        }
        if let Some(ref s) = self.fall_sound {
            self.play_stereo(s);
        }
    }

    pub fn play_jump_fall_step(&self, d_val: u8) {
        if !self.available || !self.enabled || self.modern_mode {
            return;
        }
        let s = Self::beeper_halfcycles(32, d_val.max(8), 13.0);
        self.play_stereo(&s);
    }

    pub fn play_item_collect(&mut self) {
        if !self.available || !self.enabled || !self.modern_mode {
            return;
        }
        if self.item_chime.is_none() {
            let n = (SAMPLE_RATE as f32 * 0.16) as usize;
            let mut out = Vec::with_capacity(n * 2);
            for i in 0..n {
                let t = i as f32 / SAMPLE_RATE as f32;
                let c1 = (2.0 * PI * 1046.5 * t).sin() * (-t * 22.0).exp();
                let c2 = if t >= 0.045 {
                    let t2 = t - 0.045;
                    (2.0 * PI * 1567.98 * t2).sin() * (-t2 * 18.0).exp()
                } else {
                    0.0
                };
                out.push(((c1 + c2 * 0.85) * 5200.0).clamp(-32767.0, 32767.0) as i16);
                out.push(((c1 * 0.85 + c2) * 5200.0).clamp(-32767.0, 32767.0) as i16);
            }
            self.item_chime = Some(out);
        }
        if let Some(ref s) = self.item_chime {
            self.play_stereo(s);
        }
    }

    pub fn play_death_step(&self, attr_val: u8) {
        if !self.available || !self.enabled {
            return;
        }
        if self.modern_mode {
            let step = (71_u8.saturating_sub(attr_val)) as i32;
            let freq = 440.0 * 0.84_f32.powi(step);
            let n = (SAMPLE_RATE as f32 * 0.055) as usize;
            let env = Self::adsr(n, 0.003, 0.03);
            let mut out = Vec::with_capacity(n * 2);
            for (i, &e) in env.iter().enumerate() {
                let t = i as f32 / SAMPLE_RATE as f32;
                let (l1, r1) = Self::warm_sample(freq, t, 1.01);
                let (l2, r2) = Self::warm_sample(freq * 0.5, t, 0.99);
                out.push(((l1 + l2 * 0.6) * e * 5800.0).clamp(-32767.0, 32767.0) as i16);
                out.push(((r1 + r2 * 0.6) * e * 5800.0).clamp(-32767.0, 32767.0) as i16);
            }
            self.play_stereo(&out);
        } else {
            let d_val = ((attr_val ^ 0xFF) & 0x07) * 8 | 0x07;
            let c_val = 8 + 32 * (attr_val & 0x07) as usize;
            let s = Self::beeper_halfcycles(c_val, d_val, 13.0);
            self.play_stereo(&s);
        }
    }

    pub fn play_air_tick(&self, remaining_air: u8) {
        if !self.available || !self.enabled {
            return;
        }
        if self.modern_mode {
            let freq = 520.0 + (remaining_air & 0x3F) as f32 * 14.0;
            let n = (SAMPLE_RATE as f32 * 0.025) as usize;
            let mut out = Vec::with_capacity(n * 2);
            for i in 0..n {
                let t = i as f32 / SAMPLE_RATE as f32;
                let v = ((2.0 * PI * freq * t).sin() * (-t * 90.0).exp() * 4200.0)
                    .clamp(-32767.0, 32767.0) as i16;
                out.push(v);
                out.push(v);
            }
            self.play_stereo(&out);
        } else {
            let d_val = 2 * (63 - (remaining_air & 0x3F));
            let s = Self::beeper_halfcycles(8, d_val.max(4), 13.0);
            self.play_stereo(&s);
        }
    }

    pub fn play_boot_step(&self, dist: u8) {
        if !self.available || !self.enabled {
            return;
        }
        if self.modern_mode {
            let freq = 120.0 + (dist as f32 / 196.0) * 320.0;
            let n = (SAMPLE_RATE as f32 * 0.032) as usize;
            let env = Self::adsr(n, 0.002, 0.015);
            let mut out = Vec::with_capacity(n * 2);
            for (i, &e) in env.iter().enumerate() {
                let t = i as f32 / SAMPLE_RATE as f32;
                let (l, r) = Self::warm_sample(freq, t, 1.005);
                out.push((l * e * 4500.0).clamp(-32767.0, 32767.0) as i16);
                out.push((r * e * 4500.0).clamp(-32767.0, 32767.0) as i16);
            }
            self.play_stereo(&out);
        } else {
            let e_val = 255_u8.wrapping_sub(dist);
            let s = Self::beeper_halfcycles(64, e_val.max(8), 13.0);
            self.play_stereo(&s);
        }
    }

    pub fn play_kong_fall_step(&self, y_px: u8) {
        if !self.available || !self.enabled {
            return;
        }
        if self.modern_mode {
            let freq = (380.0 - y_px as f32 * 2.5).max(85.0);
            let n = (SAMPLE_RATE as f32 * 0.035) as usize;
            let env = Self::adsr(n, 0.002, 0.015);
            let mut out = Vec::with_capacity(n * 2);
            for (i, &e) in env.iter().enumerate() {
                let t = i as f32 / SAMPLE_RATE as f32;
                let (l, r) = Self::warm_sample(freq, t, 1.008);
                out.push((l * e * 4800.0).clamp(-32767.0, 32767.0) as i16);
                out.push((r * e * 4800.0).clamp(-32767.0, 32767.0) as i16);
            }
            self.play_stereo(&out);
        } else {
            let s = Self::beeper_halfcycles(16, y_px.max(4), 13.0);
            self.play_stereo(&s);
        }
    }

    pub fn play_final_fanfare(&self) {
        if !self.available || !self.enabled {
            return;
        }
        if self.modern_mode {
            let notes = [(523.25_f32, 0.14_f32), (659.25, 0.14), (783.99, 0.14), (1046.50, 0.45)];
            let mut out = Vec::new();
            for (freq, dur) in notes {
                let n = (SAMPLE_RATE as f32 * dur) as usize;
                let env = Self::adsr(n, 0.01, 0.08);
                for (i, &e) in env.iter().enumerate() {
                    let t = i as f32 / SAMPLE_RATE as f32;
                    let (l1, r1) = Self::warm_sample(freq, t, 1.004);
                    let (l2, r2) = Self::warm_sample(freq * 0.5, t, 0.996);
                    out.push(((l1 + l2 * 0.6) * e * 6000.0).clamp(-32767.0, 32767.0) as i16);
                    out.push(((r1 + r2 * 0.6) * e * 6000.0).clamp(-32767.0, 32767.0) as i16);
                }
            }
            self.play_stereo(&out);
        } else {
            let mut out = Vec::new();
            for d in (1..=50).rev().step_by(2) {
                out.extend_from_slice(&Self::beeper_halfcycles(32, (d * 3).max(8) as u8, 13.0));
            }
            self.play_stereo(&out);
        }
    }
}
