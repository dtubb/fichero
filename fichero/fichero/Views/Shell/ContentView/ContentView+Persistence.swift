import OSLog
import SwiftUI

// MARK: - ContentView Persistence Extension
// Agent: PersistenceAgent
// Responsibility: State serialization/deserialization for @SceneStorage

private let logger = Logger(subsystem: "app.fichero.fichero", category: "ContentView")

extension ContentView {

    static func restoredColumnVisibility(from rawValue: Int) -> NavigationSplitViewVisibility {
        switch rawValue {
        case 0:
            return .automatic
        case 1:
            return .detailOnly
        case 2:
            #if os(macOS)
            return .all
            #else
            return .detailOnly
            #endif
        case 3:
            return .doubleColumn
        default:
            #if os(macOS)
            return .all
            #else
            return .detailOnly
            #endif
        }
    }

    static func persistedColumnVisibilityRaw(for visibility: NavigationSplitViewVisibility) -> Int {
        if visibility == .automatic {
            return 0
        } else if visibility == .detailOnly {
            return 1
        } else if visibility == .all {
            #if os(macOS)
            return 2
            #else
            return 3
            #endif
        } else if visibility == .doubleColumn {
            return 3
        } else {
            #if os(macOS)
            return 2
            #else
            return 1
            #endif
        }
    }

    // MARK: - State Restoration

    func restoreViewMode(type: String, itemId: String?) -> AppViewMode {
        if let mode = Self.restoredIdFreeViewMode(type: type) { return mode }
        switch type {
        case "library":
            guard let id = normalizedStoredItemId(for: type, rawItemId: itemId) else {
                return .library(nil)
            }
            let doc = documentStore.collections.first { $0.id == id }
            return .library(doc)

        case "chat":
            guard let id = normalizedStoredItemId(for: type, rawItemId: itemId) else {
                return .chat(nil)
            }
            let conversation = conversationService.conversations.first { $0.id == id }
            return .chat(conversation)

        case "workflow":
            // A workspace saved with a workflow open restores to Library: the main window has no canvas.
            if !FeatureManager.shared.isMainWindowWorkflowsEnabled { return .library(nil) }
            guard let id = normalizedStoredItemId(for: type, rawItemId: itemId) else {
                return .workflow(nil)
            }
            let workflow = workflowStore.workflows.first { $0.id == id }
            return .workflow(workflow)

        default:
            return .library(nil)
        }
    }

    /// The persisted types that restore WITHOUT looking anything up (no id to resolve), including
    /// the RETIRED strings: pre-#4106 "search" and pre-#4705 "batch" (`AppViewMode.batch` was
    /// deleted) must still restore safely, not fall to `default`. nil = the type needs a lookup.
    static func restoredIdFreeViewMode(type: String) -> AppViewMode? {
        switch type {
        case "search": return .library(nil)
        case "comparison": return .comparison(nil)
        case "chain": return FeatureManager.shared.isMainWindowWorkflowsEnabled ? .chain(nil) : .library(nil)
        case "batches", "batch", "activity": return .activity(nil)
        case "automation", "schedule", "trigger": return .automation
        default: return nil
        }
    }

    /// Pure `AppViewMode` → persisted `(type, id)` mapping. Static so the save
    /// contract (what iOS scene-background / macOS terminate flush) is unit-
    /// testable without a live ContentView (#3016).
    static func serializeViewMode(_ mode: AppViewMode) -> (type: String, id: String?) {
        switch mode {
        case .library(let doc):
            return ("library", doc?.id)
        case .chat(let conversation):
            return ("chat", conversation?.id)
        case .comparison(let comparison):
            return ("comparison", comparison.map { $0.comparisonId })
        case .workflow(let workflow):
            return ("workflow", workflow?.id)
        case .chain(let chain):
            return ("chain", chain?.id)
        case .batches:
            return ("activity", nil)
        case .automation:
            return ("automation", nil)
        case .schedule(let schedule):
            return ("schedule", schedule.map { $0.scheduleId })
        case .trigger(let trigger):
            return ("trigger", trigger.map { $0.triggerId })
        case .activity(let run):
            return ("activity", run?.id)
        }
    }

