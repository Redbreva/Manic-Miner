// Manic Miner for macOS: the window, the frame loop, the keys and the mouse. Each repaint runs one
// frame of GameScreen, as the Rust version's eframe app did.
//
//   ManicMinerApp                                  play
//   ManicMinerApp --snapshot SCRIPT FRAMES OUT.png [orig]
//                                                  play a key script (see Trace.swift) without a
//                                                  window and save the last frame at twice the size

import AppKit
import BBCAppShell
import BBCController
import GameController
import ManicMinerCore
import QuartzCore

/// ManicMiner.bin and the assets folder: in the app's Resources, or (run unbundled) in the
/// current folder's Original_Source and assets.
enum Resources {
    static var base: URL {
        if let r = Bundle.main.resourceURL, FileManager.default.fileExists(atPath: r.appendingPathComponent("ManicMiner.bin").path) {
            return r
        }
        return URL(fileURLWithPath: FileManager.default.currentDirectoryPath)
    }

    static func gameData() -> GameData? {
        GameData(contentsOf: base.appendingPathComponent("ManicMiner.bin"))
            ?? GameData(contentsOf: base.appendingPathComponent("Original_Source/ManicMiner.bin"))
    }

    static var assets: URL { base.appendingPathComponent("assets") }
}

/// Mac key codes to the key names egui gave the Rust version (letters and digits by their place
/// on the keyboard).
enum Keys {
    static let names: [UInt16: String] = [
        0: "A", 11: "B", 8: "C", 2: "D", 14: "E", 3: "F", 5: "G", 4: "H", 34: "I", 38: "J", 40: "K", 37: "L", 46: "M",
        45: "N", 31: "O", 35: "P", 12: "Q", 15: "R", 1: "S", 17: "T", 32: "U", 9: "V", 13: "W", 7: "X", 16: "Y", 6: "Z",
        29: "0", 18: "1", 19: "2", 20: "3", 21: "4", 23: "5", 22: "6", 26: "7", 28: "8", 25: "9",
        82: "0", 83: "1", 84: "2", 85: "3", 86: "4", 87: "5", 88: "6", 89: "7", 91: "8", 92: "9",
        123: "Left", 124: "Right", 125: "Down", 126: "Up", 49: "Space", 36: "Enter", 76: "Enter", 53: "Escape",
        48: "Tab", 51: "Backspace", 117: "Delete", 115: "Home", 119: "End", 116: "PageUp", 121: "PageDown",
        27: "Minus", 24: "Equals", 33: "OpenBracket", 30: "CloseBracket", 41: "Semicolon", 39: "Quote",
        43: "Comma", 47: "Period", 44: "Slash", 42: "Backslash", 50: "Backtick",
        122: "F1", 120: "F2", 99: "F3", 118: "F4", 96: "F5", 97: "F6", 98: "F7", 100: "F8", 101: "F9", 109: "F10",
        103: "F11", 111: "F12",
    ]
}

final class GameView: NSView {
    weak var app: AppDelegate?

