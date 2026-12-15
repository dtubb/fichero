import Foundation

/// The Artifacts tab's groups by kind (`inspector.artifacts-grouped-by-kind`, #7109), in the order they are shown.
/// Which group a kind falls in is the one table below; a kind it does not name falls in Other.
enum ArtifactKindGroup: String, CaseIterable, Identifiable {
    case readings = "Readings and Transcriptions"
    case layout = "Layout and Orders"
    case knowledge = "Knowledge"
    case exports = "Exports"
    case other = "Other"

    var id: String { rawValue }

    /// The group's heading in the reader's language.
    var title: String {
        switch self {
        case .readings: String(localized: "Readings and Transcriptions")
        case .layout: String(localized: "Layout and Orders")
        case .knowledge: String(localized: "Knowledge")
        case .exports: String(localized: "Exports")
        case .other: String(localized: "Other")
        }
    }

    /// One shown section: its group and the artifacts in it, in the order given.
    struct Section: Identifiable, Equatable {
        let group: ArtifactKindGroup
        let artifacts: [Artifact]
        var id: String { group.id }
        var count: Int { artifacts.count }
    }

    static func group(forKind kind: String) -> ArtifactKindGroup {
        switch kind {
        case "transcription", "translation", "summary": .readings
        case "segmentation", "grouping": .layout
        case "entities", "classification", "embedding": .knowledge
        case "export": .exports
        default: .other
        }
    }

    /// The sections in group order; a group with nothing in it is left out.
    static func sections(from artifacts: [Artifact]) -> [Section] {
        allCases.compactMap { group in
            let members = artifacts.filter { Self.group(forKind: $0.artifactType) == group }
            return members.isEmpty ? nil : Section(group: group, artifacts: members)
        }
    }
}
