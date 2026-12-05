// The drawing calls the Rust version made on egui's painter, in egui's own geometry (f32
// points). The app draws them with Core Graphics; the trace logs them.

import Foundation

public struct Pos2: Equatable {
    public var x: Float, y: Float
    public init(_ x: Float, _ y: Float) { self.x = x; self.y = y }
}

public struct FRect: Equatable {
    public var min: Pos2, max: Pos2
    public init(min: Pos2, max: Pos2) { self.min = min; self.max = max }
    public static func fromMinSize(_ min: Pos2, _ w: Float, _ h: Float) -> FRect {
        FRect(min: min, max: Pos2(min.x + w, min.y + h))
    }
    public var width: Float { max.x - min.x }
    public var height: Float { max.y - min.y }
    public var left: Float { min.x }
    public var top: Float { min.y }
    public var right: Float { max.x }
    public var bottom: Float { max.y }
    public var center: Pos2 { Pos2((min.x + max.x) / 2, (min.y + max.y) / 2) }
    public func contains(_ p: Pos2) -> Bool { min.x <= p.x && p.x <= max.x && min.y <= p.y && p.y <= max.y }
    public func expand(_ a: Float) -> FRect { FRect(min: Pos2(min.x - a, min.y - a), max: Pos2(max.x + a, max.y + a)) }
}

/// An sRGB colour, not premultiplied (egui's from_rgb / from_rgba_unmultiplied).
public struct Color32: Equatable {
    public var r: UInt8, g: UInt8, b: UInt8, a: UInt8
    public init(_ r: UInt8, _ g: UInt8, _ b: UInt8, _ a: UInt8 = 255) { self.r = r; self.g = g; self.b = b; self.a = a }
    public init(_ c: RGB, _ a: UInt8 = 255) { self.init(c.0, c.1, c.2, a) }
    public static let black = Color32(0, 0, 0)
    public static let white = Color32(255, 255, 255)
}

public enum Align2: String { case centerCenter = "CenterCenter", centerTop = "CenterTop", centerBottom = "CenterBottom" }

public protocol Painter: AnyObject {
    func rectFilled(_ r: FRect, _ rounding: Float, _ c: Color32)
    func lineSegment(_ a: Pos2, _ b: Pos2, _ width: Float, _ c: Color32)
    /// Monospaced text, `size` in points, anchored at `p` by `align`.
    func text(_ p: Pos2, _ align: Align2, _ s: String, _ size: Float, _ c: Color32)
    /// Uploads (or replaces) a texture's RGBA pixels; `linear` smooths it when scaled, otherwise
    /// each pixel stays a sharp square.
    func setTexture(_ name: String, _ w: Int, _ h: Int, _ rgba: [UInt8], linear: Bool)
    /// Draws a texture stretched over `r`.
    func image(_ name: String, _ r: FRect)
}
