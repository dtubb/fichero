@testable import Fichero
import Foundation
import Testing

/// `recipes-window.window.opens-on-the-row`, `recipes-window.step.detail-is-the-canvas` (Step 1.2).
@MainActor
struct RecipesWindowTests {
    private func read(_ path: String) throws -> String {
        var root = URL(fileURLWithPath: #filePath)
        for _ in 0..<6 { root.deleteLastPathComponent() }
        return try String(contentsOf: root.appendingPathComponent("fichero/\(path)"), encoding: .utf8)
    }

    @Test func theSceneIsOnePerAppAndALinkSelectsItsRow() throws {
        #expect(RecipesWindowModel.windowID == "recipes")
        let scene = try read("Views/RecipesWindow/RecipesWindowScene.swift")
        #expect(scene.contains("Window(RecipesWindowModel.windowTitle, id: RecipesWindowModel.windowID)"))
        #expect(scene.contains(".commandsRemoved()"))
        #expect(try read("FicheroApp.swift").contains("RecipesWindowScene("))
        let request = RecipesWindowRequest.shared
        _ = request.take()
        let before = request.count
        request.show(.tool("htr"))
        #expect(request.count == before + 1)
        #expect(request.take() == .tool("htr"))
    }

    @Test func aStepShowsTheCanvasEditorThatExists() throws {
        let editor = try read("Views/RecipesWindow/RecipesEditorView.swift")
        #expect(editor.contains("WorkflowEditor("))
        #expect(editor.contains("recipes-window.step.canvas"))
    }

    @Test func aStepWithOneToolOpensAsTheList() {
        #expect(StepViewModel.Kind.allCases.map(\.title) == ["List", "Canvas", "Teach"])
        #expect(StepViewModel.opening(toolCount: 1, chosen: nil) == .list)
        #expect(StepViewModel.opening(toolCount: 3, chosen: nil) == .canvas)
        #expect(StepViewModel.opening(toolCount: 1, chosen: .teach) == .teach)
    }
}
