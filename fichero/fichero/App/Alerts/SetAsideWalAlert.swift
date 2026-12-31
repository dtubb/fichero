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
            presentPlatformAlert(
                title: String(localized: "Unsaved Changes Were Set Aside",
                              comment: "Alert title: the engine could not replay a write-ahead log and moved it aside"),
                message: String(
                    localized: "\(note) The set-aside file is kept, never deleted; changes since the last save are not in the database.",
                    comment: "Alert message; the argument is the engine's note naming the file and its backups"),
                buttons: [(title: String(localized: "OK", comment: "Alert button: dismiss the set-aside notice"), destructive: false)],
                done: { _ in })
        }
    }
}
