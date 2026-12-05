// One frame of the app: reads the keys, runs the game and draws the window, as the Rust
// version's eframe `ui` did once per repaint. From Rust/src/main.rs (v1.0).

import Foundation

/// One frame's input, with egui's rules: `presses` are key-press events this frame (not key
/// repeats), `keysDown` the keys held, `click` where the mouse button was let go after a press.
/// Keys are named as egui named them: "Left", "Right", "Up", "Down", "Space", "Enter",
/// "Escape", "A"-"Z", "0"-"9", "F1"-"F12".
public struct FrameInput {
    public var presses: [String] = []
    public var keysDown = Set<String>()
    public var shift = false
    public var hover: Pos2?
    public var click: Pos2?
    public init() {}
}

public final class GameScreen {
    public let game: ManicMinerGame
    private var specRGBA = [UInt8](repeating: 0, count: screenWidth * screenHeight * 4)
    private var specLoaded = false
    private var hiresLoaded = false
    private var titleLoaded = false
    private var logoLoaded = false
    private var titleWillyFrame: Int?
    private var lifeFrame: Int?

    /// The window title, set each frame.
    public private(set) var title = ""
    /// Called when F10 or its button asks for full screen on or off.
    public var onFullscreen: ((Bool) -> Void)?
    /// Called each frame with the window title.
    public var onTitle: ((String) -> Void)?

    public init(game: ManicMinerGame) { self.game = game }

    public static func readInput(_ i: FrameInput) -> (InputState, [Int]) {
        var inp = InputState()
        var fkeys: [Int] = []
        func down(_ k: String) -> Bool { i.keysDown.contains(k) }

        inp.left = down("Left") || down("Q") || down("E") || down("T") || down("U") || down("O") || down("5")
        inp.right = down("Right") || down("W") || down("R") || down("Y") || down("I") || down("P") || down("8")
        inp.jump = down("Space") || down("Up") || down("Z") || down("X") || down("C") || down("V") || down("B")
            || down("N") || down("M") || down("0") || down("7") || i.shift
        inp.enterOrSpace = down("Enter") || down("Space")
        inp.quitPressed = down("Escape") || (i.shift && down("Space"))
        inp.pauseToggle = down("P") || down("A") || down("S") || down("D") || down("F") || down("G")
        inp.musicToggle = down("H") || down("J") || down("K") || down("L")

        inp.key1 = down("1")
        inp.key2 = down("2")
        inp.key3 = down("3")
        inp.key4 = down("4")
        inp.key5 = down("5")
        inp.key6 = down("6")

        for key in i.presses {
            inp.anyKeyPressed = true
            if key.hasPrefix("F"), let n = Int(key.dropFirst()), (1 ... 12).contains(n) {
                fkeys.append(n)
            } else {
                inp.anyNonFkeyPressed = true
            }
            if key.count == 1, let d = key.first?.wholeNumberValue {
                inp.digitPressed = UInt8(d)
            }
        }
        return (inp, fkeys)
    }

