import SwiftUI

/// One lightweight artifact row — icon, title, provenance subtitle, and a
/// small trailing badge. Deliberately renders no content body (that's the
/// detail's job), so a long document's many artifacts stay scannable.
struct ArtifactRow: View {
    let artifact: Artifact
    let provenance: ArtifactProvenanceDisplay

    var body: some View {
        HStack(spacing: 8) {
            Image(systemName: artifact.artifactTypeIcon)
                .foregroundStyle(.secondary)
                .frame(width: 18)
            VStack(alignment: .leading, spacing: 1) {
                Text(title)
                    .font(.body)
                    .lineLimit(1)
                if let subtitle {
                    Text(subtitle)
                        .font(.caption)
                        .foregroundStyle(.secondary)
                        .lineLimit(1)
                        .truncationMode(.middle)
                }
            }
            Spacer(minLength: 4)
            Text(artifact.createdAt, format: .relative(presentation: .named))
                .font(.caption2)
                .foregroundStyle(.tertiary)
                .lineLimit(1)
            if artifact.reviewed {
                Image(systemName: "checkmark.seal.fill")
                    .font(.caption)
                    .foregroundStyle(.green.opacity(0.7))
                    .help("Reviewed")
                    .accessibilityLabel("Reviewed")
            } else if let provider = artifact.provider, !provider.isEmpty {
                // AI-generated and not yet human-reviewed — mark it as an
                // instrument output, not vetted fact (#2151/#2152, #3325 step 4).
                Image(systemName: "sparkles")
                    .font(.caption2)
                    .foregroundStyle(.purple.opacity(0.7))
                    .help("AI-generated · not yet reviewed")
                    .accessibilityLabel("AI-generated, not reviewed")
            }
            if artifact.version > 1 {
                Text("v\(artifact.version)")
                    .font(.caption2)
                    .foregroundStyle(.secondary)
                    .padding(.horizontal, 5)
                    .padding(.vertical, 1)
                    .background(.quaternary, in: Capsule())
            }
            if let translationBadgeLabel {
                Text(translationBadgeLabel)
                    .font(.caption2)
                    .foregroundStyle(.secondary)
                    .padding(.horizontal, 5)
                    .padding(.vertical, 1)
                    .background(.quaternary, in: Capsule())
            }
        }
        .padding(.vertical, 2)
        .inspectorListRowTarget()
    }

    /// Title-cased artifact type (e.g. `key_people` → "Key People"). Matches
    /// `ArtifactPanel.title`.
    private var title: String {
        switch artifact.artifactType {
        case "translation":
            return "Translation"
        case "translation_review":
            return "Translation Review"
        default:
            return artifact.artifactType
                .split(separator: "_")
                .map { $0.prefix(1).uppercased() + $0.dropFirst() }
                .joined(separator: " ")
        }
    }

    private var subtitle: String? {
        provenance.rowSubtitle
    }

    private var translationBadgeLabel: String? {
        switch artifact.artifactType {
        case "translation":
            return "Translated"
        case "translation_review":
            return "Reviewed"
        default:
            return nil
        }
    }
}

#Preview {
    ArtifactRow(
        artifact: Artifact(id: "artifact-preview", documentId: "doc-preview", sourceArtifactId: nil,
                           version: 1, artifactType: "transcript", content: nil,
                           data: nil, runId: nil, provider: nil, model: nil,
                           stepName: "transcript", confidence: nil,
                           reviewed: false, createdAt: Date()),
        provenance: ArtifactProvenanceDisplay(
            sourceDocumentId: "doc-preview", sourceLabel: "Sample letter", pageLabel: "p. 2",
            relation: .currentPage, workflowLabel: nil, providerLabel: nil)
    )
    .padding()
    .frame(width: 320)
}
