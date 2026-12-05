// The proof log: runs a key script frame by frame and writes the game's state, every drawing
// call, every texture upload and every sound in the same format as the Rust v1.0 trace harness,
// so the two logs can be compared byte for byte.
//
// Script lines: "@N command args" runs at frame N (before it is drawn). Commands:
//   down KEY / up KEY   press / let go of a key      tap KEY   press it for this frame only
//   shift 0|1           hold or let go of Shift      move X Y  move the mouse
//   click X Y           click at X Y                 dt S      seconds per frame from now on
//   win W H             window size in points
//   complete            finish the cavern now (as walking into the open portal does)
//   willy OFF Y2        put Willy at attribute offset OFF (row * 32 + column), height Y2
// Anything after # is a comment.

import Foundation

public func fnv1a(_ bytes: [UInt8]) -> UInt64 {
    var h: UInt64 = 0xcbf29ce484222325
    bytes.withUnsafeBufferPointer { b in
        for x in b {
            h ^= UInt64(x)
            h = h &* 0x100000001b3
        }
    }
    return h
}

func fnv1aI16(_ s: [Int16]) -> UInt64 {
    var h: UInt64 = 0xcbf29ce484222325
    for v in s {
        let u = UInt16(bitPattern: v)
        for b in [UInt8(u & 0xFF), UInt8(u >> 8)] {
            h ^= UInt64(b)
            h = h &* 0x100000001b3
        }
    }
    return h
}

private func hex64(_ v: UInt64) -> String {
    let s = String(v, radix: 16)
    return String(repeating: "0", count: 16 - s.count) + s
}

private func fbits(_ v: Float) -> String {
    let s = String(v.bitPattern, radix: 16)
    return String(repeating: "0", count: 8 - s.count) + s
}

private func hex2(_ v: UInt8) -> String { v < 16 ? "0" + String(v, radix: 16) : String(v, radix: 16) }
private func col(_ c: Color32) -> String { hex2(c.r) + hex2(c.g) + hex2(c.b) + hex2(c.a) }
private func rect(_ r: FRect) -> String { "\(fbits(r.min.x)) \(fbits(r.min.y)) \(fbits(r.max.x)) \(fbits(r.max.y))" }

public final class TraceLog {
    public var lines: [String] = []
    public init() {}
    func log(_ s: String) { lines.append(s) }
}

final class TracePainter: Painter {
    let out: TraceLog
    init(_ out: TraceLog) { self.out = out }
    func rectFilled(_ r: FRect, _ rounding: Float, _ c: Color32) { out.log("R \(rect(r)) \(fbits(rounding)) \(col(c))") }
    func lineSegment(_ a: Pos2, _ b: Pos2, _ width: Float, _ c: Color32) {
        out.log("L \(fbits(a.x)) \(fbits(a.y)) \(fbits(b.x)) \(fbits(b.y)) \(fbits(width)) \(col(c))")
    }
    func text(_ p: Pos2, _ align: Align2, _ s: String, _ size: Float, _ c: Color32) {
        out.log("X \(fbits(p.x)) \(fbits(p.y)) \(align.rawValue) \(fbits(size)) \(col(c)) \(s)")
    }
    func setTexture(_ name: String, _ w: Int, _ h: Int, _ rgba: [UInt8], linear: Bool) {
        out.log("T \(name) \(w)x\(h) \(linear ? "L" : "N") \(hex64(fnv1a(rgba)))")
    }
    func image(_ name: String, _ r: FRect) { out.log("I \(name) \(rect(r))") }
}

final class TraceSound: SoundOutput {
    let out: TraceLog
    init(_ out: TraceLog) { self.out = out }
    func play(_ samples: [Int16]) { out.log("S \(samples.count) \(hex64(fnv1aI16(samples)))") }
}

