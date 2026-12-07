import FicheroAPIClient
import Foundation
import simd
import SwiftUI
#if canImport(AppKit)
import AppKit
#endif

// MARK: - Renderer-agnostic interaction semantics (#3103)

/// A user gesture, renderer-agnostic. Renderers translate their native events
/// into these and dispatch them; the `CanvasInteractionController` owns what
/// each one MEANS against the shared stores. Both renderers share this exactly.
enum CanvasIntent {
    /// nil clears selection. `modifiers` carries ⌘/⇧ so this surface can use
    /// the shared `SelectionGrammar` instead of its own rule (#4436).
    case tap(id: String?, modifiers: SelectionGrammar.Modifiers)
    /// Rubber-band multi-select. `modifiers` carries ⌘/⇧ because in Finder a
    /// modifier-marquee ADDS to the selection rather than replacing it (#4436).
    case marquee(ids: Set<String>, modifiers: SelectionGrammar.Modifiers)
    case dragBegan(id: String)
    case dragMoved(id: String, position: SIMD3<Double>)
    case dragEnded(id: String, position: SIMD3<Double>, dropTarget: CanvasDropTarget?, modifiers: CanvasDropModifiers)
    /// A committed corner-handle resize (#4409). `position` rides along because
    /// a placeable being resized may have NO saved layout row yet — it is
    /// sitting in its default grid slot — and writing a size-only row would
    /// default x/y/z to the origin and teleport the card there.
    case resize(id: String, size: CGSize, position: SIMD3<Double>)
    case addItem(kind: Components.Schemas.CanvasItemKind, position: SIMD3<Double>)
    case editItem(id: String, text: String)
    case deleteItem(id: String)
    case connect(sourceId: String, targetId: String)
}

// MARK: - Store seams (so the controller is unit-testable without a network)

/// The layout-persistence surface the controller needs. `CanvasLayoutStore`
/// (#3082) conforms as-is; tests inject a spy. Keeps the stores unchanged.
@MainActor
protocol CanvasLayoutPersisting: AnyObject {
    func layout(for scopeId: String) -> [CanvasItemLayout]
    @discardableResult func saveLayout(folderId: String, items: [CanvasItemLayout]) async -> Bool
    /// The same save, registered as one step on the window's stack (`CanvasLayoutStep`).
    @discardableResult func saveLayout(folderId: String, items: [CanvasItemLayout], step: CanvasLayoutStep) async -> Bool
    var loadError: String? { get }
}

extension CanvasLayoutPersisting {
    /// A persister with no actions door saves without a step.
    @discardableResult
    func saveLayout(folderId: String, items: [CanvasItemLayout], step: CanvasLayoutStep) async -> Bool {
        await saveLayout(folderId: folderId, items: items)
    }
}

/// The item-CRUD surface the controller needs. `CanvasItemStore` conforms as-is.
@MainActor
protocol CanvasItemMutating: AnyObject {
    func items(for scopeId: String) -> [CanvasItemDisplay]
    @discardableResult func createItem(
        folderId: String,
        kind: Components.Schemas.CanvasItemKind,
        text: String?,
        sourceItemId: String?,
        targetItemId: String?
    ) async -> CanvasItemDisplay?
    // swiftlint:disable:next function_parameter_count
    @discardableResult func updateItem(   // mirrors the #3082 CanvasItemStore API (unchanged)
        folderId: String,
        itemId: String,
        kind: Components.Schemas.CanvasItemKind?,
        text: String?,
        sourceItemId: String?,
        targetItemId: String?
    ) async -> Bool
    @discardableResult func deleteItem(folderId: String, itemId: String) async -> Bool
    var loadError: String? { get }
}

extension CanvasLayoutStore: CanvasLayoutPersisting {}
extension CanvasItemStore: CanvasItemMutating {}

// MARK: - The controller

/// One per open canvas scene (both renderers share ONE). Turns renderer-agnostic
/// `CanvasIntent`s into store mutations, owning the subtle rules both renderers
/// used to re-implement: don't fight the gesture mid-drag, snap on release,
/// persist a SINGLE row (not the pin-all-visible batch), optimistic-with-rollback.
@MainActor
final class CanvasInteractionController {
    private let layoutStore: any CanvasLayoutPersisting
    private let itemStore: any CanvasItemMutating
    private let scopeId: String
    private let selection: Binding<Set<String>>

