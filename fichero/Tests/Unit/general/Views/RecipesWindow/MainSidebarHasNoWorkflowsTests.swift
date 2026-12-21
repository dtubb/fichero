@testable import Fichero
import Foundation
import Testing

/// `recipes-window.main-sidebar.has-no-workflows`, `recipes-window.main-window.opening-a-step-opens-recipes`,
/// `recipes-window.main-window.saved-workspace-falls-back` (`docs/contributor_manual/specs/ui/recipes-window.md`, Step 1.1).
@MainActor
struct MainSidebarHasNoWorkflowsTests {
    private func read(_ path: String) throws -> String {
        let root = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
            .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
            .deletingLastPathComponent()
        return try String(contentsOf: root.appendingPathComponent("fichero/\(path)"), encoding: .utf8)
    }

    @Test func theMainWindowOffersNoWorkflowsModeSectionOrMenuItem() throws {
        let features = FeatureManager.shared
        #expect(features.isMainWindowWorkflowsEnabled == false)
        #expect(features.showsWorkflowsInMainWindow == false)
        // Each place that offered a workflow reads the main-window flag.
        #expect(try read("App/Menus/ViewMenuCommands.swift").contains("showsWorkflowsInMainWindow"))
        #expect(try read("App/Menus/PageAndProjectMenuCommands.swift").contains("showsWorkflowsInMainWindow"))
        #expect(try read("App/Menus/AddItemMenu.swift").contains("isMainWindowWorkflowsEnabled"))
        #expect(try read("Views/Sidebar/Sections/SidebarView+UnifiedLibrarySections.swift")
            .contains("isMainWindowWorkflowsEnabled"))
    }

    @Test func whatOpenedTheCanvasOpensTheRecipesWindow() {
        let item = WorkflowSidebarItem(id: "w1", name: "Read Each Line")
        #expect(RecipesWindowModel.row(for: .workflow(item)) == .step("w1"))
        #expect(RecipesWindowModel.row(for: .workflow(nil)) == RecipesWindowModel.Row.none)
        #expect(RecipesWindowModel.row(for: .library(nil)) == nil)
        // The main window stays in Library.
        #expect(RecipesWindowModel.mainWindowMode(for: .workflow(item), mainWindowWorkflows: false) == .library(nil))
        #expect(RecipesWindowModel.mainWindowMode(for: .activity(nil), mainWindowWorkflows: false) == .activity(nil))
        let request = RecipesWindowRequest.shared
        request.show(.step("w1"))
        #expect(request.take() == .step("w1"))
        #expect(request.take() == nil)
    }

    @Test func aWorkspaceSavedInTheHiddenModeRestoresToLibrary() {
        #expect(SidebarMode.restored(from: "workflows") == .library)
        #expect(SidebarMode.restored(from: "chat") == .chat)
    }
}
