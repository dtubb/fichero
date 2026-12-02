//
//  ReaderHeadShowsWhatItDisplaysTests.swift
//  FicheroTests
//
//  Daniel, live 2026-09-02: the reader pane head "has two proxy icons and
//  never says WHAT is displayed (document content vs which artifact)", and
//  with splits open "there is no way to pin a pane to what it currently
//  shows". These pin the three structural halves of that fix:
//
//   1. the artifact label names its MODEL, not a bare type and a date
//      (`ReaderArtifactLens.label` — pure, so it is tested for real);
//   2. the head's identity capsule carries ONE menu, which both NAMES what is
//      shown and offers every representation/artifact the two retired head
//      menus used to (source pin — SwiftUI menu trees are not renderable
//      off-screen, so the seam is what the source wires);
//   3. pin is a one-click TOGGLE in the shared pane chrome, not a row two
//      clicks deep inside the "+" split menu (source pin, PaneHead).
//

@testable import Fichero
import Foundation
import SwiftUI
import Testing

struct ReaderHeadShowsWhatItDisplaysTests {

    // MARK: - 1. The artifact label names the model

    @Test("an artifact is named by its type and the MODEL that wrote it")
    func artifactLabelNamesModel() {
        #expect(
            ReaderArtifactLens.label(
                type: "transcription", model: "claude-opus-5", relativeDate: "2 hours ago"
            ) == "Transcript — claude-opus-5"
        )
        #expect(
            ReaderArtifactLens.label(
                type: "translation", model: "gpt-5.6", relativeDate: "yesterday"
            ) == "Translation — gpt-5.6"
        )
    }

    @Test("with no recorded model the date is the fallback discriminator")
    func artifactLabelFallsBackToDate() {
        // A bare type would leave two rows of the same type reading
        // identically — the defect the model name fixes in the normal case.
        #expect(
            ReaderArtifactLens.label(
                type: "summary", model: nil, relativeDate: "3 days ago"
            ) == "Summary · 3 days ago"
        )
        #expect(
            ReaderArtifactLens.label(
                type: "summary", model: "   ", relativeDate: "3 days ago"
            ) == "Summary · 3 days ago"
        )
    }

    @Test("an unknown artifact type still reads legibly")
    func artifactLabelUnknownType() {
        #expect(
            ReaderArtifactLens.label(
                type: "diplomatic", model: "mlx-local", relativeDate: "now"
            ) == "Diplomatic — mlx-local"
        )
    }

    // MARK: - Source access

    private func source(_ relativePath: String) throws -> String {
        let repoRoot = try AppSource.root()
            .deletingLastPathComponent()   // fichero/ (product dir)
            .deletingLastPathComponent()   // repo root
        return try String(
            contentsOf: repoRoot.appendingPathComponent(relativePath), encoding: .utf8
        )
    }

    private var readingPaneViewPath: String {
        "fichero/fichero/Views/Reader/Page/ReadingPaneView.swift"
    }
    /// The Showing menu and its compare entries live in ReaderArtifactLensContent.swift, split out
    /// of ReadingPaneView+ArtifactLens.swift.
    private var artifactLensPath: String {
        "fichero/fichero/Views/Reader/Page/Lenses/ReaderArtifactLensContent.swift"
    }
    private var paneHeadPath: String {
        "fichero/fichero/Views/Shell/PaneHead/PaneHead.swift"
    }
    private var chromeMenuPath: String {
        "fichero/fichero/Views/Shell/PaneHead/PaneChromeMenu.swift"
    }
    private var selectorPath: String {
        "fichero/fichero/Views/Shell/PaneHead/PaneKindSelector.swift"
    }

    // MARK: - 2. The head says what it is showing

    @Test("the reader's selector is handed a label naming what is displayed")
    func readerSelectorNamesWhatIsShown() throws {
        let pane = try source(readingPaneViewPath)
        #expect(
            pane.contains("shownLabel: readerShownLabel"),
            """
            The reader's PaneKindSelector must pass `shownLabel` — without it \
            the head is one glyph that reads the same whether the pane shows \
            the document's content, a translation, or a named artifact.
            """
        )
    }

    @Test("the selector says the shown label in the pane menu button's tooltip (#7103)")
    func selectorRendersShownLabel() throws {
        let selector = try source(selectorPath)
        #expect(selector.contains("var shownLabel: String?"))
        #expect(
            selector.contains("shown: shownDescription") && selector.contains("shownLabel.map {"),
            "A `shownLabel` the selector never says is a value that changes nothing."
        )
    }

    @Test("the View menu gains the Showing submenu of representations + artifacts")
    func viewMenuCarriesShowingSubmenu() throws {
        let pane = try source(readingPaneViewPath)
        #expect(pane.contains("extraLensMenu: { self.readerShowingMenu() }"))

        let lens = try source(artifactLensPath)
        #expect(lens.contains("func readerShowingMenu() -> AnyView"))
        // Every row the two retired head menus offered survives here.
        #expect(lens.contains("Section(\"Representations\")"))
        // Artifacts are sectioned BY RUN now (Daniel, 2026-09-04) — one
        // section per producing pass, not one flat "Artifacts" wall.
        #expect(lens.contains("ForEach(artifactLensGroups) { group in"))
        #expect(lens.contains("Section(group.header)"))
        #expect(
            lens.contains("readerRepresentationChoices") && lens.contains("artifactLensGroups"),
            "The submenu must read the SAME choice lists the retired menus read."
        )
    }

    @Test("the Showing submenu can start and stop an artifact comparison")
    func showingSubmenuDrivesTheCompareLens() throws {
        let lens = try source(artifactLensPath)
        #expect(lens.contains("Menu(isComparingArtifacts ? \"Add to Comparison\" : \"Compare With\")"))
        #expect(
            lens.contains("Button(\"Stop Comparing\") { stopComparingArtifacts() }"),
            "A lens you can enter and not leave is a trap."
        )
        #expect(
            lens.contains("return \"Comparing \\(artifactCompareIds.count) artifacts\""),
            "The head SAYS what it is showing — a comparison included."
        )
    }

    @Test("the compare lens outranks every other reading of the page")
    func compareLensOutranksTheOtherLenses() throws {
        let tabs = try source("fichero/fichero/Views/Reader/Page/ReadingPaneView+Tabs.swift")
        #expect(tabs.contains("if isComparingArtifacts {"))
        #expect(tabs.contains("artifactCompareContent"))
    }

    @Test("the Showing submenu is absent when there is nothing to point the pane at")
    func showingSubmenuAbsentWhenEmpty() throws {
        let lens = try source(artifactLensPath)
        #expect(
            lens.contains(
                "guard !readerRepresentationChoices.isEmpty || !artifactLensGroups.isEmpty"
            ),
            """
            A submenu whose only row is the state you are already in is the \
            menu lying (dead-simple-UX): it must not render at all.
            """
        )
    }

    @Test("the two retired head menus are gone — one control, not three")
    func retiredHeadMenusAreGone() throws {
        let pane = try source(readingPaneViewPath)
        #expect(
            !pane.contains("self.readerRepresentationControl"),
            "The representation menu folded into the View menu's Showing submenu."
        )
        #expect(
            !pane.contains("self.artifactLensControl"),
            "The artifact-lens menu folded into the View menu's Showing submenu."
        )
        // The CSV chip is an ACTION on what is shown, not a third way to
        // choose it, so it stays in the controls capsule.
        #expect(pane.contains("self.readerTableExportControl"))
    }

    // MARK: - 3. Pin lives in the pane menu (#6741; the head's own pin button is gone)

    @Test("pin is an entry of the pane menu, its icon filled while pinned, not a button in the head")
    func pinIsInThePaneMenu() throws {
        let head = try source(paneHeadPath)
        #expect(!head.contains("pinToggle"))
        #expect(!head.contains("accessibilityIdentifier(\"paneHeadPinToggle\")"))
        let chrome = try source(chromeMenuPath)
        #expect(chrome.contains("case .pin: \"Pin Pane\""))
        #expect(chrome.contains("Label(item.title, systemImage: Self.pinIcon(isPinned: pinned))"))
    }

    @Test("the pane head's + is the pane menu: split, pin and close from one place (2026-10-17)")
    func splitMenuIsThePaneMenu() throws {
        // The pane menu carries Pin Pane, checked while pinned, beside split and close (bc06da6c4, #6741); the head's
        // button and its right-click pass the same binding.
        let chrome = try source(chromeMenuPath)
        #expect(chrome.contains("var isPinned: Binding<Bool>?"))
        let head = try source(paneHeadPath)
        #expect(head.contains("splitActions: canSplit ? splitAxisActions : nil,"))
        #expect(head.contains("isPinned: isPinned,"))
        // #4705 increment 2: `canSplit` is the new invariant here — a
        // Preview pane showing the workflow canvas must not offer to split
        // into a second `WorkflowEditor` (two editors bound to the same
        // `editingWorkflow` would race their autosave tasks), so the split
        // menu is now gated rather than unconditionally wired to
        // `splitAxisActions`. Pin that the gate is a real, declared
        // property — not just a string coincidence in the call site above.
        #expect(head.contains("var canSplit: Bool = true"))
    }

    @Test("pin state stays per-PANE, so two split readers pin independently")
    func pinStateIsPerPane() throws {
        let pane = try source(readingPaneViewPath)
        #expect(
            pane.contains("@State var isPinned = false"),
            """
            @SceneStorage here would be per-WINDOW: pinning the left reader \
            would drag the right one with it, which is exactly the "both panes \
            mirror the same thing" report.
            """
        )
        // Same rule for what the pane is POINTED at.
        #expect(pane.contains("@State var readerRepresentation: String?"))
        #expect(pane.contains("@State var artifactLens: ReaderArtifactLens?"))
    }
}
