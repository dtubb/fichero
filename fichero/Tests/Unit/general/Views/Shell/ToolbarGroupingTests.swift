@testable import Fichero
import Foundation
import Testing

/// #4374: the window toolbar's information architecture.
///
/// Six controls of three different kinds sat in one undifferentiated
/// `.automatic` run: a display-mode menu, three pane toggles, a sort menu and a
/// filter toggle. Nothing told the system that the three toggles are one
/// control and the two library controls are another, which is why overflow shed
/// an arbitrary pane toggle rather than collapsing a group as a unit. The
/// missing structure was the bug; the spacing was its symptom.
struct ToolbarGroupingTests {
    private static func appSource(_ relativePath: String) throws -> String {
        // FOUR components: this file sits at fichero-tests/Views/Shell/, so
        // stripping three lands on `fichero-tests` and every read resolved to
        // fichero-tests/fichero/... — a path that cannot exist. Every test here
        // failed with NSCocoaErrorDomain "no such file" while the app was fine.
        let url = try AppSource.root()
            .appendingPathComponent(relativePath)
        return try String(contentsOf: url, encoding: .utf8)
    }

    private static var toolbarSource: String {
        get throws { try appSource("Views/Shell/ContentView/ContentView+Toolbar.swift") }
    }

    // MARK: - The redundant View button is gone

    /// It rendered the same panes the adjacent toggles toggle and the same
    /// display mode the adjacent menu offers. Every item in it had a direct
    /// control within a few points.
    @Test("the toolbar no longer hosts a View menu")
    func toolbarHasNoViewMenu() throws {
        let source = try Self.toolbarSource
        #expect(!source.contains("ToolbarItem(id: ContentToolbarID.viewMenu"))
        #expect(!source.contains("platformViewMenuButton"))
        #expect(!source.contains("ViewMenuCommands()"))
    }

    /// Deleting the button means deleting its identifier and its glyph too —
    /// a dangling id or an orphaned symbol is how a "deleted" control comes
    /// back.
    @Test("the View menu's identifier and glyph are gone with it")
    func viewMenuIdentifierAndGlyphAreGone() throws {
        let source = try Self.toolbarSource
        #expect(!source.contains("static let viewMenu"))

        let symbols = try Self.appSource("Views/Shell/Toolbar/ToolbarSymbols.swift")
        #expect(!symbols.contains("static let viewMenu"))
        #expect(!symbols.contains("(\"view menu\""))
    }

    /// The commands themselves are NOT deleted — a complete list of view
    /// commands belongs in the menu bar, and that is where it stays.
    @Test("the view commands still live in the menu bar")
    func viewCommandsRemainInTheMenuBar() throws {
        let app = try Self.appSource("FicheroApp.swift")
        #expect(app.contains("ViewMenuCommands()"))
        #expect(app.contains("CommandGroup(after: .toolbar)"))
    }

    // MARK: - The controls are grouped

    /// `ToolbarItemGroup` has NO identified initialiser — only
    /// `(placement:content:)` — so the group is recognised by being the one
    /// and only `ToolbarItemGroup` in the file, not by an id (7e02f0954
    /// deleted `ContentToolbarID.paneToggleGroup` with the last reference).
    ///
    /// Shape assertions come BEFORE any subscript: the previous version did a
    /// bare `[1]` on a split whose separator had left the file, and an Array
    /// bounds trap in a test kills the whole host — every test after it in
    /// run order reports failed (the 2026-08-04 whole-suite red).
    @Test("the toolbar has no Hide Items, Hide Source or Hide Reader buttons")
    func toolbarHasNoPaneToggles() throws {
        let source = try Self.toolbarSource
        for gone in ["libraryPaneToggleButton", "ItemsPane.hideLabel", "SourcePane.hideLabel", "Hide Reader", "Show Reader"] {
            #expect(!source.contains(gone), Comment(rawValue: "the toolbar still carries \(gone)"))
        }
    }

    /// Which panes show is the Workspaces menu's and View ▸ Panes' to say (#6730): each pane is a checked item.
    @Test("the Workspaces menu lists every pane with a check that follows its visibility, both ways")
    func workspacesMenuChecksFollowVisibility() throws {
        let menu = try Self.appSource("Views/Shell/ContentView/ContentView+PaneToggleMenu.swift")
        #expect(menu.contains("Toggle(isOn: Binding("))
        #expect(menu.contains("PaneMenuEntry.allCases"))
        let shown = PaneVisibility(grid: true, canvas: false, reading: true)
        let hidden = PaneVisibility(grid: false, canvas: true, reading: false)
        #expect(PaneMenuEntry.items.isChecked(shown, inspector: false))
        #expect(!PaneMenuEntry.source.isChecked(shown, inspector: false))
        #expect(PaneMenuEntry.reader.isChecked(shown, inspector: false))
        #expect(PaneMenuEntry.inspector.isChecked(shown, inspector: true))
        #expect(!PaneMenuEntry.items.isChecked(hidden, inspector: false))
        #expect(PaneMenuEntry.source.isChecked(hidden, inspector: false))
        #expect(!PaneMenuEntry.reader.isChecked(hidden, inspector: false))
        #expect(!PaneMenuEntry.inspector.isChecked(hidden, inspector: false))
    }

