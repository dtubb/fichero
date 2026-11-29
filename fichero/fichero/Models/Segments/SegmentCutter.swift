import Foundation

/// Cut into Words / Cut into Characters on a selection of regions, lines or words
/// (`source.editor.cut-into-words-or-characters`, #7111): the one plan and the one send every menu uses. The rules are
/// pure; `run` sends the one audited `segment.cut_into` (one ⌘Z).
enum SegmentCutter {
    enum Level: String, CaseIterable {
        case word, character

        var title: String { self == .word ? "Cut into Words" : "Cut into Characters" }
    }

    /// What a cut of `ids` would do.
    enum Plan: Equatable {
        /// Send this call.
        case send(SegmentEdit.Call)
        /// These lines have no reading yet: nothing is sent, the alert names them and offers to read them first.
        case unread([String])
        case refused(SegmentEdit.Refusal)
    }

    /// The kinds a level can be asked of: a region stands for its lines; a word is cut only into characters.
    static func cuttable(_ segment: Segment, into level: Level) -> Bool {
        switch segment.kind.lowercased() {
        case "region", "line": true
        case "word": level == .character
        default: false
        }
    }

    /// Whether the menus offer `level` for this selection: something in it can be cut that way.
    static func isOffered(_ level: Level, for selection: [Segment]) -> Bool {
        selection.contains { cuttable($0, into: level) }
    }

    /// The lines the selection stands for: the selected lines, and the lines under the selected regions, each once, in
    /// the order of `all`.
    static func lines(of selection: [Segment], among all: [Segment]) -> [Segment] {
        var regions = Set(selection.filter { $0.kind.lowercased() == "region" }.map(\.id))
        var grew = true
        while grew {
            let inner = all.filter { $0.kind.lowercased() == "region" && $0.parentSegmentId.map(regions.contains) == true }
            grew = !regions.isSuperset(of: inner.map(\.id))
            regions.formUnion(inner.map(\.id))
        }
        let picked = Set(selection.filter { $0.kind.lowercased() == "line" }.map(\.id))
        return all.filter { line in
            line.kind.lowercased() == "line" && (picked.contains(line.id) || line.parentSegmentId.map(regions.contains) == true)
        }
    }

    static func plan(_ selection: [Segment], into level: Level, among all: [Segment]) -> Plan {
        let asked = selection.filter { cuttable($0, into: level) }
        guard !asked.isEmpty else { return .refused(.tooFew) }
        let unread = lines(of: asked, among: all).filter { ($0.text ?? "").trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }
        guard unread.isEmpty else { return .unread(unread.map(\.id)) }
        guard let versions = SegmentEdit.versions(of: asked) else { return .refused(.versionUnknown) }
        return .send(SegmentEdit.Call(action: "segment.cut_into", params: .batch(.cutInto(SegmentCutIntoRequest(
            segmentIds: asked.map(\.id), level: level.rawValue, expectedVersions: versions
        )))))
    }

    static let unreadTitle = "Not Read Yet"
    static let readFirstTitle = "Read Them First"

    /// What the alert says when lines have no reading: how many, and what the offer does.
    static func unreadWords(_ count: Int, into level: Level, canRead: Bool) -> String {
        let lines = count == 1 ? "1 line has no reading yet" : "\(count) lines have no reading yet"
        let what = level == .word ? "words" : "characters"
        let way = canRead ? "Read them first, then cut again." : "Read them first (Run Step ▸ Read), then cut again."
        return "\(lines), so nothing was cut into \(what). \(way)"
    }

    /// The recipe's step that reads lines, from its steps to run again: the first whose stages include `read`.
    static func readStep(in steps: [(name: String, steps: [String])]) -> [String]? {
        steps.first { $0.steps.contains("read") }?.steps
    }

    /// What the page says after a cut that left some lines or words alone; nil when it cut them all.
    static func notice(made: Int, leftAlone: Int, into level: Level) -> String? {
        guard leftAlone > 0 else { return nil }
        let what = level == .word ? "words" : "words and characters"
        return "Made \(made) \(what); \(leftAlone) could not be cut (no positions from the reader, or no gaps to find)"
    }
}

extension SegmentCutter {
    /// The page being cut and what sends the cut.
    struct Page {
        let documentId: String
        let store: SegmentStore
        let actions: ActionsService?
        let steps: WindowSteps?
    }

    /// Cut `ids` into `level`: nil when it was sent, else why not. Unread lines are said in an alert whose first button,
    /// when `readFirst` is given, reads them.
    @MainActor
    static func run(
        _ ids: [String], into level: Level, on page: Page, readFirst: (([String]) -> Void)?,
        afterChange: @escaping @MainActor () async -> Void = {}
    ) async -> String? {
        let (documentId, store) = (page.documentId, page.store)
        guard let actionsService = page.actions else { return "This window cannot edit." }
        let all = store.segments(documentId: documentId)
        let chosen = Set(ids)
        switch plan(all.filter { chosen.contains($0.id) }, into: level, among: all) {
        case .refused(let refusal):
            return SegmentEdit.notSentWords(level.title, refusal)
        case .unread(let unread):
            #if canImport(AppKit)
            var buttons = [(title: "OK", destructive: false)]
            if readFirst != nil { buttons = [(title: readFirstTitle, destructive: false), (title: "Cancel", destructive: false)] }
            presentPlatformAlert(
                title: unreadTitle, message: unreadWords(unread.count, into: level, canRead: readFirst != nil), buttons: buttons
            ) { picked in
                if picked == 0 { readFirst?(unread) }
            }
            return nil
            #else
            return unreadWords(unread.count, into: level, canRead: false)
            #endif
        case .send(let call):
            do {
                let result = try await SegmentEditRunner(actionsService: actionsService, store: store).runAnswering(
                    call, documentId: documentId, actionName: level.title, steps: page.steps, afterChange: afterChange
                )
                return notice(
                    made: result.resultListCounts["segment_ids"] ?? 0, leftAlone: result.resultListCounts["left_alone"] ?? 0,
                    into: level
                )
            } catch {
                return "\(level.title) did not happen: \(error.localizedDescription)"
            }
        }
    }

    /// The alert's offer: run the recipe's reading step on the unread lines. Nil when the project's recipe has no step
    /// that reads, so the alert then only says what to do.
    @MainActor
    static func reader(for documentStore: DocumentStore?, in manager: LibraryManager?) -> (([String]) -> Void)? {
        guard let documentStore, let library = manager?.library(owningService: documentStore) else { return nil }
        let recipe = library.recipeSetupStore
        guard let steps = readStep(in: recipe.redoSteps.map { (name: $0.name, steps: $0.steps) }) else { return nil }
        return { ids in
            Task {
                guard await recipe.start(steps: steps, segments: ids) else {
                    RunRefusalAlert.show(RunRefusalAlert.words(startError: recipe.errorMessage, planRefusals: []))
                    return
                }
            }
        }
    }
}
