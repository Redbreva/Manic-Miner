import Foundation
import XCTest
@testable import ManicMinerCore

/// What the controller's rumble follows: each moment is noted once, when it happens, and an ordinary step or jump is not.
final class JoltTests: XCTestCase {
    private func game() throws -> ManicMinerGame {
        ManicMinerGame(data: try TraceTests.gameData(), hiresMode: false, assetsDir: TraceTests.repo.appendingPathComponent("assets"), soundOutput: nil)
    }

    /// Dropped from everywhere there is in the first cavern: he feels the longer falls he survives, and the ones he doesn't
    func testFalls() throws {
        let game = try game()
        var short = 0, long = 0, deadly = 0
        for off in 0 ..< 12 * 32 where off & 31 < 31 {
            game.startNewGame(false)
            let empty = game.tileAttrs[0]
            guard [0, 1, 32, 33].allSatisfy({ game.emptyAttr[off + $0] == empty }) else { continue }
            game.tracePlaceWilly(off, UInt8(off >> 5) << 4)
            var fell: UInt8 = 0
            for _ in 0 ..< 60 {
                fell = max(fell, game.airborne)
                game.stepGameFrame(InputState())
                let jolt = game.takeJolt()
                if game.state == .dying {
                    XCTAssertEqual(jolt, .death)
                    deadly += 1
                    break
                }
                guard game.airborne == 0 else { XCTAssertNil(jolt); continue }
                if fell >= 8 {
                    XCTAssertEqual(jolt, .landing(Float(fell - 8) / 3))
                    long += 1
                } else {
                    XCTAssertTrue(jolt == nil || jolt == .crumbling, "\(String(describing: jolt)) after \(fell)")
                    short += 1
                }
                break
            }
        }
        XCTAssertGreaterThan(short, 20)
        XCTAssertGreaterThan(long, 20)
        XCTAssertGreaterThan(deadly, 20)
    }

    func testCrumblingFloor() throws {
        let game = try game()
        game.startNewGame(false)
        let crumbly = game.tileAttrs[2]
        let below = try XCTUnwrap((64 ..< 511).first { game.emptyAttr[$0] == crumbly && game.emptyAttr[$0 + 1] == crumbly })
        game.tracePlaceWilly(below - 64, UInt8((below - 64) >> 5) << 4)
        var felt: [Jolt] = []
        for _ in 0 ..< 8 {
            game.stepGameFrame(InputState())
            if let j = game.takeJolt() { felt.append(j) }
        }
        XCTAssertEqual(felt, Array(repeating: .crumbling, count: 7) + [.gaveWay])
    }

    func testKongFallsAndLands() throws {
        let game = try game()
        game.startNewGame(false)
        game.loadCavern(7)
        var felt: [Int: Jolt] = [:]
        for n in 0 ..< 60 {
            game.tracePlaceWilly(18, 0)
            game.stepGameFrame(InputState())
            if let j = game.takeJolt() { felt[n] = j }
        }
        XCTAssertEqual(felt, [0: .kongFalls, 25: .kongLands])
    }

    func testTheBoot() throws {
        let game = try game()
        game.startNewGame(false)
        game.lives = 0
        game.state = .dying
        game.seqCounter = 71
        var felt: [Jolt] = []
        for _ in 0 ..< 400 where game.state != .titleTune {
            game.update(0.05, InputState())
            if let j = game.takeJolt() { felt.append(j) }
        }
        XCTAssertEqual(game.state, .titleTune)
        XCTAssertEqual(felt, [.boot])
    }
}
