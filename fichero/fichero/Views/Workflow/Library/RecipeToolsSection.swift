import SwiftUI

// The Tools section of the recipe library and a tool's page (`recipe-tools.surface.tools-section-and-page`).
// Everything here is read from GET /api/workflows/tools/grouped: the app keeps no table of tools, so a tool added
// to the engine's registry appears with no app change.

/// What a tool's page says, built from one tools answer.
struct RecipeToolPage: Equatable {
    let name: String
    /// The description's first sentence.
    let sentence: String
    /// "Name (required)" / "Name" per input port.
    let takes: [String]
    /// The output ports' names.
    let makes: [String]
    /// "No model", "A text model", "A model that reads images" or "A speech model".
    let modelKind: String
    /// "Tested" or "Not tested yet".
    let testedLine: String
    /// The tool's own instructions (its default prompt); nil for a tool with none.
    let instructions: String?

    init(_ tool: ToolInfo) {
        name = tool.displayName
        sentence = Self.firstSentence(tool.description)
        takes = tool.inputPorts.map { $0.required ? "\($0.name) (required)" : $0.name }
        makes = tool.outputPorts.map(\.name)
        modelKind = Self.modelKindLabel(tool.modelKind)
        testedLine = tool.tested ? "Tested" : "Not tested yet"
        let prompt = tool.defaultPrompt?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        instructions = prompt.isEmpty ? nil : prompt
    }

    static func firstSentence(_ text: String) -> String {
        let flat = text.split(whereSeparator: \.isWhitespace).joined(separator: " ")
        guard let end = flat.range(of: ". ") else { return flat }
        return String(flat[..<end.upperBound]).trimmingCharacters(in: .whitespaces)
    }

    /// The engine's `model_kind` in a person's words; an engine that does not send it says so.
    static func modelKindLabel(_ kind: String?) -> String {
        switch kind {
        case "none": return "No model"
        case "text": return "A text model"
        case "vision": return "A model that reads images"
        case "speech": return "A speech model"
        case .some(let other): return other
        case nil: return "Not stated by this engine"
        }
    }
}

/// The sidebar's Tools section: the engine's groups, in its order, one row per tool.
enum RecipeToolsSection {
    struct Group: Equatable, Identifiable {
        let id: String
        let title: String
        let toolNames: [String]
    }

    static func groups(from categories: [CategoryTools]) -> [Group] {
        categories.compactMap { category in
            guard !category.tools.isEmpty else { return nil }
            return Group(
                id: category.category,
                title: category.displayName,
                toolNames: category.tools.sorted { $0.sortOrder < $1.sortOrder }.map(\.name)
            )
        }
    }
}

/// A tool's page: shown as a sheet from the library's Tools section.
struct RecipeToolPageView: View {
    let tool: ToolInfo

    var body: some View {
        let page = RecipeToolPage(tool)
        Form {
            Section {
                Text(page.name).font(.title2.bold())
                Text(page.sentence).foregroundStyle(.secondary)
            }
            Section("Takes") { lines(page.takes) }
            Section("Makes") { lines(page.makes) }
            Section("Model") { Text(page.modelKind) }
            Section("Tested") { Text(page.testedLine) }
            if let instructions = page.instructions {
                Section("Instructions") { Text(instructions).font(.callout).textSelection(.enabled) }
            }
        }
        .formStyle(.grouped)
        .frame(minWidth: 420, minHeight: 420)
        .accessibilityIdentifier("recipeToolPage")
    }

    @ViewBuilder
    private func lines(_ items: [String]) -> some View {
        if items.isEmpty {
            Text("Nothing").foregroundStyle(.secondary)
        } else {
            ForEach(items, id: \.self) { Text($0) }
        }
    }
}
