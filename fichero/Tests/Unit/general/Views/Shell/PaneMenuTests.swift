@testable import Fichero
import Foundation
import Testing

/// Spec: docs/contributor_manual/specs/ui/panes-workspaces.md -- `panes.chrome.one-pane-menu`. The pane menu's button is
/// the pane's own icon with a chevron, never a +; the menu offers Focus on Pane for the pane it is chosen on, and Leave
/// Focus while that pane is in Focus. What breaks without these: a + that reads as "add", or a Focus entry that names
/// the wrong pane.
@MainActor
struct PaneMenuTests {
    /// #6458/#6741: the head's left view chooser is gone, so the menu button is what says how the pane is shown.
    @Test("the button wears the current view's icon, else the pane's kind icon, never a +")
    func buttonIcon() {
        for kind in PaneSpec.Kind.selectableKinds {
            #expect(PaneMenuEntries.buttonIcon(view: nil, kind: kind) == kind.icon)
            #expect(PaneMenuEntries.buttonIcon(view: "square.grid.2x2", kind: kind) == "square.grid.2x2")
        }
        #expect(PaneMenuEntries.buttonIcon(view: nil, kind: nil) != "plus")
    }

    private func itemsChooser(_ mode: ViewDisplayMode) -> PaneKindSelector<ViewDisplayMode> {
        PaneKindSelector(
            kindTitle: "Items", kindIcon: "list.bullet", currentKind: .library,
            lenses: ViewDisplayMode.allCases, lensTitle: { $0.label }, lensIcon: { $0.icon }, lens: .constant(mode)
        )
    }

    @Test("a view chooser names its current view's icon and title for the menu button")
    func chooserNamesItsView() {
        for mode in ViewDisplayMode.allCases {
            #expect(itemsChooser(mode).currentViewIcon == mode.icon)
            #expect(itemsChooser(mode).currentViewTitle == mode.label)
        }
    }

    /// The owner, 2026-11-28: the pane menu sits at the head's left and says, in a word, what the pane is showing.
    @Test("the menu button names the current view in a word")
    func buttonSaysTheView() {
        for mode in ViewDisplayMode.allCases {
            #expect(itemsChooser(mode).currentViewName == mode.label)
        }
    }

    @Test("any pane with a parent in its path has ↑ to it, not only Source")
    func upToTheParentInEveryPane() {
        let library = PaneCrumb(id: "lib", title: "Marshall", icon: "books.vertical")
        let folder = PaneCrumb(id: "f", title: "1933", icon: "folder")
        let page = PaneCrumb(id: "p", title: "Hoja 1", icon: "photo")
        #expect(PaneHeadUp.parent(of: [library, folder], canNavigate: true)?.id == "lib")
        #expect(PaneHeadUp.parent(of: [library, folder, page], canNavigate: true)?.id == "f")
        #expect(PaneHeadUp.parent(of: [library], canNavigate: true) == nil, "the top has nowhere to go up to")
        #expect(PaneHeadUp.parent(of: [library, folder], canNavigate: false) == nil, "a head that cannot navigate")
        var fixed = library
        fixed.isNavigable = false
        #expect(PaneHeadUp.parent(of: [fixed, folder], canNavigate: true) == nil, "a parent that cannot be shown")
    }

    @Test("the head keeps no view chooser at the left: Items hands it nothing, Source only ↑ ‹ 1/40 ›")
    func leftKeepsOnlyWhatMoves() {
        #expect(itemsChooser(ViewDisplayMode.allCases[0]).navigation == nil)
        let source = PreviewHeadSelectorGroup(
            selector: PaneKindSelector(
                kindTitle: SourcePane.name, kindIcon: "photo", currentKind: .preview, lenses: PreviewWorkMode.allCases,
                lensTitle: { $0.title }, lensIcon: { $0.icon }, lens: .constant(.read)
            ),
            chrome: PreviewPaneChrome()
        )
        #expect(source.navigation != nil)
        #expect(source.currentViewIcon == PreviewWorkMode.read.icon)
    }

    @Test("Focus on Pane for the pane chosen on; Leave Focus while that very pane is in Focus")
    func focusEntry() {
        let mine = UUID(), other = UUID()
        #expect(PaneMenuEntries.focusTitle(leaf: mine, focused: nil) == "Focus on Pane")
        #expect(PaneMenuEntries.focusTitle(leaf: mine, focused: mine) == "Leave Focus")
        #expect(PaneMenuEntries.focusTitle(leaf: mine, focused: other) == "Focus on Pane")
        #expect(PaneMenuEntries.focusTitle(leaf: nil, focused: nil) == "Focus on Pane")
    }

    @Test("both view choosers hand View As ▸ their own view list (#6741)")
    func viewAsInTheMenu() {
        let selector = PaneKindSelector(
            kindTitle: "Items", kindIcon: "list.bullet", currentKind: .library,
            lenses: ViewDisplayMode.allCases, lensTitle: { $0.label }, lensIcon: { $0.icon },
            lens: .constant(ViewDisplayMode.allCases[0])
        )
        #expect((selector as Any) is PaneViewChooser, "the head's view chooser does not hand its list to the menu")
        #expect((PreviewHeadSelectorGroup.self as Any) is PaneViewChooser.Type, "the Preview head's chooser does not either")
    }
}
