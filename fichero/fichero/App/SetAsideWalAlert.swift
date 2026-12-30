import AppKit
import Foundation

/// The alert at launch for a set-aside WAL (`data.recovery.unreplayable-wal-is-set-aside`, #8775): the engine could not
/// replay a file's write-ahead log, moved it aside and opened the file without it. Health carries one sentence per file,
/// newline-joined, under `dependencies["wal_set_aside"]`; each names the file, the set-aside copy and the newest backup.
/// One alert per set-aside file: a sentence names its copy by time stamp, so it is its own memory key.
enum SetAsideWalAlert {
    static let healthKey = "wal_set_aside"
    private static func key(_ note: String) -> String { "setAsideWalAlerted.\(note)" }

    /// The notes in health's `wal_set_aside` value that the person was not told yet.
    static func pending(health value: String?, defaults: UserDefaults = .standard) -> [String] {
        (value ?? "").split(separator: "\n").map(String.init)
            .filter { !$0.isEmpty && !defaults.bool(forKey: key($0)) }
    }

    static func markAlerted(_ note: String, defaults: UserDefaults = .standard) {
        defaults.set(true, forKey: key(note))
    }

    /// Shows one alert per pending note, then remembers it.
    @MainActor
    static func showIfNeeded(dependencies: [String: String]) {
        for note in pending(health: dependencies[healthKey]) {
            markAlerted(note)
            let alert = NSAlert()
            alert.messageText = "Unsaved Changes Were Set Aside"
            alert.informativeText = note
                + " The set-aside file is kept, never deleted; changes made since the last save are not in the database."
            alert.alertStyle = .warning
            alert.addButton(withTitle: "OK")
            alert.runModal()
        }
    }
}
