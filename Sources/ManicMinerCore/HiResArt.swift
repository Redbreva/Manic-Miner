// The sprite files: 32x32 Hi-Res tiles, 64x64 Hi-Res sprites, the title pictures and the
// Lo-Res (Spectrum) overrides. From Rust/src/hires_art.rs (v1.0).
//
// The PNGs are read with the small decoder below, straight to RGBA bytes as the Rust `image`
// crate read them (no colour management, no premultiplying). Every file is already the size the
// game asks for, so the Rust version's resizing never happened and is not needed here.

import Compression
import Foundation

public struct RGBASprite {
    public let w: Int, h: Int
    public var data: [UInt8]

    init(_ w: Int, _ h: Int) {
        self.w = w; self.h = h
        data = [UInt8](repeating: 0, count: w * h * 4)
    }

    init(w: Int, h: Int, data: [UInt8]) { self.w = w; self.h = h; self.data = data }
}

/// Reads 8-bit RGB / RGBA / grey / palette PNGs (not interlaced) to RGBA.
enum PNG {
    static func decode(_ url: URL) -> RGBASprite? {
        guard let d = try? Data(contentsOf: url) else { return nil }
        return decode([UInt8](d))
    }

    static func decode(_ b: [UInt8]) -> RGBASprite? {
        guard b.count > 8, b[0 ..< 8].elementsEqual([137, 80, 78, 71, 13, 10, 26, 10]) else { return nil }
        func u32(_ i: Int) -> Int { Int(b[i]) << 24 | Int(b[i + 1]) << 16 | Int(b[i + 2]) << 8 | Int(b[i + 3]) }
        var p = 8
        var w = 0, h = 0, depth = 0, colorType = 0, interlace = 0
        var idat: [UInt8] = []
        var palette: [UInt8] = []
        var trns: [UInt8] = []
        while p + 8 <= b.count {
            let len = u32(p)
            let type = String(bytes: b[p + 4 ..< p + 8], encoding: .ascii) ?? ""
            let body = p + 8
            guard body + len <= b.count else { return nil }
            switch type {
            case "IHDR":
                w = u32(body); h = u32(body + 4)
                depth = Int(b[body + 8]); colorType = Int(b[body + 9]); interlace = Int(b[body + 12])
            case "PLTE": palette = Array(b[body ..< body + len])
            case "tRNS": trns = Array(b[body ..< body + len])
            case "IDAT": idat.append(contentsOf: b[body ..< body + len])
            default: break
            }
            if type == "IEND" { break }
            p = body + len + 4
        }
        guard w > 0, h > 0, depth == 8, interlace == 0, idat.count > 6 else { return nil }
        let channels: Int
        switch colorType {
        case 0: channels = 1
        case 2: channels = 3
        case 3: channels = 1
        case 4: channels = 2
        case 6: channels = 4
        default: return nil
        }
        let stride = w * channels
        let rawSize = h * (stride + 1)
        // zlib stream: skip the 2-byte header; Compression's ZLIB is raw DEFLATE.
        var raw = [UInt8](repeating: 0, count: rawSize)
        let got = idat.withUnsafeBufferPointer { src in
            raw.withUnsafeMutableBufferPointer { dst in
                compression_decode_buffer(dst.baseAddress!, rawSize, src.baseAddress! + 2, src.count - 2, nil, COMPRESSION_ZLIB)
            }
        }
        guard got == rawSize else { return nil }
        // Undo the row filters.
        var px = [UInt8](repeating: 0, count: h * stride)
        for y in 0 ..< h {
            let filter = raw[y * (stride + 1)]
            let src = y * (stride + 1) + 1
            let dst = y * stride
            for x in 0 ..< stride {
                let a = x >= channels ? Int(px[dst + x - channels]) : 0
                let up = y > 0 ? Int(px[dst - stride + x]) : 0
                let c = (x >= channels && y > 0) ? Int(px[dst - stride + x - channels]) : 0
                let v = Int(raw[src + x])
                let out: Int
                switch filter {
                case 0: out = v
                case 1: out = v + a
                case 2: out = v + up
                case 3: out = v + (a + up) / 2
                case 4:
                    let pp = a + up - c
                    let pa = abs(pp - a), pb = abs(pp - up), pc = abs(pp - c)
                    out = v + ((pa <= pb && pa <= pc) ? a : (pb <= pc ? up : c))
                default: return nil
                }
                px[dst + x] = UInt8(truncatingIfNeeded: out)
            }
        }
        var rgba = [UInt8](repeating: 255, count: w * h * 4)
        for i in 0 ..< w * h {
            switch colorType {
            case 6:
                rgba[i * 4] = px[i * 4]; rgba[i * 4 + 1] = px[i * 4 + 1]
                rgba[i * 4 + 2] = px[i * 4 + 2]; rgba[i * 4 + 3] = px[i * 4 + 3]
            case 2:
                rgba[i * 4] = px[i * 3]; rgba[i * 4 + 1] = px[i * 3 + 1]; rgba[i * 4 + 2] = px[i * 3 + 2]
            case 0:
                rgba[i * 4] = px[i]; rgba[i * 4 + 1] = px[i]; rgba[i * 4 + 2] = px[i]
            case 4:
                rgba[i * 4] = px[i * 2]; rgba[i * 4 + 1] = px[i * 2]; rgba[i * 4 + 2] = px[i * 2]
                rgba[i * 4 + 3] = px[i * 2 + 1]
            default: // palette
                let k = Int(px[i])
                if k * 3 + 2 < palette.count {
                    rgba[i * 4] = palette[k * 3]; rgba[i * 4 + 1] = palette[k * 3 + 1]; rgba[i * 4 + 2] = palette[k * 3 + 2]
                }
                if k < trns.count { rgba[i * 4 + 3] = trns[k] }
            }
        }
        return RGBASprite(w: w, h: h, data: rgba)
    }
}

