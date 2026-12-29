// The game: the title screen, the 20 caverns, Willy, the guardians and the Hi-Res playfield.
// From Rust/src/game.rs (v1.0). Arithmetic on bytes wraps, as it did in the Rust release build.

import Foundation

private let dirMovTable: [UInt8] = [
    0, 1, 0, 1, // no input
    1, 3, 1, 3, // left
    2, 0, 2, 0, // right
    0, 1, 2, 3, // both
]

public enum GameState: Int {
    case titleTune, titleBanner, playing, paused, dying
    case cavernCompleteFanfare, cavernCompleteCycle, cavernCompleteAir
    case gameOverBoot, gameOverGlisten
}

/// Something to be felt through the controller as well as seen. The game only notes these: nothing in it depends on them.
public enum Jolt: Equatable {
    /// The floor crumbling under Willy, and the last of it going
    case crumbling, gaveWay
    /// Landing after a long fall, 0 for the shortest that counts to 1 for the longest he can survive
    case landing(Float)
    case kongFalls, kongLands
    case death
    /// The boot coming down at the end of the game
    case boot

    /// Which is felt when two come at once
    var rank: Int {
        switch self {
        case .crumbling: return 0
        case .gaveWay: return 1
        case .landing: return 2
        case .kongFalls: return 3
        case .kongLands: return 4
        case .death: return 5
        case .boot: return 6
        }
    }
}

public struct InputState {
    public var left = false, right = false, jump = false
    public var enterOrSpace = false
    public var anyKeyPressed = false, anyNonFkeyPressed = false
    public var quitPressed = false, pauseToggle = false, musicToggle = false
    public var digitPressed: UInt8?
    public var key6 = false, key1 = false, key2 = false, key3 = false, key4 = false, key5 = false
    public init() {}
}

private struct ItemDef {
    var attr: UInt8
    var attrOff: Int
    var row: Int
    var col: Int
}

private struct HGuardian {
    var attrSpeed: UInt8
    var attrOff: Int
    var frame: UInt8
    var leftCol: UInt8
    var rightCol: UInt8
}

private struct VGuardian {
    var attr: UInt8
    var frame: UInt8
    var yPx: Int32
    var col: Int
    var dy: Int32
    var minY: Int32
    var maxY: Int32
}

private let tileNames = ["", "FLOOR", "CRUMB", "WALL", "CONV", "NAST1", "NAST2", "EXTRA"]

public final class ManicMinerGame {
    let data: GameData
    public let display: SpectrumDisplay
    public let audio: SpectrumAudio
    public let hiresArt: HiResArtBank
    public var hiresCanvas = [UInt8](repeating: 0, count: 1024 * 512 * 4)

    public internal(set) var state: GameState = .titleTune
    public internal(set) var highScore: UInt32 = 0
    public internal(set) var score: UInt32 = 0
    public internal(set) var lives: UInt8 = 2
    public internal(set) var cavernIdx = 0
    public internal(set) var isDemo = false
    var demoTimer: Int32 = 0
    public internal(set) var musicEnabled = true
    public internal(set) var musicNoteIdx: UInt8 = 0
    var screenFlashCounter: UInt8 = 0
    var cheatProgress = 0
    public internal(set) var cheatActive = false

    // Title screen
    private var titleTune: [(UInt8, UInt8, UInt8)]
    private var tuneIdx = 0
    private var tuneTimer: Float = 0
    private var activePianoKeys: [Int] = []
    private var bannerIdx = 0
    public internal(set) var titleWillyFrame = 1
    private var bannerTimer: Float = 0

    // Cavern buffers
    var emptyAttr = [UInt8](repeating: 0, count: 512)
    var emptyScreen = [UInt8](repeating: 0, count: 4096)
    var attrBuf = [UInt8](repeating: 0, count: 512)
    var screenBuf = [UInt8](repeating: 0, count: 4096)

    var cavernName = ""
    var tileAttrs = [UInt8](repeating: 0, count: 8)
    var tilePixels = [[UInt8]](repeating: [UInt8](repeating: 0, count: 8), count: 8)

    public internal(set) var willyY2: UInt8 = 0
    public internal(set) var willyFrame: UInt8 = 0
    public internal(set) var willyFlags: UInt8 = 0
    public internal(set) var airborne: UInt8 = 0
    public internal(set) var willyAttrOff = 0
    public internal(set) var jumpCounter: UInt8 = 0
    private var hiresWillyTurnTicks: UInt8 = 0

    var conveyorDir: UInt8 = 0
    var conveyorRow = 0
    var conveyorCol = 0
    var conveyorLen = 0

    var borderColor: UInt8 = 0
    var attrLastItem: UInt8 = 0
    private var items: [ItemDef] = []
    private var itemGraphic = [UInt8](repeating: 0, count: 8)

    var portalAttr: UInt8 = 0
    private var portalGraphic = [UInt8](repeating: 0, count: 32)
    private var portalAttrOff = 0
    var portalCol = 0
    var portalY = 0

    public internal(set) var remainingAir: UInt8 = 63
    public internal(set) var gameClock: UInt8 = 0

    private var hGuardians: [HGuardian] = []
    var eugeneOrKongStatus: UInt8 = 0
    var multiUseCoord: UInt8 = 0
    private var vGuardians: [VGuardian] = []
    private var eugeneSprite = [UInt8](repeating: 0, count: 32)
    private var guardianGraphics = [UInt8](repeating: 0, count: 256)

    private var leftSwitchFlipped = false
    private var rightSwitchFlipped = false
    private var wallOpenRows = 8

    var seqCounter: Int32 = 0
    private var seqTimer: Float = 0
    private var gameTickAccum: Float = 0
    private let baseTickInterval: Float = 1.0 / 18.0
    public internal(set) var speedMult: Float = 1.0
    public internal(set) var hiresMode: Bool
    public var fullscreen = false
    private var jolt: Jolt?

    private var prevMusicToggle = false
    private var prevPauseToggle = false
    private var flashAccum: Float = 0

    public init(data: GameData, hiresMode: Bool, assetsDir: URL?, soundOutput: SoundOutput?) {
        self.data = data
        display = SpectrumDisplay(hiresMode: hiresMode)
        audio = SpectrumAudio(enabled: true, modernMode: hiresMode, output: soundOutput)
        hiresArt = HiResArtBank(assetsDir: assetsDir)
        titleTune = data.titleScreenTune()
        self.hiresMode = hiresMode
        enterTitleScreen()
    }

    // MARK: Rumble

    private func feel(_ new: Jolt) {
        if new.rank >= (jolt?.rank ?? 0) { jolt = new }
    }

    /// The strongest since this was last asked, if there was one.
    public func takeJolt() -> Jolt? {
        defer { jolt = nil }
        return jolt
    }

    // MARK: Screens

