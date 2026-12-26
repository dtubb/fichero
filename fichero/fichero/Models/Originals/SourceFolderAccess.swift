import Foundation

/// A page's original that cannot be shown because the app has no grant for its folder (#7038): the words the failure
/// says, and the one button that asks for the folder (`FolderAccessManager.requestFolderAccess`, opened at it).
struct SourceFolderAccess: Equatable {
    /// The folder holding the original.
    let folder: URL

    /// Nil unless `error` is the storage endpoint's "no grant for the source's folder" refusal and the document has a
    /// path to name the folder from. Any other failure keeps its own message and Retry.
    init?(error: Error, sourcePath: String?) {
        guard let sourcePath, !sourcePath.isEmpty, Self.isFolderRefusal(error) else { return nil }
        folder = URL(fileURLWithPath: sourcePath).deletingLastPathComponent()
    }

    /// The refusal as the endpoint words it: no source found for a folder the app has no bookmark for, or the engine's
    /// `access_not_granted`.
    static func isFolderRefusal(_ error: Error) -> Bool {
        // The engine's reason, when it gives one (#6306): only a missing grant is a folder to pick.
        if case StorageServiceError.originalUnreachable(let unreachable) = error { return unreachable.accessIsNotGranted }
        let text = String(describing: error).lowercased()
        return text.contains("no source found") || text.contains("has_bookmark")
    }

    /// Names the folder; says nothing about the engine.
    var message: String {
        String(
            localized: "Fichero can't read the folder \u{201C}\(folder.path)\u{201D}.",
            comment: "Why a page's original is not shown: no access to its folder. The argument is the folder's path."
        )
    }

    /// The one button: it runs the Grant Folder Access panel at the folder, then the open is tried again.
    var buttonTitle: String {
        String(localized: "Grant Access", comment: "The button that asks for the folder the original is in.")
    }
}
