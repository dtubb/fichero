import FicheroAPIClient
import Foundation
import Observation
import OSLog

/// The single owner of a document's segments and passes (source-model App
/// slice A, #4954: `source.app.one-segment-store`). The ONLY caller of
/// `SegmentService` — nothing else in the app keeps segments. Keyed by
/// document id so loading (or later, patching) one document's entry never
/// touches another's.
///
/// Stage 2 as of 2026-09-27: `ChangeEventConsumer` conformance
/// (`source.app.segment-events-patch-in-place`). The stage-1 note said this had to
/// wait "after the engine's `segment_ids`/`pass_ids` change-stream fields exist —
/// wiring it against events that cannot fire yet would be untestable and
/// untested". That was true when written and is not now: `segment_ids` is emitted
/// by `reading_orders.py` (three sites), `typed_links.py` and
/// `segment_conversion.py`, and `pass_ids` by `segments.py` (three sites) and
/// `content_representations.py`.
@MainActor
@Observable
final class SegmentStore {
    private(set) var segmentsByDocument: [String: [Segment]] = [:]
    private(set) var passesByDocument: [String: [SegmentPassValue]] = [:]
    /// Each page's resolved line directions (segment id -> direction), for the on-image labels (#5199).
    private(set) var directionsByDocument: [String: [String: String]] = [:]
    /// Each page's region types (`source.editor.region-type-is-seen-and-set`), for the Type submenus everywhere.
    private(set) var regionTypesByDocument: [String: [RegionTypeChoice]] = [:]
    private(set) var loadingDocumentIds: Set<String> = []
    /// The pass a person picked to see on each page (#6670, `source.editor.pass-shown-is-picked`), while the app runs.
    /// Not a promotion: the engine's working pass is unchanged, and stays the default.
    private(set) var pickedPassByDocument: [String: String] = [:]
    /// The reading order a list shows for each page, as one sequence of segment ids (#6422): the Preview shades its
    /// lines along it. Nil: the pass's as-written order.
    private(set) var orderShownByDocument: [String: [String]] = [:]
    private(set) var loadErrorsByDocumentId: [String: String] = [:]
    /// Per-document generation, bumped when rows CHANGE UNDER a surface: a patch from a
    /// change event, or a forced re-read. NOT by a first load, which a surface asks for
    /// itself -- bumping there would re-fire the very task that asked.
    ///
    /// Why it exists: the image Preview copies this store's answer into its own draw
    /// model once per task run, keyed on ARTIFACT events. ⌘Z on a region edit emits a
    /// SEGMENT event, this store patched the row, and the page kept drawing the edit
    /// that had just been undone. A surface that snapshots puts this in its task key.
    private(set) var revisions: [String: Int] = [:]
    /// Per segment: how many `representation.*` events named it. A view showing a line's readings (the
    /// Inspector's Text section) re-reads them when THIS line's number moves, and no other line's does
    /// (`source.inspector.shows-a-correction-at-once`).
    private(set) var readingRevisions: [String: Int] = [:]
    /// Per source (a folder, a document or a page): how many `source_setting.*` events named it, whether or not this
    /// store holds its segments. The Info tab's Direction row re-reads when its source's number moves.
    private(set) var settingRevisions: [String: Int] = [:]

    private let service: SegmentService

    /// Sends the lines a shape edit touched, once, after the person stops editing (`SegmentReread`).
    @ObservationIgnored private var rereadScheduler: SegmentRereadScheduler?

    init(service: SegmentService) {
        self.service = service
    }

    /// A shape edit touched these lines: after a pause with no further edit, the engine reads again the ones a local model
    /// read, and the ones a paid cloud model read are marked out of date (`segment-actions.automatic-rerun-after-an-edit`).
    func noteShapeEdited(_ ids: [String]) {
        let scheduler = rereadScheduler ?? SegmentRereadScheduler { [service] ids in
            let state = SegmentRereadState.shared
            do {
                let answer = try await service.rereadEdited(segmentIds: ids)
                state.clear(ids)
                state.markStale(answer.stale)
            } catch {
                state.markFailed(ids, "Could not read again: \(error.localizedDescription)")
            }
        }
        rereadScheduler = scheduler
        scheduler.note(ids)
    }

