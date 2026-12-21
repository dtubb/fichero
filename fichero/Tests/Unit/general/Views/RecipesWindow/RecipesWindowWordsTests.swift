@testable import Fichero
import Foundation
import Testing

/// `recipes-window.words.recipe-step-tool`, `recipes-window.words.instructions-and-ingredients` (Step 1.4): the strings the
/// Recipes window's views show say Recipe, Step, Tool, Ingredients, Instructions and Makes.
@MainActor
struct RecipesWindowWordsTests {
    private func shownStrings() throws -> [String] {
        var root = URL(fileURLWithPath: #filePath)
        for _ in 0..<6 { root.deleteLastPathComponent() }
        let dir = root.appendingPathComponent("fichero/Views/RecipesWindow")
        let files = try FileManager.default.contentsOfDirectory(at: dir, includingPropertiesForKeys: nil).filter { $0.pathExtension == "swift" }
        #expect(!files.isEmpty)
        let literal = try Regex(#"(?<!\\)"([^"\n]*)""#)
        return try files.flatMap { file in
            try String(contentsOf: file, encoding: .utf8).split(separator: "\n")
                .filter { !$0.trimmingCharacters(in: .whitespaces).hasPrefix("//") && !$0.trimmingCharacters(in: .whitespaces).hasPrefix("///") }
                .filter { $0.contains("Text(") || $0.contains("Section(") || $0.contains("Button(") || $0.contains("ContentUnavailableView(") || $0.contains("title") }
                .flatMap { line in line.matches(of: literal).compactMap { $0.output[1].substring.map(String.init) } }
        }
    }

    @Test func noLabelSaysWorkflowOrNode() throws {
        for text in try shownStrings() {
            for word in ["workflow", "chain", "node", "stage", "compound tool"] {
                #expect(!text.lowercased().contains(word), "\"\(text)\" says \(word)")
            }
        }
    }

    @Test func noLabelSaysReadsWritesOrInputs() throws {
        for text in try shownStrings() {
            for word in ["reads", "writes", "inputs"] {
                #expect(!text.lowercased().contains(word), "\"\(text)\" says \(word)")
            }
        }
    }
}
