// The Painter calls drawn with Core Graphics, in window points with y down (the context must be
// flipped). Text uses Menlo in place of egui's built-in Hack font: both are monospaced.

import AppKit
import ManicMinerCore

final class CGPainter: Painter {
    var ctx: CGContext?
    private var textures: [String: (CGImage, Bool)] = [:]
    private var fonts: [Int: NSFont] = [:]

    private static func cg(_ c: Color32) -> CGColor {
        CGColor(srgbRed: CGFloat(c.r) / 255, green: CGFloat(c.g) / 255, blue: CGFloat(c.b) / 255, alpha: CGFloat(c.a) / 255)
    }

    private static func cg(_ r: FRect) -> CGRect {
        CGRect(x: CGFloat(r.min.x), y: CGFloat(r.min.y), width: CGFloat(r.width), height: CGFloat(r.height))
    }

    func rectFilled(_ r: FRect, _ rounding: Float, _ c: Color32) {
        guard let ctx else { return }
        ctx.setFillColor(Self.cg(c))
        let rect = Self.cg(r)
        if rounding > 0 {
            let rad = min(CGFloat(rounding), rect.width / 2, rect.height / 2)
            ctx.addPath(CGPath(roundedRect: rect, cornerWidth: rad, cornerHeight: rad, transform: nil))
            ctx.fillPath()
        } else {
            ctx.fill(rect)
        }
    }

    func lineSegment(_ a: Pos2, _ b: Pos2, _ width: Float, _ c: Color32) {
        guard let ctx else { return }
        ctx.setStrokeColor(Self.cg(c))
        ctx.setLineWidth(CGFloat(width))
        ctx.setLineCap(.butt)
        ctx.beginPath()
        ctx.move(to: CGPoint(x: CGFloat(a.x), y: CGFloat(a.y)))
        ctx.addLine(to: CGPoint(x: CGFloat(b.x), y: CGFloat(b.y)))
        ctx.strokePath()
    }

    private func font(_ size: Float) -> NSFont {
        let key = Int((size * 8).rounded())
        if let f = fonts[key] { return f }
        let f = NSFont(name: "Menlo-Regular", size: CGFloat(size)) ?? NSFont.monospacedSystemFont(ofSize: CGFloat(size), weight: .regular)
        fonts[key] = f
        return f
    }

    func text(_ p: Pos2, _ align: Align2, _ s: String, _ size: Float, _ c: Color32) {
        guard let ctx, size > 0.5, !s.isEmpty else { return }
        let str = NSAttributedString(string: s, attributes: [.font: font(size), .foregroundColor: NSColor(cgColor: Self.cg(c)) ?? .white])
        let sz = str.size()
        let x = CGFloat(p.x) - sz.width / 2
        let y: CGFloat
        switch align {
        case .centerCenter: y = CGFloat(p.y) - sz.height / 2
        case .centerTop: y = CGFloat(p.y)
        case .centerBottom: y = CGFloat(p.y) - sz.height
        }
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current = NSGraphicsContext(cgContext: ctx, flipped: true)
        str.draw(at: CGPoint(x: x, y: y))
        NSGraphicsContext.restoreGraphicsState()
    }

    func setTexture(_ name: String, _ w: Int, _ h: Int, _ rgba: [UInt8], linear: Bool) {
        guard w > 0, h > 0, rgba.count >= w * h * 4,
              let provider = CGDataProvider(data: Data(rgba[0 ..< w * h * 4]) as CFData),
              let img = CGImage(width: w, height: h, bitsPerComponent: 8, bitsPerPixel: 32, bytesPerRow: w * 4,
                                space: CGColorSpace(name: CGColorSpace.sRGB)!,
                                bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.last.rawValue),
                                provider: provider, decode: nil, shouldInterpolate: linear, intent: .defaultIntent)
        else { return }
        textures[name] = (img, linear)
    }

    func image(_ name: String, _ r: FRect) {
        guard let ctx, let (img, linear) = textures[name] else { return }
        let rect = Self.cg(r)
        ctx.saveGState()
        ctx.interpolationQuality = linear ? .high : .none
        ctx.translateBy(x: rect.minX, y: rect.maxY)
        ctx.scaleBy(x: 1, y: -1)
        ctx.draw(img, in: CGRect(origin: .zero, size: rect.size))
        ctx.restoreGState()
    }
}