    func enterTitleScreen() {
        state = .titleTune
        cavernIdx = 0
        isDemo = false
        demoTimer = 0
        musicNoteIdx = 0
        screenFlashCounter = 0
        lives = 2
        cheatProgress = 0
        cheatActive = false

        display.clear(0)
        display.pixels.replaceSubrange(0 ..< 4096, with: data.titleScreenTop())
        SpectrumDisplay.drawSprite(&display.pixels, 29, 72, data.willySprite(1), blendCollide: false, orOnly: false)
        display.attrs.replaceSubrange(0 ..< 256, with: data.cavern(19).prefix(256))
        display.attrs.replaceSubrange(256 ..< 768, with: data.bottomAttributes())
        display.borderColor = 0

        tuneIdx = 0
        tuneTimer = 0
        activePianoKeys.removeAll()
        bannerIdx = 0
        bannerTimer = 0
        titleWillyFrame = 1
        hiresWillyTurnTicks = 0
    }

    func startNewGame(_ demo: Bool) {
        score = 0
        lives = 2
        cavernIdx = 0
        isDemo = demo
        demoTimer = demo ? 64 : 0
        cheatProgress = 0
        cheatActive = false
        loadCavern(0)
        state = .playing
    }

    func loadCavern(_ idx: Int) {
        cavernIdx = idx % 20
        let raw = Array(data.cavern(cavernIdx))
        func le16(_ i: Int) -> UInt16 { UInt16(raw[i]) | UInt16(raw[i + 1]) << 8 }

        emptyAttr = Array(raw[0x000 ..< 0x200])
        cavernName = String(decoding: raw[0x200 ..< 0x220], as: UTF8.self)

        let assets = hiresArt.assetsDir
        for t in 0 ..< 8 {
            let base = 0x220 + t * 9
            tileAttrs[t] = raw[base]
            tilePixels[t] = Array(raw[base + 1 ..< base + 9])
            if t >= 1, let ov = loadLoresBits(assets, String(format: "C%02d-", cavernIdx) + tileNames[t], 8, 8) {
                tilePixels[t] = Array(ov[0 ..< 8])
            }
        }

        willyY2 = raw[0x268]
        willyFrame = raw[0x269]
        willyFlags = raw[0x26A]
        airborne = raw[0x26B]
        willyAttrOff = Int(le16(0x26C) &- 0x5C00) & 0x1FF
        jumpCounter = raw[0x26E]
        hiresWillyTurnTicks = 0

        conveyorDir = raw[0x26F]
        (conveyorRow, conveyorCol) = screenBufAddrToRC(le16(0x270))
        conveyorLen = Int(raw[0x272])

        borderColor = raw[0x273]
        attrLastItem = raw[0x274]

        items.removeAll()
        for i in 0 ..< 5 {
            let off = 0x275 + i * 5
            let iAttr = raw[off]
            if iAttr == 0xFF { break }
            let addr = le16(off + 1)
            let (r, c) = attrAddrToRC(addr)
            items.append(ItemDef(attr: iAttr, attrOff: Int(addr &- 0x5C00) & 0x1FF, row: r, col: c))
        }

        portalAttr = raw[0x28F]
        if let ov = loadLoresBits(assets, String(format: "C%02d-PORTAL", cavernIdx), 16, 16) {
            portalGraphic = Array(ov[0 ..< 32])
        } else {
            portalGraphic = Array(raw[0x290 ..< 0x2B0])
        }
        portalAttrOff = Int(le16(0x2B0) &- 0x5C00) & 0x1FF
        let (pRow, pCol) = screenBufAddrToRC(le16(0x2B2))
        portalCol = pCol
        portalY = pRow * 8

        if let ov = loadLoresBits(assets, String(format: "C%02d-ITEM", cavernIdx), 8, 8) {
            itemGraphic = Array(ov[0 ..< 8])
        } else {
            itemGraphic = Array(raw[0x2B4 ..< 0x2BC])
        }

        remainingAir = raw[0x2BC]
        gameClock = raw[0x2BD]

        hGuardians.removeAll()
        for i in 0 ..< 4 {
            let off = 0x2BE + i * 7
            let gAttr = raw[off]
            if gAttr == 0xFF { break }
            hGuardians.append(HGuardian(attrSpeed: gAttr, attrOff: Int(le16(off + 1) &- 0x5C00) & 0x1FF,
                                        frame: raw[off + 4], leftCol: raw[off + 5] & 0x1F, rightCol: raw[off + 6] & 0x1F))
        }
        if cavernIdx == 18 {
            // Solar Power Generator: the original data lets the three right-hand guardians patrol past
            // the left end of their ledges (cols 22/23); stop them at the ledge end (col 24) instead.
            for i in 0 ..< min(3, hGuardians.count) { hGuardians[i].leftCol = max(hGuardians[i].leftCol, 24) }
        }

        eugeneOrKongStatus = raw[0x2DB]
        multiUseCoord = raw[0x2DC]

        vGuardians.removeAll()
        for i in 0 ..< 4 {
            let off = 0x2DD + i * 7
            let vAttr = raw[off]
            if vAttr == 0xFF { break }
            vGuardians.append(VGuardian(attr: vAttr, frame: raw[off + 1], yPx: Int32(raw[off + 2]), col: Int(raw[off + 3]),
                                        dy: Int32(Int8(bitPattern: raw[off + 4])), minY: Int32(raw[off + 5]), maxY: Int32(raw[off + 6])))
        }

        eugeneSprite = Array(raw[0x2E0 ..< 0x300])
        guardianGraphics = Array(raw[0x300 ..< 0x400])

        leftSwitchFlipped = false
        rightSwitchFlipped = false
        wallOpenRows = 8

        buildEmptyScreen()

        display.clearBottomThird()
        display.attrs.replaceSubrange(512 ..< 768, with: data.bottomAttributes().dropFirst(256))
        display.printMessage(0, 16, cavernName)
        display.printMessage(0, 17, "AIR")
        drawFullAirBar()
        display.printMessage(0, 19, "High Score 000000   Score 000000")
        drawScores()
        display.borderColor = borderColor

        if isDemo { demoTimer = 64 }
    }

    private func buildEmptyScreen() {
        for i in emptyScreen.indices { emptyScreen[i] = 0 }
        for idx in 0 ..< 512 {
            let attr = emptyAttr[idx]
            var tilePix = tilePixels[0]
            for t in 0 ..< 8 where tileAttrs[t] == attr {
                tilePix = tilePixels[t]
                break
            }
            let row = idx >> 5, col = idx & 31
            for py in 0 ..< 8 { emptyScreen[screenOffset(col, row * 8 + py)] = tilePix[py] }
        }
        if cavernIdx == 19 {
            emptyScreen.replaceSubrange(0 ..< 2048, with: data.titleScreenTop().prefix(2048))
        }
    }

    private func updateHiresAir() {
        let units = Float(remainingAir.subtractingSaturating(0x24)) * 8.0 + Float(gameClock >> 5)
        display.hiresAirFrac = min(max(units / (27.0 * 8.0), 0.0), 1.0)
    }

    private func drawFullAirBar() {
        let barLen = Int(remainingAir.subtractingSaturating(0x24))
        for py in 138 ..< 142 {
            for col in 4 ..< max(4, min(4 + barLen, 32)) { display.pixels[screenOffset(col, py)] = 0xFF }
        }
        updateHiresAir()
    }

    private func drawScores() {
        display.printMessage(11, 19, String(format: "%06u", highScore))
        display.printMessage(26, 19, String(format: "%06u", score))
    }