    func restorePersistedState() {
        wipeImplicitFolderDisplayModesOnce()
        // A first launch (no project known yet) opens with the sidebar shown and Sources selected, whatever
        // window state an earlier install left behind (Daniel's first-launch test, 2026-10-11).
        if OpeningSelection.isFirstLaunch(
            firstRunCompleted: featureManager.firstRunCompleted,
            knownProjectPaths: libraryManager.openLibraries.map(\.url.path) + libraryManager.getSavedLibraryPaths()
                + LibraryRecents.shared.entries.map(\.path)
        ) {
            let fresh = OpeningSelection.FirstLaunchState()
            columnVisibilityRaw = fresh.columnVisibilityRaw
            storedViewModeType = fresh.viewModeType
            storedViewModeItemId = fresh.viewModeItemId
            selectedSidebarItemId = fresh.selectedItemId
            browserSelectionData = Data()
        }
        columnVisibility = Self.restoredColumnVisibility(from: columnVisibilityRaw)
        // Derive explicit left-sidebar state from persisted split-view visibility.
        // In this app's layout, `.doubleColumn` means sidebar + content.
        showSidebar = columnVisibility != .detailOnly

        if let decodedSelection = try? JSONDecoder().decode(Set<String>.self, from: browserSelectionData) {
            browserSelection = decodedSelection
        }

        viewMode = restoreViewMode(type: storedViewModeType, itemId: storedViewModeItemId)
        if selectedSidebarItemId == nil {
            let restoredId = Self.sidebarSelectionId(
                for: storedViewModeType,
                itemId: storedViewModeItemId
            )
            // Nothing restored: the project's Sources folder when its top level is already here
            // (else `handleCollectionsChange` picks it when it loads), never Workflows (2026-10-10).
            selectedSidebarItemId = OpeningSelection.selectionId(
                restoredId: restoredId, viewModeType: storedViewModeType, roots: documentStore.collections
            )
            if restoredId == nil, storedViewModeType == "library",
               let sources = OpeningSelection.sourcesFolder(in: documentStore.collections) {
                viewMode = .library(sources)
            }
        }
        // #4453: a persisted id can name something that no longer exists — the
        // item was deleted (possibly in another window) since this state was
        // written, or a WindowSeed carried it into a window that never saw the
        // deletion. Validate HERE, at the restore boundary, because it is the
        // one place both paths meet: `Duplicate Window` seeds the same
        // `selectedSidebarItem` scene storage this reads, so a single check
        // covers scene restore and seeding rather than making them two rules.
        //
        // `restoreViewMode` above already resolves per type and degrades to a
        // nil payload when the target is gone, so that answer is REUSED rather
        // than a second existence check written: if it could not find the item,
        // a selection naming that same item is dangling.
        //
        // Selecting nothing is the correct outcome, not a fallback hiding an
        // error — a window restoring after a deletion is a legitimate state.
        if Self.viewModeLostItsItem(viewMode, storedItemId: storedViewModeItemId),
           selectedSidebarItemId == Self.sidebarSelectionId(
               for: storedViewModeType, itemId: storedViewModeItemId
           ) {
            logger.info("Dropping dangling restored selection: \(selectedSidebarItemId ?? "nil")")
            selectedSidebarItemId = nil
        }
        sidebarSelectionState.selectedItemId = selectedSidebarItemId

        logger.info("""
            Restored persisted state: viewMode=\(storedViewModeType), \
            selectedItem=\(selectedSidebarItemId ?? "nil")
            """)
    }

    // MARK: - Per-Folder Display Mode

    func displayMode(for folderId: String?) -> ViewDisplayMode? {
        guard let folderId else { return nil }
        guard let data = folderViewDisplayModesJSON.data(using: .utf8),
              let dict = try? JSONDecoder().decode([String: String].self, from: data),
              let rawValue = dict[folderId] else { return nil }
        return ViewDisplayMode.persisted(rawValue)
    }

    func saveDisplayMode(_ mode: ViewDisplayMode, for folderId: String?) {
        guard let folderId else { return }
        guard let data = folderViewDisplayModesJSON.data(using: .utf8),
              var dict = try? JSONDecoder().decode([String: String].self, from: data) else { return }
        dict[folderId] = mode.rawValue
        if let encoded = try? JSONEncoder().encode(dict),
           let json = String(data: encoded, encoding: .utf8) {
            folderViewDisplayModesJSON = json
        }
    }

    /// Remove a folder's explicit view-mode override ("Stop Remembering",
    /// #4575). The folder then follows the window's mode again.
    func forgetDisplayMode(for folderId: String?) {
        guard let folderId else { return }
        guard let data = folderViewDisplayModesJSON.data(using: .utf8),
              var dict = try? JSONDecoder().decode([String: String].self, from: data),
              dict.removeValue(forKey: folderId) != nil,
              let encoded = try? JSONEncoder().encode(dict),
              let json = String(data: encoded, encoding: .utf8) else { return }
        folderViewDisplayModesJSON = json
    }

