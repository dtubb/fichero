import Foundation
import Observation
import SwiftUI

/// A library the app remembered but could not find on launch (`image.ops.missing-library-says-so`, #6384): one alert that names it,
/// with Locate and Remove, instead of a line in the log. The saved path is already dropped from the open list (so it does not
/// fail on every launch); Locate opens the library from where the person chooses, and Remove leaves it dropped. One at a time.
@MainActor
@Observable
final class MissingLibraryNotice {
    static let shared = MissingLibraryNotice()

    /// The paths not yet answered, oldest first.
    private(set) var paths: [String] = []

    /// The unmounted-drive libraries the person answered Later: still listed in the sidebar row, not asked again.
    private(set) var postponed: Set<String> = []

    /// Why each listed path is missing, worked out once when it is reported and again by Look Again, never in a view body
    /// (a stale network volume can block a file-system call on the main actor).
    private(set) var causes: [String: Cause] = [:]

    private let pathExists: (String) -> Bool
    private let isDirectory: (String) -> Bool
    private let open: (URL) -> Void

    /// The closures stand in for the file system and the library manager in tests.
    init(
        pathExists: @escaping (String) -> Bool = { FileManager.default.fileExists(atPath: $0) },
        isDirectory: @escaping (String) -> Bool = MissingLibraryNotice.directoryExists,
        open: @escaping (URL) -> Void = { _ = LibraryManager.shared.openLibrary(at: $0) }
    ) {
        self.pathExists = pathExists
        self.isDirectory = isDirectory
        self.open = open
    }

    nonisolated static func directoryExists(_ path: String) -> Bool {
        var isDir: ObjCBool = false
        return FileManager.default.fileExists(atPath: path, isDirectory: &isDir) && isDir.boolValue
    }

    /// The path the alert is about.
    var current: String? { paths.first { !postponed.contains($0) } }

    /// Why a saved library is not there: its drive is not connected, or the drive is there and the folder is gone.
    enum Cause: Equatable {
        case driveNotConnected(volume: String)
        case movedOrDeleted
    }

    /// A path under the volumes root whose volume folder is not there is on a drive that is not mounted. The closure
    /// stands in for the file system in tests.
    nonisolated static func cause(
        of path: String,
        volumesRoot: String = "/Volumes",
        isDirectory: (String) -> Bool = MissingLibraryNotice.directoryExists
    ) -> Cause {
        let parts = URL(fileURLWithPath: path).pathComponents
        let root = URL(fileURLWithPath: volumesRoot).pathComponents
        guard parts.count > root.count, Array(parts.prefix(root.count)) == root else { return .movedOrDeleted }
        let volume = parts[root.count]
        return isDirectory(volumesRoot + "/" + volume) ? .movedOrDeleted : .driveNotConnected(volume: volume)
    }

    /// The cause recorded for a listed path (no file-system call).
    func cause(of path: String) -> Cause { causes[path] ?? .movedOrDeleted }

    /// The sentence the alert and the sidebar row show.
    func message(for path: String) -> String {
        let name = URL(fileURLWithPath: path).deletingPathExtension().lastPathComponent
        switch cause(of: path) {
        case .driveNotConnected(let volume):
            return String(
                localized: "The drive \u{201C}\(volume)\u{201D} is not connected. Connect it and Fichero will open this library.",
                comment: "Missing library alert and sidebar row: its drive is not mounted. The argument is the drive's name.")
        case .movedOrDeleted:
            return String(
                localized: "\u{201C}\(name)\u{201D} was moved or deleted. Locate it, or remove it from your libraries.",
                comment: "Missing library alert and row: the folder is gone from a drive that is there. The argument is its name.")
        }
    }