    private func addScore(_ points: UInt32) {
        let old10k = score / 10000
        score = (score + points) % 1_000_000
        let new10k = score / 10000
        if new10k > old10k {
            screenFlashCounter = 8
            lives = lives.addingSaturating(UInt8(truncatingIfNeeded: new10k - old10k))
        }
    }

    // MARK: Update

    public func update(_ dt: Float, _ input: InputState) {
        flashAccum += dt
        while flashAccum >= 0.02 {
            flashAccum -= 0.02
            display.tickFlash()
        }

        switch state {
        case .titleTune: updateTitleTune(dt, input)
        case .titleBanner: updateTitleBanner(dt, input)
        case .playing: updatePlaying(dt, input)
        case .paused:
            if input.pauseToggle && !prevPauseToggle {
                prevPauseToggle = true
                state = .playing
                return
            }
            prevPauseToggle = input.pauseToggle
            if input.left || input.right || input.jump { state = .playing }
        case .dying: updateDying(dt)
        case .cavernCompleteFanfare:
            seqTimer -= dt
            if seqTimer <= 0 {
                state = .cavernCompleteCycle
                seqCounter = 63
                seqTimer = 0
            }
        case .cavernCompleteCycle: updateCompleteCycle(dt)
        case .cavernCompleteAir: updateCompleteAir(dt)
        case .gameOverBoot: updateGameOverBoot(dt)
        case .gameOverGlisten: updateGameOverGlisten(dt)
        }
    }

    private func updateTitleTune(_ dt: Float, _ input: InputState) {
        if input.enterOrSpace {
            startNewGame(false)
            return
        }
        tuneTimer -= dt
        while tuneTimer <= 0 {
            for k in activePianoKeys { display.attrs[0x1E0 + k] = 56 }
            activePianoKeys.removeAll()

            if tuneIdx >= titleTune.count {
                state = .titleBanner
                bannerIdx = 0
                bannerTimer = 0
                return
            }
            let (cDur, dVal, eVal) = titleTune[tuneIdx]
            tuneIdx += 1

            let k1 = max(31 - Int((dVal &- 8) >> 3), 0)
            let k2 = max(31 - Int((eVal &- 8) >> 3), 0)
            if k1 < 32 {
                display.attrs[0x1E0 + k1] = 80
                activePianoKeys.append(k1)
            }
            if k2 < 32 {
                display.attrs[0x1E0 + k2] = 40
                activePianoKeys.append(k2)
            }
            tuneTimer += audio.playTitleNote(cDur, dVal, eVal)
        }
    }

    private func updateTitleBanner(_ dt: Float, _ input: InputState) {
        if input.enterOrSpace {
            startNewGame(false)
            return
        }
        bannerTimer -= dt
        if bannerTimer <= 0 {
            bannerTimer = 0.1
            let banner = data.titleScreenBanner()
            let start = banner.startIndex + bannerIdx
            let end = min(start + 32, banner.endIndex)
            let msg = String(decoding: banner[start ..< end], as: UTF8.self)
            display.printMessage(0, 19, msg)
            let frame = (bannerIdx & 0x06) >> 1
            titleWillyFrame = frame
            SpectrumDisplay.drawSprite(&display.pixels, 29, 72, data.willySprite(frame), blendCollide: false, orOnly: false)
            bannerIdx += 1
            if bannerIdx >= 224 { startNewGame(true) }
        }
    }

    private func updatePlaying(_ dt: Float, _ input: InputState) {
        if isDemo && input.anyNonFkeyPressed {
            enterTitleScreen()
            return
        }
        if input.quitPressed {
            enterTitleScreen()
            return
        }
        if input.musicToggle && !prevMusicToggle { musicEnabled.toggle() }
        prevMusicToggle = input.musicToggle

        if input.pauseToggle && !prevPauseToggle {
            prevPauseToggle = true
            state = .paused
            return
        }
        prevPauseToggle = input.pauseToggle

        checkCheatAndTeleport(input)

        gameTickAccum += dt
        let interval = baseTickInterval / speedMult
        if gameTickAccum < interval { return }
        gameTickAccum -= interval
        stepGameFrame(input)
    }

    private func checkCheatAndTeleport(_ input: InputState) {
        let cheatDigits: [UInt8] = [6, 0, 3, 1, 7, 6, 9]
        if cheatActive {
            if input.key6 {
                var bits = 0
                if input.key1 { bits |= 1 }
                if input.key2 { bits |= 2 }
                if input.key3 { bits |= 4 }
                if input.key4 { bits |= 8 }
                if input.key5 { bits |= 16 }
                if (bits > 0 && bits < 20) || (bits == 0 && (input.key1 || input.key2 || input.key3 || input.key4 || input.key5)) {
                    if bits < 20 { loadCavern(bits) }
                }
            }
        } else if let d = input.digitPressed {
            if d == cheatDigits[cheatProgress] {
                cheatProgress += 1
                if cheatProgress == cheatDigits.count { cheatActive = true }
            } else {
                cheatProgress = d == cheatDigits[0] ? 1 : 0
            }
        }
    }

    func stepGameFrame(_ input: InputState) {
        for py in 168 ..< 184 {
            let off = screenOffset(0, py)
            for i in off ..< off + 32 { display.pixels[i] = 0 }
        }
        let lifeFrame = Int((musicNoteIdx >> 1) & 0x03)
        var col = 0
        for _ in 0 ..< min(Int(lives), 14) {
            SpectrumDisplay.drawSprite(&display.pixels, col, 168, data.willySprite(lifeFrame), blendCollide: false, orOnly: false)
            col += 2
        }
        if cheatActive && col <= 30 {
            SpectrumDisplay.drawSprite(&display.pixels, col, 168, data.bootSprite(), blendCollide: false, orOnly: false)
        }

        attrBuf = emptyAttr
        screenBuf = emptyScreen

        moveHorzGuardians()

        var willyDied = false
        if !isDemo {
            if moveWilly(input) || checkSetWillyAttrs() {
                willyDied = true
            } else {
                drawWilly()
            }
        }

        if !willyDied && drawHorzGuardians() { willyDied = true }
        if !willyDied {
            moveConveyor()
            drawCollectItems()
            if cavernIdx == 4 && moveDrawEugene() { willyDied = true }
            if !willyDied && cavernIdx == 13 {
                if moveDrawSkylabs() { willyDied = true }
            } else if !willyDied && cavernIdx >= 8 && moveDrawVerticalGuardians() {
                willyDied = true
            }
            if !willyDied && (cavernIdx == 7 || cavernIdx == 11) && moveDrawKongBeast() { willyDied = true }
            if !willyDied && cavernIdx == 18 { moveDrawLightBeam() }
        }

        if !willyDied && drawPortal() { return }

        display.pixels.replaceSubrange(0 ..< 4096, with: screenBuf)
        if screenFlashCounter > 0 {
            screenFlashCounter -= 1
            let flashAttr = (screenFlashCounter & 0x07) << 3
            for i in attrBuf.indices { attrBuf[i] = flashAttr }
        }
        display.attrs.replaceSubrange(0 ..< 512, with: attrBuf)
        drawScores()

        if !decreaseAir() { willyDied = true }

        if willyDied {
            if isDemo {
                startNextCavern()
            } else {
                state = .dying
                feel(.death)
                seqCounter = 71
                seqTimer = 0
            }
            return
        }

        if musicEnabled {
            musicNoteIdx = musicNoteIdx &+ 1
            if !audio.modernMode || (musicNoteIdx & 1) == 0 {
                let tune = data.inGameTune()
                let note = tune[tune.startIndex + Int((musicNoteIdx & 126) >> 1)]
                audio.playIngameNote(note)
            }
        }

        if isDemo {
            demoTimer -= 1
            if demoTimer <= 0 { startNextCavern() }
        }
    }

