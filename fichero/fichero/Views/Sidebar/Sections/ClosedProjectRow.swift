import SwiftUI

/// The sidebar row for a known project that is closed (#9097): dimmed; a click opens it.
struct ClosedProjectRow: View {
    let entry: KnownLibraryMenuEntry
    let onOpen: () -> Void

    var body: some View {
        Button(action: onOpen) {
            Label(entry.displayName, systemImage: "shippingbox")
                .foregroundStyle(.secondary)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityIdentifier("sidebar.closedProject.\(entry.path)")
        .accessibilityHint("Closed. Opens the project.")
    }
}

#Preview {
    ClosedProjectRow(
        entry: KnownLibraryMenuEntry(id: "/p/A.fichero", path: "/p/A.fichero", name: nil, addedAt: nil, lastAccessed: nil),
        onOpen: {})
        .padding()
}

extension SidebarView {
    func closedProjectRow(_ entry: KnownLibraryMenuEntry) -> some View {
        ClosedProjectRow(entry: entry) { _ = libraryManager.openLibrary(at: URL(fileURLWithPath: entry.path)) }
    }

    /// A project the engine knows that is closed shows dimmed, and a click opens it (#9097, owner 2026-12-30). Local engine only:
    /// a remote Mac's known list is its own.
    var closedProjectRows: [KnownLibraryMenuEntry] {
        EngineConfig.requiresExternalBackendConnection ? [] : ClosedProjectRows.rows(
            known: KnownLibraryRegistryStore.shared.libraries,
            openPaths: libraryManager.openLibraries.map(\.url.path),
            exists: { KnownLibraryRegistryStore.shared.pathsOnDisk.contains($0) },
            keys: KnownLibraryRegistryStore.shared.canonicalKeys)
    }
}

extension View {
    /// The sidebar reads the engine's known list again every few seconds, so a project made from the CLI, MCP or AppleScript
    /// shows without Finder (#9097).
    func refreshingKnownProjects(openPaths: [String]) -> some View {
        task(id: openPaths) { await KnownLibraryRegistryStore.shared.cacheKeys(for: openPaths) }
        .task {
            while !Task.isCancelled {
                await KnownLibraryRegistryStore.shared.refresh()
                try? await Task.sleep(for: .seconds(5))
            }
        }
    }
}
