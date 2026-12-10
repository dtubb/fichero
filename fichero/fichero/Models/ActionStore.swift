import Foundation
import Observation
import OSLog

/// Observable domain store for the Action Library (#1905, mirrors `NoteStore`).
///
/// The single endpoint accessor for action-library data. A view never calls
/// `ActionsService` directly: it observes the state below and dispatches the
/// named actions. Each action performs the typed write and then refreshes state
/// — today via an explicit reload, and via `apply(_:)` once the per-library
/// change-stream starts emitting `action.*` events. Swapping reload for push
/// is then a no-op at every call site.
///
/// One instance per library (registered on `LibraryReference`), shared across
/// that library's windows.
@MainActor
@Observable
final class ActionStore: ObservableDomainStore {
    // ─── Published domain state (views read these directly) ───
    private(set) var actions: [ActionItem] = []
    private(set) var categories: [String] = []
    private(set) var recentActions: [ActionItem] = []
    private(set) var isLoading = false
    private(set) var loadError: String?

    /// Monotonic counter bumped on every applied `action.*` change event.
    private(set) var changeToken: Int = 0

    // ─── Transport: the EXISTING ActionsService wrapper, unchanged ───
    /// Accessible (not private) as a transitional seam: `ActionDetailView`
    /// still accepts `service: ActionsService` directly and will be updated
    /// to use the store in a follow-up PR.
    let actionsService: ActionsService
    private let log = Logger(subsystem: "app.fichero.fichero", category: "ActionStore")

    init(service: ActionsService) {
        self.actionsService = service
    }

    // MARK: - Load (the store, not the view, owns fetching)

    func loadActions() async {
        isLoading = true
        loadError = nil
        defer { isLoading = false }
        await actionsService.loadActions()
        actions = actionsService.actions
        loadError = actionsService.error
        log.debug("Loaded \(self.actions.count, privacy: .public) actions")
    }

    func loadCategories() async {
        await actionsService.loadCategories()
        categories = actionsService.categories
    }

    func loadRecentActions(limit: Int = 10) async {
        await actionsService.loadRecentActions(limit: limit)
        recentActions = actionsService.recentActions
    }

    func loadBuiltinActions() async -> [ActionItem] {
        await actionsService.loadBuiltinActions()
    }

    func loadCustomActions() async -> [ActionItem] {
        await actionsService.loadCustomActions()
    }

    func loadPopularActions(limit: Int = 10) async -> [ActionItem] {
        await actionsService.loadPopularActions(limit: limit)
    }

    /// Re-fetch actions (post-mutation / reconnect resync).
    func reload() async {
        await loadActions()
    }

    // MARK: - Named actions (map 1:1 to the audited action layer, #1848)

    @discardableResult
    func createAction(_ request: CreateActionRequest) async throws -> ActionItem {
        let item = try await actionsService.createAction(request)
        append(item)
        return item
    }

    func deleteAction(id: String) async throws {
        try await actionsService.deleteAction(id: id)
        actions.removeAll { $0.id == id }
    }

    @discardableResult
    func importAction(json: String) async throws -> ActionItem {
        let item = try await actionsService.importAction(json: json)
        append(item)
        return item
    }

    private func append(_ item: ActionItem) {
        if let index = actions.firstIndex(where: { $0.id == item.id }) {
            actions[index] = item
        } else {
            actions.append(item)
        }
    }

    func recordUse(_ actionId: String) async {
        await actionsService.recordUse(actionId: actionId)
    }

    func exportAction(id: String) async throws -> String {
        try await actionsService.exportAction(id: id)
    }

    // MARK: - ChangeEventConsumer (called by LibraryChangeStream, NOT by views)

    nonisolated var changeDomain: String { "action" }

    /// A created or updated event fetches only the named action ids and splices them into `actions`; a deleted
    /// event removes them. The two derived lists, categories and recent actions, are re-fetched on their own
    /// (never the whole action list).
    func apply(_ event: ChangeEvent) {
        changeToken &+= 1
        let ids = event.actionIds
        switch event.verb {
        case "deleted":
            guard !ids.isEmpty else { return }
            let gone = Set(ids)
            actions.removeAll { gone.contains($0.id) }
            recentActions.removeAll { gone.contains($0.id) }
            refreshDerivedLists()
        case "created", "updated":
            guard !ids.isEmpty else { return }
            spliceNamedRows(ids)
        default:
            break
        }
    }

    /// Fetch the named rows in one request and put each into `actions` in place: a held row is replaced at its
    /// index, a new row is appended. Never reassigns `actions` wholesale.
    private func spliceNamedRows(_ ids: [String]) {
        Task { [weak self] in
            guard let self else { return }
            do {
                let rows = try await self.actionsService.fetch(ids: ids)
                for row in rows {
                    if let index = self.actions.firstIndex(where: { $0.id == row.id }) {
                        self.actions[index] = row
                    } else {
                        self.actions.append(row)
                    }
                }
                self.refreshDerivedLists()
            } catch {
                self.log.error("Failed to fetch the actions a change event named: \(error.localizedDescription, privacy: .public)")
            }
        }
    }

    private func refreshDerivedLists() {
        Task { [weak self] in
            await self?.loadCategories()
            await self?.loadRecentActions()
        }
    }

    /// Holds the shared 300ms trailing-reload debouncer (#1973). `scheduleReload()`
    /// (called above for create/update/delete) and `resync()` are provided by the
    /// `ObservableDomainStore` extension — no per-store copies.
    let reloadDebouncer = ReloadDebouncer()
}