    // MARK: Willy

    private func updateWillyAttrOff() {
        let row = Int((willyY2 >> 4) & 0x0F)
        let col = willyAttrOff & 0x1F
        willyAttrOff = (row << 5) | col
    }

    private func moveWilly(_ input: InputState) -> Bool {
        let wallAttr = tileAttrs[3]
        let crumbleAttr = tileAttrs[2]
        let nasty1 = tileAttrs[5]
        let nasty2 = tileAttrs[6]
        let bgAttr = tileAttrs[0]
        let convAttr = tileAttrs[4]

        if airborne == 1 {
            hiresWillyTurnTicks = 0
            let delta = Int16(jumpCounter & 0xFE) - 8
            willyY2 = UInt8(truncatingIfNeeded: (Int16(willyY2) + delta) & 0xFF)
            updateWillyAttrOff()

            if emptyAttr[willyAttrOff] == wallAttr || emptyAttr[(willyAttrOff + 1) & 0x1FF] == wallAttr {
                willyY2 = (willyY2 &+ 16) & 0xF0
                updateWillyAttrOff()
                airborne = 2
                willyFlags &= ~0x02
                return false
            }

            jumpCounter = jumpCounter &+ 1
            let dVal = UInt8(truncatingIfNeeded: (1 + abs(Int16(jumpCounter) - 8)) << 3)
            audio.playJumpFallStep(dVal)

            if jumpCounter == 18 {
                airborne = 6
                return false
            }
            if jumpCounter != 13 && jumpCounter != 16 { return moveWillyHorizontalOnly() }
        }

        if (willyY2 & 15) == 0 {
            let belowLeft = (willyAttrOff + 64) & 0x1FF
            let belowRight = (belowLeft + 1) & 0x1FF

            if emptyAttr[belowLeft] == crumbleAttr { animateCrumblingFloor(belowLeft) }
            let leftNasty = emptyAttr[belowLeft] == nasty1 || emptyAttr[belowLeft] == nasty2
            if !leftNasty {
                if emptyAttr[belowRight] == crumbleAttr { animateCrumblingFloor(belowRight) }
                let rightNasty = emptyAttr[belowRight] == nasty1 || emptyAttr[belowRight] == nasty2
                if !rightNasty && (emptyAttr[belowRight] != bgAttr || emptyAttr[belowLeft] != bgAttr) {
                    if airborne >= 12 { return true }
                    if airborne >= 8 { feel(.landing(Float(airborne - 8) / 3)) }
                    airborne = 0
                    return handleGroundControls(input, belowLeft, belowRight, convAttr)
                }
            }
        }

        if airborne == 1 { return moveWillyHorizontalOnly() }

        willyFlags &= ~0x02
        if airborne == 0 {
            airborne = 2
            audio.playModernFall()
            return false
        }
        airborne = airborne &+ 1
        audio.playJumpFallStep(airborne << 4)
        willyY2 = willyY2 &+ 8
        updateWillyAttrOff()
        return false
    }

    private func animateCrumblingFloor(_ attrOff: Int) {
        let row = attrOff >> 5, col = attrOff & 31
        let baseY = row * 8
        for py in stride(from: 7, through: 1, by: -1) {
            emptyScreen[screenOffset(col, baseY + py)] = emptyScreen[screenOffset(col, baseY + py - 1)]
        }
        emptyScreen[screenOffset(col, baseY)] = 0
        let gone = emptyScreen[screenOffset(col, baseY + 7)] == 0
        if gone { emptyAttr[attrOff] = tileAttrs[0] }
        feel(gone ? .gaveWay : .crumbling)
    }

    private func handleGroundControls(_ input: InputState, _ belowLeft: Int, _ belowRight: Int, _ convAttr: UInt8) -> Bool {
        var moveLeft = input.left
        var moveRight = input.right
        if emptyAttr[belowLeft] == convAttr || emptyAttr[belowRight] == convAttr {
            if conveyorDir == 0 { moveLeft = true } else { moveRight = true }
        }
        let moveBits = (moveLeft ? 1 : 0) | ((moveRight ? 1 : 0) << 1)
        let prevFacingLeft = (willyFlags & 1) != 0
        willyFlags = dirMovTable[(moveBits << 2) | (Int(willyFlags) & 3)]
        let nowFacingLeft = (willyFlags & 1) != 0
        if nowFacingLeft != prevFacingLeft && airborne == 0 {
            hiresWillyTurnTicks = 2
        } else if hiresWillyTurnTicks > 0 {
            hiresWillyTurnTicks -= 1
        }
        if input.jump {
            hiresWillyTurnTicks = 0
            jumpCounter = 0
            airborne = 1
            audio.playModernJump()
        }
        return moveWillyHorizontalOnly()
    }

    private func moveWillyHorizontalOnly() -> Bool {
        if (willyFlags & 0x02) == 0 { return false }
        let wallAttr = tileAttrs[3]
        if (willyFlags & 0x01) != 0 {
            if willyFrame > 0 {
                willyFrame -= 1
            } else {
                let off = willyAttrOff
                if emptyAttr[(off + 31) & 0x1FF] == wallAttr { return false }
                if (willyY2 & 0x0F) != 0 && emptyAttr[(off + 63) & 0x1FF] == wallAttr { return false }
                if emptyAttr[(off &- 1) & 0x1FF] == wallAttr { return false }
                willyAttrOff = (off &- 1) & 0x1FF
                willyFrame = 3
            }
        } else if willyFrame < 3 {
            willyFrame += 1
        } else {
            let off = willyAttrOff
            if emptyAttr[(off + 34) & 0x1FF] == wallAttr { return false }
            if (willyY2 & 0x0F) != 0 && emptyAttr[(off + 66) & 0x1FF] == wallAttr { return false }
            if emptyAttr[(off + 2) & 0x1FF] == wallAttr { return false }
            willyAttrOff = (off + 1) & 0x1FF
            willyFrame = 0
        }
        return false
    }

    private func checkSetWillyAttrs() -> Bool {
        let bgAttr = tileAttrs[0]
        let nasty1 = tileAttrs[5]
        let nasty2 = tileAttrs[6]
        let off = willyAttrOff
        let cells: [(Int, UInt8)] = [
            (off, 15), ((off + 1) & 0x1FF, 15), ((off + 32) & 0x1FF, 15), ((off + 33) & 0x1FF, 15),
            ((off + 64) & 0x1FF, willyY2), ((off + 65) & 0x1FF, willyY2),
        ]
        for (cOff, cFlag) in cells {
            let cur = attrBuf[cOff]
            if cur == bgAttr && (cFlag & 0x0F) != 0 { attrBuf[cOff] = bgAttr | 0x07 }
            if cur == nasty1 || cur == nasty2 { return true }
        }
        return false
    }

