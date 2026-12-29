import Foundation

/// Which libraries this build may open. The test app (bundle id `app.fichero.fichero.test`) is
/// started with `FICHERO_ALLOWED_LIBRARY_ROOT` naming a folder; it opens only libraries under it,
/// so it can never open the owner's real library (#8322). With no root named the policy allows all.
public struct LibraryOpenPolicy: Equatable {
    public static let environmentKey = "FICHERO_ALLOWED_LIBRARY_ROOT"

    /// Standardized, symlink-resolved path of the allowed folder; nil allows every library.
    let allowedRoot: String?

    public init(allowedRoot: URL?) {
        self.allowedRoot = allowedRoot.map { $0.standardizedFileURL.resolvingSymlinksInPath().path }
    }

    public static var current: LibraryOpenPolicy {
        let raw = (ProcessInfo.processInfo.environment[environmentKey] ?? "").trimmingCharacters(in: .whitespaces)
        return LibraryOpenPolicy(allowedRoot: raw.isEmpty ? nil : URL(fileURLWithPath: raw))
    }

    public func permits(_ library: URL) -> Bool {
        guard let root = allowedRoot else { return true }
        let path = library.standardizedFileURL.resolvingSymlinksInPath().path
        return path.hasPrefix(root.hasSuffix("/") ? root : root + "/")
    }
}