/// A Lo-Res override from sprites_lores/<name>.png as Spectrum bit rows (a pixel is set when its
/// alpha is over 128), or nil when there is no such file.
func loadLoresBits(_ assetsDir: URL?, _ name: String, _ w: Int, _ h: Int) -> [UInt8]? {
    guard let dir = assetsDir else { return nil }
    let url = dir.appendingPathComponent("sprites_lores").appendingPathComponent("\(name).png")
    guard FileManager.default.fileExists(atPath: url.path), let img = PNG.decode(url), img.w == w, img.h == h else { return nil }
    var out: [UInt8] = []
    out.reserveCapacity((w / 8) * h)
    for py in 0 ..< h {
        for bx in 0 ..< (w / 8) {
            var byte: UInt8 = 0
            for bit in 0 ..< 8 {
                let px = bx * 8 + bit
                if img.data[(py * w + px) * 4 + 3] > 128 { byte |= 1 << (7 - bit) }
            }
            out.append(byte)
        }
    }
    return out
}

public final class HiResArtBank {
    public let assetsDir: URL?
    private var rawCache: [String: RGBASprite?] = [:]
    private var tileDynCache: [String: RGBASprite] = [:]

    public init(assetsDir: URL?) { self.assetsDir = assetsDir }

    private func loadCached(_ name: String, _ w: Int, _ h: Int) -> RGBASprite? {
        if let hit = rawCache[name] { return hit }
        var loaded: RGBASprite?
        if let d = assetsDir,
           let img = PNG.decode(d.appendingPathComponent("sprites_hires").appendingPathComponent("\(name).png")),
           img.w == w, img.h == h {
            loaded = img
        }
        rawCache[name] = .some(loaded)
        return loaded
    }

    public func getWilly(_ frameIdx: Int) -> RGBASprite? { loadCached("WILLY-\(frameIdx & 7)", 64, 64) }

    public func getWillyWalk(facingLeft: Bool, step: Int) -> RGBASprite? {
        let key = facingLeft ? "WILLY-L-\(step & 7)" : "WILLY-R-\(step & 7)"
        if let s = loadCached(key, 64, 64) { return s }
        return getWilly((facingLeft ? 4 : 0) + ((step >> 1) & 3))
    }

    public func getWillyIdle(facingLeft: Bool) -> RGBASprite? {
        if let s = loadCached(facingLeft ? "WILLY-IDLE-L" : "WILLY-IDLE-R", 64, 64) { return s }
        return getWilly(facingLeft ? 5 : 1)
    }

    public func getWillyTurn() -> RGBASprite? {
        loadCached("WILLY-TURN", 64, 64)
    }

    /// The 1024x256 Hi-Res title picture (also the top third of The Final Barrier).
    func getTitlePicture() -> RGBASprite? { loadCached("TITLE-PICTURE", 1024, 256) }

    /// The title-screen version of the picture, with the cavern openings filled in.
    public func getTitleScreenPicture() -> RGBASprite? {
        if let p = loadCached("TITLE-PICTURE-FULL", 1024, 256) { return p }
        return getTitlePicture()
    }

    /// The 1024x256 middle third of the title screen (logo, PRESS ENTER, piano keyboard).
    public func getTitleLogo() -> RGBASprite? { loadCached("TITLE-LOGO", 1024, 256) }

    func getItem(_ cavern: Int) -> RGBASprite? { loadCached(String(format: "C%02d-ITEM", cavern), 32, 32) }