    /// `.moveInto` drops route here — #3086 wires this to the audited
    /// `document.move` action + the layout-row-leaves-scope. A hook so this
    /// contract slice carries no backend-move dependency.
    var onMoveInto: ((_ itemId: String, _ containerId: String) -> Void)?

    /// A failed optimistic persist routes here so the renderer snaps the entity
    /// back to `position` — rollback is surfaced, never silently dropped.
    var onRollback: ((_ id: String, _ position: SIMD3<Double>) -> Void)?

    /// The window's undo stack: a move or a resize this controller saves is registered on it as one step.
    /// Nil on a surface outside a window, where the save runs and no step is registered.
    var windowSteps: WindowSteps?

    // Drag state machine — the "don't fight the gesture" rule.
    private(set) var draggingId: String?
    private var dragOriginPosition: SIMD3<Double>?
    private var dragCurrentPosition: SIMD3<Double>?

    /// The live selection set (marquee-capable).
    ///
    /// This was always a set; the binding beside it used to be `String?`, so
    /// every renderer saw one id (#4409). No renderer is entitled to a narrower
    /// view of selection than the controller has, so the binding is now the
    /// same type and this stays in step with it.
    private(set) var selectionSet: Set<String> = []

    init(
        layoutStore: any CanvasLayoutPersisting,
        itemStore: any CanvasItemMutating,
        scopeId: String,
        selection: Binding<Set<String>>
    ) {
        self.layoutStore = layoutStore
        self.itemStore = itemStore
        self.scopeId = scopeId
        self.selection = selection
    }

    /// The most recent store error (rollback context) — never a silent substitute.
    var lastError: String? { layoutStore.loadError ?? itemStore.loadError }

    /// True while `id` is being dragged: renderers skip store-echo `.move` ops
    /// for it so a mid-drag store patch never fights the live gesture.
    func isDragging(_ id: String) -> Bool { draggingId == id }

    // MARK: Renderer entry point

    /// Fire-and-forget dispatch for renderers. Synchronous intents run inline;
    /// mutating intents run in a Task (the async methods are unit-tested directly).
    func dispatch(_ intent: CanvasIntent) {
        switch intent {
        case .tap(let id, let modifiers):
            select(id, modifiers: modifiers)
        case .marquee(let ids, let modifiers):
            selectMany(ids, modifiers: modifiers)
        case .dragBegan(let id):
            beginDrag(id)
        case .dragMoved(let id, let position):
            dragMoved(id: id, position: position)
        case .dragEnded(let id, let position, let dropTarget, let modifiers):
            Task { await endDrag(id: id, position: position, dropTarget: dropTarget, modifiers: modifiers) }
        case .resize(let id, let size, let position):
            Task { await resizeItem(id: id, to: size, at: position) }
        case .addItem(let kind, let position):
            Task { await addItem(kind: kind, position: position) }
        case .editItem(let id, let text):
            Task { await editItem(id: id, text: text) }
        case .deleteItem(let id):
            Task { await deleteItem(id: id) }
        case .connect(let sourceId, let targetId):
            Task { await connect(sourceId: sourceId, targetId: targetId) }
        }
    }

    // MARK: Selection

    /// The anchor ⌘/⇧ extend from — the row you last ACTED on. Owned here
    /// because `SelectionGrammar` is pure and keeps no state (#4436).
    private(set) var selectionAnchor: String?

    /// The selection the NEXT gesture starts from.
    ///
    /// The binding is the shared library selection and is authoritative for
    /// everything it can represent. The controller used to ignore it entirely —
    /// it wrote `selection.wrappedValue` on every gesture and never read it
    /// back — so `selectionSet` was a second copy that went stale the moment
    /// selection happened anywhere else. Select three rows in List, switch to
    /// Canvas, ⌘-click a fourth card, and the three vanished: the grammar was
    /// applied to an empty set (#4436).
    ///
    /// The union is not belt-and-braces. A STANDALONE CANVAS ITEM has no
    /// document id, and `LibraryView.librarySelection(forCanvasNodeIds:)` drops
    /// every id it cannot map, so the binding round-trip cannot carry one.
    /// Those ids are kept locally and merged back; taking the binding alone
    /// would make ⌘-clicking two notes together impossible.
    private var currentSelection: Set<String> {
        let unrepresentable = selectionSet.filter {
            SpatialLibraryProjector.documentId(fromNodeId: $0) == nil
        }
        return selection.wrappedValue.union(unrepresentable)
    }