    /// One-time wipe of the pre-#4575 per-folder map (Daniel's ruling:
    /// per-folder memory only when EXPLICIT). Every entry that exists before
    /// this flag flips was stamped implicitly by a toolbar pick — the exact
    /// entries that made the mode "revert" on revisit — so they are all
    /// deleted once. Entries created after this exist only via "Remember View
    /// for This Folder" and are kept forever.
    func wipeImplicitFolderDisplayModesOnce() {
        let flag = "library.folderViewModes.explicitOnlyMigrated"
        guard !UserDefaults.standard.bool(forKey: flag) else { return }
        folderViewDisplayModesJSON = "{}"
        UserDefaults.standard.set(true, forKey: flag)
        logger.info("Per-folder view modes wiped once — explicit-only from here (#4575)")
    }

    func savePersistedState() {
        if horizontalSizeClass != .compact && !shouldUseRuntimeSidebarCollapse {
            // Map NavigationSplitViewVisibility to raw integer for @SceneStorage
            columnVisibilityRaw = Self.persistedColumnVisibilityRaw(for: columnVisibility)
        }

        if let encoded = try? JSONEncoder().encode(browserSelection) {
            browserSelectionData = encoded
        }

        let (type, id) = Self.serializeViewMode(viewMode)
        storedViewModeType = type
        storedViewModeItemId = id
        selectedSidebarItemId = sidebarSelectionState.selectedItemId ?? Self.sidebarSelectionId(for: type, itemId: id)
    }

    /// Whether `restoreViewMode` was given an item id and could NOT resolve it
    /// (#4453) — i.e. the stored target no longer exists.
    ///
    /// Only the modes that carry a resolved payload can answer this. A mode with
    /// no item (`.automation`, `.batches`) never dangles, and a nil payload with
    /// no stored id is simply "nothing was selected", not a loss.
    static func viewModeLostItsItem(_ mode: AppViewMode, storedItemId: String?) -> Bool {
        guard let storedItemId, !storedItemId.isEmpty else { return false }
        switch mode {
        case .library(let document):
            return document == nil
        case .chat(let conversation):
            return conversation == nil
        case .workflow(let workflow):
            return workflow == nil
        default:
            return false
        }
    }

    // MARK: - Sidebar Selection ID Mapping

    // swiftlint:disable:next cyclomatic_complexity
    static func sidebarSelectionId(for type: String, itemId: String?) -> String? {
        guard let itemId, !itemId.isEmpty else { return nil }
        switch type {
        case "library":
            return "doc:\(stripPrefix(itemId, prefix: "doc:"))"
        case "search":
            return "search:\(stripPrefix(itemId, prefix: "search:"))"
        case "chat":
            return "chat:\(stripPrefix(itemId, prefix: "chat:"))"
        case "workflow":
            return "workflow:\(stripPrefix(itemId, prefix: "workflow:"))"
        case "chain":
            return "chain:\(stripPrefix(itemId, prefix: "chain:"))"
        case "schedule":
            return "schedule:\(stripPrefix(itemId, prefix: "schedule:"))"
        case "trigger":
            return "trigger:\(stripPrefix(itemId, prefix: "trigger:"))"
        case "batch":
            return "batch:\(stripPrefix(itemId, prefix: "batch:"))"
        case "activity":
            return "activity:\(stripPrefix(itemId, prefix: "activity:"))"
        default:
            return itemId
        }
    }

    // swiftlint:disable:next cyclomatic_complexity
    func normalizedStoredItemId(for type: String, rawItemId: String?) -> String? {
        guard let rawItemId, !rawItemId.isEmpty else { return nil }
        switch type {
        case "library":
            return Self.stripPrefix(rawItemId, prefix: "doc:")
        case "search":
            return Self.stripPrefix(rawItemId, prefix: "search:")
        case "chat":
            return Self.stripPrefix(rawItemId, prefix: "chat:")
        case "workflow":
            return Self.stripPrefix(rawItemId, prefix: "workflow:")
        case "chain":
            return Self.stripPrefix(rawItemId, prefix: "chain:")
        case "schedule":
            return Self.stripPrefix(rawItemId, prefix: "schedule:")
        case "trigger":
            return Self.stripPrefix(rawItemId, prefix: "trigger:")
        case "batch":
            return Self.stripPrefix(rawItemId, prefix: "batch:")
        case "activity":
            return Self.stripPrefix(rawItemId, prefix: "activity:")
        default:
            return rawItemId
        }
    }

    /// internal (not private): the restore path in +StatePreview.swift strips
    /// the doc: prefix for the sidebar reveal — `private` is FILE-scoped.
    static func stripPrefix(_ value: String, prefix: String) -> String {
        if value.hasPrefix(prefix) {
            return String(value.dropFirst(prefix.count))
        }
        return value
    }
}
