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

    /// The one-row save every drag, move and resize goes through; with a `stepName` it registers one window step.
    @discardableResult
    func persistSingleRow(
        id: String,
        to position: SIMD3<Double>,
        size: CGSize? = nil,
        rollbackTo origin: SIMD3<Double>?,
        stepName: String? = nil
    ) async -> Bool {
        var rows = layoutStore.layout(for: scopeId)
        if let index = rows.firstIndex(where: { $0.itemId == id }) {
            rows[index].x = position.x
            rows[index].y = position.y
            rows[index].z = position.z
            if let size {
                rows[index].w = Double(size.width)
                rows[index].h = Double(size.height)
            }
        } else {
            rows.append(CanvasItemLayout(
                itemId: id,
                x: position.x, y: position.y, z: position.z,
                w: size.map { Double($0.width) }, h: size.map { Double($0.height) }
            ))
        }
        let succeeded: Bool
        if let stepName {
            succeeded = await layoutStore.saveLayout(
                folderId: scopeId, items: rows, step: CanvasLayoutStep(name: stepName, steps: windowSteps)
            )
        } else {
            succeeded = await layoutStore.saveLayout(folderId: scopeId, items: rows)
        }
        if !succeeded, let origin {
            onRollback?(id, origin)
        }
        return succeeded
    }
}
