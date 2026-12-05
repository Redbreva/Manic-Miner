// The original game's 64K memory image (ManicMiner.bin) and the parts the game reads from it.
// From Rust/src/data.rs (v1.0).

import Foundation

public final class GameData {
    public let mem: [UInt8]

    public init(mem: [UInt8]) {
        precondition(mem.count == 65536, "ManicMiner.bin must be 64K")
        self.mem = mem
    }

    /// Loads ManicMiner.bin from a file.
    public convenience init?(contentsOf url: URL) {
        guard let d = try? Data(contentsOf: url), d.count == 65536 else { return nil }
        self.init(mem: [UInt8](d))
    }

    func willySprite(_ idx: Int) -> ArraySlice<UInt8> {
        let base = 0x8200 + (idx & 7) * 32
        return mem[base ..< base + 32]
    }

    func titleScreenTune() -> [(UInt8, UInt8, UInt8)] {
        var out: [(UInt8, UInt8, UInt8)] = []
        var i = 0x846E
        while i + 2 < mem.count && mem[i] != 0xFF {
            out.append((mem[i], mem[i + 1], mem[i + 2]))
            i += 3
        }
        return out
    }

    func inGameTune() -> ArraySlice<UInt8> { mem[0x858C ..< 0x85CC] }
    func titleScreenBanner() -> ArraySlice<UInt8> { mem[0x9D00 ..< 0x9E00] }
    func bottomAttributes() -> ArraySlice<UInt8> { mem[0x9E00 ..< 0xA000] }
    func titleScreenTop() -> ArraySlice<UInt8> { mem[0xA000 ..< 0xB000] }
    func swordfishSprite() -> ArraySlice<UInt8> { mem[0xB2E0 ..< 0xB300] }
    func plinthSprite() -> ArraySlice<UInt8> { mem[0xB6E0 ..< 0xB700] }
    func bootSprite() -> ArraySlice<UInt8> { mem[0xBAE0 ..< 0xBB00] }

    func cavern(_ idx: Int) -> ArraySlice<UInt8> {
        let base = 0xB000 + (idx % 20) * 0x400
        return mem[base ..< base + 0x400]
    }
}

extension UInt8 {
    /// Rust's saturating_sub / saturating_add.
    func subtractingSaturating(_ b: UInt8) -> UInt8 { self > b ? self - b : 0 }
    func addingSaturating(_ b: UInt8) -> UInt8 { UInt16(self) + UInt16(b) > 255 ? 255 : self + b }
}
