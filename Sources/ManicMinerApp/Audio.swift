// Sound output: each sound the game makes (16-bit stereo at 44.1 kHz) is mixed with any still
// playing, as the Rust version's rodio output did.

import AVFoundation
import ManicMinerCore
import os

final class MixerAudio: SoundOutput {
    private struct Voice { var samples: [Float]; var pos: Int }
    private let engine = AVAudioEngine()
    private let voices = OSAllocatedUnfairLock(initialState: [Voice]())
    private var running = false

    init() {
        let format = AVAudioFormat(standardFormatWithSampleRate: 44100, channels: 2)!
        let voices = self.voices
        let node = AVAudioSourceNode(format: format) { _, _, frameCount, ablPointer in
            let abl = UnsafeMutableAudioBufferListPointer(ablPointer)
            let n = Int(frameCount)
            guard abl.count >= 2,
                  let l = abl[0].mData?.assumingMemoryBound(to: Float.self),
                  let r = abl[1].mData?.assumingMemoryBound(to: Float.self) else { return noErr }
            for i in 0 ..< n { l[i] = 0; r[i] = 0 }
            voices.withLock { vs in
                for v in vs.indices {
                    let s = vs[v].samples
                    var p = vs[v].pos
                    var i = 0
                    while i < n && p + 1 < s.count {
                        l[i] += s[p]
                        r[i] += s[p + 1]
                        p += 2
                        i += 1
                    }
                    vs[v].pos = p
                }
                vs.removeAll { $0.pos + 1 >= $0.samples.count }
            }
            for i in 0 ..< n {
                l[i] = max(-1, min(1, l[i]))
                r[i] = max(-1, min(1, r[i]))
            }
            return noErr
        }
        engine.attach(node)
        engine.connect(node, to: engine.mainMixerNode, format: format)
        do {
            try engine.start()
            running = true
        } catch {
            running = false
        }
    }

    func play(_ samples: [Int16]) {
        guard running, !samples.isEmpty else { return }
        let f = samples.map { Float($0) / 32768 }
        voices.withLock { $0.append(Voice(samples: f, pos: 0)) }
    }
}
