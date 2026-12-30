@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// The Swift script setter in the document language editor (#8460) sends the bulk route's wire shape with this one
/// document's id, and its change is one step named "Set Script" on the window's stack, so ⌘Z takes it back.
@MainActor
struct DocumentSetScriptUndoTests {
    @MainActor
    final class Engine: UndoSetEngine {
        let projectPath: String? = "/tmp/P.fichero"
        var sets: [[String]] = []

        func undoSet(auditIds: [String]) async throws -> [String] {
            sets.append(auditIds)
            return auditIds.map { "u" + $0 }
        }
    }

    @Test("the script write sends the bulk route's body with this one document id")
    func wireShape() throws {
        let params = Components.Schemas.DocumentSetLanguageScriptParams(documentIds: ["d1"], script: "Latn")
        let data = try JSONEncoder().encode(params)
        let object = try #require(try JSONSerialization.jsonObject(with: data) as? [String: Any])
        #expect(object["document_ids"] as? [String] == ["d1"])
        #expect(object["script"] as? String == "Latn")
    }

    @Test("a script change is one step named Set Script on the window's stack")
    func undoStepIsNamed() {
        let steps = WindowSteps()
        steps.register(["a1"], named: "Set Script", engine: Engine())
        #expect(steps.canUndo)
        #expect(steps.undoName == "Set Script")
    }
}
