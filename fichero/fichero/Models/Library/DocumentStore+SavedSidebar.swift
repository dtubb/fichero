import Foundation
import OSLog

/// The sidebar's roots shown from the app's own copy while the engine starts (#7105,
/// `engine.launch.sidebar-from-saved-rows`). The engine's roots replace them at the first successful load.
extension DocumentStore {
    /// Where the saved rows live. A test points this at a scratch folder.
    static var savedSidebarDirectory = SavedSidebar.directory

    /// Whether the launch's "sidebar first rows" milestone was logged: once per process, for the first store with rows.
    private static var sidebarFirstRowsLogged = false

    /// Show the roots saved at this library's last load. Called when the library is opened, before any engine call;
    /// does nothing when the store already has rows or nothing was saved.
    func showingSavedSidebar(libraryPath: String) -> DocumentStore {
        showSavedSidebar(libraryPath: libraryPath)
        return self
    }

    private func showSavedSidebar(libraryPath: String) {
        guard collections.isEmpty else { return }
        do {
            guard let rows = try SavedSidebar.read(Document.self, libraryPath: libraryPath, in: Self.savedSidebarDirectory),
                  !rows.isEmpty else { return }
            collections = rows
            showsSavedSidebar = true
            Self.noteSidebarFirstRows(from: "saved")
        } catch {
            // The unreadable file is already removed; the sidebar waits for the engine, as it did before #7105.
            logger.error("Saved sidebar could not be read and was removed: \(String(describing: error))")
        }
    }

    /// A collection selected from the saved rows asked for its children before the engine answered: ask again.
    func reloadSavedSelectionChildren() async {
        guard showsSavedSidebar else { return }
        showsSavedSidebar = false
        if let selected = selectedCollection { await loadChildren(of: selected) }
    }

    /// The engine's roots just replaced `collections`: save them for the next launch, off the main thread.
    func saveSidebar(libraryPath: String) {
        if !collections.isEmpty { Self.noteSidebarFirstRows(from: "engine") }
        let rows = collections
        let directory = Self.savedSidebarDirectory
        savedSidebarWrite = Task.detached(priority: .utility) {
            do {
                try SavedSidebar.write(rows, libraryPath: libraryPath, in: directory)
            } catch {
                documentStoreLogger.error("Saved sidebar could not be written: \(String(describing: error))")
            }
        }
    }

    private static func noteSidebarFirstRows(from source: String) {
        guard !sidebarFirstRowsLogged else { return }
        sidebarFirstRowsLogged = true
        LaunchProfile.milestone("sidebar first rows", detail: source)
    }
}