public enum Trace {
    static func stateLine(_ g: ManicMinerGame) -> String {
        "G \(g.state.rawValue) cav=\(g.cavernIdx) sc=\(g.score) hi=\(g.highScore) lives=\(g.lives) air=\(g.remainingAir) "
            + "clk=\(g.gameClock) wy=\(g.willyY2) wf=\(g.willyFrame) wfl=\(g.willyFlags) ab=\(g.airborne) "
            + "wo=\(g.willyAttrOff) jc=\(g.jumpCounter) demo=\(g.isDemo) mus=\(g.musicEnabled) snd=\(g.audio.enabled) "
            + "hr=\(g.hiresMode) cheat=\(g.cheatActive) spd=\(fbits(g.speedMult)) pix=\(hex64(fnv1a(g.display.pixels))) "
            + "att=\(hex64(fnv1a(g.display.attrs))) bord=\(g.display.borderColor)"
    }

    /// Runs `script` for `frames` frames and returns the log lines.
    public static func run(script: String, frames: Int, hires: Bool, data: GameData, assetsDir: URL?) -> [String] {
        let out = TraceLog()
        let sound = TraceSound(out)
        let painter = TracePainter(out)
        let game = ManicMinerGame(data: data, hiresMode: hires, assetsDir: assetsDir, soundOutput: sound)
        let screen = GameScreen(game: game)
        screen.onTitle = { out.log("TITLE \($0)") }
        screen.onFullscreen = { out.log("FULLSCREEN \($0)") }
        let player = ScriptPlayer(script)
        for n in 0 ..< frames {
            let (fr, win, dt) = player.input(frame: n, game: game)
            out.log("F \(n)")
            screen.frame(fr, painter, win, dt)
            out.log(stateLine(game))
        }
        return out.lines
    }

    /// FNV-1a 64 of the lines, each followed by a newline (the hash of the log file).
    public static func hash(_ lines: [String]) -> UInt64 {
        var h: UInt64 = 0xcbf29ce484222325
        for l in lines {
            for b in l.utf8 {
                h ^= UInt64(b)
                h = h &* 0x100000001b3
            }
            h ^= 10
            h = h &* 0x100000001b3
        }
        return h
    }
}

/// Plays a key script (the commands above) one frame at a time.
public final class ScriptPlayer {
    private var cmds: [Int: [[String]]] = [:]
    private var win: (Float, Float) = (816, 678)
    private var dt: Float = 1.0 / 60.0
    private var keysDown = Set<String>()
    private var shift = false
    private var hover: Pos2?
    private var releaseAfter: [String] = []

    public init(_ script: String) {
        for raw in script.split(separator: "\n", omittingEmptySubsequences: false) {
            let line = raw.split(separator: "#", maxSplits: 1, omittingEmptySubsequences: false).first.map(String.init)?
                .trimmingCharacters(in: .whitespaces) ?? ""
            if line.isEmpty { continue }
            var parts = line.split(separator: " ", omittingEmptySubsequences: true).map(String.init)
            let at = Int(parts.removeFirst().dropFirst())!
            cmds[at, default: []].append(parts)
        }
    }

    /// The input, window rectangle and frame time for frame `n` (frames must be asked for in order).
    public func input(frame n: Int, game: ManicMinerGame) -> (FrameInput, FRect, Float) {
        for k in releaseAfter { keysDown.remove(k) }
        releaseAfter = []
        var fr = FrameInput()
        for c in cmds[n] ?? [] {
            switch c[0] {
            case "down": fr.presses.append(c[1]); keysDown.insert(c[1])
            case "up": keysDown.remove(c[1])
            case "tap": fr.presses.append(c[1]); keysDown.insert(c[1]); releaseAfter.append(c[1])
            case "shift": shift = c[1] == "1"
            case "move": hover = Pos2(Float(c[1])!, Float(c[2])!)
            case "click":
                let p = Pos2(Float(c[1])!, Float(c[2])!)
                hover = p
                fr.click = p
            case "dt": dt = Float(c[1])!
            case "complete": game.traceComplete()
            case "willy": game.tracePlaceWilly(Int(c[1])!, UInt8(c[2])!)
            case "win": win = (Float(c[1])!, Float(c[2])!)
            default: fatalError("unknown command \(c[0])")
            }
        }
        fr.keysDown = keysDown
        fr.shift = shift
        fr.hover = hover
        return (fr, FRect(min: Pos2(0, 0), max: Pos2(win.0, win.1)), dt)
    }
}
