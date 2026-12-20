import Foundation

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
}
