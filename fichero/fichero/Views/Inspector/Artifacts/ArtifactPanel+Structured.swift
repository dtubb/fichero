import SwiftUI

extension ArtifactPanel {
    // MARK: - Structured output

    /// Formatted view for structured outputs (JSON formatted)
    @ViewBuilder
    var structuredOutputView: some View {
        switch kind {
        case .pageContent:
            // Shouldn't happen since isStructuredOutput is false for pageContent
            Text("Unsupported content type")
                .foregroundColor(.red)
        case .artifact(let artifact):
            if let content = artifact.content, !content.isEmpty {
                structuredScroll(Self.structuredDisplayText(content))
            } else {
                Text("(no content)")
                    .foregroundColor(.secondary)
                    .italic()
            }
        }
    }

    /// The whole artifact as text: pretty-printed when it parses as JSON, verbatim otherwise.
    /// Never truncated (#8115).
    static func structuredDisplayText(_ content: String) -> String {
        if let data = content.data(using: .utf8),
           let object = try? JSONSerialization.jsonObject(with: data, options: []),
           let pretty = try? JSONSerialization.data(withJSONObject: object, options: [.prettyPrinted]),
           let text = String(data: pretty, encoding: .utf8) {
            return text
        }
        return content
    }

    /// Scrolls inside the inspector and takes the height the pane gives it (no fixed frame, no
    /// line limit), so a long artifact is readable to its last line (#8115).
    private func structuredScroll(_ text: String) -> some View {
        ScrollView {
            Text(text)
                .font(.system(.body, design: .monospaced))
                .foregroundColor(.primary)
                .textSelection(.enabled)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding()
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .frame(minHeight: 200)
    }
}
