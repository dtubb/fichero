import FicheroAPIClient
import Foundation
import Observation

/// One thing in a project's Trash, as `GET /api/documents/trash` lists it
/// (`safety.trash.lists-what-and-why`): each thing deleted once, with what went with it, when,
/// by whom, where it was, and why ("Deleted by ana", "Moved to Istmina on 10 Oct 2026"). The
/// words are the engine's; the app only lays them out.
struct TrashEntry: Identifiable, Equatable {
    let id: String
    let name: String
    let isFolder: Bool
    let deletedAt: Date?
    let deletedBy: String?
    /// How many things inside it were deleted with it.
    let itemCount: Int
    /// Where it was, in words ("Box 3 / Letters", "A folder now gone").
    let fromWhere: String
    /// Why it is here, in words.
    let why: String
    let wasMoved: Bool

    init(_ item: Components.Schemas.TrashItem) {
        id = item.id
        name = item.name
        isFolder = item.docType == .folder
        deletedAt = item.deletedAt
        deletedBy = item.deletedBy
        itemCount = item.itemCount
        fromWhere = item.fromWhere
        why = item.why
        wasMoved = item.reason.rawValue == "moved"
    }

    init(
        id: String, name: String, isFolder: Bool = false, deletedAt: Date? = nil, deletedBy: String? = nil,
        itemCount: Int = 0, fromWhere: String, why: String, wasMoved: Bool = false
    ) {
        self.id = id
        self.name = name
        self.isFolder = isFolder
        self.deletedAt = deletedAt
        self.deletedBy = deletedBy
        self.itemCount = itemCount
        self.fromWhere = fromWhere
        self.why = why
        self.wasMoved = wasMoved
    }

    /// "40 items inside", or nil for a thing with nothing inside.
    var contentsText: String? {
        switch itemCount {
        case 0: return nil
        case 1: return "1 item inside"
        default: return "\(itemCount) items inside"
        }
    }

    /// "From Box 3 / Letters · 10 Oct 2026 at 14:02".
    var whereAndWhenText: String {
        guard let deletedAt else { return "From \(fromWhere)" }
        return "From \(fromWhere) · \(deletedAt.formatted(date: .abbreviated, time: .shortened))"
    }
}

/// What Empty Trash will remove, asked before it runs (`safety.trash.empty-says-what-will-go`,
/// `safety.trash.empty-names-moved-items`): the engine's question and one sentence per project a
/// move sent items from.
struct EmptyTrashQuestion: Equatable {
    let question: String
    let movedSentences: [String]
    let itemCount: Int
    /// What else goes with the items, with the counts ("It also removes 3 stored files (4.2 MB) and 2 notes."); empty
    /// when nothing does (`safety.trash.empty-says-what-will-go`).
    var detail: String = ""

    /// The alert's message: what else goes, the moved-items sentences, then that it cannot be undone.
    var message: String {
        ([detail].filter { !$0.isEmpty } + movedSentences + ["This cannot be undone."]).joined(separator: "\n\n")
    }
}

/// A project's Trash (#2077, #5243, `safety.trash.one-per-project`): the list the Trash row opens,
/// Put Back and Empty Trash. One per project (on `LibraryReference`), read through that project's
/// client, so each project's Trash lists only its own deleted items.
///
/// Updates one entry at a time (no wholesale re-render): Put Back removes that entry in place, and
/// a reload after a `document.*` change event merges by id: gone entries leave, new ones are
/// inserted where the engine lists them, changed ones are replaced in place.
@MainActor
@Observable
final class TrashStore: ChangeEventConsumer {
    private(set) var entries: [TrashEntry] = []
    /// The same rows as documents, in the engine's order: what the folder list view draws when the Trash is opened
    /// (`safety.trash.opens-like-any-folder`).
    private(set) var documents: [Document] = []
    private(set) var hasLoaded = false
    /// The engine's last sentence about what happened ("Put back in Sources: its folder is in the
    /// Trash."); the pane shows it until the next action.
    private(set) var notice: String?
    private(set) var errorMessage: String?
    /// Set while Empty Trash is asking; the pane presents it, and nothing is removed until confirmed.
    var emptyQuestion: EmptyTrashQuestion?
    private(set) var isWorking = false

    @ObservationIgnored private let client: FicheroClient
    @ObservationIgnored private let actions: ActionLibraryService
    @ObservationIgnored private let documentService: DocumentService
    @ObservationIgnored private let reloadDebouncer: ReloadDebouncer

    init(
        client: FicheroClient, entries: [TrashEntry] = [], reloadDebouncer: ReloadDebouncer = ReloadDebouncer(),
        actions: ActionLibraryService? = nil
    ) {
        self.client = client
        self.actions = actions ?? ActionsService(client: client)
        self.documentService = DocumentService(ficheroClient: client)
        self.entries = entries
        self.reloadDebouncer = reloadDebouncer
    }

    var isEmpty: Bool { entries.isEmpty }

    /// Read the project's Trash and merge it in, one entry at a time.
    func load() async {
        do {
            switch try await client.api.listDeletedDocumentsApiDocumentsTrashGet(query: .init()) {
            case .ok(let success):
                let items = try success.body.json.items
                merge(items.map(TrashEntry.init))
                documents = try items.map(document)
                hasLoaded = true
                errorMessage = nil
            case .unprocessableContent:
                errorMessage = "Could not read the Trash."
            case .undocumented(let code, _):
                errorMessage = "Could not read the Trash (HTTP \(code))."
            }
        } catch {
            if error.isCancellationError { return }
            errorMessage = "Could not read the Trash: \(error.localizedDescription)"
        }
    }

    /// One listed item as the `Document` the folder view draws: the listing's row carries every field a document
    /// has, so it is read as one and goes through the one wire-to-document converter.
    private static let wireEncoder = JSONEncoder()
    private static let wireDecoder = JSONDecoder()

