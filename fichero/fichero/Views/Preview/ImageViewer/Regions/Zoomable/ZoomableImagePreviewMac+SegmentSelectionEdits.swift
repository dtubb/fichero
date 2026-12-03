#if os(macOS)
import OSLog
import SwiftUI

/// The selection verbs of the segment editor (#6582): select same kind or the next doubtful one,
/// drop and reassign lines, and the per-word, simplify and baseline tools -- each one audited
/// segment action through `runSegmentEdit`.
extension ZoomableImagePreview {
    /// ⌘⇧A: every box on the page whose segment is of a kind the selection holds (`segment-editor.select-shift-toggles`).
    /// Selecting is not an action: nothing is sent.
    func selectSameKind() {
        guard let artifactId = ocrGeometrySelectionScope, let all = ocrGeometry?.boxes, let documentId,
              let store = segmentEditStore else { return }
        let kindOf = Dictionary(
            store.segments(documentId: documentId).map { ($0.id, $0.kind) }, uniquingKeysWith: { first, _ in first }
        )
        let indices = SegmentSelectionGestures.sameKind(
            as: regionSelection.resolvedIndices(in: all), kinds: all.map { $0.segmentId.flatMap { kindOf[$0] } }
        )
        guard !indices.isEmpty else { return }
        regionSelection.selectAll(indices, artifactId: artifactId, documentId: documentId, in: all)
    }

    /// Next Doubtful (`segment-editor.low-confidence-lens`): select the next line the engine is least sure of, from
    /// the top again after the last. Selecting is not an action. The page says so when nothing is doubtful.
    func selectNextDoubtful() {
        guard let documentId, let segmentService, let artifactId = ocrGeometrySelectionScope else { return }
        let current = selectedSegments(documentId).first?.id
        Task {
            do {
                let doubtful = try await segmentService.doubtfulLines(documentId: documentId)
                guard let next = SegmentSelectionGestures.nextDoubtful(after: current, in: doubtful),
                      let all = ocrGeometry?.boxes, let index = all.firstIndex(where: { $0.segmentId == next }) else {
                    windowState?.segmentNotice = "Nothing on this page is doubtful"
                    return
                }
                regionSelection.select(index, artifactId: artifactId, documentId: documentId, in: all)
            } catch {
                Self.logger.error("Next Doubtful failed: \(error.localizedDescription, privacy: .public)")
            }
        }
    }

    /// What letting the selection go at `point` does (`segment-editor.reassign-by-drag`): judged against the segments of
    /// the selection's own pass.
    func dropOfSelection(at point: [Double], command: Bool) -> SegmentMover.Drop {
        guard let documentId, let store = segmentEditStore else { return .move }
        let dragged = selectedSegments(documentId)
        let onPass = store.segments(documentId: documentId).filter { $0.passId == dragged.first?.passId }
        return SegmentMover.drop(of: dragged, at: point, among: onPass, commandHeld: command)
    }

    /// REASSIGN the selected lines to a region (nil: the page) by a drag: one `segment.reparent`, which also places them
    /// in every order by page position, one ⌘Z.
    func reassignSelectedLines(into parent: String?) {
        guard let documentId else { return }
        runSegmentEdit(
            SegmentEdit.reparent(selectedSegments(documentId), into: parent), documentId: documentId, name: SegmentMover.actionName
        )
    }

    /// CUT CHARACTERS in the selected words (`segment-editor.cut-characters`): one ⌘Z.
    func cutCharactersInSelectedWords() {
        guard let documentId else { return }
        runSegmentEdit(SegmentEdit.cutCharacters(selectedSegments(documentId)), documentId: documentId, name: "Cut Characters")
    }

    /// CUT INTO WORDS / CHARACTERS (`source.editor.cut-into-words-or-characters`): the selected regions, lines or words
    /// as one `segment.cut_into`, one ⌘Z; unread lines are said in an alert that offers to read them first.
    func cutSelection(into level: SegmentCutter.Level) {
        guard let documentId, let store = segmentEditStore else { return }
        let ids = selectedSegments(documentId).map(\.id)
        let page = SegmentCutter.Page(
            documentId: documentId, store: store, actions: actionStore?.actionsService, steps: windowSteps
        )
        let readFirst = SegmentCutter.reader(for: documentStore, in: LibraryManager.shared)
        Task {
            let note = await SegmentCutter.run(
                ids, into: level, on: page, readFirst: readFirst, afterChange: { await loadOCRGeometry() }
            )
            if let note { windowState?.segmentNotice = note }
        }
    }

