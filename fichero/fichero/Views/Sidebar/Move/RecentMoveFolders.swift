import Foundation

/// The last folders Move To and Copy To sent items to, newest first, per project.
enum RecentMoveFolders {
    static let limit = 5

    private static func key(_ libraryId: String) -> String { "recentMoveFolderIds.\(libraryId)" }

    static func ids(libraryId: String, defaults: UserDefaults = .standard) -> [String] {
        defaults.stringArray(forKey: key(libraryId)) ?? []
    }

    static func record(_ folderId: String, libraryId: String, defaults: UserDefaults = .standard) {
        let kept = ids(libraryId: libraryId, defaults: defaults).filter { $0 != folderId }
        defaults.set(Array(([folderId] + kept).prefix(limit)), forKey: key(libraryId))
    }
}