    private func document(_ item: Components.Schemas.TrashItem) throws -> Document {
        let wire = try Self.wireDecoder.decode(Components.Schemas.Document.self, from: Self.wireEncoder.encode(item))
        return try documentService.convertToDocument(wire)
    }

    /// Bring `entries` to `fresh` by id, touching only what changed.
    func merge(_ fresh: [TrashEntry]) {
        let freshIds = Set(fresh.map(\.id))
        entries.removeAll { !freshIds.contains($0.id) }
        for (index, entry) in fresh.enumerated() {
            if let current = entries.firstIndex(where: { $0.id == entry.id }) {
                if entries[current] != entry { entries[current] = entry }
                if current != index, index < entries.count {
                    let moved = entries.remove(at: current)
                    entries.insert(moved, at: min(index, entries.count))
                }
            } else {
                entries.insert(entry, at: min(index, entries.count))
            }
        }
    }

    /// Put Back (`safety.trash.put-back`): each item returns to its old folder, or to Sources when
    /// that folder is gone or in the Trash. The selection is ONE step on the window's stack
    /// (`UndoableChange.batch`, named "Put Back 3 Items"), so ⌘Z sends all of it back to the Trash. Each
    /// put-back entry leaves the list in place; `notice` holds the engine's sentence about where the last
    /// one went. `folderId` is the folder the items were dragged onto: they go there, not where they came from.
    @discardableResult
    func putBack(_ ids: [String], into folderId: String? = nil, steps: WindowSteps? = nil) async -> String? {
        isWorking = true
        defer { isWorking = false }
        var said: [String] = []
        do {
            try await UndoableChange.batch(
                ids, named: { UndoableChange.named("Put Back", count: $0, one: "Item", many: "Items") },
                service: actions, steps: steps, afterEach: { [weak self] in await self?.load() },
                change: { id in
                    let result = try await self.actions.invokeAction(
                        name: "document.restore", params: TrashPutBackParams(docId: id, toFolderId: folderId)
                    )
                    if let sentence = result.resultObjectStrings["put_back"]?["message"] { said.append(sentence) }
                    self.entries.removeAll { $0.id == id }
                    self.documents.removeAll { $0.id == id }
                    return [result.auditId]
                }
            )
        } catch {
            if !error.isCancellationError {
                if case APIError.httpError(_, let message) = error {
                    errorMessage = message
                } else {
                    errorMessage = "Could not put that back: \(error.localizedDescription)"
                }
            }
        }
        if !said.isEmpty {
            notice = said.count == 1 ? said[0] : "Put back \(said.count) items. " + (said.last ?? "")
        }
        return said.last
    }

    /// The items of a drag (document ids, bare or `doc:`-prefixed) that this Trash lists, as bare ids in the Trash's
    /// order: what a drop on a folder puts back there. Empty for a drag of live documents, which is a move.
    func draggedOut(_ prefixedIds: [String]) -> [String] {
        let dragged = Set(prefixedIds.filter { !$0.contains(":") || $0.hasPrefix("doc:") }.map { extractActualId(from: $0) })
        return entries.map(\.id).filter(dragged.contains)
    }

    /// Empty Trash…, first half: read what would go and ask (`emptyQuestion`). Nothing is removed.
    func askToEmpty() async {
        do {
            switch try await client.api.previewEmptyTrashApiDocumentsTrashEmptyGet() {
            case .ok(let success):
                let preview = try success.body.json
                emptyQuestion = EmptyTrashQuestion(
                    question: preview.sentence,
                    movedSentences: (preview.moved ?? []).map(\.sentence),
                    itemCount: preview.items,
                    detail: preview.detail ?? ""
                )
                errorMessage = nil
            case .undocumented(let code, _):
                errorMessage = "Could not read what is in the Trash (HTTP \(code))."
            }
        } catch {
            if error.isCancellationError { return }
            errorMessage = "Could not read what is in the Trash: \(error.localizedDescription)"
        }
    }

    /// Empty Trash…, second half, after the person said yes: one recorded step that cannot be undone.
    func confirmEmpty() async {
        emptyQuestion = nil
        isWorking = true
        defer { isWorking = false }
        do {
            switch try await client.api.emptyTheTrashApiDocumentsTrashEmptyPost() {
            case .ok(let success):
                let result = try success.body.json
                entries.removeAll()
                documents.removeAll()
                notice = result.documents == 1 ? "Deleted 1 item for good." : "Deleted \(result.documents) items for good."
                errorMessage = nil
            case .unprocessableContent:
                errorMessage = "Could not empty the Trash."
            case .undocumented(let code, _):
                errorMessage = code == 503
                    ? "The Trash was not emptied: a snapshot could not be made first."
                    : "Could not empty the Trash (HTTP \(code))."
            }
        } catch {
            if error.isCancellationError { return }
            errorMessage = "Could not empty the Trash: \(error.localizedDescription)"
        }
    }

    func cancelEmpty() { emptyQuestion = nil }

    // MARK: - ChangeEventConsumer

    nonisolated var changeDomains: Set<String> { ["document"] }

    func apply(_ event: ChangeEvent) {
        reloadDebouncer.schedule { [weak self] in
            await self?.load()
        }
    }

    func resync() async {
        await load()
    }
}

/// `document.restore`'s params for one Put Back: the item, which the engine returns to where it came from, or to
/// `toFolderId` when it was dragged onto that folder (left out of the JSON when nil).
struct TrashPutBackParams: Encodable, Sendable {
    let docId: String
    var toFolderId: String?

    enum CodingKeys: String, CodingKey {
        case docId = "doc_id"
        case toFolderId = "to_folder_id"
    }
}
