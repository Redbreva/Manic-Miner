// The ZX Spectrum 48K's 256x192 screen, its 32x24 colour attributes and sprite drawing.
// From Rust/src/spectrum.rs (v1.0).

public typealias RGB = (UInt8, UInt8, UInt8)

public let spectrumPalette: [RGB] = [
    (0x00, 0x00, 0x00), // 0: black
    (0x00, 0x00, 0xD7), // 1: blue
    (0xD7, 0x00, 0x00), // 2: red
    (0xD7, 0x00, 0xD7), // 3: magenta
    (0x00, 0xD7, 0x00), // 4: green
    (0x00, 0xD7, 0xD7), // 5: cyan
    (0xD7, 0xD7, 0x00), // 6: yellow
    (0xD7, 0xD7, 0xD7), // 7: white
    (0x00, 0x00, 0x00), // 8: bright black
    (0x00, 0x00, 0xFF), // 9: bright blue
    (0xFF, 0x00, 0x00), // 10: bright red
    (0xFF, 0x00, 0xFF), // 11: bright magenta
    (0x00, 0xFF, 0x00), // 12: bright green
    (0x00, 0xFF, 0xFF), // 13: bright cyan
    (0xFF, 0xFF, 0x00), // 14: bright yellow
    (0xFF, 0xFF, 0xFF), // 15: bright white
]

public let screenWidth = 256
public let screenHeight = 192
public let border = 8
public let totalWidth = screenWidth + border * 2
public let totalHeight = screenHeight + border * 2

@inline(__always) func yRowOffset(_ y: Int) -> Int {
    ((y & 0xC0) << 5) | ((y & 0x07) << 8) | ((y & 0x38) << 2)
}

@inline(__always) func screenOffset(_ xByte: Int, _ y: Int) -> Int {
    yRowOffset(y) + (xByte & 0x1F)
}

func attrAddrToRC(_ addr: UInt16) -> (Int, Int) {
    let off = Int(addr &- 0x5C00)
    return ((off >> 5) & 0x0F, off & 0x1F)
}

func screenBufAddrToRC(_ addr: UInt16) -> (Int, Int) {
    let off = Int(addr & 0x0FFF)
    let third = (off >> 11) & 1
    let charRow = (off >> 5) & 7
    let col = off & 31
    return (third * 8 + charRow, col)
}

/// A text written with print_message, kept so the Hi-Res picture can draw it in a real font.
public struct TextKey: Hashable, Comparable {
    public let col: Int, row: Int
    public static func < (a: TextKey, b: TextKey) -> Bool { (a.col, a.row) < (b.col, b.row) }
}

public final class SpectrumDisplay {
    public var hiresMode: Bool
    public var pixels = [UInt8](repeating: 0, count: 6144)
    public var attrs = [UInt8](repeating: 0, count: 768)
    public var borderColor: UInt8 = 0
    public var flashCounter: UInt8 = 0
    public var flashInvert = false
    public var hiresTexts: [TextKey: String] = [:]
    public var hiresAirFrac: Float?

    init(hiresMode: Bool) { self.hiresMode = hiresMode }

    func clear(_ attr: UInt8) {
        for i in pixels.indices { pixels[i] = 0 }
        for i in attrs.indices { attrs[i] = attr }
        hiresTexts.removeAll()
        hiresAirFrac = nil
    }

    func clearBottomThird() {
        for i in 4096 ..< 6144 { pixels[i] = 0 }
        hiresTexts = hiresTexts.filter { $0.key.row < 16 }
        hiresAirFrac = nil
    }

    func clearTopTwoThirds() {
        for i in 0 ..< 4096 { pixels[i] = 0 }
        hiresTexts = hiresTexts.filter { $0.key.row >= 16 }
    }

    func setTopAttrs(_ value: UInt8) {
        for i in 0 ..< 512 { attrs[i] = value }
    }

    func tickFlash() {
        flashCounter = (flashCounter &+ 1) & 0x1F
        flashInvert = (flashCounter & 0x10) != 0
    }

    func drawChar(_ col: Int, _ row: Int, _ ch: UInt8) {
        let g = Font.glyph(ch)
        let baseY = row * 8
        for py in 0 ..< 8 { pixels[screenOffset(col, baseY + py)] = g[py] }
    }

    func printMessage(_ col: Int, _ row: Int, _ text: String) {
        hiresTexts[TextKey(col: col, row: row)] = text
        for (i, b) in text.utf8.enumerated() {
            let c = (col + i) & 0x1F
            let r = row + ((col + i) >> 5)
            if r < 24 { drawChar(c, r, b) }
        }
    }

    /// Draws a 16x16 sprite; with `blendCollide`, returns true (and stops) on touching set pixels.
    @discardableResult
    static func drawSprite(_ buf: inout [UInt8], _ xByte: Int, _ y: Int, _ sprite: ArraySlice<UInt8>,
                           blendCollide: Bool, orOnly: Bool) -> Bool {
        let s = sprite.startIndex
        for py in 0 ..< 16 {
            let yy = y + py
            if yy >= 192 { break }
            let off = yRowOffset(yy) + (xByte & 0x1F)
            let b0 = sprite[s + py * 2]
            let b1 = sprite[s + py * 2 + 1]
            if orOnly {
                buf[off] |= b0
                buf[off + 1] |= b1
            } else if blendCollide {
                if (b0 & buf[off]) != 0 || (b1 & buf[off + 1]) != 0 { return true }
                buf[off] |= b0
                buf[off + 1] |= b1
            } else {
                buf[off] = b0
                buf[off + 1] = b1
            }
        }
        return false
    }

    public func attrColors(_ attrByte: UInt8) -> (ink: RGB, paper: RGB) {
        let bright: UInt8 = (attrByte & 0x40) != 0 ? 8 : 0
        var ink = Int((attrByte & 7) | bright)
        var paper = Int(((attrByte >> 3) & 7) | bright)
        if flashInvert && (attrByte & 0x80) != 0 { swap(&ink, &paper) }
        return (spectrumPalette[ink], spectrumPalette[paper])
    }

    /// The screen as 256x192 RGBA.
    public func renderRGBA(_ out: inout [UInt8]) {
        out.withUnsafeMutableBufferPointer { o in
            for y in 0 ..< screenHeight {
                let rowBase = yRowOffset(y)
                let attrRow = (y >> 3) * 32
                for col in 0 ..< 32 {
                    let b = pixels[rowBase + col]
                    let (ink, paper) = attrColors(attrs[attrRow + col])
                    let dstX = col * 8
                    for bit in 0 ..< 8 {
                        let c = (b >> (7 - bit)) & 1 != 0 ? ink : paper
                        let idx = (y * screenWidth + dstX + bit) * 4
                        o[idx] = c.0
                        o[idx + 1] = c.1
                        o[idx + 2] = c.2
                        o[idx + 3] = 255
                    }
                }
            }
        }
    }
}
