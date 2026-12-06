import Foundation
import Observation

/// One document's reading order, as the Reader and the Inspector list it (ruled 2026-09-27, Q5:
/// reorder in all three places, by drag and by keys, ONE implementation). Every list reads this
/// store and every move goes through `move(_:to:)` or `move(_:step:)`, which turn into the one
/// `reading_order.place` through `ReadingOrderMove`. Never three copies of the rule.
///
/// A move updates ONE row in place (its position and version), never a reload of the list.
@MainActor
@Observable
final class ReadingOrderStore {
    private let transport: ReadingOrderTransport
    private(set) var documentId: String?
    private(set) var orders: [ReadingOrderSummary] = []
    private(set) var orderId: String?
    /// The top level of the chosen order, in reading sequence.
    private(set) var entries: [ReadingOrderMove.Entry] = []
    /// Levels below the top (a block's lines), keyed by their parent entry, read when a move names
    /// a segment that is not at the top -- the Reader's caret is on a LINE.
    private var levels: [String: [ReadingOrderMove.Entry]] = [:]
    /// Why the last move did not happen, for the list to say; nil after a move that did.
    private(set) var lastRefusal: String?

    private enum Shown: Equatable {
        case top
        /// The children of one entry: a block's lines, a line's words (the Inspector's Order section).
        case children(ofEntry: String)
        /// A segment the order does not hold: its children cannot be listed, and the top is NOT
        /// shown in their place -- that would be a different level wearing this one's name.
        case nothing
    }

    private var shownLevel: Shown = .top

    /// The level a list shows and a drag moves in: the top until `show(childrenOf:)` picks another.
    var shown: [ReadingOrderMove.Entry] {
        switch shownLevel {
        case .top: entries
        case .children(let entryId): levels[entryId] ?? []
        case .nothing: []
        }
    }

    /// The order shown as one sequence, for the Preview's shading (#6422): each top entry, then the level below it
    /// where it has been read. The Preview shades lines along it, so a reorder or another order reshades the page.
    var sequence: [String] {
        entries.flatMap { [$0.segmentId] + (levels[$0.entryId]?.map(\.segmentId) ?? []) }
    }

    /// `sequence`, first reading the level below each top entry `opens` names (a region's lines) that is not read yet.
    func fullSequence(opening opens: (String) -> Bool) async -> [String] {
        if let orderId {
            for parent in entries where levels[parent.entryId] == nil && opens(parent.segmentId) {
                let children = try? await transport.entries(orderId: orderId, parentEntryId: parent.entryId)
                levels[parent.entryId] = children ?? []
            }
        }
        return sequence
    }

    /// A segment edit made anywhere (a delete, its ⌘Z) changes which rows the order holds. The engine's change
    /// stream reaches `SegmentStore`, which bumps the page's revision; the level shown is read again when THIS
    /// page's revision moves (#6423: a deleted segment stayed listed).
    @ObservationIgnored private var followedSegments: SegmentStore?
    @ObservationIgnored private var seenRevision: [String: Int] = [:]

    init(transport: ReadingOrderTransport) {
        self.transport = transport
    }

    /// Follow `segments`' revision of the page this store holds; a second call for the same store does nothing.
    func follow(_ segments: SegmentStore) {
        guard followedSegments !== segments else { return }
        followedSegments = segments
        seenRevision = segments.revisions
        armFollow(segments)
    }

    private func armFollow(_ segments: SegmentStore) {
        withObservationTracking {
            _ = segments.revisions
        } onChange: { [weak self, weak segments] in
            Task { @MainActor in
                guard let self, let segments, self.followedSegments === segments else { return }
                let now = segments.revisions
                let moved = self.documentId.map { now[$0] != self.seenRevision[$0] } ?? false
                self.seenRevision = now
                self.armFollow(segments)
                if moved { await self.reloadEntries() }
            }
        }
    }

    /// The page's working pass when its orders were read (`SegmentStore.workingPass`), so the list can
    /// tell when the engine names another one.
    private(set) var workingPassId: String?

