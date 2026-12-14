@testable import Fichero
import XCTest

final class MenuTerminologyBoundaryTests: XCTestCase {
    func testFileAndImportMenusUseProjectAndMoveTerminology() throws {
        // Export handlers split to FileMenuCommands+Export.swift (2026-08-21,
        // file_length) — the service call moved there; the labels stayed.
        let fileMenuSource = try Self.appSource("App/Menus/FileMenuCommands.swift")
            + Self.appSource("App/Menus/FileMenuCommands+Export.swift")
        // Library was renamed Project (2026-10-03); File says so (ruled 2026-10-10).
        XCTAssertTrue(fileMenuSource.contains("CloseProjectMenuItem(close: closeProject)"))
        XCTAssertEqual(CloseProjectMenuItem.title, "Close Project")
        XCTAssertTrue(fileMenuSource.contains("Button(\"Save Project As…\")"))
        XCTAssertTrue(fileMenuSource.contains("Label(\"Markdown Static Site…\", systemImage: \"globe\")"))
        XCTAssertTrue(fileMenuSource.contains("library.documentService.exportEleventySite("))
        XCTAssertTrue(fileMenuSource.contains("Text(\"Couldn’t load recent projects\")"))
        // Open Recent's empty/error states are explicit menu ROWS now, not a
        // .disabled modifier (the lane's refactor): pin the branch chain.
        XCTAssertTrue(fileMenuSource.contains("Text(\"No Recent Projects\")"))
        XCTAssertFalse(fileMenuSource.contains(".disabled(registry.libraries.isEmpty"))
        XCTAssertFalse(fileMenuSource.contains("Close Database"))
        XCTAssertFalse(fileMenuSource.contains("Save Database As..."))
        XCTAssertFalse(fileMenuSource.contains("Label(\"Static Site (11ty)...\", systemImage: \"globe\")"))

        // The "Move Files..." button moved into the +SidebarActions.swift sibling.
        let focusedCommandsSource = try [
            Self.appSource("App/Menus/FocusedCommands/FocusedCommandButtons.swift"),
            Self.appSource("App/Menus/FocusedCommands/FocusedCommandButtons+SidebarActions.swift")
        ].joined(separator: "\n")
        XCTAssertTrue(focusedCommandsSource.contains("Button(\"Move Files...\")"))
        XCTAssertFalse(focusedCommandsSource.contains("Button(\"Add Files...\")"))

        let addItemMenuSource = try Self.appSource("App/Menus/AddItemMenu.swift")
        XCTAssertTrue(addItemMenuSource.contains("Button(\"Move Files...\")"))
        XCTAssertFalse(addItemMenuSource.contains("Button(\"Add Files...\")"))
    }

    /// Ruled 2026-10-10: File's labels say Project, never Library (renamed 2026-10-03), and end
    /// in the ellipsis character, never three dots. Only quoted labels are checked, so comments,
    /// type names (`LibraryRecents`) and identifiers (`closeLibraryAction`) are not words a
    /// person reads.
    func testFileMenuLabelsSayProjectAndUseTheEllipsis() throws {
        let source = try Self.appSource("App/Menus/FileMenuCommands.swift")
        let labels = try Self.quotedLabels(in: source)
        XCTAssertFalse(labels.isEmpty, "found no labels in File — the scan measures nothing")
        for label in labels {
            XCTAssertFalse(label.localizedCaseInsensitiveContains("librar"), "File says Library: \(label)")
            XCTAssertFalse(label.contains("..."), "File uses three dots, not …: \(label)")
        }
        // One set-up item in File: Set Up New Project… makes a project; setting up the key window's
        // project is Project › Set Up….
        XCTAssertTrue(labels.contains("Set Up New Project…"))
        XCTAssertFalse(labels.contains("Set Up Project…"), "Set Up Project… is Project › Set Up… now")
    }