    private func drawWilly() {
        let spriteIdx = ((willyFlags & 1) != 0 ? 4 : 0) + Int(willyFrame & 3)
        let col = willyAttrOff & 0x1F
        let yPx = Int((willyY2 >> 1) & 0x7F)
        SpectrumDisplay.drawSprite(&screenBuf, col, yPx, data.willySprite(spriteIdx), blendCollide: false, orOnly: true)
    }

    // MARK: Guardians and the cavern

    private func moveHorzGuardians() {
        let clockSlow = (gameClock & 0x04) != 0
        for i in hGuardians.indices {
            var g = hGuardians[i]
            if g.attrSpeed == 0 { continue }
            if (g.attrSpeed & 0x80) != 0 && clockSlow { continue }
            let col = UInt8(g.attrOff & 0x1F)
            let rowBase = g.attrOff & 0x1E0
            if g.frame == 3 {
                if col == g.rightCol {
                    g.frame = 7
                } else {
                    g.frame = 0
                    g.attrOff = rowBase | Int((col &+ 1) & 0x1F)
                }
            } else if g.frame == 4 {
                if col == g.leftCol {
                    g.frame = 0
                } else {
                    g.frame = 7
                    g.attrOff = rowBase | Int((col &- 1) & 0x1F)
                }
            } else if g.frame > 4 {
                g.frame -= 1
            } else {
                g.frame += 1
            }
            hGuardians[i] = g
        }
    }

    private func drawHorzGuardians() -> Bool {
        let use47 = !((0 ... 6).contains(cavernIdx) || cavernIdx == 9 || cavernIdx == 15)
        for g in hGuardians {
            if g.attrSpeed == 0 { continue }
            let attr = g.attrSpeed & 0x7F
            let off = g.attrOff
            attrBuf[off] = attr
            attrBuf[(off + 1) & 0x1FF] = attr
            attrBuf[(off + 32) & 0x1FF] = attr
            attrBuf[(off + 33) & 0x1FF] = attr

            let frame = Int(g.frame) | (use47 ? 4 : 0)
            let spr = guardianGraphics[frame * 32 ..< (frame + 1) * 32]
            if SpectrumDisplay.drawSprite(&screenBuf, off & 0x1F, (off >> 5) * 8, spr, blendCollide: true, orOnly: false) {
                return true
            }
        }
        return false
    }

    private func moveConveyor() {
        if conveyorLen == 0 { return }
        let y0 = conveyorRow * 8
        let y2 = y0 + 2
        var b0 = emptyScreen[screenOffset(conveyorCol, y0)]
        var b2 = emptyScreen[screenOffset(conveyorCol, y2)]
        func rotl(_ v: UInt8, _ n: UInt8) -> UInt8 { (v << n) | (v >> (8 - n)) }
        func rotr(_ v: UInt8, _ n: UInt8) -> UInt8 { (v >> n) | (v << (8 - n)) }
        if conveyorDir == 0 {
            b0 = rotl(b0, 2)
            b2 = rotr(b2, 2)
        } else {
            b0 = rotr(b0, 2)
            b2 = rotl(b2, 2)
        }
        for i in 0 ..< conveyorLen {
            let c = (conveyorCol + i) & 0x1F
            emptyScreen[screenOffset(c, y0)] = b0
            emptyScreen[screenOffset(c, y2)] = b2
        }
    }

    private func drawCollectItems() {
        attrLastItem = 0
        var collected: UInt32 = 0
        for i in items.indices {
            if items[i].attr == 0 { continue }
            if (attrBuf[items[i].attrOff] & 0x07) == 0x07 {
                collected += 100
                items[i].attr = 0
                continue
            }
            let a = items[i].attr
            let newAttr = ((a & 0xF8) | 0x03) &+ (a & 0x03)
            items[i].attr = newAttr
            attrBuf[items[i].attrOff] = newAttr
            attrLastItem = newAttr
            let baseY = items[i].row * 8
            for py in 0 ..< 8 { screenBuf[screenOffset(items[i].col, baseY + py)] = itemGraphic[py] }
        }
        if collected > 0 {
            addScore(collected)
            audio.playItemCollect()
        }
        if attrLastItem == 0 { portalAttr |= 0x80 }
    }

    private func setAttrMulti(_ baseOff: Int, _ ink: UInt8) {
        let attr = (tileAttrs[0] & 0xF8) | (ink & 0x07)
        for d in [0, 1, 32, 33, 64, 65] { attrBuf[(baseOff + d) & 0x1FF] = attr }
    }

    private func moveDrawEugene() -> Bool {
        if attrLastItem != 0 && eugeneOrKongStatus != 0 {
            multiUseCoord = multiUseCoord.subtractingSaturating(1)
            if multiUseCoord == 0 { eugeneOrKongStatus ^= 1 }
        } else {
            if multiUseCoord < 0x58 { multiUseCoord += 1 }
            if multiUseCoord == 0x58 { eugeneOrKongStatus ^= 1 }
        }
        let yPx = Int(multiUseCoord & 0x7F)
        if SpectrumDisplay.drawSprite(&screenBuf, 15, yPx, eugeneSprite[0 ..< 32], blendCollide: true, orOnly: false) {
            return true
        }
        let row = yPx >> 3
        let ink: UInt8 = attrLastItem != 0 ? 7 : (gameClock >> 2) & 0x07
        setAttrMulti((row << 5) | 15, ink)
        return false
    }

    private func moveDrawSkylabs() -> Bool {
        for i in vGuardians.indices {
            var v = vGuardians[i]
            if v.yPx < v.maxY {
                v.yPx += v.dy
            } else {
                v.frame = v.frame &+ 1
                if v.frame == 8 {
                    v.yPx = v.minY
                    v.col = (v.col + 8) & 0x1F
                    v.frame = 0
                }
            }
            vGuardians[i] = v
            let frame = Int(v.frame & 7)
            let yPx = Int(max(v.yPx, 0))
            let spr = guardianGraphics[frame * 32 ..< (frame + 1) * 32]
            if SpectrumDisplay.drawSprite(&screenBuf, v.col, yPx, spr, blendCollide: true, orOnly: false) { return true }
            setAttrMulti(((yPx >> 3) << 5) | v.col, v.attr)
        }
        return false
    }

    private func moveDrawVerticalGuardians() -> Bool {
        for i in vGuardians.indices {
            var v = vGuardians[i]
            v.frame = (v.frame &+ 1) & 0x03
            let ny = v.yPx + v.dy
            if ny < v.minY || ny >= v.maxY {
                v.dy = -v.dy
            } else {
                v.yPx = ny
            }
            vGuardians[i] = v
            let frame = Int(v.frame & 3)
            let yPx = Int(v.yPx & 0x7F)
            let spr = guardianGraphics[frame * 32 ..< (frame + 1) * 32]
            if SpectrumDisplay.drawSprite(&screenBuf, v.col, yPx, spr, blendCollide: true, orOnly: false) { return true }
            setAttrMulti(((yPx >> 3) << 5) | v.col, v.attr)
        }
        return false
    }

