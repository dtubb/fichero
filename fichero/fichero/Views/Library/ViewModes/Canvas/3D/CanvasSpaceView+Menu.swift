import SwiftUI

extension CanvasSpaceView {
    // MARK: - The context menu (#5632)

    func performMenuItem(_ item: CanvasMenuItem) {
        switch item {
        case .zoomToCard:
            if let id = singleItemCommandTarget { toggleFocusZoom(on: id) }
        case .newNote:
            addItem(.note)
        case .arrange:
            break
        case .zoomToFit:
            zoomToFit()
        case .actualSize:
            jumpHistory.record(renderer.cameraSnapshot())
            renderer.setDistance(CanvasScene3DRenderer.defaultDistance)
        case .makeBigger, .makeSmaller, .normalSize:
            break  // ponytail: sizes are set on the 2D board; the 3D space shows them. Add here if asked.
        }
    }

    /// Lay every card out in `arrangement` and save those places, as the 2D canvas does: the
    /// same rows, so both canvases show the arranged board.
    /// Sort, on the Space: the same rows as the 2D canvas's (`CanvasArrangement.rowsBySort`).
    func arrangeBySort(in size: CGSize) {
        guard let layoutStore, let saveSortArrangement else { return }
        let rows = CanvasArrangement.rowsBySort(
            resolvedState(in: size, savedRows: [], arrangement: .asFiled), keeping: layoutStore.layout(for: scopeKey)
        )
        saveSortArrangement(scopeKey, rows)
    }

    func arrangeBoard(_ arrangement: CanvasArrangement, in size: CGSize) {
        guard arrangement != .free, let layoutStore else { return }
        arrangementRaw = arrangement.rawValue
        let rows = CanvasArrangement.rowsPinning(
            resolvedState(in: size, savedRows: []).placeables, keeping: layoutStore.layout(for: scopeKey)
        )
        let scope = scopeKey
        Task { await layoutStore.saveLayout(folderId: scope, items: rows) }
    }

    // MARK: - Opening settled (#5629)

    /// Load what the first frame depends on, then let the board draw: the scope's saved places
    /// and items, and the first cards' page shapes. The same waits as the 2D canvas, each bounded.
    func settleBoard() async {
        let scope = scopeKey
        if let folderId = folderScopeId {
            await layoutStore?.loadLayout(folderId: folderId)
            await itemStore?.loadItems(folderId: folderId)
            await CanvasOpenGate.wait(
                until: { (layoutStore?.hasLoaded(folderId) ?? true) && (itemStore?.hasLoaded(folderId) ?? true) },
                deadline: CanvasOpenGate.storeLoadDeadline
            )
        }
        await CanvasOpenGate.prefetchAspects(forSourceIds: nodes.compactMap(\.sourceId), using: storageService)
        guard !Task.isCancelled else { return }
        settledScope = scope
    }

}
