import FicheroAPIClient
import Foundation
import OSLog

// Split out of SegmentStore.swift to keep it under the file-length bound (named `+SwiftUI` because
// file placement keeps only a split half of an app type in Models/ under that name); the store's reaction to change events
// (`source.app.segment-events-patch-in-place`, `segments.refresh-bounded`).
extension SegmentStore: ChangeEventConsumer {
    /// `segment.*`, `pass.*` and `source_setting.*` (a direction stated on a source reaches the pages below; the event
    /// names them, and a held one is re-read). Not `artifact.*`: an artifact event says a RESULT
    /// changed, and until a pass is the thing the app edits, reacting to it here
    /// would re-read a page on every workflow run that touched it.
    nonisolated var changeDomains: Set<String> { ["segment", "pass", "representation", "source_setting"] }

    func apply(_ event: ChangeEvent) {
        if event.type.hasPrefix("source_setting.") {
            noteSettings(of: event.documentIds)
        }
        if event.type.hasPrefix("representation.") {
            // A reading never adds or removes a row, so: bump the named lines' readings generation, and
            // re-read only the rows this store holds that the event names -- never a document reload.
            // (A batch that leaves a line out also moved that row's version, which the re-read picks up.)
            noteReadings(of: event.segmentIds)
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

    nonisolated private static let log = Logger(subsystem: "app.fichero.fichero", category: "SegmentStore")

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