    /// Read this page's orders again only if the page or its WORKING PASS changed since they were read
    /// (#5465): when a run's result becomes a pass and the engine makes it the working one, the list
    /// re-reads THIS page's orders -- whose `as-written` the engine lists first for the working pass
    /// (#5450) -- in place; no other page, no other store. The list's identity changed (another pass's
    /// order), so there is no row to splice. Unchanged, nothing is read.
    func loadFollowing(documentId: String, workingPassId: String?) async throws {
        guard documentId != self.documentId || workingPassId != self.workingPassId else { return }
        // Marked before the read, so the pane and its list asking together read once; a failed read is
        // not marked, so the next ask tries again.
        self.workingPassId = workingPassId
        do {
            try await load(documentId: documentId)
        } catch {
            self.workingPassId = nil
            throw error
        }
    }

    /// Load a document's orders and show `preferred` (the file's own order, by default) or the first.
    func load(documentId: String, preferred name: String = "as-written") async throws {
        // Read everything first, assign after: a read that fails or is cancelled (the page changed under it) must not
        // leave this store believing it holds `documentId`, or `loadFollowing` skips every retry and the list stays empty.
        let loaded = try await transport.orders(documentId: documentId)
        // The shown pass's own order first (#6670: a pass picked to show is not the one the engine lists first).
        let chosen = (loaded.first { $0.name == name && $0.passId != nil && $0.passId == workingPassId }
            ?? loaded.first { $0.name == name } ?? loaded.first)?.id
        var top: [ReadingOrderMove.Entry] = []
        if let chosen { top = try await transport.entries(orderId: chosen, parentEntryId: nil) }
        self.documentId = documentId
        orders = loaded
        orderId = chosen
        levels = [:]
        shownLevel = .top
        entries = top
    }

    /// Show another of the page's orders (the picker, #5160): its top level, from the engine.
    ///
    /// Choosing the order already shown is a no-op: nothing is re-read and the level shown stays. Only a
    /// DIFFERENT order replaces the list -- the list's identity changed, there is nothing to splice.
    func choose(_ orderId: String) async throws {
        guard orderId != self.orderId, orders.contains(where: { $0.id == orderId }) else { return }
        self.orderId = orderId
        levels = [:]
        shownLevel = .top
        entries = try await transport.entries(orderId: orderId, parentEntryId: nil)
    }

    /// Re-read the page's orders, keeping the one shown (after New Order / New Flow).
    func reloadOrders() async throws {
        guard let documentId else { return }
        orders = try await transport.orders(documentId: documentId)
    }

    /// A DRAG: `segmentId` to occupy `index` in the final list. Answers the audit id for ⌘Z.
    @discardableResult
    func move(_ segmentId: String, to index: Int) async -> String? {
        guard let orderId else { return nil }
        return await perform(ReadingOrderMove.place(orderId: orderId, entries: shown, moving: segmentId, to: index))
    }

    /// Show the children of `segmentId` in the order (ruled 2026-09-27: the Inspector's Order section
    /// lists the inspected segment's children, lines under a block and words under a line alike), or
    /// the top with nil.
    func show(childrenOf segmentId: String?) async {
        guard let segmentId else { shownLevel = .top; return }
        guard let orderId, let level = await level(holding: segmentId),
              let entry = level.first(where: { $0.segmentId == segmentId }) else {
            shownLevel = .nothing
            return
        }
        if levels[entry.entryId] == nil {
            levels[entry.entryId] = (try? await transport.entries(orderId: orderId, parentEntryId: entry.entryId)) ?? []
        }
        shownLevel = .children(ofEntry: entry.entryId)
    }

