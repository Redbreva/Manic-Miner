// Both sound sets, synthesised as the Rust version did: the 1983 1-bit beeper and the
// Hi-Res synth. Samples are 44.1 kHz stereo Int16, handed to a SoundOutput to play.
// From Rust/src/audio.rs (v1.0).

import Foundation

/// Plays interleaved stereo Int16 samples at 44.1 kHz, mixed with anything already playing.
public protocol SoundOutput: AnyObject {
    func play(_ samples: [Int16])
}

private let sampleRate: UInt32 = 44100
/// Rust's f32 PI (the nearest Float to pi). Swift's Float.pi is rounded toward zero, one bit lower.
private let PI = Float(bitPattern: 0x4049_0FDB)
private let beeperAmp: Float = 5500.0

/// f32::powi as Rust compiles it (compiler-rt's __powisf2: square and multiply).
func powi(_ a0: Float, _ b0: Int32) -> Float {
    let recip = b0 < 0
    var a = a0, b = b0, r: Float = 1
    while true {
        if b & 1 != 0 { r *= a }
        b /= 2
        if b == 0 { break }
        a *= a
    }
    return recip ? 1 / r : r
}

@inline(__always) private func clampI16(_ v: Float) -> Int16 {
    Int16(min(max(v, -32767.0), 32767.0))
}

public final class SpectrumAudio {
    public var enabled: Bool
    public var modernMode: Bool
    public var available: Bool
    weak var output: SoundOutput?
    private var titleCache: [Int: [Int16]] = [:]
    private var ingameCache: [Int: [Int16]] = [:]
    private var itemChime: [Int16]?
    private var jumpSound: [Int16]?
    private var fallSound: [Int16]?

    init(enabled: Bool, modernMode: Bool, output: SoundOutput?) {
        self.enabled = enabled
        self.modernMode = modernMode
        self.output = output
        self.available = output != nil
    }

    private func playStereo(_ samples: [Int16]) {
        if !available || !enabled || samples.isEmpty { return }
        output?.play(samples)
    }

    private static func adsr(_ n: Int, _ attackS: Float, _ releaseS: Float) -> [Float] {
        var env = [Float](repeating: 1.0, count: n)
        let att = min(n / 2, Int(max(Float(sampleRate) * attackS, 1.0)))
        let rel = min(n / 2, Int(max(Float(sampleRate) * releaseS, 1.0)))
        for i in 0 ..< min(att, n) { env[i] = Float(i) / Float(max(att, 1)) }
        for i in 0 ..< rel {
            let idx = n - rel + i
            env[idx] *= Float(rel - i) / Float(max(rel, 1))
        }
        return env
    }

    @inline(__always) private static func warmSample(_ freqHz: Float, _ t: Float, _ detune: Float) -> (Float, Float) {
        if !(freqHz >= 20.0 && freqHz <= 12000.0) { return (0, 0) }
        let p1 = 2.0 * PI * freqHz * t
        let p2 = 2.0 * PI * (freqHz * detune) * t
        let k: Float = 2.0 / PI
        let l = 0.65 * sin(p1) + 0.125 * sin(2.0 * p1) + 0.15 * k * asin(sin(p1))
        let r = 0.65 * sin(p2) + 0.125 * sin(2.0 * p2) + 0.15 * k * asin(sin(p2))
        return (l, r)
    }

    private static func beeperHalfcycles(_ halfCycles: Int, _ delayLoop: UInt8, _ tstatesPerLoop: Float) -> [Int16] {
        let halfPeriodS = max((Float(delayLoop) * tstatesPerLoop + 30.0) / 3_500_000.0, 1e-5)
        let samplesPerHalf = Int(max((halfPeriodS * Float(sampleRate)).rounded(), 1.0))
        var out: [Int16] = []
        out.reserveCapacity(halfCycles * samplesPerHalf * 2)
        for i in 0 ..< halfCycles {
            let v: Int16 = (i & 1) == 0 ? Int16(beeperAmp) : -Int16(beeperAmp)
            for _ in 0 ..< samplesPerHalf {
                out.append(v)
                out.append(v)
            }
        }
        return out
    }

