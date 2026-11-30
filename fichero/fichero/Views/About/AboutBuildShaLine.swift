import SwiftUI

extension AboutInfo {
    /// "Build 2b9b216c34": the commit the app was built from (`FicheroBuildSHA`, stamped at embed time by
    /// `stamp_engine_version_into_app.sh`); nil when the bundle carries none or "unknown", so the box never prints a blank build.
    static func buildShaLine(_ sha: String?) -> String? {
        guard displayValue(sha) != "—", sha?.trimmingCharacters(in: .whitespacesAndNewlines) != "unknown" else { return nil }
        return "Build \(displayValue(sha))"
    }
}

/// The About box's build lines (#6474, #7107), so a screenshot or a crash can be tied to the build that ran.
struct AboutBuildShaLine: View {
    var body: some View {
        let info = Bundle.main.infoDictionary ?? [:]
        ForEach(AboutInfo.buildDetailLines(info: info, engineVersion: nil, engineCommit: nil), id: \.self) { line in
            Text(line)
                .font(.callout.monospaced())
                .foregroundStyle(.secondary)
                .textSelection(.enabled)
        }
        .accessibilityIdentifier("about.buildSha")
    }
}

#Preview("Build line") {
    // Outside a stamped bundle the key is absent and the line hides; this shows the shape it takes with one.
    Text(AboutInfo.buildShaLine("2b9b216c34") ?? "")
        .font(.callout.monospaced())
        .foregroundStyle(.secondary)
        .padding()
}
