@testable import Fichero
import Foundation
import Testing

/// `recipes-window.sidebar.five-sections-and-search` (`docs/contributor_manual/specs/ui/recipes-window.md`, Step 1.2).
struct RecipesSidebarTests {
    private let library = RecipesSidebarModel.Library(
        projectRecipe: .init(id: "p1", title: "Parish Registers", steps: ["Find Lines", "Read Each Line"]),
        steps: [
            .init(id: "s1", name: "Find Lines", folder: "Find", isLocked: true, isUntested: false),
            .init(id: "s2", name: "Read Each Line", folder: "Read", isLocked: false, isUntested: true)
        ],
        tools: [.init(name: "htr", title: "Read Handwriting", category: "Read", summary: "Reads a line")])

    @Test func theSidebarIsFiveSectionsAndSearchFiltersThem() {
        let all = RecipesSidebarModel.sections(library)
        #expect(all.map(\.section.title) == ["This Project", "My Recipes", "Built-in", "Steps", "Tools"])
        let project = all[0].rows[0]
        #expect(project.title == "Parish Registers" && project.count == 2 && project.state == .inUse)
        let step = all[3].rows.flatMap(\.children).first { $0.id == "s1" }
        #expect(step?.state == .locked)
        #expect(all[3].rows.flatMap(\.children).first { $0.id == "s2" }?.state == .untested)

        let found = RecipesSidebarModel.sections(library, query: "read each")
        #expect(found.count == 5)
        #expect(found[3].rows.flatMap(\.children).map(\.id) == ["s2"])
        #expect(found[4].rows.isEmpty)
        #expect(found[0].rows[0].children.map(\.title) == ["Read Each Line"])
        #expect(RecipesSidebarModel.sections(library, query: "handwriting")[4].rows.flatMap(\.children).count == 1)
        #expect(RecipesSidebarModel.sections(library, query: "zzz").allSatisfy { $0.rows.isEmpty })
    }

    /// `recipes-window.sidebar.group-names-have-no-leading-slash` (#8341): the folder path keeps its slash as the key,
    /// but the group row's name does not show it.
    @Test func groupNamesHaveNoLeadingSlash() {
        let slashed = RecipesSidebarModel.Library(
            steps: [.init(id: "s3", name: "Count Books", folder: "/Books", isLocked: false, isUntested: false)])
        let group = RecipesSidebarModel.sections(slashed)[3].rows[0]
        #expect(group.title == "Books")
        #expect(group.id == "folder:/Books")
    }

    @Test func withNoProjectThisProjectSaysToOpenOneAndMyRecipesSaysWhatToDo() {
        #expect(RecipesSidebarModel.emptyLine(.thisProject, hasProject: false) == "Open a project to see its recipe.")
        #expect(RecipesSidebarModel.emptyLine(.myRecipes, hasProject: true) == "Duplicate a built-in recipe or make a new one.")
        #expect(RecipesSidebarModel.sections(.init())[0].rows.isEmpty)
    }
}