    override var isFlipped: Bool { true }
    override var acceptsFirstResponder: Bool { true }
    override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }

    override func draw(_ dirtyRect: NSRect) {
        guard let app, let ctx = NSGraphicsContext.current?.cgContext else { return }
        app.drawFrame(ctx, bounds.size)
    }

    override func updateTrackingAreas() {
        super.updateTrackingAreas()
        for t in trackingAreas { removeTrackingArea(t) }
        addTrackingArea(NSTrackingArea(rect: bounds, options: [.mouseMoved, .activeInKeyWindow, .inVisibleRect, .mouseEnteredAndExited],
                                       owner: self, userInfo: nil))
    }

    override func keyDown(with event: NSEvent) {
        if event.modifierFlags.contains(.command) { super.keyDown(with: event); return }
        guard let name = Keys.names[event.keyCode] else { return }
        if !event.isARepeat { app?.presses.append(name) }
        app?.keysDown.insert(name)
    }

    override func keyUp(with event: NSEvent) {
        if let name = Keys.names[event.keyCode] { app?.keysDown.remove(name) }
    }

    override func flagsChanged(with event: NSEvent) { app?.shift = event.modifierFlags.contains(.shift) }

    private func point(_ e: NSEvent) -> Pos2 {
        let p = convert(e.locationInWindow, from: nil)
        return Pos2(Float(p.x), Float(p.y))
    }

    override func mouseMoved(with event: NSEvent) { app?.hover = point(event) }
    override func mouseDragged(with event: NSEvent) { app?.hover = point(event) }
    override func mouseExited(with event: NSEvent) { app?.hover = nil }
    override func mouseDown(with event: NSEvent) { app?.hover = point(event); app?.mouseIsDown = true }
    override func mouseUp(with event: NSEvent) {
        let p = point(event)
        app?.hover = p
        if app?.mouseIsDown == true { app?.click = p }
        app?.mouseIsDown = false
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate {
    var window: NSWindow!
    var view: GameView!
    let game: ManicMinerGame
    let screen: GameScreen
    let audio = MixerAudio()
    let painter = CGPainter()
    let controllerMonitor = BBCControllerMonitor()
    lazy var controllerSession = BBCControllerSession(monitor: controllerMonitor, allowedModes: [.keys, .joystick],
                                                      selectsControllerOnConnect: true)
    private var prevPadStart = false
    private var prevPadPause = false
    /// Whether Willy was last moved by the controller, which rumbles only then.
    private var onPad = false
    /// The Space, Return or button that started the game must be let go before Willy jumps.
    private var startHeld = false
    private var displayLink: CADisplayLink?
    private var lastTime: CFTimeInterval = 0

    var presses: [String] = []
    var keysDown = Set<String>()
    var shift = false
    var hover: Pos2?
    var click: Pos2?
    var mouseIsDown = false

    init(data: GameData) {
        // Classic the first time the game is run, then the display last chosen
        game = ManicMinerGame(data: data, hiresMode: UserDefaults.standard.bool(forKey: "hiresMode"), assetsDir: Resources.assets, soundOutput: audio)
        screen = GameScreen(game: game)
        super.init()
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        buildMenu()
        // The collection's standard frame: a 1024 x 768 picture over the 64-high key strip
        window = BBCAppShell.makeWindow(BBCWindowConfig(title: "Manic Miner"), delegate: self)

        view = GameView(frame: NSRect(origin: .zero, size: window.contentLayoutRect.size))
        view.app = self
        view.autoresizingMask = [.width, .height]
        window.contentView = view
        window.makeKeyAndOrderFront(nil)
        window.makeFirstResponder(view)

        screen.onTitle = { [weak self] t in
            let clean = t.contains("PAUSED") ? "Manic Miner (Paused)" : "Manic Miner"
            if self?.window.title != clean { self?.window.title = clean }
        }
        screen.onFullscreen = { [weak self] on in
            guard let w = self?.window else { return }
            if w.styleMask.contains(.fullScreen) != on { w.toggleFullScreen(nil) }
        }

        let link = view.displayLink(target: self, selector: #selector(tick(_:)))
        link.add(to: .main, forMode: .common)
        displayLink = link
        NSApp.activate(ignoringOtherApps: true)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    /// Keys held when the app loses focus would otherwise stay down.
    func applicationDidResignActive(_ notification: Notification) {
        keysDown.removeAll()
        shift = false
    }

    // The game's full-screen setting follows the window when it is changed with the green button.
    func windowDidEnterFullScreen(_ notification: Notification) { game.fullscreen = true }
    func windowDidExitFullScreen(_ notification: Notification) { game.fullscreen = false }

    private func buildMenu() {
        let main = NSMenu()
        let appItem = NSMenuItem()
        main.addItem(appItem)
        let appMenu = NSMenu()
        appMenu.addItem(withTitle: "About Manic Miner", action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent: "")
        appMenu.addItem(.separator())
        appMenu.addItem(withTitle: "Hide Manic Miner", action: #selector(NSApplication.hide(_:)), keyEquivalent: "h")
        appMenu.addItem(.separator())
        appMenu.addItem(withTitle: "Quit Manic Miner", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appItem.submenu = appMenu

        let gameItem = NSMenuItem()
        main.addItem(gameItem)
        let gameMenu = NSMenu(title: "Game")
        gameMenu.addItem(withTitle: "Pause / Resume (F2)", action: #selector(menuPause), keyEquivalent: "p")
        gameMenu.addItem(withTitle: "Return to Title (Esc)", action: #selector(menuTitle), keyEquivalent: "")
        gameItem.submenu = gameMenu

        let viewItem = NSMenuItem()
        main.addItem(viewItem)
        let viewMenu = NSMenu(title: "View")
        let fs = viewMenu.addItem(withTitle: "Toggle Full Screen", action: #selector(menuFullScreen), keyEquivalent: "f")
        fs.keyEquivalentModifierMask = [.command, .control]
        viewItem.submenu = viewMenu
        NSApp.mainMenu = main
    }

    @objc func menuPause() { presses.append("F2") }
    @objc func menuTitle() { presses.append("Escape") }
    @objc func menuFullScreen() { window.toggleFullScreen(nil) }

    @objc func tick(_ link: CADisplayLink) { view.needsDisplay = true }

    /// The size the picture and key strip are laid out at: the shape of the standard 1024 x 832 frame,
    /// with the strip 54 high. Everything, the key labels too, is then scaled to the window.
    static let design = CGSize(width: 864, height: 702)

    /// Where the design sits in a view of `size`: its scale and top left corner, with black bars round it.
    private static func fit(_ size: CGSize) -> (scale: CGFloat, x: CGFloat, y: CGFloat) {
        let s = max(min(size.width / design.width, size.height / design.height), 0.05)
        return (s, (size.width - design.width * s) / 2, (size.height - design.height * s) / 2)
    }

    /// One frame: the input since the last one, the game, and the drawing.
    func drawFrame(_ ctx: CGContext, _ size: CGSize) {
        let now = CACurrentMediaTime()
        let dt = lastTime == 0 ? Float(1.0 / 60.0) : Float(now - lastTime)
        lastTime = now

        var fr = FrameInput()
        fr.presses = presses
        fr.keysDown = keysDown
        fr.shift = shift
        let f = Self.fit(size)
        func toDesign(_ p: Pos2) -> Pos2 { Pos2((p.x - Float(f.x)) / Float(f.scale), (p.y - Float(f.y)) / Float(f.scale)) }
        fr.hover = hover.map(toDesign)
        fr.click = click.map(toDesign)
        presses = []
        click = nil

        if !fr.presses.isEmpty { onPad = false }
        controllerMonitor.refreshController()
        let ctrlTick = controllerSession.tick(
            dt: Double(dt),
            isPlaying: game.state == .playing,
            isPaused: game.state == .paused,
            allowBatteryPopup: game.state == .playing || game.state == .paused
        )
        if ctrlTick.shouldAutoPause && game.state == .playing {
            fr.presses.append("F2")
        }
        if !fr.presses.isEmpty && game.state == .paused {
            controllerSession.clearPauseBanner()
        }
        if let pad = controllerMonitor.extendedGamepad {
            if pad.dpad.left.isPressed || pad.leftThumbstick.xAxis.value < -0.35 {
                fr.keysDown.insert("Left")
                onPad = true
            }
            if pad.dpad.right.isPressed || pad.leftThumbstick.xAxis.value > 0.35 {
                fr.keysDown.insert("Right")
                onPad = true
            }
            let startNow = pad.buttonA.isPressed || pad.buttonX.isPressed || pad.rightShoulder.isPressed || pad.rightTrigger.value > 0.3
            if startNow {
                onPad = true
                fr.keysDown.insert("Space")
                if !prevPadStart {
                    fr.presses.append("Space")
                    controllerSession.clearPauseBanner()
                }
            }
            prevPadStart = startNow
            let pauseNow = pad.buttonMenu.isPressed
            if pauseNow && !prevPadPause {
                fr.presses.append("F2")
                controllerSession.clearPauseBanner()
            }
            prevPadPause = pauseNow
        } else {
            prevPadStart = false
            prevPadPause = false
        }

        if startHeld, fr.keysDown.isDisjoint(with: ["Space", "Enter"]) { startHeld = false }
        if startHeld { fr.keysDown.subtract(["Space", "Enter"]) }
        let onTitle = game.state == .titleTune || game.state == .titleBanner

        ctx.setFillColor(.black)
        ctx.fill(CGRect(origin: .zero, size: size))
        ctx.saveGState()
        ctx.translateBy(x: f.x, y: f.y)
        ctx.scaleBy(x: f.scale, y: f.scale)
        ctx.clip(to: CGRect(origin: .zero, size: Self.design))
        painter.ctx = ctx
        let wasHires = game.hiresMode
        screen.frame(fr, painter, FRect(min: Pos2(0, 0), max: Pos2(Float(Self.design.width), Float(Self.design.height))), dt)
        painter.ctx = nil
        ctx.restoreGState()
        if let jolt = game.takeJolt(), onPad { rumble(jolt) }
        if onTitle, game.state == .playing { startHeld = true }
        if game.hiresMode != wasHires { UserDefaults.standard.set(game.hiresMode, forKey: "hiresMode") }

        drawControllerOverlays(ctx, size: size)
    }

    private func rumble(_ jolt: Jolt) {
        func play(_ strength: Float, _ sharpness: Float, _ seconds: Double) {
            controllerMonitor.playRumble(impactIntensity: strength, impactSharpness: 0.8, continuousIntensity: strength * 0.8,
                                         continuousSharpness: sharpness, duration: seconds, decayTail: true)
        }
        switch jolt {
        case .crumbling: controllerMonitor.playKick(intensity: 0.22, sharpness: 0.3)
        case .gaveWay: controllerMonitor.playKick(intensity: 0.5, sharpness: 0.4)
        case .landing(let hard): play(0.4 + 0.3 * hard, 0.4, 0.12)
        case .kongFalls: play(0.45, 0.2, 1.3)
        case .kongLands: play(0.9, 0.3, 0.35)
        case .death: play(0.95, 0.3, 0.45)
        case .boot: play(1, 0.2, 0.6)
        }
    }

    private func drawControllerOverlays(_ ctx: CGContext, size: CGSize) {
        if controllerSession.showLowBatteryBanner {
            drawPill(ctx, size: size, y: 14, text: "CONTROLLER BATTERY LOW: \(controllerSession.lowBatteryToastPercent)%",
                     bg: NSColor(calibratedRed: 0.24, green: 0.09, blue: 0.03, alpha: 0.94),
                     fg: NSColor(calibratedRed: 1.0, green: 0.80, blue: 0.28, alpha: 1))
        } else if game.state == .paused && controllerSession.pauseBanner != .none {
            let batterySuffix = controllerMonitor.battery.map { "  (JOYSTICK \($0.percent)%)" } ?? ""
            let msg: String
            let fg: NSColor
            switch controllerSession.pauseBanner {
            case .disconnected:
                msg = "CONTROLLER DISCONNECTED - PRESS SPACE / RECONNECT"
                fg = NSColor(calibratedRed: 1.0, green: 0.42, blue: 0.28, alpha: 1)
            case .reconnected:
                msg = "CONTROLLER RECONNECTED - PRESS SPACE / MENU\(batterySuffix)"
                fg = NSColor(calibratedRed: 0.45, green: 0.96, blue: 0.44, alpha: 1)
            case .none:
                return
            }
            drawPill(ctx, size: size, y: 14, text: msg,
                     bg: NSColor(calibratedRed: 0.05, green: 0.07, blue: 0.11, alpha: 0.92),
                     fg: fg)
        }
    }

    private func drawPill(_ ctx: CGContext, size: CGSize, y: CGFloat, text: String, bg: NSColor, fg: NSColor) {
        let font = NSFont.monospacedSystemFont(ofSize: 13, weight: .bold)
        let attrs: [NSAttributedString.Key: Any] = [.font: font, .foregroundColor: fg]
        let attrStr = NSAttributedString(string: text, attributes: attrs)
        let tSize = attrStr.size()
        let pw = min(size.width - 24, tSize.width + 28)
        let ph: CGFloat = 28
        let rect = CGRect(x: (size.width - pw) / 2, y: y, width: pw, height: ph)
        ctx.saveGState()
        let path = CGPath(roundedRect: rect, cornerWidth: 6, cornerHeight: 6, transform: nil)
        ctx.addPath(path)
        ctx.setFillColor(bg.cgColor)
        ctx.fillPath()
        ctx.addPath(path)
        ctx.setStrokeColor(fg.withAlphaComponent(0.7).cgColor)
        ctx.setLineWidth(1.5)
        ctx.strokePath()
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current = NSGraphicsContext(cgContext: ctx, flipped: true)
        attrStr.draw(at: CGPoint(x: rect.midX - tSize.width / 2, y: rect.midY - tSize.height / 2))
        NSGraphicsContext.restoreGraphicsState()
        ctx.restoreGState()
    }
}

// MARK: - Snapshot

enum Snapshot {
    static func run(script path: String, frames: Int, out: String, hires: Bool, data: GameData) {
        guard let script = try? String(contentsOfFile: path, encoding: .utf8) else {
            FileHandle.standardError.write("cannot read \(path)\n".data(using: .utf8)!)
            exit(1)
        }
        let game = ManicMinerGame(data: data, hiresMode: hires, assetsDir: Resources.assets, soundOutput: nil)
        let screen = GameScreen(game: game)
        let painter = CGPainter()
        let player = ScriptPlayer(script)
        let scale: CGFloat = 2
        var ctx: CGContext?
        for n in 0 ..< frames {
            var (fr, win, dt) = player.input(frame: n, game: game)
            // The picture saved is the last frame, in the shape of the app's window
            if n == frames - 1 { win = FRect(min: Pos2(0, 0), max: Pos2(Float(AppDelegate.design.width), Float(AppDelegate.design.height))) }
            let w = Int(CGFloat(win.width) * scale), h = Int(CGFloat(win.height) * scale)
            if ctx?.width != w || ctx?.height != h {
                ctx = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0,
                                space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)
                ctx?.translateBy(x: 0, y: CGFloat(h))
                ctx?.scaleBy(x: scale, y: -scale)
            }
            ctx?.setFillColor(CGColor(gray: 0, alpha: 1))
            ctx?.fill(CGRect(x: 0, y: 0, width: CGFloat(win.width), height: CGFloat(win.height)))
            painter.ctx = ctx
            screen.frame(fr, painter, win, dt)
        }
        guard let img = ctx?.makeImage(), let dest = CGImageDestinationCreateWithURL(URL(fileURLWithPath: out) as CFURL, "public.png" as CFString, 1, nil) else {
            exit(1)
        }
        CGImageDestinationAddImage(dest, img, nil)
        CGImageDestinationFinalize(dest)
    }
}

// MARK: - Entry

guard let data = Resources.gameData() else {
    FileHandle.standardError.write("ManicMiner.bin not found\n".data(using: .utf8)!)
    exit(1)
}
let args = CommandLine.arguments
if let i = args.firstIndex(of: "--snapshot"), i + 3 < args.count, let frames = Int(args[i + 2]) {
    Snapshot.run(script: args[i + 1], frames: frames, out: args[i + 3], hires: !(i + 4 < args.count && args[i + 4] == "orig"), data: data)
    exit(0)
}

let app = NSApplication.shared
app.setActivationPolicy(.regular)
let delegate = AppDelegate(data: data)
app.delegate = delegate
app.run()