    private func moveDrawKongBeast() -> Bool {
        if !leftSwitchFlipped && (willyAttrOff & 0x1FE) == 6 {
            leftSwitchFlipped = true
            flipSwitchVisual(6)
        }
        if eugeneOrKongStatus == 2 { return false }
        if leftSwitchFlipped && wallOpenRows > 0 {
            wallOpenRows -= 1
            let py = wallOpenRows
            emptyScreen[screenOffset(17, 11 * 8 + py)] = 0
            emptyScreen[screenOffset(17, 12 * 8 + (7 - py))] = 0
            if wallOpenRows == 0 {
                let bg = tileAttrs[0]
                emptyAttr[11 * 32 + 17] = bg
                emptyAttr[12 * 32 + 17] = bg
                if hGuardians.count > 1 { hGuardians[1].rightCol = 18 }
            }
        }
        if !rightSwitchFlipped && (willyAttrOff & 0x1FE) == 18 {
            rightSwitchFlipped = true
            flipSwitchVisual(18)
            multiUseCoord = 0
            eugeneOrKongStatus = 1
            feel(.kongFalls)
            let bg = tileAttrs[0]
            emptyAttr[2 * 32 + 15] = bg
            emptyAttr[2 * 32 + 16] = bg
            for py in 16 ..< 24 {
                emptyScreen[screenOffset(15, py)] = 0
                emptyScreen[screenOffset(16, py)] = 0
            }
        }
        if eugeneOrKongStatus == 0 {
            let frame = (gameClock & 32) != 0 ? 1 : 0
            let spr = guardianGraphics[frame * 32 ..< (frame + 1) * 32]
            if SpectrumDisplay.drawSprite(&screenBuf, 15, 0, spr, blendCollide: true, orOnly: false) { return true }
            for off in [15, 16, 47, 48] { attrBuf[off] = 0x44 }
        } else {
            if multiUseCoord == 100 {
                eugeneOrKongStatus = 2
                feel(.kongLands)
                return false
            }
            multiUseCoord = multiUseCoord &+ 4
            audio.playKongFallStep(multiUseCoord)
            let frame = 2 + ((gameClock & 32) != 0 ? 1 : 0)
            let spr = guardianGraphics[frame * 32 ..< (frame + 1) * 32]
            SpectrumDisplay.drawSprite(&screenBuf, 15, Int(multiUseCoord), spr, blendCollide: false, orOnly: false)
            addScore(100)
            let row = Int(multiUseCoord >> 3)
            setAttrMulti((row << 5) | 15, 6)
        }
        return false
    }

    private func flipSwitchVisual(_ col: Int) {
        emptyScreen[screenOffset(col, 5)] = 0x08
        emptyScreen[screenOffset(col, 6)] = 0x06
        emptyScreen[screenOffset(col, 7)] = 0x06
    }

    private func moveDrawLightBeam() {
        var off = 23
        var delta = 32
        let floorAttr = tileAttrs[1]
        let wallAttr = tileAttrs[3]
        let bgAttr = tileAttrs[0]
        while (0 ..< 512).contains(off) {
            let cur = attrBuf[off]
            if cur == floorAttr || cur == wallAttr { return }
            if cur == 0x27 {
                for _ in 0 ..< 4 { _ = decreaseAir() }
            } else if cur != bgAttr {
                delta = delta == 32 ? -1 : 32
            }
            attrBuf[off] = 0x77
            off += delta
        }
    }

    private func drawPortal() -> Bool {
        if willyAttrOff == portalAttrOff && (portalAttr & 0x80) != 0 {
            startNextCavern()
            return true
        }
        let off = portalAttrOff
        attrBuf[off] = portalAttr
        attrBuf[(off + 1) & 0x1FF] = portalAttr
        attrBuf[(off + 32) & 0x1FF] = portalAttr
        attrBuf[(off + 33) & 0x1FF] = portalAttr
        SpectrumDisplay.drawSprite(&screenBuf, portalCol, portalY, portalGraphic[0 ..< 32], blendCollide: false, orOnly: false)
        return false
    }

    @discardableResult
    private func decreaseAir() -> Bool {
        gameClock = gameClock &- 4
        if gameClock == 0xFC {
            if remainingAir == 0x24 { return false }
            remainingAir -= 1
        }
        let pixelsRight = (gameClock & 0xE0) >> 5
        let mask: UInt8 = pixelsRight > 0 ? UInt8(truncatingIfNeeded: UInt16(0xFF) << (8 - UInt16(pixelsRight))) : 0
        let col = Int(remainingAir &- 0x20)
        if col < 32 {
            for py in 138 ..< 142 { display.pixels[screenOffset(col, py)] = mask }
        }
        updateHiresAir()
        return true
    }

    // MARK: Sequences

    private func updateDying(_ dt: Float) {
        seqTimer -= dt
        if seqTimer > 0 { return }
        if seqCounter >= 64 {
            display.setTopAttrs(UInt8(truncatingIfNeeded: seqCounter))
            audio.playDeathStep(UInt8(truncatingIfNeeded: seqCounter))
            seqCounter -= 1
            seqTimer = 0.045
        } else if lives == 0 {
            startGameOver()
        } else {
            lives -= 1
            loadCavern(cavernIdx)
            state = .playing
        }
    }

    private func startNextCavern() {
        if cavernIdx == 19 && !isDemo && !cheatActive {
            SpectrumDisplay.drawSprite(&display.pixels, 19, 16, data.willySprite(2), blendCollide: false, orOnly: false)
            SpectrumDisplay.drawSprite(&display.pixels, 19, 40, data.swordfishSprite(), blendCollide: false, orOnly: false)
            display.attrs[2 * 32 + 19] = 47
            display.attrs[2 * 32 + 20] = 47
            display.attrs[3 * 32 + 19] = 39
            display.attrs[3 * 32 + 20] = 39
            display.attrs[5 * 32 + 19] = 69
            display.attrs[5 * 32 + 20] = 69
            display.attrs[6 * 32 + 19] = 70
            display.attrs[6 * 32 + 20] = 71
            display.attrs[7 * 32 + 19] = 0
            display.attrs[7 * 32 + 20] = 0
            audio.playFinalFanfare()
            state = .cavernCompleteFanfare
            seqTimer = 1.8
            return
        }
        state = .cavernCompleteCycle
        seqCounter = 63
        seqTimer = 0
    }

    private func updateCompleteCycle(_ dt: Float) {
        seqTimer -= dt
        if seqTimer > 0 { return }
        if seqCounter > 0 {
            display.setTopAttrs(UInt8(truncatingIfNeeded: seqCounter))
            seqCounter -= 1
            seqTimer = 0.008
        } else if isDemo {
            cavernIdx = (cavernIdx + 1) % 20
            loadCavern(cavernIdx)
            state = .playing
        } else {
            state = .cavernCompleteAir
            seqTimer = 0
        }
    }

