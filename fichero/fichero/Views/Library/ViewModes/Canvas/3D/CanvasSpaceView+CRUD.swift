import SwiftUI

extension CanvasSpaceView {
    var commandTargetIsCanvasItem: Bool {
        guard let id = singleItemCommandTarget else { return false }
        return (itemStore?.items(for: scopeKey) ?? []).contains { $0.id == id }
    }

    /// Add note/quote/text, push/pull the selected item along z, and delete —
    /// ALL through the shared `CanvasInteractionController`, so 3D CRUD behaves
    /// identically to 2D (it IS the same controller).
    var canvasToolbar: some View {
        // VERTICAL, top-right going down (Daniel, 2026-08-23): spatial
        // manipulation is the right-edge capsule stack; Arrange/Colour-by
        // moved to the library's bottom bar with the other filters.
        VStack(spacing: 6) {
            Menu {
                Button("Note") { addItem(.note) }
                Button("Quote") { addItem(.quote) }
                Button("Text") { addItem(.text) }
            } label: {
                Image(systemName: "plus")
            }
            .fixedSize()
            .accessibilityLabel("Add canvas item")
            .help("Add a canvas item at the camera focus")

            if let id = singleItemCommandTarget {
                Button { adjustZ(of: id, by: 0.25) } label: { Image(systemName: "arrow.up.forward") }
                    .accessibilityLabel("Push canvas item away")
                    .help("Push away (−z toward the camera axis)")
                Button { adjustZ(of: id, by: -0.25) } label: { Image(systemName: "arrow.down.backward") }
                    .accessibilityLabel("Pull canvas item forward")
                    .help("Pull forward along z")
            }
            if commandTargetIsCanvasItem, let id = singleItemCommandTarget {
                Button(role: .destructive) { controller?.dispatch(.deleteItem(id: id)) } label: {
                    Image(systemName: "trash")
                }
                .accessibilityLabel("Delete canvas item")
                .help("Delete this canvas item")
            }
        }
        .buttonStyle(.borderless)
        .padding(8)
        .background(.regularMaterial, in: Capsule())
        .padding(8)
    }

    func addItem(_ kind: Components.Schemas.CanvasItemKind) {
        controller?.dispatch(.addItem(kind: kind, position: renderer.focusWorldPosition))
    }

    /// Push/pull the selected placeable along z, persisting through the shared
    /// controller (the 2D canvas ignores z, so this stays two projections of one
    /// row). Reads the resolved current position so it works with or without a row.
    func adjustZ(of id: String, by delta: Double) {
        // From the renderer's applied placeables rather than a fresh resolve:
        // it IS the state on screen, and resolving needs a viewport now that
        // columns are viewport-derived (§18.1 defect 3).
        guard let current = renderer.placeablesById[id]?.position else { return }
        let moved = SIMD3<Double>(current.x, current.y, current.z + delta)
        Task { await controller?.moveItem(id: id, to: moved) }
    }

    var truncationBanner: some View {
        Text("Showing first \(Self.maxRenderedPlaceables) of \(nodes.count + renderableItems.count) items")
            .font(.caption)
            .padding(.horizontal, 10)
            .padding(.vertical, 5)
            .background(.regularMaterial, in: Capsule())
            .padding(.top, 8)
    }

}