    /// Ruled 2026-10-10: one Project menu with Set Up… and Start at the top, then a titled section per
    /// recipe stage in recipe order (Read · Organise · Structure · Connect · Train). Knowledge retired
    /// into it.
    func testProjectMenuDeclaresTheStageSectionsInRecipeOrder() throws {
        XCTAssertEqual(
            ProjectMenuStage.allCases.map(\.title),
            ["Read", "Organise", "Structure", "Connect", "Train"]
        )

        let source = try Self.appSource("App/Menus/PageAndProjectMenuCommands.swift")
        XCTAssertFalse(source.contains("CommandMenu(\"Knowledge\")"), "the Knowledge menu retired into Project")
        let project = try XCTUnwrap(source.range(of: "CommandMenu(\"Project\")"), "no Project menu")
        let body = String(source[project.upperBound...])

        // Set Up… and Start come first, before the stages.
        let setUp = try XCTUnwrap(body.range(of: "FocusedSetUpButton()"))
        let start = try XCTUnwrap(body.range(of: "FocusedStartRecipeButton()"))
        let stages = try XCTUnwrap(body.range(of: "ForEach(ProjectMenuStage.allCases)"))
        XCTAssertLessThan(setUp.lowerBound, start.lowerBound)
        XCTAssertLessThan(start.lowerBound, stages.lowerBound)
        // The project's cloud switch follows Start (`ai.cloud.switch-in-the-project`, #6022).
        let cloud = try XCTUnwrap(body.range(of: "FocusedCloudSwitchButton()"), "the Project menu lacks the cloud switch")
        XCTAssertLessThan(start.lowerBound, cloud.lowerBound)
        XCTAssertLessThan(cloud.lowerBound, stages.lowerBound)

        // Each built stage is a titled Section holding its verbs; Workflows ▸ and Chat ▸ moved here.
        XCTAssertTrue(body.contains(
            "case .read:\n            Section(stage.title) {\n                // Reading ▸: the reading verbs on the selection (#5652 slice 2).\n"
                + "                Menu(\"Reading\") {\n                    FocusedRunRecipeOnFolderButton()"
        ))
        XCTAssertTrue(body.contains("case .organise:\n            Section(stage.title) {\n                FocusedFindDocumentsButton()"))
        XCTAssertTrue(body.contains("case .connect:\n            Section(stage.title) {"))
        XCTAssertTrue(body.contains("case .train:\n            Section(stage.title) {\n                FocusedTrainButtons()"))
        XCTAssertTrue(body.contains("Button(\"SPARQL Console…\")"))
        XCTAssertTrue(body.contains("Menu(\"Workflows\")"))
        XCTAssertTrue(body.contains("Menu(\"Chat\")"))
    }

    /// Every context-menu verb is in the menu bar through ONE component (ruled 2026-10-10,
    /// `menus.context-matches-bar`): the label "Find the Documents" is written once in the app, in
    /// `FindDocumentsMenuItem`, and both context menus and the Project menu render that component.
    func testFindTheDocumentsIsOneComponent() throws {
        let root = try AppSource.root().standardizedFileURL
        let enumerator = try XCTUnwrap(FileManager.default.enumerator(at: root, includingPropertiesForKeys: nil))
        var labelSites: [String] = []
        var componentSites: [String] = []
        for case let url as URL in enumerator where url.pathExtension == "swift" {
            let relative = AppSource.relativePath(of: url, under: root)
            let source = try String(contentsOf: url, encoding: .utf8)
            for line in source.components(separatedBy: .newlines) {
                let trimmed = line.trimmingCharacters(in: .whitespaces)
                if trimmed.hasPrefix("//") { continue }
                if trimmed.contains("Label(\"Find the Documents\"") || trimmed.contains("Button(\"Find the Documents\"") {
                    labelSites.append(relative)
                }
                if trimmed.contains("FindDocumentsMenuItem(") && !trimmed.hasPrefix("struct ") {
                    componentSites.append(relative)
                }
            }
        }
        XCTAssertEqual(labelSites, ["App/Menus/FocusedCommands/FocusedCommandButtons+Recipe.swift"])
        XCTAssertEqual(
            Set(componentSites),
            [
                "App/Menus/FocusedCommands/FocusedCommandButtons+Recipe.swift",
                "Views/Library/LibraryView+ContextMenu.swift",
                "Views/Sidebar/ItemRow/SidebarItemRow+Presentation.swift"
            ]
        )
        // No surface calls the service itself any more.
        for file in ["Views/Library/LibraryView+ContextMenu.swift", "Views/Sidebar/ItemRow/SidebarItemRow+Presentation.swift"] {
            XCTAssertFalse(try Self.appSource(file).contains("findDocuments(scopeIds:"), "\(file) calls the service itself")
        }
    }