    /// SIMPLIFY the selected segments' outlines and baselines (`segment-editor.vertices`, ⌥⌘S): one ⌘Z.
    func simplifySelectedSegments(tolerance: Double? = nil) {
        let tolerance = tolerance ?? SegmentEdit.menuSimplifyTolerance(imageWidth: Double(imageSize.width))
        guard let documentId else { return }
        runSegmentEdit(
            SegmentEdit.simplify(selectedSegments(documentId), tolerance: tolerance), documentId: documentId,
            name: "Simplify Outline"
        ) { result in
            windowState?.segmentNotice = SegmentEdit.simplifyNotice(removed: result.resultIntegers["removed"] ?? 0)
        }
    }

    /// The Simplify slider moved: what the engine would make of the selection at `tolerance`, drawn over the page and
    /// written nowhere. A slower answer for an older tolerance is dropped.
    func previewSimplify(_ tolerance: Double?) {
        guard let windowState else { return }
        guard let tolerance, let documentId, let segmentService else { windowState.simplifyPreview = []; return }
        let ids = selectedSegments(documentId).map(\.id)
        guard !ids.isEmpty else { windowState.simplifyPreview = []; return }
        Task {
            do {
                let paths = try await segmentService.simplifyPreview(documentId: documentId, segmentIds: ids, tolerance: tolerance)
                if windowState.simplifyTolerance == tolerance { windowState.simplifyPreview = paths }
            } catch {
                Self.logger.error("Simplify preview failed: \(error.localizedDescription, privacy: .public)")
            }
        }
    }

    /// CUT WORDS on the selected lines (`segment-editor.cut-words-from-positions`, ⇧⌘W): one ⌘Z; the page says how many
    /// lines could not be cut.
    func cutWordsOnSelectedLines() {
        guard let documentId else { return }
        runSegmentEdit(SegmentEdit.cutWords(selectedSegments(documentId)), documentId: documentId, name: "Cut Words") { result in
            let pairs = result.resultIdPairs["joinable"] ?? []
            windowState?.brokenWords = pairs
            windowState?.segmentNotice = SegmentEdit.brokenWordsNotice(pairs.count) ?? SegmentEdit.cutWordsNotice(
                made: result.resultListCounts["segment_ids"] ?? 0, leftAlone: result.resultListCounts["left_alone"] ?? 0
            )
        }
    }

    /// ADD LINE on a selected region, ADD WORD on a selected line (#7083): the polygon tool armed at that level; the shape
    /// drawn inside the selection goes into it (`SegmentShapes.containingParent`).
    func addDrawnInSelection() {
        guard let documentId, let level = SegmentShapes.addLevel(for: selectedSegments(documentId)) else { return }
        windowState?.armDraw(level)
    }