    @Test("View > Panes lists the same panes, each checked")
    func viewMenuChecksPanes() throws {
        let view = try Self.appSource("App/Menus/ViewMenuPaneSections.swift")
        #expect(view.contains("Toggle(isOn:"))
        #expect(!view.contains("Hide Reader"))
    }

    /// #4407 dissolved the window-level sort/filter group entirely: the
    /// controls follow the pane they act on, into the library's mini toolbar.
    /// The invariant is now absence here plus presence there — a second sort
    /// path reappearing in the window chrome is the #4282 duplicate class.
    @Test("sort and filter live in the library mini toolbar, not window chrome")
    func libraryControlsLiveInTheMiniToolbar() throws {
        let source = try Self.toolbarSource
        #expect(!source.contains("librarySortMenu"))
        #expect(!source.contains("libraryFilterToggleButton"))
        let mini = try Self.appSource("Views/Library/LibraryView+MiniToolbar.swift")
        #expect(mini.contains("librarySortMenu"))
        #expect(mini.contains("PaneFilterField("))  // the inline field (owner 2026-11-13), not the old toggle
    }

    /// The per-item identifiers the toggles used to carry are gone: leaving
    /// them behind would be dead constants that read as live toolbar items.
    @Test("the grouped items' old individual identifiers are gone")
    func oldPerItemIdentifiersAreGone() throws {
        let source = try Self.toolbarSource
        for dead in [
            "static let libraryPaneToggle",
            "static let previewPaneToggle",
            "static let readingPaneToggle",
            "static let librarySortMenu =",
            "static let libraryFilterToggle",
        ] {
            #expect(!source.contains(dead), Comment(rawValue: dead))
        }
    }

    /// #3163: every window toolbar ITEM carries an explicit id. Groups cannot
    /// — `ToolbarItemGroup` has no identified initialiser (7e02f0954), so the
    /// old form of this test ("every group has an id") could never pass. A
    /// group is positional; customisation identity belongs to the items.
    @Test("every toolbar item carries an explicit identifier")
    func everyItemHasAnExplicitIdentifier() throws {
        // Strip the plain VIEWS whose names merely end in "ToolbarItem(" —
        // the island, and (since 2026-08-23) the engine/activity views the
        // toolbar hosts as their own identified items.
        let source = try Self.toolbarSource
            .replacingOccurrences(of: "StatusIslandToolbarItem(", with: "")
            .replacingOccurrences(of: "EngineStatusToolbarItem(", with: "")
            .replacingOccurrences(of: "ActivityStatusToolbarItem(", with: "")
            .replacingOccurrences(of: "ModelChipToolbarItem(", with: "")
            // The system search item (iOS) carries the system's own identity (com.apple.SwiftUI.search, #3163).
            .replacingOccurrences(of: "DefaultToolbarItem(", with: "")
        let itemDeclarations = source.components(separatedBy: "ToolbarItem(").count - 1
        let identifiedItems = source.components(separatedBy: "ToolbarItem(id: ").count - 1
        #expect(itemDeclarations > 0, "no ToolbarItem declarations found — wrong file?")
        #expect(itemDeclarations == identifiedItems, "an unidentified ToolbarItem exists")
    }

    // MARK: - Left alone on purpose

    /// The Filter flag is OFF, not broken (`libraryFilterToolbarEnabledInternal`
    /// defaults false and `resetToV001()` sets it false again). Whether to
    /// enable or delete it is a product decision that needs the filter bar
    /// exercised first, so this change does not touch it — and this test says
    /// so, to stop a later sweep "tidying" it up on the way past.
    @Test("the filter feature flag is deliberately untouched")
    func filterFlagIsUntouched() throws {
        let manager = try Self.appSource("Models/FeatureManager.swift")
        #expect(manager.contains("libraryFilterToolbarEnabledInternal"))
        let tiers = try Self.appSource("Models/FeatureManager+Tiers.swift")
        #expect(tiers.contains("libraryFilterToolbarEnabledInternal = false"))
    }