    /// `source.recipe.folder-scoped-start` (#5540): "Run the Recipe on This Folder…" is written once, in
    /// `RunRecipeOnFolderMenuItem`, and the Project menu and both folder context menus render that component;
    /// no surface calls the store's folder start itself.
    func testRunTheRecipeOnThisFolderIsOneComponent() throws {
        let root = try AppSource.root().standardizedFileURL
        let enumerator = try XCTUnwrap(FileManager.default.enumerator(at: root, includingPropertiesForKeys: nil))
        var labelSites: [String] = []
        var componentSites: [String] = []
        var startSites: [String] = []
        for case let url as URL in enumerator where url.pathExtension == "swift" {
            let relative = AppSource.relativePath(of: url, under: root)
            let source = try String(contentsOf: url, encoding: .utf8)
            for line in source.components(separatedBy: .newlines) {
                let trimmed = line.trimmingCharacters(in: .whitespaces)
                if trimmed.hasPrefix("//") { continue }
                if trimmed.contains("\"Run the Recipe on This Folder…\"") { labelSites.append(relative) }
                if trimmed.contains("RunRecipeOnFolderMenuItem(") && !trimmed.hasPrefix("struct ") {
                    componentSites.append(relative)
                }
                if trimmed.contains("start(folderId:") && !trimmed.hasPrefix("func ") { startSites.append(relative) }
            }
        }
        // The label is written once, in `RecipeFolderScope.Scope.recipeTitle` (#7223), which the item renders.
        XCTAssertEqual(labelSites, ["App/Menus/FocusedCommands/RecipeFolderScope.swift"])
        XCTAssertEqual(
            Set(componentSites),
            [
                "App/Menus/FocusedCommands/FocusedCommandButtons+Recipe.swift",
                "Views/Library/LibraryView+ContextMenu.swift",
                "Views/Sidebar/ItemRow/SidebarItemRow+Presentation.swift"
            ]
        )
        // The shared item starts a folder's run from a menu; `LibraryManager.runAgainOnMissed` is the one other
        // caller, Run Again on what a finished run missed (`source.recipe.run-again-on-what-was-missed`, #6170).
        // Sorted: the enumerator walks in the disk's directory order, which is not alphabetical and differs between
        // machines (#7323).
        XCTAssertEqual(startSites.sorted(), [
            "App/Menus/FocusedCommands/FocusedCommandButtons+Recipe.swift",
            "Models/LibraryManager+Operations.swift"
        ], "only the shared item and Run Again on what was missed start a folder's run")
    }

    /// What the recipe runs on, from a context menu and from the menu bar: any selection, any kind (#7223).
    func testRecipeFolderScope() {
        let documents = [
            Document(id: "f", parentId: nil, docType: .folder, name: "F"),
            Document(id: "g", parentId: nil, docType: .folder, name: "G"),
            Document(id: "p", parentId: "f", name: "P"),
            Document(id: "q", parentId: "g", name: "Q")
        ]
        // A context menu: the clicked row, or the selection it is in.
        XCTAssertEqual(RecipeFolderScope.forClick(on: "f", selection: [], in: documents).folderId, "f")
        XCTAssertEqual(RecipeFolderScope.forClick(on: "f", selection: ["a", "b"], in: documents).pages, ["p"],
                       "a folder clicked outside the selection is the one clicked")
        let several = RecipeFolderScope.forClick(on: "f", selection: ["f", "g"], in: documents)
        XCTAssertNil(several.folderId)
        XCTAssertEqual(several.pages, ["p", "q"])
        XCTAssertEqual(String(localized: several.recipeTitle), "Run the Recipe on These 2 Items…")
        let page = RecipeFolderScope.forClick(on: "p", selection: [], in: documents)
        XCTAssertEqual(page.pages, ["p"])
        XCTAssertEqual(String(localized: page.recipeTitle), "Run the Recipe on This Item…")
        // The menu bar: the selection; with nothing selected, the folder the window shows.
        XCTAssertEqual(RecipeFolderScope.forSelection(["p"], shownFolderId: "g", in: documents).pages, ["p"])
        XCTAssertEqual(RecipeFolderScope.forSelection([], shownFolderId: "g", in: documents).folderId, "g")
        XCTAssertTrue(RecipeFolderScope.forSelection([], shownFolderId: nil, in: documents).isEmpty)
        // The menu bar's published scope walks no pages: the folder id and the count, with pages read by the item.
        let light = RecipeFolderScope.lightScope(selection: [], shownFolderId: "g") { id in
            documents.first { $0.id == id }?.docType == .folder
        }
        XCTAssertEqual(light.folderId, "g")
        XCTAssertEqual(light.count, 1)
        XCTAssertTrue(light.pages.isEmpty)
        XCTAssertEqual(light.resolved(in: documents).pages, ["q"])
        XCTAssertEqual(String(localized: RecipeFolderScope.noFolderReason), "Select an item or a folder to run the recipe on")
    }

