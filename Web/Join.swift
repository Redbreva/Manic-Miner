import AppleShims
import BBCController
import ManicMinerCore

/// What the Mac's AppDelegate keeps between frames. Its frame loop, from main.swift, is the class AppDelegate made from this one.
class Player {
    let game: ManicMinerGame
    let screen: GameScreen
    let audio = MixerAudio()
    let painter = CGPainter()
    let controllerMonitor = BBCControllerMonitor()
    lazy var controllerSession = BBCControllerSession(monitor: controllerMonitor, allowedModes: [.keys, .joystick],
                                                      selectsControllerOnConnect: true)
    var prevPadStart = false
    var prevPadPause = false
    var onPad = false
    var startHeld = false
    var lastTime = 0.0

    var presses: [String] = []
    var keysDown = Set<String>()
    var shift = false
    var hover: Pos2?
    var click: Pos2?
    var mouseIsDown = false

    static let assets = URL(fileURLWithPath: "assets")
    static let data = GameData(contentsOf: URL(fileURLWithPath: "Original_Source/ManicMiner.bin"))!

    init() {
        game = ManicMinerGame(data: Self.data, hiresMode: UserDefaults.standard.bool(forKey: "hiresMode"), assetsDir: Self.assets, soundOutput: audio)
        screen = GameScreen(game: game)
        screen.onFullscreen = { _ in js_fullscreen() }
    }
}

func makeGame() -> PaintedGame { AppDelegate() }

/// What the Mac's GameView does.
extension AppDelegate: PaintedGame {
    func key(_ code: UInt16, down: Bool) {
        guard let name = Keys.names[code] else { return }
        if down { presses.append(name); keysDown.insert(name) } else { keysDown.remove(name) }
    }
    func modifiers(shift: Bool, control: Bool) { self.shift = shift }

    func mouse(_ kind: Int32, _ button: Int, _ p: CGPoint) {
        let at = Pos2(Float(p.x), Float(p.y))
        hover = kind == 3 ? nil : at
        guard button == 0 else { return }
        if kind == 1 { mouseIsDown = true }
        if kind == 2 {
            if mouseIsDown { click = at }
            mouseIsDown = false
        }
    }

    /// Pauses too, which the Mac game doesn't: a browser stops drawing a page that is out of sight.
    func leave() {
        keysDown.removeAll()
        shift = false
        if game.state == .playing { presses.append("F2") }
    }
    func fullscreen(_ on: Bool) { game.fullscreen = on }

    /// 1 to 0 steer, jump and type the cheat in play, as on the Spectrum. Everywhere else they are F1 to F10.
    var numberKeysInPlay: Int { game.state == .playing ? 10 : 0 }

    /// 3 is the cavern counting from 0, 8 Willy's height, 9 the air left, 10 whether the cheat is on, 11 the state, 12 a demo.
    func testState(_ which: Int32) -> Double {
        switch which {
        case 0: return Double(game.score)
        case 1: return Double(game.lives)
        case 2: return Double(game.cavernIdx + 1)
        case 3: return Double(game.cavernIdx)
        case 4:
            switch game.state {
            case .titleTune, .titleBanner: return 0
            case .gameOverBoot, .gameOverGlisten: return 3
            default: return 1
            }
        case 5: return game.hiresMode ? 0 : 2
        case 6: return game.state == .paused ? 1 : 0
        case 7: return Double((game.willyAttrOff & 31) * 8 + Int(game.willyFrame & 3) * 2)
        case 8: return Double(game.willyY2)
        case 9: return Double(game.remainingAir)
        case 10: return game.cheatActive ? 1 : 0
        case 11: return Double(game.state.rawValue)
        default: return game.isDemo ? 1 : 0
        }
    }

    /// 0 finishes the cavern, 1 puts Willy at a place (256 times the offset, and his height), 2 starts the cavern again, 3 goes to a
    /// cavern, counting from 0.
    func testSet(_ which: Int32, _ value: Int) {
        switch which {
        case 0: _ = ScriptPlayer("@0 complete").input(frame: 0, game: game)
        case 1: _ = ScriptPlayer("@0 willy \(value >> 8) \(value & 255)").input(frame: 0, game: game)
        case 2: _ = game.handleFunctionKey(9)
        default: while game.cavernIdx != value % 20 { _ = game.handleFunctionKey(6) }
        }
    }
}

// MARK: The Mac's proofs, run in the browser

/// Plays a key script from the inbox and shows its last frame, as the Mac's --snapshot does.
@_expose(wasm, "test_script") @_cdecl("test_script")
public func testScript(_ bytes: Int32, _ frames: Int32, _ hires: Int32, _ pw: Int32, _ ph: Int32) {
    let game = ManicMinerGame(data: Player.data, hiresMode: hires != 0, assetsDir: Player.assets, soundOutput: nil)
    let screen = GameScreen(game: game), painter = CGPainter(), player = ScriptPlayer(inboxText(bytes)), size = AppDelegate.design
    for n in 0..<Int(frames) {
        var (fr, win, dt) = player.input(frame: n, game: game)
        if n == Int(frames) - 1 { win = FRect(min: Pos2(0, 0), max: Pos2(Float(size.width), Float(size.height))) }
        canvas.begin(scaleX: Double(pw) / size.width, scaleY: Double(ph) / size.height)
        canvas.setFillColor(.black)
        canvas.fill(CGRect(origin: .zero, size: size))
        painter.ctx = canvas
        screen.frame(fr, painter, win, dt)
    }
    canvas.show()
}

/// Runs a key script as Tests/ManicMinerCoreTests does. Returns how many lines its log has, and leaves the log's hash in the inbox.
@_expose(wasm, "test_trace") @_cdecl("test_trace")
public func testTrace(_ bytes: Int32, _ frames: Int32, _ hires: Int32) -> Int32 {
    let lines = Trace.run(script: inboxText(bytes), frames: Int(frames), hires: hires != 0, data: Player.data, assetsDir: Player.assets)
    inbox.storeBytes(of: Trace.hash(lines), as: UInt64.self)
    return Int32(lines.count)
}