    /// The `.principal` zone is a separate problem (#4378): breadcrumb and
    /// status island both claim it, and that needs settling before either
    /// #4378 / #3163: `.principal` is a SINGLE slot. Two items claiming it is
    /// a duplicate-identifier crash, not a layout that resolves badly — and it
    /// is invisible in review because each declaration reads fine alone.
    ///
    /// THREE principal items since 2026-08-23 (Daniel: island, engine status
    /// and activity each get their own glass) — counted deliberately so a
    /// fourth claimant still fails here instead of at runtime. Each carries
    /// a DISTINCT id (the #3163 crash class is duplicate identifiers, not
    /// multiple placements).
    @Test("exactly four toolbar ITEMS claim .principal, each with its own id, separated by spacers")
    func exactlyFourPrincipalItems() throws {
        // 2026-08-30 (Daniel): model chip · island · the BARS capsule
        // (workflow toggle + annotation pencil) · machinery (server +
        // activity combined). ToolbarSpacer(.fixed) sits between every pair
        // — the spacers are what actually break the Liquid Glass capsule
        // groups, so they claim .principal too and are counted separately.
        let source = try Self.appSource("Views/Shell/ContentView/ContentView+Toolbar.swift")
        let principalItems = source.components(separatedBy: "placement: .principal").count - 1
        let spacers = source.components(separatedBy: "ToolbarSpacer(.fixed, placement: .principal)").count - 1
        // #6563: the breadcrumb names `.principal` itself; its three neighbours take `islandNeighbourPlacement`, which is
        // `.principal` on the Mac and a secondary action on iOS, whose bar draws only one centre item.
        #expect(principalItems - spacers == 1, Comment(rawValue: "\(principalItems - spacers) items name .principal (\(spacers) spacers)"))
        #expect(spacers == 3, Comment(rawValue: "\(spacers) fixed spacers — one between each adjacent pair"))
        #expect(source.contains("ToolbarItem(id: ContentToolbarID.breadcrumb, placement: .principal)"))
        for id in ["ContentToolbarID.modelChip", "ContentToolbarID.workflowSuggest", "ContentToolbarID.engineStatus"] {
            #expect(source.contains("ToolbarItem(id: \(id), placement: Self.islandNeighbourPlacement)"))
        }
        // Activity is the engine status button's neighbour, with no spacer between them (owner, 2026-12-21).
        #expect(source.contains("ToolbarItem(id: ContentToolbarID.activityStatus, placement: Self.islandNeighbourPlacement)"))
        #expect(!source.contains("ToolbarItem(id: ContentToolbarID.activityStatus, placement: .automatic)"))
    }

    /// Activity and the backend (engine status) button are both about what the engine is doing: they are adjacent
    /// items in one group, and Search is declared elsewhere, on its own.
    @Test("Activity sits directly after the engine status button; Search stands alone")
    func activityFollowsEngineStatus() throws {
        let source = try Self.toolbarSource
        let engine = try #require(source.range(of: "ToolbarItem(id: ContentToolbarID.engineStatus"))
        let activity = try #require(source.range(of: "ToolbarItem(id: ContentToolbarID.activityStatus"))
        #expect(engine.lowerBound < activity.lowerBound)
        let between = source[engine.upperBound..<activity.lowerBound]
        #expect(!between.contains("ToolbarSpacer"), "a spacer would split Activity from the engine button")
        #expect(!between.contains("ToolbarItem(id:"), "another item sits between the engine button and Activity")
        #expect(!source.contains("ContentToolbarID.search"), "Search is declared outside the window toolbar's item zones")
    }

    /// The breadcrumb is the one that keeps it: `.principal` is the window's
    /// identity slot, which is what makes the proxy icon and ⌘-click-to-parent
    /// possible at all. Status is chrome about a transient condition.
    @Test("the breadcrumb owns the identity slot")
    func breadcrumbOwnsTheIdentitySlot() throws {
        let source = try Self.appSource("Views/Shell/ContentView/ContentView+Toolbar.swift")
        #expect(source.contains("ToolbarItem(id: ContentToolbarID.breadcrumb, placement: .principal)"))
    }

    /// #4519 settled the principal zone: the breadcrumb keeps the identity
    /// slot and the status island rides INSIDE it — status beside the path,
    /// not among the pane toggles, and never a second `.principal` claimant.
    @Test("status rides inside the breadcrumb item, not as its own claimant")
    func statusRidesInsideTheBreadcrumbItem() throws {
        let source = try Self.toolbarSource
        #expect(source.contains("ToolbarItem(id: ContentToolbarID.breadcrumb, placement: .principal)"))
        // #4519: no standalone island item at ANY placement — a standalone
        // `.automatic` item is what macOS laid beside the pane-toggle group,
        // making status glyphs read as extra toggles (#4391).
        #expect(!source.contains("ContentToolbarID.statusIsland"))
        #expect(source.contains("StatusIslandToolbarItem("))
    }
}