    /// Look Again: every listed library that is on disk now opens by itself and leaves the list; the rest stay listed with
    /// their cause worked out again (a drive that came back without the folder now says moved or deleted).
    func lookAgain() {
        for path in paths {
            if pathExists(path) {
                open(URL(fileURLWithPath: path))
                paths.removeAll { $0 == path }
                postponed.remove(path)
                causes[path] = nil
            } else {
                let cause = Self.cause(of: path, isDirectory: isDirectory)
                causes[path] = cause
                // The row now says Locate or Remove, so the alert must ask again with those buttons.
                if cause == .movedOrDeleted { postponed.remove(path) }
            }
        }
    }

    /// Later: the alert moves on; the sidebar row stays until the drive mounts or the person removes it.
    func postpone() {
        if let path = current { postponed.insert(path) }
    }

    /// The alert's Look Again: look, then postpone only the library the alert was about, and only if it is still missing,
    /// so a library that opened does not leave the next one's alert postponed.
    func lookAgainFromAlert() {
        let asked = current
        lookAgain()
        if let asked, paths.contains(asked) { postponed.insert(asked) }
    }

    #if os(macOS)
    private var mountObserver: NSObjectProtocol?

    /// Opens a waiting library by itself once its drive mounts.
    func watchMounts() {
        guard mountObserver == nil else { return }
        mountObserver = NSWorkspace.shared.notificationCenter.addObserver(
            forName: NSWorkspace.didMountNotification, object: nil, queue: .main
        ) { _ in Task { @MainActor in MissingLibraryNotice.shared.lookAgain() } }
    }
    #endif

    /// True while the panel is up, so the alert is not drawn again behind it.
    private(set) var isLocating = false

    /// Whether the alert shows.
    var isShowing: Bool { current != nil && !isLocating }

    /// The name the alert shows: the package without its extension.
    var currentName: String {
        current.map { URL(fileURLWithPath: $0).deletingPathExtension().lastPathComponent } ?? ""
    }

    func report(_ path: String) {
        if !paths.contains(path) { paths.append(path) }
        causes[path] = Self.cause(of: path, isDirectory: isDirectory)
        #if os(macOS)
        watchMounts()
        #endif
    }

    /// Remove: the library stays out of the open list; the alert moves on to the next.
    func remove() {
        guard let path = current else { return }
        paths.removeAll { $0 == path }
        causes[path] = nil
    }

    /// Locate: open the library from the package the person chose, then move on.
    func located(at url: URL) {
        _ = LibraryManager.shared.openLibrary(at: url)
        remove()
    }
}

#if os(macOS)
extension MissingLibraryNotice {
    /// Locate…: the panel at the missing library's folder, the ordered grant, then the library opens from where it was found.
    func locate() async {
        guard let path = current else { return }
        isLocating = true
        defer { isLocating = false }
        let request = LibraryAccessGrant.Request(missingLibraryURL: URL(fileURLWithPath: path))
        guard let chosen = await FolderAccessManager.shared.chooseForAccess(request) else { return }
        try? await FolderAccessManager.shared.saveBookmarkIfDirectory(chosen)
        located(at: chosen)
    }
}
#endif

extension View {
    /// The alert for `MissingLibraryNotice`: the buttons answer it, so a dismissal is not an answer (Locate… opens a panel first).
    func missingLibraryAlert() -> some View {
        alert(
            "Project Not Found",
            isPresented: Binding(get: { MissingLibraryNotice.shared.isShowing }, set: { _ in })
        ) {
            if let path = MissingLibraryNotice.shared.current,
               case .driveNotConnected = MissingLibraryNotice.shared.cause(of: path) {
                Button("Look Again") { MissingLibraryNotice.shared.lookAgainFromAlert() }
                Button("Later", role: .cancel) { MissingLibraryNotice.shared.postpone() }
            } else {
                #if os(macOS)
                Button("Locate\u{2026}") { Task { await MissingLibraryNotice.shared.locate() } }
                #endif
                Button("Remove", role: .cancel) { MissingLibraryNotice.shared.remove() }
            }
        } message: {
            Text(MissingLibraryNotice.shared.current.map { MissingLibraryNotice.shared.message(for: $0) } ?? "")
        }
    }
}
