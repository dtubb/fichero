import CoreGraphics

/// What a finished two-finger gesture does, from its accumulated deltas (#7037). Pure, so the rule is testable
/// without an NSEvent: the axis is read from the totals; a horizontal swipe steps a sibling only when the scaled
/// image cannot pan horizontally; a vertical one flips the rendition only when nothing pans (or in ladder mode).
enum SwipeDecision: Equatable {
    case sibling(Int)
    case rendition(Int)

    static let threshold: CGFloat = 60

    static func outcome(
        accumulatedX: CGFloat, accumulatedY: CGFloat,
        canPanHorizontally: Bool, canPanVertically: Bool,
        verticalSwipeAlwaysNavigates: Bool
    ) -> SwipeDecision? {
        let horizontalIntent = abs(accumulatedX) > abs(accumulatedY)
        if horizontalIntent, !canPanHorizontally, abs(accumulatedX) > threshold {
            // Natural scrolling: fingers left → negative deltaX → NEXT, matching Preview.app's page grammar.
            return .sibling(accumulatedX < 0 ? 1 : -1)
        }
        if !horizontalIntent, !canPanVertically || verticalSwipeAlwaysNavigates, abs(accumulatedY) > threshold {
            // Vertical = the RENDITION axis. Fingers up → negative deltaY → NEXT rendition.
            return .rendition(accumulatedY < 0 ? 1 : -1)
        }
        return nil
    }
}