    /// One store per `SegmentService`, the same keyed-singleton idiom
    /// `ArtifactEntityStore.shared(for:)` uses — and for the same reason: the
    /// drawing paths resolve the store from the service they already hold, so the
    /// instance `LibraryManager` registers with the change stream IS the instance a
    /// loader reads, with no new plumbing between them.
    ///
    /// `source.app.one-segment-store` is the whole point: a second instance would be
    /// a second store, so construction is funnelled through here rather than left to
    /// each caller.
    @MainActor private static var registry: [ObjectIdentifier: SegmentStore] = [:]

    static func shared(for service: SegmentService) -> SegmentStore {
        let key = ObjectIdentifier(service)
        if let existing = registry[key] { return existing }
        let store = SegmentStore(service: service)
        registry[key] = store
        return store
    }

    /// Drops a closed library's store (and the service it retains) from the registry (#8261).
    @MainActor static func forget(service: SegmentService) {
        registry.removeValue(forKey: ObjectIdentifier(service))
    }

    /// Load one document's segments and passes. Idempotent against an
    /// already-loaded document unless `force` — the same shape
    /// `EntityStore.loadEntities(forDocument:)` uses. Replaces ONLY this
    /// document's entry in both dictionaries; every other loaded document's
    /// arrays are untouched (no wholesale reload).
    func load(documentId: String, force: Bool = false) async {
        // A forced reload while one of this document is in flight joins it: one request, not one per asker
        // (`segments.refresh-bounded`, #8461).
        if force, let inFlight = forcedLoads[documentId] {
            await inFlight.value
            return
        }
        if force {
            let task = Task { [weak self] in await self?.performLoad(documentId: documentId, force: true) }
            forcedLoads[documentId] = task
            await task.value
            forcedLoads[documentId] = nil
            return
        }
        await performLoad(documentId: documentId, force: false)
    }

    /// The forced loads in flight, one per document.
    @ObservationIgnored private var forcedLoads: [String: Task<Void, Never>] = [:]

    private func performLoad(documentId: String, force: Bool) async {
        // The generation this read is made under, taken BEFORE the await so a run that finishes mid-read still
        // moves it for the next ask. Any surface's load compares against it, not only the Preview's.
        let generation = artifactRevision?(documentId)
        let moved = generation != nil && loadedAtArtifactRevision[documentId].map { $0 != generation } == true
        if !force, !moved, segmentsByDocument[documentId] != nil, loadErrorsByDocumentId[documentId] == nil {
            return
        }
        loadingDocumentIds.insert(documentId)
        loadErrorsByDocumentId[documentId] = nil
        defer { loadingDocumentIds.remove(documentId) }
        do {
            let result = try await service.listDocumentSegments(documentId: documentId)
            passesByDocument[documentId] = result.passes
            segmentsByDocument[documentId] = result.segments
            // Best effort: a page whose text cannot be read still draws, its labels isolated but unoriented.
            directionsByDocument[documentId] = (try? await service.lineDirections(documentId: documentId)) ?? [:]
            regionTypesByDocument[documentId] = (try? await service.regionTypes(documentId: documentId)) ?? []
            if force || moved { revisions[documentId, default: 0] += 1 }
            if let generation { loadedAtArtifactRevision[documentId] = generation }
        } catch {
            if error.isCancellationError { return }
            loadErrorsByDocumentId[documentId] = error.localizedDescription
        }
    }

    /// The current artifact generation of a document (`ArtifactEntityStore.revision(for:)`), wired by `LibraryManager`
    /// where both stores are registered; nil in a store with no artifact store (a test). With it, EVERY load records the
    /// generation it read under and a later load under a moved one re-reads, so the Lines pane, Gathered list, Regions
    /// panel and Order tab show a recipe run's lines too (`source.preview.draws-what-a-run-wrote`, ## 1054).
    var artifactRevision: ((String) -> Int)?

    /// The artifact revision each document was last read or asked for under (`ArtifactEntityStore`'s generation).
    private var loadedAtArtifactRevision: [String: Int] = [:]

