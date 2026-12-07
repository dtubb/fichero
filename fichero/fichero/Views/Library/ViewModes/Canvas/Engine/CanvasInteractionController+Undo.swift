import CoreGraphics
import Foundation
import simd
import SwiftUI

// MARK: - Canvas move and resize (#3084 / #4409)

/// Split out of `CanvasInteractionController` by cohesion: the two one-row saves a move and a resize make.
///
/// Each is saved as the audited `canvas.layout.save` and registered as one step on the window's stack
/// (`undo.one-path.no-local-closures`, #6552): ⌘Z takes the audit row back through the engine. Nothing here
/// registers on an `UndoManager` of its own.
extension CanvasInteractionController {

    /// Persist a single item's snapped position, as the step "Move" — a programmatic move such as
    /// pushing a card along z. Reuses the exactly-one-row persist.
    @discardableResult
    func moveItem(id: String, to worldPosition: SIMD3<Double>) async -> Bool {
        await persistSingleRow(
            id: id, to: snap(worldPosition), rollbackTo: nil, stepName: CanvasLayoutStep.moveName(cards: 1)
        )
    }

    /// Persist a card's new size, as the step "Resize". Goes through the SAME exactly-one-row persist
    /// as a move, so a resize can never become the pin-all-visible batch that #3084 called save-poison.
    @discardableResult
    func resizeItem(id: String, to size: CGSize, at worldPosition: SIMD3<Double>) async -> Bool {
        await persistSingleRow(id: id, to: worldPosition, size: size, rollbackTo: nil, stepName: "Resize")
    }
}