    func select(_ id: String?, modifiers: SelectionGrammar.Modifiers = []) {
        guard let id else {
            // Empty-space click. Through `clear()` rather than three
            // assignments, for the same reason list, icon and columns modes
            // all do: three surfaces hand-writing the same three fields is
            // how one of them ends up writing only two (#4436).
            let cleared = SelectionGrammar.clear()
            selectionSet = cleared.selection
            selectionAnchor = cleared.anchor
            selection.wrappedValue = cleared.selection
            return
        }
        // ⇧ is deliberately NOT routed. Its branch builds a range by indexing an
        // ORDERED list, and a spatial canvas has no inherent order — choosing one
        // is a product decision, filed as #4460. Until it is made, ⇧ falls through
        // to a plain replace, which is exactly what this surface did before.
        //
        // ⌘ has no such problem: that branch is a pure toggle and never indexes
        // `in:`, which is why passing an empty array here is correct TODAY and
        // would be silently wrong the moment ⇧ is added. Whoever wires #4460 must
        // supply a real order here, not reuse this call.
        let result = SelectionGrammar.click(
            id: id,
            in: [],
            selection: currentSelection,
            anchor: selectionAnchor,
            modifiers: modifiers.contains(.command) ? .command : []
        )
        selectionSet = result.selection
        selectionAnchor = result.anchor
        selection.wrappedValue = result.selection
    }

    /// Live platform modifier state for a canvas tap.
    ///
    /// Translated HERE rather than inside `SelectionGrammar`, whose `Modifiers`
    /// is deliberately not `NSEvent.ModifierFlags` so the grammar stays pure and
    /// constructible in a test and on iOS. Mirrors
    /// `LibraryView.currentSelectionModifiers`, including its note that
    /// `NSEvent.modifierFlags` is still valid inside a tap callback.
    @MainActor
    static func liveSelectionModifiers() -> SelectionGrammar.Modifiers {
        #if canImport(AppKit)
        let flags = NSEvent.modifierFlags
        var modifiers: SelectionGrammar.Modifiers = []
        if flags.contains(.shift) { modifiers.insert(.shift) }
        if flags.contains(.command) { modifiers.insert(.command) }
        return modifiers
        #else
        return []
        #endif
    }

    /// Rubber-band selection, through the ONE grammar (#4436).
    ///
    /// This used to assign `ids` over the top of whatever was selected and
    /// touch neither the anchor nor the existing set, so a ⇧-marquee discarded
    /// the selection it was meant to extend — the half of #4409 that survived
    /// the "published one of five" fix (the `ids.first` that caused THAT is
    /// gone and stays gone; `SelectionGrammar.marquee` returns the whole set).
    func selectMany(_ ids: Set<String>, modifiers: SelectionGrammar.Modifiers = []) {
        let result = SelectionGrammar.marquee(
            ids: ids,
            selection: currentSelection,
            modifiers: modifiers
        )
        selectionSet = result.selection
        selectionAnchor = result.anchor
        selection.wrappedValue = result.selection
    }

    // MARK: Drag machine

    func beginDrag(_ id: String) {
        draggingId = id
        // Pre-drag world position (from the saved row, if any) so a failed
        // persist can snap the entity back.
        dragOriginPosition = layoutStore.layout(for: scopeId).first { $0.itemId == id }
            .map { SIMD3<Double>($0.x, $0.y, $0.z) }
        dragCurrentPosition = nil
        // Grabbing a card that is ALREADY part of the selection keeps the
        // selection — Finder never collapses a multi-selection to the one item
        // you happened to grab. Grabbing an unselected card selects just it,
        // but only when the drag ends (2026-10-09): the Inspector and Reader
        // follow the selection, and loading them mid-drag made a direct drag hang.
        selectWhenDropped = currentSelection.contains(id) ? nil : id
    }

    /// An unselected card being dragged, selected on release (see `beginDrag`).
    private(set) var selectWhenDropped: String?

    func dragMoved(id: String, position: SIMD3<Double>) {
        guard draggingId == id else { return }
        dragCurrentPosition = position
    }