    /// A KEY: one place up or down, or to the start or end, within the segment's OWN level (a line
    /// among its block's lines). The same call as a drag, from the Inspector or the Reader.
    @discardableResult
    func move(_ segmentId: String, step: ReadingOrderMove.Step) async -> String? {
        guard let orderId else { return nil }
        guard let level = await level(holding: segmentId) else {
            lastRefusal = String(describing: ReadingOrderMove.Refusal.notInThisOrder)
            return nil
        }
        return await perform(ReadingOrderMove.place(orderId: orderId, entries: level, moving: segmentId, step: step))
    }

    /// The level that holds `segmentId`: the top, a level already read, or the first block whose
    /// lines hold it.
    private func level(holding segmentId: String) async -> [ReadingOrderMove.Entry]? {
        // ponytail: one read per block until found (then kept), and two levels deep -- lines under
        // blocks, which is what the Reader moves. A parent id on the neighbours answer makes it one read.
        if entries.contains(where: { $0.segmentId == segmentId }) { return entries }
        if let known = levels.values.first(where: { $0.contains { $0.segmentId == segmentId } }) { return known }
        guard let orderId else { return nil }
        for parent in entries where levels[parent.entryId] == nil {
            guard let children = try? await transport.entries(orderId: orderId, parentEntryId: parent.entryId) else {
                continue
            }
            levels[parent.entryId] = children
            if children.contains(where: { $0.segmentId == segmentId }) { return children }
        }
        return nil
    }

    private func perform(_ planned: Result<ReadingOrderMove.Place, ReadingOrderMove.Refusal>) async -> String? {
        switch planned {
        case .failure(let refusal):
            // Nothing is sent: a move to where it already is would write an action that did nothing.
            lastRefusal = String(describing: refusal)
            return nil
        case .success(let place):
            do {
                let auditId = try await transport.place(place)
                apply(place)
                lastRefusal = nil
                return auditId
            } catch {
                lastRefusal = String(describing: error)
                return nil
            }
        }
    }

    /// Re-read the chosen order's entries -- after ⌘Z or ⇧⌘Z, when the engine put a row back and
    /// the local sequence no longer says where it is. One level of one order, not the page.
    func reloadEntries() async {
        guard let orderId else { return }
        levels = [:]
        if let fresh = try? await transport.entries(orderId: orderId, parentEntryId: nil) { entries = fresh }
        if case .children(let entryId) = shownLevel {
            levels[entryId] = (try? await transport.entries(orderId: orderId, parentEntryId: entryId)) ?? []
        }
    }

    /// ⌘Z for a move, on the window's steps (`UndoableChange`, #5658): the engine inverts the audit
    /// row, and the list re-reads the order so it shows where the row went back to.
    /// `afterUndo` is for a surface that shows the order some other way -- the Reader's text.
    func registerUndo(
        auditId: String?, steps: WindowSteps?, actionsService: ActionsService?,
        afterUndo: @escaping @MainActor () -> Void = {}
    ) {
        UndoableChange.register(
            [auditId].compactMap { $0 }, named: "Move in Reading Order", service: actionsService, steps: steps,
            afterEach: { [weak self] in
                await self?.reloadEntries()
                afterUndo()
            }
        )
    }

    /// The engine's answer, applied to the one moved row: it now follows `afterEntryId`, and its
    /// version went up by one, as the engine's did.
    private func apply(_ place: ReadingOrderMove.Place) {
        guard let parent = place.parentEntryId else { return Self.apply(place, to: &entries) }
        guard var level = levels[parent] else { return }
        Self.apply(place, to: &level)
        levels[parent] = level
    }

    private static func apply(_ place: ReadingOrderMove.Place, to level: inout [ReadingOrderMove.Entry]) {
        guard let from = level.firstIndex(where: { $0.segmentId == place.segmentId }) else { return }
        var moved = level.remove(at: from)
        let target = place.afterEntryId.flatMap { after in level.firstIndex { $0.entryId == after } }
            .map { $0 + 1 } ?? 0
        moved = ReadingOrderMove.Entry(
            entryId: moved.entryId, segmentId: moved.segmentId, version: moved.version + 1,
            parentEntryId: moved.parentEntryId
        )
        level.insert(moved, at: target)
    }
}