    /// Runs and draws one frame in a window of size `avail`; `dt` is the time since the last frame.
    public func frame(_ input: FrameInput, _ painter: Painter, _ avail: FRect, _ dt0: Float) {
        let dt = min(dt0, 0.1)
        let (inp, fkeys) = Self.readInput(input)
        for f in fkeys where game.handleFunctionKey(f) { onFullscreen?(game.fullscreen) }

        game.update(dt, inp)

        let modeStr = game.hiresMode ? "Hi-Res Edition" : "ZX Spectrum 48K"
        title = game.state == .paused ? "Manic Miner (\(modeStr)) — PAUSED" : "Manic Miner — \(modeStr)"
        onTitle?(title)

        let vp = FRect(min: avail.min, max: Pos2(avail.right, max(avail.bottom - stripHeight, avail.top + 1.0)))
        let strip = FRect(min: Pos2(avail.left, vp.bottom), max: avail.max)

        // Border
        let bc = spectrumPalette[Int(game.display.borderColor & 7)]
        painter.rectFilled(vp, 0, Color32(bc))

        let scale = min(vp.width / Float(totalWidth), vp.height / Float(totalHeight))
        let sw = max(Float(screenWidth) * scale, 1.0)
        let sh = max(Float(screenHeight) * scale, 1.0)
        let ox = vp.left + (vp.width - sw) * 0.5
        let oy = vp.top + (vp.height - sh) * 0.5
        let scr = FRect.fromMinSize(Pos2(ox, oy), sw, sh)

        // The Spectrum screen
        game.display.renderRGBA(&specRGBA)
        if !specLoaded {
            painter.setTexture("spec_screen", screenWidth, screenHeight, specRGBA, linear: false)
            specLoaded = true
        }
        painter.setTexture("spec_screen", screenWidth, screenHeight, specRGBA, linear: false)
        painter.image("spec_screen", scr)

        if game.hiresMode {
            let cellW = sw / 32.0
            let cellH = sh / 24.0
            let fontPx = max(cellH * 0.82, 10.0)

            // The 1024x512 Hi-Res playfield
            if game.isHiresPlayfieldActive {
                game.renderHiresPlayfield()
                if !hiresLoaded {
                    painter.setTexture("hires_pf", 1024, 512, game.hiresCanvas, linear: true)
                    hiresLoaded = true
                }
                painter.setTexture("hires_pf", 1024, 512, game.hiresCanvas, linear: true)
                painter.image("hires_pf", FRect.fromMinSize(Pos2(ox, oy), sw, sh * (128.0 / 192.0)))

                // HD extra lives in row 21
                let lf = Int((game.musicNoteIdx >> 1) & 0x03)
                if let ws = game.hiresArt.getWilly(lf) {
                    if lifeFrame != lf {
                        painter.setTexture("life_willy", 64, 64, ws.data, linear: true)
                        lifeFrame = lf
                    }
                    let ly = oy + 21.0 * cellH
                    painter.rectFilled(FRect.fromMinSize(Pos2(ox, ly), sw, cellH * 2.0 + 2.0), 0, .black)
                    for i in 0 ..< min(Int(game.lives), 14) {
                        let lx = ox + Float(i * 2) * cellW
                        painter.image("life_willy", FRect.fromMinSize(Pos2(lx, ly), cellW * 2.0, cellH * 2.0))
                    }
                }
            }

            // Title screen: the Hi-Res picture over the top third
            if game.isTitleScreen {
                if !titleLoaded, let pic = game.hiresArt.getTitleScreenPicture() {
                    painter.setTexture("title_picture", pic.w, pic.h, pic.data, linear: true)
                    titleLoaded = true
                }
                if titleLoaded {
                    painter.image("title_picture", FRect.fromMinSize(Pos2(ox, oy), sw, sh * (64.0 / 192.0)))
                }

                // Middle third: the logo, PRESS ENTER and the piano keyboard
                if !logoLoaded, let logo = game.hiresArt.getTitleLogo() {
                    painter.setTexture("title_logo", logo.w, logo.h, logo.data, linear: true)
                    logoLoaded = true
                }
                if logoLoaded {
                    let third = sh * (64.0 / 192.0)
                    painter.image("title_logo", FRect.fromMinSize(Pos2(ox, oy + third), sw, third))
                    // Piano keys lit by the tune
                    for k in 0 ..< 32 {
                        let a = game.display.attrs[0x1E0 + k]
                        if a != 56 {
                            let (_, paper) = game.display.attrColors(a)
                            let kr = FRect.fromMinSize(Pos2(ox + Float(k) * cellW, oy + 15.0 * cellH), cellW * 30.0 / 32.0, cellH)
                            painter.rectFilled(kr, 0, Color32(paper, 190))
                        }
                    }
                    // HD Miner Willy in place of the Lo-Res one
                    let wf = game.titleWillyFrame & 7
                    if titleWillyFrame != wf, let ws = game.hiresArt.getWilly(wf) {
                        painter.setTexture("title_willy", 64, 64, ws.data, linear: true)
                        titleWillyFrame = wf
                    }
                    if titleWillyFrame != nil {
                        painter.image("title_willy", FRect.fromMinSize(Pos2(ox + 29.0 * cellW, oy + 9.0 * cellH), cellW * 2.0, cellH * 2.0))
                    }
                }
            }

            // Hi-Res text, in a real font (in key order, so later columns draw over earlier ones)
            for key in game.display.hiresTexts.keys.sorted() {
                let textStr = game.display.hiresTexts[key]!
                for (i, ch) in textStr.enumerated() {
                    let c = (key.col + i) & 0x1F
                    let r = key.row + ((key.col + i) >> 5)
                    if r >= 24 { continue }
                    let (ink, paper) = game.display.attrColors(game.display.attrs[r * 32 + c])
                    let rx = ox + Float(c) * cellW
                    let ry = oy + Float(r) * cellH
                    let cell = FRect.fromMinSize(Pos2(rx, ry), cellW + 0.5, cellH + 0.5)
                    painter.rectFilled(cell, 0, Color32(paper))
                    if ch != " " { painter.text(cell.center, .centerCenter, String(ch), fontPx, Color32(ink)) }
                }
            }

            // Smooth Hi-Res air bar
            if let frac = game.display.hiresAirFrac {
                let bx = ox + 4.0 * cellW
                let bw = 28.0 * cellW
                let (_, airPaper) = game.display.attrColors(game.display.attrs[17 * 32 + 4])
                painter.rectFilled(FRect.fromMinSize(Pos2(bx, oy + 17.0 * cellH), bw, cellH + 1.0), 0, Color32(airPaper))
                let by = oy + 17.0 * cellH + cellH * 0.22
                let bh = max(cellH * 0.56, 4.0)
                let rad = max(bh / 3.0, 2.0)
                painter.rectFilled(FRect.fromMinSize(Pos2(bx, by), bw, bh), rad, Color32(40, 0, 0))
                let fillW = bw * min(max(frac, 0.0), 1.0)
                if fillW > 0 {
                    let col = frac > 0.25 ? Color32.white : Color32(255, 220, 60)
                    painter.rectFilled(FRect.fromMinSize(Pos2(bx, by), fillW, bh), rad, col)
                }
            }
        }

        // Function key strip
        if let f = drawKeyStrip(painter, strip, game.statusMap(), hover: input.hover, click: input.click),
           game.handleFunctionKey(f) {
            onFullscreen?(game.fullscreen)
        }
    }
}