    /// A surface's load that knows the artifact generation it was started for. A finished workflow run emits ONE
    /// `artifact.updated` event (this store reacts to segment and pass events only), which moves that generation: the
    /// load then re-reads the page instead of returning the list held from before the run, so the Preview draws the lines
    /// a recipe run just wrote (`source.preview.draws-what-a-run-wrote`). The first ask, with nothing recorded, is an
    /// ordinary load.
    func load(documentId: String, seeingArtifactRevision revision: Int) async {
        let moved = loadedAtArtifactRevision[documentId].map { $0 != revision } ?? false
        loadedAtArtifactRevision[documentId] = revision
        await load(documentId: documentId, force: moved)
    }

    func segments(documentId: String) -> [Segment] {
        segmentsByDocument[documentId] ?? []
    }

    /// A segment's resolved direction: its own line's, else the nearest ancestor's with one (a word is
    /// written in its line's direction). Nil when the page text named none.
    func direction(of segmentId: String, documentId: String) -> String? {
        directionResolver(documentId: documentId)(segmentId)
    }

    /// The same resolution for many segments of one page, indexing the page once (#5411): the overlay
    /// sets every drawn box's reading in its direction on each draw, and `direction(of:)` per box rebuilt
    /// the page's index per box.
    func directionResolver(documentId: String) -> (String) -> String? {
        let directions = directionsByDocument[documentId] ?? [:]
        let byId = Dictionary(segments(documentId: documentId).map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
        return { segmentId in
            var cursor: String? = segmentId
            var hops = 0
            while let id = cursor, hops < 16 {
                if let direction = directions[id] { return direction }
                cursor = byId[id]?.parentSegmentId
                hops += 1
            }
            return nil
        }
    }

    func passes(documentId: String) -> [SegmentPassValue] {
        passesByDocument[documentId] ?? []
    }

    /// The page's working pass AS THE ENGINE NAMES IT (`PassRead.working`, `resolve_working_pass`;
    /// #5467). The app never ranks passes to find it: the segments route marks one, and nil means
    /// it marked none.
    func workingPass(documentId: String) -> SegmentPassValue? {
        passes(documentId: documentId).first(where: \.working)
    }

    /// Show this pass on the page (the Pass menu, #6670); nil goes back to the working pass.
    func pickPass(_ passId: String?, documentId: String) {
        guard pickedPassByDocument[documentId] != passId else { return }
        pickedPassByDocument[documentId] = passId
        // The Preview snapshots its boxes keyed on this generation: moving it draws the picked pass at once.
        revisions[documentId, default: 0] += 1
    }

    /// A list shows this order for the page (#6422): the Preview reshades along it.
    func showOrder(_ segmentIds: [String], documentId: String) {
        guard orderShownByDocument[documentId] != segmentIds else { return }
        orderShownByDocument[documentId] = segmentIds
        revisions[documentId, default: 0] += 1
    }

    /// The pass the page shows: the one picked, else the working pass (`PassChoice.shown`).
    func shownPass(documentId: String) -> SegmentPassValue? {
        PassChoice.shown(passes: passes(documentId: documentId), pickedId: pickedPassByDocument[documentId])
    }

    /// THE pass-filtered read of a page (#5467 (d)): the shown pass's segments -- the working pass's, unless a
    /// person picked another (#6670) -- nothing of any other pass. The Segments list lists these, the Preview
    /// draws them first (`SegmentDisplay.drawingOrder`), and the Reader's lines are these.
    /// `segments(documentId:)` stays the page's whole answer for a lookup by id.
    func workingSegments(documentId: String) -> [Segment] {
        guard let shown = shownPass(documentId: documentId) else { return [] }
        return segments(documentId: documentId).filter { $0.passId == shown.id }
    }

    func isLoading(documentId: String) -> Bool {
        loadingDocumentIds.contains(documentId)
    }

    func loadError(documentId: String) -> String? {
        loadErrorsByDocumentId[documentId]
    }

    // MARK: - Reacting to change events (`source.app.segment-events-patch-in-place`)

    /// What an event asks this store to do. A PURE decision, separated from doing
    /// it for the same reason `SegmentDisplay` splits its mapping half out: the
    /// interesting claim — "those items and no others" — is a claim about the
    /// decision, and a test can make it without a service, a task or a clock.
    enum ChangePlan: Equatable {
        /// Nothing here concerns a document this store holds.
        case nothing
        /// Re-read exactly these segment rows, leaving every other row alone.
        case patch(segmentIds: [String])
        /// This document's results changed and the event does not say which rows,
        /// so its list is re-read. ONE document, never the whole store.
        case reload(documentIds: [String])
    }

    /// The decision, given what the store holds.
    ///
    /// Rules, in order:
    ///
    /// * segments this store holds and the event names → **patch those**. This is
    ///   the case the behaviour is about, and the reason it is not a reload: a
    ///   reload re-reads rows nobody touched, which loses selection and scroll and
    ///   makes every event cost a page.
    /// * no named segment this store holds, but the event names a document it has
    ///   loaded → **reload that document**, because the row set itself may have
    ///   changed (a split adds rows; a delete removes one) and a patch of named
    ///   ids cannot express "there is one more row than before".
    /// * a document this store has never loaded → **nothing**. Loading on an event
    ///   would fetch pages nobody is looking at.
    nonisolated static func plan(
        for event: ChangeEvent,
        heldSegmentIds: Set<String>,
        loadedDocumentIds: Set<String>
    ) -> ChangePlan {
        let named = event.segmentIds.filter { heldSegmentIds.contains($0) }
        if !named.isEmpty {
            return .patch(segmentIds: named)
        }
        let documents = event.documentIds.filter { loadedDocumentIds.contains($0) }
        if !documents.isEmpty {
            return .reload(documentIds: documents)
        }
        return .nothing
    }

    /// Replace ONE segment in place, keeping its position in the document's array.
    ///
    /// Position is the engine's index (`source.app.index-is-the-engines`), so a
    /// patch must never reorder or append: a replacement that moved a row would
    /// change what every index-addressed reader means by that box. A segment the
    /// engine can no longer resolve is dropped, and a row this store does not hold
    /// is ignored rather than appended — an event about somebody else's page is
    /// not an instruction to load it.
    func patch(segmentId: String, with replacement: Segment?) {
        for (documentId, rows) in segmentsByDocument {
            guard let index = rows.firstIndex(where: { $0.id == segmentId }) else { continue }
            var updated = rows
            if var replacement {
                // The per-segment read has no `box_index`; the held row's place in the pass stays (#6424).
                if replacement.boxIndex == nil { replacement.boxIndex = rows[index].boxIndex }
                updated[index] = replacement
            } else {
                updated.remove(at: index)
            }
            segmentsByDocument[documentId] = updated
            revisions[documentId, default: 0] += 1
            return
        }
    }

    /// This segment's readings generation; see `readingRevisions`.
    func readingRevision(for segmentId: String) -> Int {
        readingRevisions[segmentId] ?? 0
    }

    /// This source's setting generation; see `settingRevisions`.
    func settingRevision(for documentId: String) -> Int {
        settingRevisions[documentId] ?? 0
    }

    /// This document's generation; see `revisions`.
    func revision(for documentId: String) -> Int {
        revisions[documentId] ?? 0
    }

    private var heldSegmentIds: Set<String> {
        Set(segmentsByDocument.values.flatMap { $0 }.map(\.id))
    }
}

extension SegmentStore: ChangeEventConsumer {
    /// `segment.*`, `pass.*` and `source_setting.*` (a direction stated on a source reaches the pages below; the event
    /// names them, and a held one is re-read). Not `artifact.*`: an artifact event says a RESULT
    /// changed, and until a pass is the thing the app edits, reacting to it here
    /// would re-read a page on every workflow run that touched it.
    nonisolated var changeDomains: Set<String> { ["segment", "pass", "representation", "source_setting"] }