    private func updateCompleteAir(_ dt: Float) {
        seqTimer -= dt
        if seqTimer > 0 { return }
        if decreaseAir() {
            addScore(1)
            drawScores()
            audio.playAirTick(remainingAir)
            seqTimer = 0.006
        } else {
            cavernIdx = (cavernIdx + 1) % 20
            loadCavern(cavernIdx)
            state = .playing
        }
    }

    private func startGameOver() {
        if score > highScore { highScore = score }
        drawScores()
        display.clearTopTwoThirds()
        display.borderColor = 0
        SpectrumDisplay.drawSprite(&display.pixels, 15, 96, data.willySprite(1), blendCollide: false, orOnly: false)
        SpectrumDisplay.drawSprite(&display.pixels, 15, 112, data.plinthSprite(), blendCollide: false, orOnly: false)
        seqCounter = 0
        seqTimer = 0
        state = .gameOverBoot
    }

    private func updateGameOverBoot(_ dt: Float) {
        seqTimer -= dt
        if seqTimer > 0 { return }
        if seqCounter < 196 {
            let yPx = Int((seqCounter >> 1) & 0x7F)
            SpectrumDisplay.drawSprite(&display.pixels, 15, yPx, data.bootSprite(), blendCollide: false, orOnly: false)
            let paper = UInt8(truncatingIfNeeded: (seqCounter & 0x0C) << 1)
            display.setTopAttrs(paper | 71)
            audio.playBootStep(UInt8(truncatingIfNeeded: seqCounter))
            seqCounter += 4
            seqTimer = 0.025
        } else {
            feel(.boot)
            display.printMessage(10, 6, "Game")
            display.printMessage(18, 6, "Over")
            seqCounter = 0
            seqTimer = 0
            state = .gameOverGlisten
        }
    }

    private func updateGameOverGlisten(_ dt: Float) {
        seqTimer -= dt
        if seqTimer > 0 { return }
        if seqCounter < 80 {
            let cols = [10, 11, 12, 13, 18, 19, 20, 21]
            for (i, col) in cols.enumerated() {
                display.attrs[6 * 32 + col] = 0x40 | UInt8(truncatingIfNeeded: (seqCounter + Int32(i)) & 0x07)
            }
            seqCounter += 1
            seqTimer = 0.02
        } else {
            enterTitleScreen()
        }
    }

    // MARK: Trace hooks

    /// Trace only: the effect of walking into the open portal.
    func traceComplete() { startNextCavern() }

    /// Trace only: put Willy at an attribute offset and height.
    func tracePlaceWilly(_ off: Int, _ y2: UInt8) {
        willyAttrOff = off & 0x1FF
        willyY2 = y2
        airborne = 0
    }

    // MARK: Function keys

    func toggleHires() {
        hiresMode.toggle()
        display.hiresMode = hiresMode
        audio.modernMode = hiresMode
    }

    public func statusMap() -> [String: String] {
        var m: [String: String] = [:]
        m["start"] = (state == .titleTune || state == .titleBanner) ? "TITLE" : "GAME"
        m["pause"] = state == .paused ? "PAUSED" : "RUN"
        m["music"] = musicEnabled ? "ON" : "OFF"
        m["sound"] = audio.enabled ? "ON" : "MUTE"
        m["cav_prev"] = String(format: "%02d/20", cavernIdx + 1)
        m["cav_next"] = String(format: "%02d/20", cavernIdx + 1)
        m["cheat"] = cheatActive ? "6031769" : "OFF"
        m["speed"] = String(format: "%.1fx", Double(speedMult))
        m["retry"] = "CAVERN"
        m["fullscreen"] = fullscreen ? "FULL" : "WIN"
        m["demo"] = isDemo ? "DEMO" : "PLAY"
        m["hires"] = hiresMode ? "HI-RES" : "ORIG 48K"
        return m
    }

    /// Runs function key `f` (1-12); returns true when full screen should change.
    public func handleFunctionKey(_ f: Int) -> Bool {
        switch f {
        case 1:
            if state == .titleTune || state == .titleBanner { startNewGame(false) } else { enterTitleScreen() }
        case 2:
            if state == .playing { state = .paused } else if state == .paused { state = .playing }
        case 3: musicEnabled.toggle()
        case 4: audio.enabled.toggle()
        case 5:
            if !(state == .playing || state == .paused) { startNewGame(false) }
            loadCavern((cavernIdx + 19) % 20)
            state = .playing
        case 6:
            if !(state == .playing || state == .paused) { startNewGame(false) }
            loadCavern((cavernIdx + 1) % 20)
            state = .playing
        case 7:
            cheatActive.toggle()
            cheatProgress = cheatActive ? 7 : 0
        case 8:
            if abs(speedMult - 1.0) < 0.05 {
                speedMult = 1.2
            } else if abs(speedMult - 1.2) < 0.05 {
                speedMult = 0.8
            } else {
                speedMult = 1.0
            }
        case 9:
            if state == .playing || state == .paused {
                loadCavern(cavernIdx)
                state = .playing
            }
        case 10:
            fullscreen.toggle()
            return true
        case 11: startNewGame(true)
        case 12: toggleHires()
        default: break
        }
        return false
    }

    public var isHiresPlayfieldActive: Bool {
        hiresMode && [.playing, .paused, .dying, .cavernCompleteCycle].contains(state)
    }

    public var isTitleScreen: Bool { state == .titleTune || state == .titleBanner }

    // MARK: Hi-Res playfield

