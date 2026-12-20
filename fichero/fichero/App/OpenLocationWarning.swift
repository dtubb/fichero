#if canImport(AppKit)
import AppKit
#endif
import Foundation

#if os(macOS)

/// The warning at OPEN (#8082): the engine names a network volume or a synced folder in
/// `GET /api/registry/open` (`volume_warning`); it is shown once per library, then remembered.
/// A warning, never a refusal: whether to refuse is the maintainer's ruling.
enum OpenLocationWarning {
    private static func key(_ path: String) -> String { "openLocationWarned.\(path)" }

    /// The words to show for `path`, or nil when the volume is fine or the person was already told.
    static func pending(path: String, warning: String?, defaults: UserDefaults = .standard) -> String? {
        guard let warning, !defaults.bool(forKey: key(path)) else { return nil }
        return warning
    }

    static func markWarned(_ path: String, defaults: UserDefaults = .standard) {
        defaults.set(true, forKey: key(path))
    }

    /// Shows the alert for the current project if it has not been shown for this library.
    @MainActor
    static func warnIfNeeded(path: String?, warning: String?) {
        guard let path, let words = pending(path: path, warning: warning) else { return }
        markWarned(path)
        let alert = NSAlert()
        alert.messageText = "This Library Is Not on a Safe Location"
        alert.informativeText = words
        alert.alertStyle = .warning
        alert.addButton(withTitle: "OK")
        alert.runModal()
    }
}

#endif