    func apply(_ event: ChangeEvent) {
        if event.type.hasPrefix("source_setting.") {
            for documentId in event.documentIds { settingRevisions[documentId, default: 0] += 1 }
        }
        if event.type.hasPrefix("representation.") {
            // A reading never adds or removes a row, so: bump the named lines' readings generation, and
            // re-read only the rows this store holds that the event names -- never a document reload.
            // (A batch that leaves a line out also moved that row's version, which the re-read picks up.)
            for segmentId in event.segmentIds { readingRevisions[segmentId, default: 0] += 1 }
            let held = heldSegmentIds
            refresh(event.segmentIds.filter { held.contains($0) })
            return
        }
        switch Self.plan(
            for: event,
            heldSegmentIds: heldSegmentIds,
            loadedDocumentIds: Set(segmentsByDocument.keys)
        ) {
        case .nothing:
            return
        case .patch(let segmentIds):
            refresh(segmentIds)
        case .reload(let documentIds):
            for documentId in documentIds {
                Task { [weak self] in
                    await self?.load(documentId: documentId, force: true)
                }
            }
        }
    }

    private static let log = Logger(subsystem: "app.fichero.fichero", category: "SegmentStore")

    /// An event may name every line of a pass. Up to this many held lines of one page are read one by one; more than
    /// that, the page is read once (`segments.refresh-bounded`, #8461).
    static let rereadLimit = 8
    /// How many one-line reads of an event are in flight at once, far below the connection pool.
    static let rereadConcurrency = 4

