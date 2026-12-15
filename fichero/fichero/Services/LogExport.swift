import Foundation
import OSLog

/// The app's own log lines as one text file a person can share (#6124): this process's entries for the app's subsystem.
/// Values logged as private show as <private> outside a debugger; secrets are never logged.
enum LogExport {
    static let subsystem = "app.fichero.fichero"

    /// The store could not be opened or read; the person is told so in words, never handed an empty file.
    struct Unreadable: LocalizedError {
        let underlying: Error
        var errorDescription: String? {
            "Fichero couldn't read its log (\(underlying.localizedDescription)). Quit and open Fichero again, then share the log."
        }
    }

    static func write(since seconds: TimeInterval = 3600) throws -> URL {
        let lines: [String]
        do {
            let store = try OSLogStore(scope: .currentProcessIdentifier)
            let start = store.position(date: Date().addingTimeInterval(-seconds))
            // The subsystem is matched by the store, so only the app's own entries are decoded.
            let own = NSPredicate(format: "subsystem == %@", subsystem)
            lines = try store.getEntries(at: start, matching: own)
                .compactMap { $0 as? OSLogEntryLog }
                .map { "\($0.date.formatted(.iso8601)) [\($0.category)] \($0.composedMessage)" }
        } catch {
            throw Unreadable(underlying: error)
        }
        let url = FileManager.default.temporaryDirectory
            .appendingPathComponent("fichero-log-\(Int(Date().timeIntervalSince1970)).txt")
        try lines.joined(separator: "\n").write(to: url, atomically: true, encoding: .utf8)
        return url
    }
}