    /// What Find the Documents looks through, from a context menu and from the menu bar.
    func testFindDocumentsScope() {
        // A context menu: several selected and the clicked one among them → all of them.
        XCTAssertEqual(FindDocumentsScope.forClick(on: "b", isFolder: false, selection: ["a", "b"]), ["a", "b"])
        // The clicked one outside the selection → only it, when it is a folder; a lone page → nothing.
        XCTAssertEqual(FindDocumentsScope.forClick(on: "f", isFolder: true, selection: ["a", "b"]), ["f"])
        XCTAssertEqual(FindDocumentsScope.forClick(on: "p", isFolder: false, selection: ["p"]), [])

        let folders: Set<String> = ["f", "shown"]
        let isFolder = { (id: String) in folders.contains(id) }
        // The menu bar: several selected → all; one folder → it; one page → nothing.
        XCTAssertEqual(FindDocumentsScope.forSelection(["a", "b"], shownFolderId: "shown", isFolder: isFolder), ["a", "b"])
        XCTAssertEqual(FindDocumentsScope.forSelection(["f"], shownFolderId: "shown", isFolder: isFolder), ["f"])
        XCTAssertEqual(FindDocumentsScope.forSelection(["p"], shownFolderId: "shown", isFolder: isFolder), [])
        // Nothing selected → the folder the window shows, if it is one.
        XCTAssertEqual(FindDocumentsScope.forSelection([], shownFolderId: "shown", isFolder: isFolder), ["shown"])
        XCTAssertEqual(FindDocumentsScope.forSelection([], shownFolderId: "p", isFolder: isFolder), [])
        XCTAssertEqual(FindDocumentsScope.forSelection([], shownFolderId: nil, isFolder: isFolder), [])
    }

    /// Start says why it cannot act; a plan not read yet is not a reason (the press reads it).
    func testStartSaysWhyItCannotAct() {
        XCTAssertEqual(
            FocusedStartRecipeButton.disabledReason(hasProject: false, plan: nil),
            "Open a project to start its recipe"
        )
        XCTAssertNil(FocusedStartRecipeButton.disabledReason(hasProject: true, plan: nil))
    }

    func testRenameShortcutIsDeclaredOnlyOnTheFocusedButton() throws {
        let appSource = try Self.appSource("FicheroApp.swift")
        XCTAssertTrue(appSource.contains("FocusedRenameButton()"))
        XCTAssertFalse(appSource.contains("FocusedRenameButton()\n                    .keyboardShortcut(.return, modifiers: [])"))
    }

    /// Activity's Stop is in the menu bar (#5652 slice 3): the Project menu's Activity section renders the focused buttons,
    /// and the Activity window's row buttons, its context menu and the menu bar render the same `ActivityStopMenuItem` on the
    /// target `runMenuTarget(for:)` makes. Read Again is in neither the menu bar nor the row menu: Retry is the one verb for
    /// running a failed row again (`activity.pane.verbs-one-word-each`, #6599). No hand-made Stop is left in the window.
    func testActivityStopIsInTheMenuBarAndRetryIsTheOneRerun() throws {
        let menus = try Self.appSource("App/Menus/PageAndProjectMenuCommands.swift")
        XCTAssertTrue(menus.contains("Section(\"Activity\") {\n                FocusedActivityRunButtons()"))
        let buttons = try Self.appSource("App/Menus/FocusedCommands/FocusedCommandButtons+Activity.swift")
        XCTAssertTrue(buttons.contains("ActivityStopMenuItem(target: target)"))
        XCTAssertFalse(buttons.contains("ActivityReadAgainMenuItem(target: target)"))
        // The Activity pane (`activity.pane.commands-through-the-table`): the selected run's target and the verb list reach the
        // menu bar from the pane; its row menu is the one verb list, Retry among it; no hand-made Stop is left.
        // Published by the focused table, never by the scene: two Activity panes never take each other's verbs.
        let table = try Self.appSource("Views/Activity/Pane/ActivityPaneView+Table.swift")
        XCTAssertTrue(table.contains(".focusedValue(\\.activityRun, selectedRunTarget(in: shown))"))
        XCTAssertTrue(table.contains(".focusedValue(\\.activityVerbs, verbTarget(in: shown))"))
        XCTAssertFalse(try Self.appSource("Views/Activity/Pane/ActivityPaneView.swift").contains(".focusedSceneValue(\\.activity"))
        XCTAssertTrue(table.contains("ForEach(ActivityPaneVerb.allCases)"))
        XCTAssertFalse(table.contains("ActivityReadAgainMenuItem"))
        XCTAssertFalse(table.contains("Button(\"Stop\")"))
        XCTAssertTrue(menus.contains("FocusedActivityVerbButtons()"))
    }