    /// Plays one note of the title tune and returns how long it lasts.
    func playTitleNote(_ cDur: UInt8, _ dVal: UInt8, _ eVal: UInt8) -> Float {
        let ticks = Float(cDur) * 256.0
        let tickRate: Float = 56450.0
        let durationS = ticks / tickRate
        if !available || !enabled { return durationS }
        let key = (modernMode ? 1 << 24 : 0) | Int(cDur) << 16 | Int(dVal) << 8 | Int(eVal)
        if titleCache[key] == nil {
            let n = Int(max(Float(sampleRate) * durationS, 1.0))
            var out: [Int16] = []
            out.reserveCapacity(n * 2)
            if modernMode {
                let f1 = tickRate / (2.0 * (dVal > 0 ? Float(dVal) : 256.0))
                let f2 = tickRate / (2.0 * (eVal > 0 ? Float(eVal) : 256.0))
                let env = Self.adsr(n, 0.012, 0.045)
                for (i, e) in env.enumerated() {
                    let t = Float(i) / Float(sampleRate)
                    let (l1, r1) = Self.warmSample(f1, t, 1.004)
                    let (l2, r2) = Self.warmSample(f2 * 0.5, t, 0.996)
                    out.append(clampI16((l1 + l2 * 0.55) * e * 6500.0))
                    out.append(clampI16((r1 + r2 * 0.55) * e * 6500.0))
                }
            } else {
                let dP = dVal > 0 ? Int(dVal) : 256
                let eP = eVal > 0 ? Int(eVal) : 256
                for i in 0 ..< n {
                    let idx = n > 1 ? Int(Float(i) * (ticks - 1.0) / Float(n - 1)) : 0
                    let spk = ((idx / dP) & 1) ^ ((idx / eP) & 1)
                    let v: Int16 = spk == 1 ? Int16(beeperAmp) : -Int16(beeperAmp)
                    out.append(v)
                    out.append(v)
                }
            }
            titleCache[key] = out
        }
        if let s = titleCache[key] { playStereo(s) }
        return durationS
    }

    func playIngameNote(_ pitchE: UInt8) {
        if !available || !enabled { return }
        let key = (modernMode ? 256 : 0) | Int(pitchE)
        if ingameCache[key] == nil {
            let ticks: Float = 768.0
            let tickRate: Float = 62000.0
            var out: [Int16] = []
            if modernMode {
                let n = Int(Float(sampleRate) * 0.115)
                let freq = tickRate / (2.0 * (pitchE > 0 ? Float(pitchE) : 256.0))
                for i in 0 ..< n {
                    let t = Float(i) / Float(sampleRate)
                    let (l, r) = Self.warmSample(freq, t, 1.003)
                    let env = exp(-t * 24.0) * min(t / 0.005, 1.0)
                    out.append(clampI16(l * env * 4000.0))
                    out.append(clampI16(r * env * 4000.0))
                }
            } else {
                let n = Int(max(Float(sampleRate) * (ticks / tickRate), 1.0))
                let period = pitchE > 0 ? Int(pitchE) : 256
                for i in 0 ..< n {
                    let idx = n > 1 ? Int(Float(i) * (ticks - 1.0) / Float(n - 1)) : 0
                    let v: Int16 = ((idx / period) & 1) == 1 ? Int16(beeperAmp * 0.55) : -Int16(beeperAmp * 0.55)
                    out.append(v)
                    out.append(v)
                }
            }
            ingameCache[key] = out
        }
        if let s = ingameCache[key] { playStereo(s) }
    }

    func playModernJump() {
        if !available || !enabled || !modernMode { return }
        if jumpSound == nil {
            let dur: Float = 0.24
            let n = Int(Float(sampleRate) * dur)
            let env = Self.adsr(n, 0.008, 0.06)
            var phase: Float = 0
            var out: [Int16] = []
            out.reserveCapacity(n * 2)
            for (i, e) in env.enumerated() {
                let u = min(Float(i) / Float(n) * 1.15, 1.0)
                let freq = 260.0 + 320.0 * sin(PI * u)
                phase += 2.0 * PI * freq / Float(sampleRate)
                let w = 0.75 * sin(phase) + 0.25 * (2.0 / PI) * asin(sin(phase))
                let v = clampI16(w * e * 4600.0)
                out.append(v)
                out.append(v)
            }
            jumpSound = out
        }
        if let s = jumpSound { playStereo(s) }
    }

    func playModernFall() {
        if !available || !enabled || !modernMode { return }
        if fallSound == nil {
            let dur: Float = 0.16
            let n = Int(Float(sampleRate) * dur)
            let env = Self.adsr(n, 0.01, 0.07)
            var phase: Float = 0
            var out: [Int16] = []
            out.reserveCapacity(n * 2)
            for (i, e) in env.enumerated() {
                let t = Float(i) / Float(sampleRate)
                let freq = 360.0 * exp(-t * 6.5)
                phase += 2.0 * PI * freq / Float(sampleRate)
                let v = clampI16(sin(phase) * e * 3200.0)
                out.append(v)
                out.append(v)
            }
            fallSound = out
        }
        if let s = fallSound { playStereo(s) }
    }

    func playJumpFallStep(_ dVal: UInt8) {
        if !available || !enabled || modernMode { return }
        playStereo(Self.beeperHalfcycles(32, max(dVal, 8), 13.0))
    }

    func playItemCollect() {
        if !available || !enabled || !modernMode { return }
        if itemChime == nil {
            let n = Int(Float(sampleRate) * 0.16)
            var out: [Int16] = []
            out.reserveCapacity(n * 2)
            for i in 0 ..< n {
                let t = Float(i) / Float(sampleRate)
                let c1 = sin(2.0 * PI * 1046.5 * t) * exp(-t * 22.0)
                var c2: Float = 0
                if t >= 0.045 {
                    let t2 = t - 0.045
                    c2 = sin(2.0 * PI * 1567.98 * t2) * exp(-t2 * 18.0)
                }
                out.append(clampI16((c1 + c2 * 0.85) * 5200.0))
                out.append(clampI16((c1 * 0.85 + c2) * 5200.0))
            }
            itemChime = out
        }
        if let s = itemChime { playStereo(s) }
    }