    /// JOIN BROKEN WORDS: each word the last Cut Words found broken at a line's end becomes one word with both pieces'
    /// shapes (`segment-editor.edge.word-across-lines`), one merge (and one ⌘Z) per word.
    func joinBrokenWords() {
        guard let windowState, let documentId, let store = segmentEditStore else { return }
        let byId = Dictionary(store.segments(documentId: documentId).map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
        let pairs = windowState.brokenWords
        windowState.brokenWords = []
        for pair in pairs {
            guard pair.count == 2, let first = byId[pair[0]], let second = byId[pair[1]] else { continue }
            runSegmentEdit(SegmentEdit.joinBrokenWord(first, second), documentId: documentId, name: "Join Broken Word")
        }
    }

    /// ADD BASELINE to the selected lines that have none (`segment-editor.edge.no-baseline`): one ⌘Z.
    func addBaselineToSelectedLines() {
        guard let documentId else { return }
        runSegmentEdit(SegmentEdit.addBaseline(selectedSegments(documentId)), documentId: documentId, name: "Add Baseline")
    }

    /// CONVERT TO BOX (`segment-editor.convert-to-box`, ⌥⌘B): the selected polygons become their bounding rectangles, one ⌘Z.
    func convertSelectedToBox() {
        guard let documentId else { return }
        runSegmentEdit(SegmentEdit.convertToBox(selectedSegments(documentId)), documentId: documentId, name: "Convert to Box")
    }

    /// CONVERT TO LINE / REGION / WORD (`segment-editor.convert-level`): the selected segments take the level; one ⌘Z.
    /// A line made a word goes under the line holding the first of them.
    func convertSelected(to level: String) {
        guard let documentId else { return }
        let selected = selectedSegments(documentId)
        let parent = level == "word"
            ? SegmentShapes.wordParent(forSelection: selected, among: segmentEditStore?.segments(documentId: documentId) ?? []) : nil
        runSegmentEdit(
            SegmentEdit.convertLevel(selected, to: level, parent: parent),
            documentId: documentId,
            name: SegmentShapes.convertName(to: level)
        )
    }

    /// JOIN LINES IN THE SAME ROW (`segment-editor.join-lines-in-the-same-row`): the selected lines, or every line of the
    /// page when none is selected, that share a row become one line each; one ⌘Z. The notice says it before and after.
    func joinLinesInTheSameRow() {
        guard let documentId, let segmentService, let store = segmentEditStore,
              let actionsService = actionStore?.actionsService else { return }
        let ids = selectedSegments(documentId).map(\.id)
        let steps = windowSteps, windowState = windowState
        Task {
            await SegmentRowJoiner(
                documentId: documentId, service: segmentService, store: store, actionsService: actionsService,
                steps: steps, windowState: windowState
            ).run(
                segmentIds: ids.isEmpty ? nil : ids, note: { windowState?.segmentNotice = $0 },
                afterReread: { await loadOCRGeometry() }
            )
        }
    }

    /// MAKE REGION FROM LINES (`segment-editor.make-region-from-lines`, ⌘G): the selected lines become the children of one
    /// new region; one ⌘Z.
    func makeRegionFromSelectedLines() {
        guard let documentId else { return }
        runSegmentEdit(
            SegmentEdit.groupLines(selectedSegments(documentId)), documentId: documentId, name: "Make Region from Lines",
            answered: { selectNewSegment($0.resultStrings["region_id"], documentId: documentId) }
        )
    }

    /// UNGROUP REGION: each selected region's lines go back to its parent and the region is removed; one ⌘Z each.
    func ungroupSelectedRegions() {
        guard let documentId else { return }
        for region in selectedSegments(documentId) where region.kind == "region" {
            runSegmentEdit(SegmentEdit.ungroupRegion(region), documentId: documentId, name: "Ungroup Region")
        }
    }

    /// SPLIT the one selected line where it was last clicked (`segment-editor.split-at-a-point`, ⌘⇧K).
    func splitSelectedLineAtLastPoint() {
        guard let documentId, let line = selectedSegments(documentId).first, let pressed = pointerFeed.latest?.point else { return }
        runSegmentEdit(
            SegmentEdit.splitAtPoint(line, at: [Double(pressed.x), Double(pressed.y)]), documentId: documentId, name: "Split Line"
        )
    }

    /// Whether every selected segment has a baseline, so Redraw can act on the selection.
    var selectionHasBaselines: Bool {
        guard let documentId else { return false }
        let segments = selectedSegments(documentId)
        return !segments.isEmpty && segments.allSatisfy(SegmentEdit.hasBaseline)
    }

    /// The Segment menu on the selection (#5157), on any page whose boxes are segments: one audited
    /// `segment.update_many`, ⌘Z.
    func setSelectedSegments(_ attribute: SegmentEdit.Attribute) {
        guard let documentId else { return }
        runSegmentEdit(
            SegmentEdit.set(attribute, on: selectedSegments(documentId)), documentId: documentId, name: "Set Segment"
        )
    }

    /// Rotate 90° (`source.segment.text-orientation`): the selected lines' orientation plus 90, one audited edit.
    func rotateSelectedLines() {
        guard let documentId else { return }
        let lines = selectedSegments(documentId).filter { $0.kind == "line" }
        let byId = Dictionary(
            (segmentEditStore?.segments(documentId: documentId) ?? []).map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first }
        )
        var inherited: [String: Double] = [:]
        for line in lines { inherited[line.id] = line.parentSegmentId.flatMap { byId[$0]?.orientation } }
        runSegmentEdit(SegmentEdit.rotate(lines, inherited: inherited), documentId: documentId, name: "Rotate 90°")
    }

    /// After a move's re-read (the move, its undo, its redo) the moved segments stay selected: a box's identity key
    /// includes its rect, so the old selection no longer found them once they had moved. Selected without a reveal.
    func reselectAfterMove(_ moved: [String], documentId: String) -> @MainActor () -> Void {
        { @MainActor in
            guard let store = segmentEditStore else { return }
            let live = Set(store.segments(documentId: documentId).map(\.id))
            InspectorPath.select(
                segmentIds: SegmentEdit.selectionAfterMove(moved: moved, live: live),
                into: regionSelection, documentId: documentId, store: store
            )
        }
    }

    /// The selection as segments, in the order picked, through the Inspector's one resolution.
    func selectedSegments(_ documentId: String) -> [Segment] {
        guard let store = segmentEditStore else { return [] }
        let ids = InspectorPath.selectedSegmentIds(selection: regionSelection, documentId: documentId, store: store)
        let byId = Dictionary(
            store.segments(documentId: documentId).map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first }
        )
        return ids.compactMap { byId[$0] }
    }
}
#endif
