@testable import Fichero
import Foundation
import Testing

/// Spec: docs/contributor_manual/specs/ui/panes-workspaces.md -- `panes.chrome.one-pane-menu`. The pane menu's button is
/// the pane's own icon with a chevron, never a +; the menu offers Focus on Pane for the pane it is chosen on, and Leave
/// Focus while that pane is in Focus. What breaks without these: a + that reads as "add", or a Focus entry that names
/// the wrong pane.
@MainActor
struct PaneMenuTests {
    @Test("the button wears the pane's kind icon, never a +")
    func buttonIcon() {
        for kind in PaneSpec.Kind.selectableKinds {
            #expect(PaneMenuEntries.buttonIcon(kind) == kind.icon)
            #expect(PaneMenuEntries.buttonIcon(kind) != "plus")
        }
        #expect(PaneMenuEntries.buttonIcon(nil) != "plus")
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
        let alwaysThere = PaneCrumb(
            id: PaneCrumb.libraryPrefix + LibraryManager.globalLibraryId.uuidString, title: "Global", icon: "books.vertical"
        )
        #expect(
            PaneHeadUp.parent(of: [alwaysThere, folder], canNavigate: true) == nil,
            "the always-there project's root is never a ↑ target: selecting it routes back to Sources"
        )
        var fixed = library
        fixed.isNavigable = false
        #expect(PaneHeadUp.parent(of: [fixed, folder], canNavigate: true) == nil, "a parent that cannot be shown")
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
