@testable import Fichero
import Foundation
import Testing

/// `docs.set-language-script` (#8460): the app's setter files the audit row the engine answered as one step,
/// so Undo takes the language and script back; an answer with no row files nothing.
@MainActor
struct DocumentLanguageScriptTests {
    @MainActor
    final class Engine: UndoSetEngine {
        let projectPath: String? = "/tmp/P.fichero"
        func undoSet(auditIds: [String]) async throws -> [String] { auditIds.map { "u-\($0)" } }
    }

    @Test("the change is one named step holding the audit row")
    func theChangeIsOneStep() async throws {
        let steps = WindowSteps()
        let answer = try await UndoableChange.runLanguageScript(service: Engine(), steps: steps) {
            .init(documentIds: ["d1"], auditId: "a1")
        }
        #expect(answer.documentIds == ["d1"])
        #expect(steps.canUndo)
        #expect(steps.undoName == "Set Language and Script")
    }

    @Test("an answer with no audit row files no step")
    func noRowNoStep() async throws {
        let steps = WindowSteps()
        try await UndoableChange.runLanguageScript(service: Engine(), steps: steps) { .init(documentIds: [], auditId: nil) }
        #expect(!steps.canUndo)
    }
}