    /// Read became Page and the Segment menu folded into it (#5652 slice 2): the bar has no Read and no Segment menu;
    /// Page holds Reader Lens, the doubtful words, Zoom, Rotate and the page's segments, each the same shared section.
    func testPageMenuReplacesReadAndSegment() throws {
        let source = try Self.appSource("App/Menus/PageAndProjectMenuCommands.swift")
        XCTAssertFalse(source.contains("CommandMenu(\"Read\")"), "Read became Page")
        XCTAssertFalse(source.contains("CommandMenu(\"Segment\")"), "the Segment menu folded into Page")
        let page = try XCTUnwrap(source.range(of: "CommandMenu(\"Page\")"), "no Page menu")
        let project = try XCTUnwrap(source.range(of: "CommandMenu(\"Project\")"))
        let body = String(source[page.upperBound..<project.lowerBound])
        for item in ["Menu(\"Reader Lens\")", "DoubtfulWordMenuSection()", "ImagePreviewMenuCommands()",
                     "RotateImageMenuSection()", "PageNamesCheckedMenuSection()"] {
            XCTAssertTrue(body.contains(item), "Page is missing \(item)")
        }
        XCTAssertFalse(body.contains("SegmentMenuContent()"), "the Segments section moved to Edit › Segments ▸ (#6413)")
        let app = try Self.appSource("FicheroApp.swift")
        XCTAssertFalse(app.contains("CommandMenu(\"Read\")"))
        XCTAssertFalse(app.contains("CommandMenu(\"Segment\")"))
    }

    /// Project › Train (#5652 slice 1): Train a Model… and Make Available in Every Project are ONE item each, rendered
    /// by the menu bar, the Models node's row menu and (Make Available) the model's Inspector; no hand-made twin.
    func testTrainAndTheModelVerbAreOneItemEverywhere() throws {
        let buttons = try Self.appSource("App/Menus/FocusedCommands/FocusedCommandButtons+Train.swift")
        XCTAssertTrue(buttons.contains("TrainModelMenuItem(projectId: target?.projectId)"))
        XCTAssertTrue(buttons.contains("MakeModelGlobalMenuItem(target: target?.trainedModel)"))
        XCTAssertFalse(buttons.contains(".keyboardShortcut"), "Train's verbs take no chord")
        let node = try Self.appSource("Views/Sidebar/Sections/SidebarModelsNode.swift")
        XCTAssertTrue(node.contains("TrainModelMenuItem(projectId: libraryId)"))
        XCTAssertTrue(node.contains("MakeModelGlobalMenuItem(target: target)"))
        let inspector = try Self.appSource("Views/Inspector/Model/ModelNodeInspector.swift")
        XCTAssertTrue(inspector.contains("MakeModelGlobalMenuItem(target: makeGlobal)"))
        XCTAssertFalse(inspector.contains("Button(\"Make Available in Every Project\")"))
        XCTAssertFalse(inspector.contains("store.makeGlobal("), "the Inspector acts through the shared target")
    }

    /// The labels a person reads: the first string literal of each `Button(`, `Text(`, `Label(` and
    /// `Menu(` call.
    private static func quotedLabels(in source: String) throws -> [String] {
        let pattern = try NSRegularExpression(pattern: #"\b(?:Button|Text|Label|Menu)\(\s*"([^"]*)""#)
        let range = NSRange(source.startIndex..<source.endIndex, in: source)
        return pattern.matches(in: source, range: range).compactMap { match in
            Range(match.range(at: 1), in: source).map { String(source[$0]) }
        }
    }

    private static func appSource(_ relativePath: String) throws -> String {
        let baseURL = try AppSource.root()
        return try String(contentsOf: baseURL.appendingPathComponent(relativePath), encoding: .utf8)
    }
}
