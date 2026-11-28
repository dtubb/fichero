import CryptoKit
import Foundation

/// A library's sidebar root rows as the engine last gave them, kept in one file per library so a launch can show
/// them before the engine answers (#7105). The rows are replaced by the engine's as soon as it gives them.
///
/// ponytail: the roots only. A row's children, and the open item's page, still wait for the engine; saving the
/// expanded rows' children too is the next step if the roots alone read as empty folders.
nonisolated enum SavedSidebar {
    /// The app's caches folder: the system may empty it, and then the sidebar waits for the engine as before.
    static var directory: URL {
        FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("SavedSidebar", isDirectory: true)
    }

    /// One file per library, named by a hash of its path: a path is not a file name, and two libraries never share one.
    static func fileURL(libraryPath: String, in directory: URL) -> URL {
        let digest = SHA256.hash(data: Data(libraryPath.utf8)).map { String(format: "%02x", $0) }.joined()
        return directory.appendingPathComponent("\(digest).json")
    }

    static func write<Row: Encodable>(_ rows: [Row], libraryPath: String, in directory: URL) throws {
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        try JSONEncoder().encode(rows).write(to: fileURL(libraryPath: libraryPath, in: directory), options: .atomic)
    }

    /// The saved rows, or nil when none were saved. A file that cannot be decoded is removed and the error thrown.
    static func read<Row: Decodable>(_ type: Row.Type, libraryPath: String, in directory: URL) throws -> [Row]? {
        let url = fileURL(libraryPath: libraryPath, in: directory)
        guard FileManager.default.fileExists(atPath: url.path) else { return nil }
        do {
            return try JSONDecoder().decode([Row].self, from: Data(contentsOf: url))
        } catch {
            try? FileManager.default.removeItem(at: url)
            throw error
        }
    }

    /// Forget a library's rows (it was closed). Nothing saved is not an error.
    static func remove(libraryPath: String, in directory: URL) throws {
        let url = fileURL(libraryPath: libraryPath, in: directory)
        guard FileManager.default.fileExists(atPath: url.path) else { return }
        try FileManager.default.removeItem(at: url)
    }
}