    func getPortal(_ cavern: Int, _ flashing: Bool) -> RGBASprite? {
        loadCached(String(format: flashing ? "C%02d-PORTAL-OPEN" : "C%02d-PORTAL", cavern), 64, 64)
    }

    private static let tileNames = ["", "FLOOR", "CRUMB", "WALL", "CONV", "NAST1", "NAST2", "EXTRA"]

    func getTile(_ kind: Int, _ cavern: Int, _ pix8: [UInt8]) -> RGBASprite? {
        guard kind < 8 else { return nil }
        let tName = Self.tileNames[kind]
        if tName.isEmpty { return nil }
        let file = String(format: "C%02d-", cavern) + tName
        if kind == 2 || kind == 4 {
            let key = "\(kind) \(cavern) \(pix8)"
            if let s = tileDynCache[key] { return s }
            guard let base = loadCached(file, 32, 32) else { return nil }
            var out = RGBASprite(32, 32)
            if kind == 2 {
                // Crumbling floor: each step moves the bitmap down a row, so shift the tile down 4 px
                // per empty leading row and clip it at the bottom of the cell.
                if let drop = pix8.firstIndex(where: { $0 != 0 }) {
                    if drop == 0 {
                        out = base
                    } else {
                        let shift = drop * 4
                        for y in 0 ..< (32 - shift) {
                            let dst = (y + shift) * 32 * 4
                            out.data.replaceSubrange(dst ..< dst + 128, with: base.data[y * 128 ..< (y + 1) * 128])
                        }
                    }
                }
            } else {
                // Conveyor scroll
                var phase = 0
                for bit in 0 ..< 8 where (pix8[0] >> (7 - bit)) & 1 != 0 {
                    phase = bit
                    break
                }
                let shift = (phase * 4) % 32
                for y in 0 ..< 32 {
                    for x in 0 ..< 32 {
                        let sx = (x + 32 - shift) % 32
                        let s = (y * 32 + sx) * 4, d = (y * 32 + x) * 4
                        out.data[d] = base.data[s]; out.data[d + 1] = base.data[s + 1]
                        out.data[d + 2] = base.data[s + 2]; out.data[d + 3] = base.data[s + 3]
                    }
                }
            }
            tileDynCache[key] = out
            return out
        }
        if kind == 7 && pix8[5] == 0x08 && pix8[6] == 0x06 && pix8[7] == 0x06 {
            // Kong Beast switch hit by Willy: lever swung to the right
            if let s = loadCached(file + "-ON", 32, 32) { return s }
        }
        return loadCached(file, 32, 32)
    }

    func getGuardian(_ cavern: Int, _ frame: Int, kong: Bool = false, eugene: Bool = false,
                     skylab: Bool = false, vguard: Bool = false) -> RGBASprite? {
        let name: String
        if eugene {
            name = "C04-EUGENE"
        } else if kong {
            name = String(format: "C%02d-KONG-%d", cavern, frame & 3)
        } else if skylab {
            name = "C13-SKYLAB-\(frame & 7)"
        } else if vguard {
            name = String(format: "C%02d-VGUARD-%d", cavern, frame & 3)
        } else {
            name = String(format: "C%02d-HGUARD-%d", cavern, frame & 7)
        }
        return loadCached(name, 64, 64)
    }
}

/// Draws `src` onto an RGBA canvas at (dx, dy) with its alpha, as the Rust version did.
func blitRGBA(_ dst: inout [UInt8], _ dstW: Int, _ dstH: Int, _ src: RGBASprite, _ dx: Int, _ dy: Int) {
    src.data.withUnsafeBufferPointer { s in
        dst.withUnsafeMutableBufferPointer { d in
            for sy in 0 ..< src.h {
                let ty = dy + sy
                if ty < 0 || ty >= dstH { continue }
                for sx in 0 ..< src.w {
                    let tx = dx + sx
                    if tx < 0 || tx >= dstW { continue }
                    let so = (sy * src.w + sx) * 4
                    let a = UInt32(s[so + 3])
                    if a == 0 { continue }
                    let doff = (ty * dstW + tx) * 4
                    if a == 255 {
                        d[doff] = s[so]; d[doff + 1] = s[so + 1]; d[doff + 2] = s[so + 2]; d[doff + 3] = s[so + 3]
                    } else {
                        let inv = 255 - a
                        d[doff] = UInt8((UInt32(s[so]) * a + UInt32(d[doff]) * inv) / 255)
                        d[doff + 1] = UInt8((UInt32(s[so + 1]) * a + UInt32(d[doff + 1]) * inv) / 255)
                        d[doff + 2] = UInt8((UInt32(s[so + 2]) * a + UInt32(d[doff + 2]) * inv) / 255)
                        d[doff + 3] = 255
                    }
                }
            }
        }
    }
}
