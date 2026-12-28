// The proof that the Swift game matches v1.0: each script in Tests/TraceScripts is run frame by
// frame and its whole log (game state, every drawing call, texture upload and sound) must have the
// line count and FNV-1a 64 hash of the log the Rust v1.0 trace harness printed for the same script.
// The pinned values come from the Rust logs, never from the Swift ones.

import Foundation
import XCTest
@testable import ManicMinerCore

final class TraceTests: XCTestCase {
    static let repo = URL(fileURLWithPath: #filePath)
        .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()

    static func gameData() throws -> GameData {
        let url = repo.appendingPathComponent("Original_Source/ManicMiner.bin")
        return try XCTUnwrap(GameData(contentsOf: url), "Original_Source/ManicMiner.bin is missing or not 64K")
    }

    func check(_ name: String, frames: Int, hires: Bool, lines expectedLines: Int, hash expectedHash: UInt64) throws {
        let script = try String(contentsOf: Self.repo.appendingPathComponent("Tests/TraceScripts/\(name).txt"),
                                encoding: .utf8)
        let lines = Trace.run(script: script, frames: frames, hires: hires, data: try Self.gameData(),
                              assetsDir: Self.repo.appendingPathComponent("assets"))
        XCTAssertEqual(lines.count, expectedLines, "\(name): line count")
        XCTAssertEqual(String(Trace.hash(lines), radix: 16), String(expectedHash, radix: 16), "\(name): log hash")
    }

    func testGameData() throws {
        XCTAssertEqual(String(fnv1a(try Self.gameData().mem), radix: 16), "b15e29e303217b65")
    }

    /// P was a walk-right key too, and walking ends a pause, so it paused for one frame only.
    func testPPausesAndCarriesOn() throws {
        let script = "@5 tap F1\n@40 down P\n@46 up P\n@80 down P\n@86 up P\n"
        let states = Trace.run(script: script, frames: 120, hires: false, data: try Self.gameData(),
                               assetsDir: Self.repo.appendingPathComponent("assets"))
            .filter { $0.hasPrefix("G ") }.map { $0.split(separator: " ")[1] }
        XCTAssertEqual(states[39], "2", "playing before P")
        XCTAssertTrue(states[42 ... 78].allSatisfy { $0 == "3" }, "still paused after P is let go")
        XCTAssertEqual(states[84], "2", "P carries on")
    }

    /// Hi-Res title and demo through all 20 caverns, key strip hovers, a window resize.
    /// Hash updated for video-extracted 8-frame HiRes Willy sprites; line count unchanged.
    func testUI1HiResTitleAndDemo() throws {
        try check("ui1", frames: 5060, hires: true, lines: 1_015_788, hash: 0x900da447edd3df0b)
    }

    /// Spectrum mode: deaths, game over, the cheat, pause, music, function keys, key strip clicks (toggles HiRes at frame 1710).
    /// Hash updated for new HiRes Willy sprites in frames 1710..1899; line count unchanged.
    func testUI2SpectrumMode() throws {
        try check("ui2", frames: 1900, hires: false, lines: 191_004, hash: 0x17c216453c70b697)
    }

    /// Hi-Res play: items, portals, Kong switches, Skylabs, the beam, extra life, game over.
    /// Hash updated for video-extracted 8-frame walk (halved cadence), idle & turn HiRes Willy sprites; line count unchanged.
    func testUI3HiResPlay() throws {
        try check("ui3", frames: 7260, hires: true, lines: 1_671_170, hash: 0xf924d94d12a73924)
    }
}
