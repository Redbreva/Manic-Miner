// The strip of twelve function-key buttons (F1-F12) along the bottom of the window.
// From Rust/src/key_strip.rs (v1.0).

public let stripHeight: Float = 54.0

private struct ButtonSpec {
    let fIndex: Int
    let fLabel: String
    let title: String
    let statusKey: String
}

private let buttonSpecs: [ButtonSpec] = [
    ButtonSpec(fIndex: 1, fLabel: "F1", title: "START", statusKey: "start"),
    ButtonSpec(fIndex: 2, fLabel: "F2", title: "PAUSE", statusKey: "pause"),
    ButtonSpec(fIndex: 3, fLabel: "F3", title: "MUSIC", statusKey: "music"),
    ButtonSpec(fIndex: 4, fLabel: "F4", title: "SOUND", statusKey: "sound"),
    ButtonSpec(fIndex: 5, fLabel: "F5", title: "CAVERN -", statusKey: "cav_prev"),
    ButtonSpec(fIndex: 6, fLabel: "F6", title: "CAVERN +", statusKey: "cav_next"),
    ButtonSpec(fIndex: 7, fLabel: "F7", title: "CHEAT", statusKey: "cheat"),
    ButtonSpec(fIndex: 8, fLabel: "F8", title: "SPEED", statusKey: "speed"),
    ButtonSpec(fIndex: 9, fLabel: "F9", title: "RETRY", statusKey: "retry"),
    ButtonSpec(fIndex: 10, fLabel: "F10", title: "FULLSCRN", statusKey: "fullscreen"),
    ButtonSpec(fIndex: 11, fLabel: "F11", title: "DEMO", statusKey: "demo"),
    ButtonSpec(fIndex: 12, fLabel: "F12", title: "HI-RES", statusKey: "hires"),
]

/// Draws the strip and returns the button clicked this frame, if any.
func drawKeyStrip(_ painter: Painter, _ rect: FRect, _ status: [String: String], hover: Pos2?, click: Pos2?) -> Int? {
    painter.rectFilled(rect, 0, Color32(24, 24, 28))
    painter.lineSegment(rect.min, Pos2(rect.max.x, rect.min.y), 2.0, Color32(95, 90, 82))

    let marginX: Float = 8.0
    let gap: Float = 4.0
    let totalW = max(rect.width - 2.0 * marginX, 240.0)
    let btnW = (totalW - gap * 11.0) / 12.0
    let btnH = stripHeight - 10.0

    var clicked: Int?
    for (idx, spec) in buttonSpecs.enumerated() {
        let bx = rect.left + marginX + Float(idx) * (btnW + gap)
        let by = rect.top + 5.0
        let btn = FRect.fromMinSize(Pos2(bx, by), btnW, btnH)

        if let c = click, btn.contains(c) { clicked = spec.fIndex }
        let hovered = hover.map { btn.contains($0) } ?? false
        let isHires = spec.fIndex == 12 && status["hires"] == "HI-RES"

        let base: Color32, topC: Color32, botC: Color32
        if isHires {
            base = hovered ? Color32(64, 158, 228) : Color32(44, 132, 200)
            topC = Color32(110, 195, 255)
            botC = Color32(20, 68, 115)
        } else if hovered {
            base = Color32(212, 52, 34)
            topC = Color32(246, 108, 86)
            botC = Color32(108, 16, 10)
        } else {
            base = Color32(178, 34, 22)
            topC = Color32(222, 74, 54)
            botC = Color32(108, 16, 10)
        }

        painter.rectFilled(btn.expand(1.0), 4.0, Color32(10, 10, 12))
        painter.rectFilled(btn, 4.0, base)
        painter.lineSegment(Pos2(btn.left + 2.0, btn.top + 1.0), Pos2(btn.right - 2.0, btn.top + 1.0), 2.0, topC)
        painter.lineSegment(Pos2(btn.left + 2.0, btn.bottom - 2.0), Pos2(btn.right - 2.0, btn.bottom - 2.0), 2.0, botC)

        let cx = btn.center.x
        painter.text(Pos2(cx, btn.top + 3.0), .centerTop, spec.fLabel, 11.0, .white)
        painter.text(Pos2(cx, btn.top + 17.0), .centerTop, spec.title, 9.5, Color32(255, 232, 190))
        if let badge = status[spec.statusKey] {
            let bCol = ["ON", "HI-RES", "RUN", "FULL"].contains(badge) ? Color32(160, 255, 175) : Color32(220, 220, 230)
            painter.text(Pos2(cx, btn.bottom - 3.0), .centerBottom, badge, 9.0, bCol)
        }
    }
    return clicked
}
