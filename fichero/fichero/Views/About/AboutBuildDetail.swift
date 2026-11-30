import Foundation

extension AboutInfo {
    /// The build's identity lines for About, Save Logs for Support and Settings (#7107), from the Info.plist
    /// keys `scripts/stamp_build_info_into_app.sh` writes. A "Release" configuration shows the commit only (its
    /// version and build number are on the version line); any other configuration also shows branch, build date,
    /// whether the tree had uncommitted changes, and the configuration. The engine row appears only when the
    /// engine answered with a version.
    static func buildDetailLines(info: [String: Any], engineVersion: String?, engineCommit: String?) -> [String] {
        func value(_ key: String) -> String? {
            guard let raw = (info[key] as? String)?.trimmingCharacters(in: .whitespacesAndNewlines),
                  !raw.isEmpty, raw != "unknown" else { return nil }
            return raw
        }
        guard let sha = value("FicheroBuildSHA") else { return [] }
        let configuration = value("FicheroBuildConfiguration")
        guard configuration != "Release" else { return ["Build \(sha)"] }

        var lines = ["Build \(sha)" + (value("FicheroBuildBranch").map { " on \($0)" } ?? "")]
        if let date = value("FicheroBuildDate") {
            lines.append("Built \(date)" + (configuration.map { " (\($0))" } ?? ""))
        }
        if let dirty = value("FicheroBuildDirty") {
            lines.append(dirty == "YES" ? "Tree: uncommitted changes" : "Tree: clean")
        }
        if let engine = engineVersionLine(engineVersion) {
            lines.append(engine + (engineCommit.flatMap { displayValue($0) == "—" ? nil : " (\($0))" } ?? ""))
        }
        return lines
    }
}