    func playDeathStep(_ attrVal: UInt8) {
        if !available || !enabled { return }
        if modernMode {
            let step = Int32(71 &- min(attrVal, 71))
            let freq = 440.0 * powi(0.84, step)
            let n = Int(Float(sampleRate) * 0.055)
            let env = Self.adsr(n, 0.003, 0.03)
            var out: [Int16] = []
            out.reserveCapacity(n * 2)
            for (i, e) in env.enumerated() {
                let t = Float(i) / Float(sampleRate)
                let (l1, r1) = Self.warmSample(freq, t, 1.01)
                let (l2, r2) = Self.warmSample(freq * 0.5, t, 0.99)
                out.append(clampI16((l1 + l2 * 0.6) * e * 5800.0))
                out.append(clampI16((r1 + r2 * 0.6) * e * 5800.0))
            }
            playStereo(out)
        } else {
            let dVal = ((attrVal ^ 0xFF) & 0x07) &* 8 | 0x07
            let cVal = 8 + 32 * Int(attrVal & 0x07)
            playStereo(Self.beeperHalfcycles(cVal, dVal, 13.0))
        }
    }

    func playAirTick(_ remainingAir: UInt8) {
        if !available || !enabled { return }
        if modernMode {
            let freq = 520.0 + Float(remainingAir & 0x3F) * 14.0
            let n = Int(Float(sampleRate) * 0.025)
            var out: [Int16] = []
            out.reserveCapacity(n * 2)
            for i in 0 ..< n {
                let t = Float(i) / Float(sampleRate)
                let v = clampI16(sin(2.0 * PI * freq * t) * exp(-t * 90.0) * 4200.0)
                out.append(v)
                out.append(v)
            }
            playStereo(out)
        } else {
            let dVal = 2 &* (63 &- (remainingAir & 0x3F))
            playStereo(Self.beeperHalfcycles(8, max(dVal, 4), 13.0))
        }
    }

    func playBootStep(_ dist: UInt8) {
        if !available || !enabled { return }
        if modernMode {
            let freq = 120.0 + (Float(dist) / 196.0) * 320.0
            let n = Int(Float(sampleRate) * 0.032)
            let env = Self.adsr(n, 0.002, 0.015)
            var out: [Int16] = []
            out.reserveCapacity(n * 2)
            for (i, e) in env.enumerated() {
                let t = Float(i) / Float(sampleRate)
                let (l, r) = Self.warmSample(freq, t, 1.005)
                out.append(clampI16(l * e * 4500.0))
                out.append(clampI16(r * e * 4500.0))
            }
            playStereo(out)
        } else {
            let eVal = 255 &- dist
            playStereo(Self.beeperHalfcycles(64, max(eVal, 8), 13.0))
        }
    }

    func playKongFallStep(_ yPx: UInt8) {
        if !available || !enabled { return }
        if modernMode {
            let freq = max(380.0 - Float(yPx) * 2.5, 85.0)
            let n = Int(Float(sampleRate) * 0.035)
            let env = Self.adsr(n, 0.002, 0.015)
            var out: [Int16] = []
            out.reserveCapacity(n * 2)
            for (i, e) in env.enumerated() {
                let t = Float(i) / Float(sampleRate)
                let (l, r) = Self.warmSample(freq, t, 1.008)
                out.append(clampI16(l * e * 4800.0))
                out.append(clampI16(r * e * 4800.0))
            }
            playStereo(out)
        } else {
            playStereo(Self.beeperHalfcycles(16, max(yPx, 4), 13.0))
        }
    }

    func playFinalFanfare() {
        if !available || !enabled { return }
        if modernMode {
            let notes: [(Float, Float)] = [(523.25, 0.14), (659.25, 0.14), (783.99, 0.14), (1046.50, 0.45)]
            var out: [Int16] = []
            for (freq, dur) in notes {
                let n = Int(Float(sampleRate) * dur)
                let env = Self.adsr(n, 0.01, 0.08)
                for (i, e) in env.enumerated() {
                    let t = Float(i) / Float(sampleRate)
                    let (l1, r1) = Self.warmSample(freq, t, 1.004)
                    let (l2, r2) = Self.warmSample(freq * 0.5, t, 0.996)
                    out.append(clampI16((l1 + l2 * 0.6) * e * 6000.0))
                    out.append(clampI16((r1 + r2 * 0.6) * e * 6000.0))
                }
            }
            playStereo(out)
        } else {
            var out: [Int16] = []
            for d in stride(from: 50, through: 1, by: -2) {
                out.append(contentsOf: Self.beeperHalfcycles(32, UInt8(truncatingIfNeeded: max(d * 3, 8)), 13.0))
            }
            playStereo(out)
        }
    }
}