    public func renderHiresPlayfield() {
        let bgAttr = tileAttrs[0]
        let bgPaper = (bgAttr >> 3) & 7
        let (br, bg, bb): (UInt8, UInt8, UInt8) = bgPaper == 0
            ? (8, 10, 22)
            : ((bgPaper & 2) != 0 ? 18 : 6, (bgPaper & 4) != 0 ? 18 : 6, (bgPaper & 1) != 0 ? 24 : 8)
        hiresCanvas.withUnsafeMutableBufferPointer { cv in
            for y in 0 ..< 512 {
                let t = Float(y) / 511.0
                let r = UInt8(min(Float(br) + 16.0 * t, 255.0))
                let g = UInt8(min(Float(bg) + 18.0 * t, 255.0))
                let b = UInt8(min(Float(bb) + 28.0 * t, 255.0))
                for x in 0 ..< 1024 {
                    let off = (y * 1024 + x) * 4
                    cv[off] = r; cv[off + 1] = g; cv[off + 2] = b; cv[off + 3] = 255
                }
            }
        }

        // Cavern 19 (The Final Barrier): the top third is the title picture, from TITLE-PICTURE.png if
        // present, otherwise drawn 4x from the cavern's own pixels and attributes.
        let titlePic = cavernIdx == 19 ? hiresArt.getTitlePicture() : nil
        if let pic = titlePic {
            blitRGBA(&hiresCanvas, 1024, 512, pic, 0, 0)
        } else if cavernIdx == 19 {
            for y in 0 ..< 64 {
                for col in 0 ..< 32 {
                    let attr = emptyAttr[(y >> 3) * 32 + col]
                    let (ink, paper) = display.attrColors(attr)
                    let byte = emptyScreen[screenOffset(col, y)]
                    for bit in 0 ..< 8 {
                        let c = (byte >> (7 - bit)) & 1 != 0 ? ink : paper
                        let x0 = (col * 8 + bit) * 4
                        for dy in 0 ..< 4 {
                            for dx in 0 ..< 4 {
                                let off = ((y * 4 + dy) * 1024 + x0 + dx) * 4
                                hiresCanvas[off] = c.0; hiresCanvas[off + 1] = c.1; hiresCanvas[off + 2] = c.2
                                hiresCanvas[off + 3] = 255
                            }
                        }
                    }
                }
            }
        }

        // Tiles
        for idx in 0 ..< 512 {
            let attr = emptyAttr[idx]
            if attr == bgAttr { continue }
            var kind = 0
            for k in 1 ..< 8 where tileAttrs[k] == attr {
                kind = k
                break
            }
            let row = idx >> 5, col = idx & 31
            if cavernIdx == 19 && idx < 256 {
                // Only draw an HD tile where the picture cell really holds that tile's graphic
                let live = (0 ..< 8).map { emptyScreen[screenOffset(col, row * 8 + $0)] }
                if kind == 0 || live != tilePixels[kind] { continue }
            }
            if kind == 0 { kind = 1 }
            // Crumbling floors, conveyors and switches change on screen, so read their live pixels
            let pix8 = (kind == 2 || kind == 4 || kind == 7)
                ? (0 ..< 8).map { emptyScreen[screenOffset(col, row * 8 + $0)] }
                : tilePixels[kind]
            if let tile = hiresArt.getTile(kind, cavernIdx, pix8) {
                blitRGBA(&hiresCanvas, 1024, 512, tile, col * 32, row * 32)
            }
        }

        // Solar Power Generator light beam (cavern 18)
        if cavernIdx == 18 {
            for idx in 0 ..< 512 where attrBuf[idx] == 0x77 {
                let cx = (idx & 31) * 32, cy = (idx >> 5) * 32
                for dy in 0 ..< 32 {
                    for dx in 0 ..< 32 {
                        let off = ((cy + dy) * 1024 + (cx + dx)) * 4
                        hiresCanvas[off] = UInt8((UInt16(hiresCanvas[off]) + 255) / 2)
                        hiresCanvas[off + 1] = UInt8((UInt16(hiresCanvas[off + 1]) + 245) / 2)
                        hiresCanvas[off + 2] = UInt8((UInt16(hiresCanvas[off + 2]) + 110) / 2)
                    }
                }
            }
        }

        // Portal
        if let p = hiresArt.getPortal(cavernIdx, (portalAttr & 0x80) != 0) {
            blitRGBA(&hiresCanvas, 1024, 512, p, portalCol * 32, portalY * 4)
        }

        // Items
        for item in items where item.attr != 0 {
            if let s = hiresArt.getItem(cavernIdx) {
                blitRGBA(&hiresCanvas, 1024, 512, s, item.col * 32, item.row * 32)
            }
        }

        // Horizontal guardians (smooth directional animation without 14 Hz strobing)
        for g in hGuardians where g.attrSpeed != 0 {
            let posFrame = Int(g.frame)
            let facingLeft = posFrame >= 4
            let col = g.attrOff & 0x1F
            let sub = posFrame & 3
            let totalSub = col * 4 + sub
            let anim = facingLeft ? 4 + (((128 - totalSub) >> 1) & 3) : (totalSub >> 1) & 3
            if let s = hiresArt.getGuardian(cavernIdx, anim) {
                blitRGBA(&hiresCanvas, 1024, 512, s, col * 32 + sub * 8, (g.attrOff >> 5) * 32)
            }
        }

        // Vertical guardians / Skylabs
        if cavernIdx == 13 {
            for v in vGuardians {
                if let s = hiresArt.getGuardian(13, Int(v.frame) & 7, skylab: true) {
                    blitRGBA(&hiresCanvas, 1024, 512, s, v.col * 32, Int(v.yPx * 4))
                }
            }
        } else if cavernIdx >= 8 {
            let vAnim = Int((gameClock >> 3) & 3)
            for v in vGuardians {
                if let s = hiresArt.getGuardian(cavernIdx, vAnim, vguard: true) {
                    blitRGBA(&hiresCanvas, 1024, 512, s, v.col * 32, Int((v.yPx & 0x7F) * 4))
                }
            }
        }

        // Eugene
        if cavernIdx == 4, let s = hiresArt.getGuardian(4, 0, eugene: true) {
            blitRGBA(&hiresCanvas, 1024, 512, s, 15 * 32, Int(multiUseCoord & 0x7F) * 4)
        }

        // Kong Beast
        if (cavernIdx == 7 || cavernIdx == 11) && eugeneOrKongStatus != 2 {
            let up = (gameClock & 32) != 0 ? 1 : 0
            let (frame, ky) = eugeneOrKongStatus == 0 ? (up, 0) : (2 + up, Int(multiUseCoord) * 4)
            if let s = hiresArt.getGuardian(cavernIdx, frame, kong: true) {
                blitRGBA(&hiresCanvas, 1024, 512, s, 15 * 32, ky)
            }
        }

        // Miner Willy (HiRes: 8-frame bipedal stride locked 1:1 to 8px steps, idle stance, and front pivot turn)
        if !isDemo {
            let facingLeft = (willyFlags & 1) != 0
            let isMoving = (willyFlags & 0x02) != 0
            let wCol = willyAttrOff & 31
            let wSub = Int(willyFrame) & 3
            let wTotal = wCol * 4 + wSub
            let wStep8 = facingLeft ? ((128 - wTotal) >> 1) & 7 : (wTotal >> 1) & 7
            let wSprite: RGBASprite?
            if hiresWillyTurnTicks > 0 && airborne == 0, let turnSpr = hiresArt.getWillyTurn() {
                wSprite = turnSpr
            } else if !isMoving && airborne == 0 {
                wSprite = hiresArt.getWillyIdle(facingLeft: facingLeft)
            } else {
                wSprite = hiresArt.getWillyWalk(facingLeft: facingLeft, step: wStep8)
            }
            if let s = wSprite {
                blitRGBA(&hiresCanvas, 1024, 512, s, wCol * 32 + wSub * 8 - 8, Int((willyY2 >> 1) & 0x7F) * 4)
            }
        }

        // Death / cavern complete colour flash tint
        if state == .dying || state == .cavernCompleteCycle {
            let cIdx = Int((seqCounter & 7) | ((seqCounter & 0x40) != 0 ? 8 : 0))
            let rgb = spectrumPalette[cIdx]
            let r = UInt16(rgb.0), g = UInt16(rgb.1), b = UInt16(rgb.2)
            hiresCanvas.withUnsafeMutableBufferPointer { cv in
                var i = 0
                while i < cv.count {
                    cv[i] = UInt8((UInt16(cv[i]) + r) / 2)
                    cv[i + 1] = UInt8((UInt16(cv[i + 1]) + g) / 2)
                    cv[i + 2] = UInt8((UInt16(cv[i + 2]) + b) / 2)
                    i += 4
                }
            }
        }
    }
}
