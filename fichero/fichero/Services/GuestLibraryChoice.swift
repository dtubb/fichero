import Foundation

/// Which library a paired guest addresses on its host (`sharing.guest-addresses-the-hosts-library`, #5965): always one the HOST
/// serves, never the guest's own local path. Pure, so the choice is tested without an engine.
enum GuestLibraryChoice {
    enum Choice: Equatable {
        case path(String)
        case none
    }

    /// What the guest says when the host serves no library for it, in words.
    static let noneServedWords = "The Mac you are connected to has no project shared with this device yet."

    /// Why nothing is shown when the host could not be asked which libraries it serves, in words: not signed in (401), a host too
    /// old to list them (404 or 405), or not reachable. The guest drops its own local library for each of these: its own path is
    /// never what a remote host is asked about (## 688).
    static func problemWords(for error: Error) -> String {
        if isNotSignedIn(error) {
            return "This device is not signed in to the Mac it is connected to. Pair it again from that Mac."
        }
        if let api = error as? APIError {
            switch api {
            case .httpError(let status, _) where status == 404 || status == 405:
                return "The Mac you are connected to needs a newer Fichero to share its projects."
            case .notFound:
                return "The Mac you are connected to needs a newer Fichero to share its projects."
            default:
                break
            }
        }
        return "The Mac you are connected to cannot be reached right now."
    }

    /// Whether the host answered that this device is not signed in (401 or 403): the Mac no longer knows it.
    static func isNotSignedIn(_ error: Error) -> Bool {
        guard case .httpError(let status, _)? = error as? APIError else { return false }
        return status == 401 || status == 403
    }

    /// The current library once the guest's local ones are dropped: it keeps a library of the HOST it already had, else takes
    /// one of the host's, else none (never another local library; ## 689).
    static func current(after current: UUID?, dropped: Set<UUID>, hostLibraries: [UUID]) -> UUID? {
        if let current, !dropped.contains(current), hostLibraries.contains(current) { return current }
        return hostLibraries.first
    }

    /// The pairing's library path if it carried one; else, from the libraries the host says this credential may open (the
    /// engine lists them most recently used first): the only one, else the host's global one, else the first.
    static func choose(paired: String, accessible: [String]) -> Choice {
        let paired = paired.trimmingCharacters(in: .whitespacesAndNewlines)
        if !paired.isEmpty { return .path(paired) }
        let paths = accessible.map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }.filter { !$0.isEmpty }
        if paths.count == 1 { return .path(paths[0]) }
        if let global = paths.first(where: { URL(fileURLWithPath: $0).lastPathComponent == "global.fichero" }) {
            return .path(global)
        }
        return paths.first.map(Choice.path) ?? .none
    }

    /// Whether a library may be loaded from the host now (#6555): when the host is remote and the pairing named its library, only
    /// that library is addressed. The guest's own local `global.fichero` is a path the host rejects (403), so loading it first
    /// spun on the refusal. With no paired path yet nothing is gated here (the host is asked for its libraries instead).
    static func mayLoad(libraryPath: String, remoteHost: Bool, pairedPath: String) -> Bool {
        let paired = pairedPath.trimmingCharacters(in: .whitespacesAndNewlines)
        guard remoteHost, !paired.isEmpty else { return true }
        return URL(fileURLWithPath: libraryPath).standardizedFileURL.path == URL(fileURLWithPath: paired).standardizedFileURL.path
    }

    /// Whether a failed load is the host refusing the library itself (outside what it may open, or not a package): trying the
    /// same path again cannot succeed, so the load stops and says so (#6555).
    static func isLibraryRefusal(_ error: Error?) -> Bool {
        guard let error, case .forbidden(let reason, _) = AccessError.classify(error) else { return false }
        return reason == AccessError.outsideAllowedLocations || reason == "library_not_a_package"
    }

    /// What the guest says when the host refused the library it sent, in words.
    static let refusedWords = "The Mac you are connected to would not open this project. Pair this device again from that Mac."
}