    func endDrag(
        id: String,
        position: SIMD3<Double>,
        dropTarget: CanvasDropTarget?,
        modifiers: CanvasDropModifiers
    ) async {
        let origin = dragOriginPosition
        defer {
            draggingId = nil
            dragOriginPosition = nil
            dragCurrentPosition = nil
            if let pending = selectWhenDropped { select(pending) }
            selectWhenDropped = nil
        }
        let snapped = snap(position)
        switch DropOutcome.classify(draggedId: id, target: dropTarget, position: snapped, modifiers: modifiers) {
        case .cancel:
            if let origin { onRollback?(id, origin) }
        case .moveInto(let containerId):
            onMoveInto?(id, containerId)
        case .link(let targetId):
            await connect(sourceId: id, targetId: targetId)
            await persistSingleRow(id: id, to: snapped, rollbackTo: origin, stepName: Self.moveStep(from: origin, to: snapped))
        case .place(let dropped):
            await persistSingleRow(id: id, to: dropped, rollbackTo: origin, stepName: Self.moveStep(from: origin, to: dropped))
        }
    }

    /// Mid-drag flush when the view disappears (gesture `.onEnded` never fires).
    func flushActiveDrag() async {
        // A drag cut short (the view went, or a cancelled gesture met a new press, #4601) still selects its card.
        defer { if let pending = selectWhenDropped { select(pending) }; selectWhenDropped = nil }
        guard let id = draggingId else { return }
        let (origin, position) = (dragOriginPosition, dragCurrentPosition)
        (draggingId, dragOriginPosition, dragCurrentPosition) = (nil, nil, nil)
        guard let position else { return }
        let dropped = snap(position)
        await persistSingleRow(id: id, to: dropped, rollbackTo: origin, stepName: Self.moveStep(from: origin, to: dropped))
    }

    /// "Move" when the card ended somewhere other than where it started; nil (no step) when it did not.
    private static func moveStep(from origin: SIMD3<Double>?, to destination: SIMD3<Double>) -> String? {
        origin == destination ? nil : CanvasLayoutStep.moveName(cards: 1)
    }

    // MARK: CRUD

    @discardableResult
    func addItem(kind: Components.Schemas.CanvasItemKind, position: SIMD3<Double>) async -> CanvasItemDisplay? {
        guard let created = await itemStore.createItem(
            folderId: scopeId, kind: kind, text: nil, sourceItemId: nil, targetItemId: nil
        ) else { return nil }
        // Immediate layout row so the new card lands where the user added it.
        await persistSingleRow(id: created.id, to: snap(position), rollbackTo: nil)
        return created
    }

    @discardableResult
    func editItem(id: String, text: String) async -> Bool {
        await itemStore.updateItem(
            folderId: scopeId, itemId: id, kind: nil, text: text, sourceItemId: nil, targetItemId: nil
        )
    }

    @discardableResult
    func deleteItem(id: String) async -> Bool {
        await itemStore.deleteItem(folderId: scopeId, itemId: id)
    }

    @discardableResult
    func connect(sourceId: String, targetId: String) async -> CanvasItemDisplay? {
        await itemStore.createItem(
            folderId: scopeId, kind: .link, text: nil, sourceItemId: sourceId, targetItemId: targetId
        )
    }

    // MARK: Persistence — exactly one row

    /// Persist ONE row's position (and optionally its size) through
    /// `saveLayout`: patch the dragged/added/resized id in place (or append it)
    /// and leave every other row untouched — NOT the pin-all-visible-nodes
    /// batch (#3084's save-poison). On failure, snap back.
    ///
    /// `size` is nil for a move, which must NOT clear a `w`/`h` the user set —
    /// a move that silently reset a card's size would be the same class of
    /// silent-loss as the z-clobber `draggedWorldPosition` guards against.
    /// Internal, not private: `CanvasInteractionController+Undo.swift` persists
    /// moves and resizes through this same one-row path, and Swift's `private`
    /// is FILE-scoped. Nothing outside this type may call it.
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

    func snap(_ point: SIMD3<Double>) -> SIMD3<Double> {
        SIMD3<Double>(SpatialNode.snap(point.x), SpatialNode.snap(point.y), SpatialNode.snap(point.z))
    }
}