    /// Re-read the named held lines, grouped by page: few are read one by one (bounded), many make one page read.
    private func refresh(_ segmentIds: [String]) {
        var byDocument: [String: [String]] = [:]
        for (documentId, rows) in segmentsByDocument {
            let held = Set(rows.map(\.id))
            let named = segmentIds.filter { held.contains($0) }
            if !named.isEmpty { byDocument[documentId] = named }
        }
        for (documentId, ids) in byDocument {
            Task { [weak self] in
                if ids.count > Self.rereadLimit {
                    await self?.load(documentId: documentId, force: true)
                } else {
                    await self?.reread(segmentIds: ids, documentId: documentId)
                }
            }
        }
    }

    /// Read these lines of one page, `rereadConcurrency` at a time. Lines the engine no longer resolves share ONE page
    /// reload (see `reread(segmentId:)` for why a gone line reloads the page).
    private func reread(segmentIds: [String], documentId: String) async {
        var gone = false
        await withTaskGroup(of: (String, Segment?)?.self) { group in
            var next = segmentIds.makeIterator()
            func start() -> Bool {
                guard let id = next.next() else { return false }
                group.addTask { [service] in
                    do { return (id, try await service.segment(id: id)) } catch {
                        if !error.isCancellationError {
                            Self.log.error("segment \(id, privacy: .public) not re-read: \(error.localizedDescription, privacy: .public)")
                        }
                        return nil
                    }
                }
                return true
            }
            for _ in 0..<Self.rereadConcurrency where start() {}
            while let result = await group.next() {
                if let (id, replacement) = result {
                    if let replacement { patch(segmentId: id, with: replacement) } else { gone = true }
                }
                _ = start()
            }
        }
        if gone { await load(documentId: documentId, force: true) }
    }

    /// Re-read one held segment after an event named it. A row is replaced only by the engine's own answer for it. A
    /// failed read (a busy engine, a timeout) keeps the row held, and a segment the engine no longer resolves (a delete)
    /// re-reads the whole page: the engine renumbers `box_index` 0..<count, and a row spliced out here left a gap that
    /// made `SegmentDisplay.geometry(from:)` refuse the whole pass, so a page whose lines were being read drew no boxes
    /// while the Lines pane (a fresh load) still listed them.
    func reread(segmentId: String) async {
        guard let documentId = segmentsByDocument.first(where: { $0.value.contains { $0.id == segmentId } })?.key else { return }
        do {
            if let replacement = try await service.segment(id: segmentId) {
                patch(segmentId: segmentId, with: replacement)
            } else {
                await load(documentId: documentId, force: true)
            }
        } catch {
            if error.isCancellationError { return }
            Self.log.error("segment \(segmentId, privacy: .public) not re-read: \(error.localizedDescription, privacy: .public)")
        }
    }

    /// After a reconnect, every loaded document is re-read: the stream has no
    /// replay, so events missed while it was down are unknowable and a patch
    /// cannot be aimed. This is the ONE place a wholesale re-read is right.
    func resync() async {
        for documentId in segmentsByDocument.keys {
            await load(documentId: documentId, force: true)
        }
    }
}
