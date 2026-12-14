@testable import Fichero
import Foundation
import Testing

/// #7041: the pane head's left button is one menu, Kind > View: each kind a submenu of its views, the current kind and
/// view checked, the label "Kind > View" (`panes.head.one-menu-button`).
@MainActor
struct PaneKindMenuTests {
    @Test("every selectable kind is listed with the views of its one list")
    func everyKindListsItsViews() {
        let groups = PaneKindMenu.groups
        #expect(groups.map(\.kind) == PaneSpec.Kind.selectableKinds)
        for group in groups { #expect(group.views == group.kind.viewChoices) }
        #expect(groups.first { $0.kind == .library }?.views.isEmpty == false)
    }

    @Test("choosing a child sets the kind and the view at once")
    func choosingSetsBoth() {
        var chosen: [(PaneSpec.Kind, String)] = []
        var kindOnly: [PaneSpec.Kind] = []
        let switcher = PaneKindSwitcher(
            slotId: "s", switchKind: { kindOnly.append($0) }, switchView: { chosen.append(($0, $1)) }
        )
        let view = PaneSpec.Kind.reading.viewChoices[0]
        PaneKindMenu.choose(kind: .reading, view: view, with: switcher)
        #expect(chosen.count == 1)
        #expect(chosen.first?.0 == .reading)
        #expect(chosen.first?.1 == view.id)
        #expect(kindOnly.isEmpty)
    }

    @Test("a kind with no views is chosen by itself")
    func aKindWithoutViews() {
        var kindOnly: [PaneSpec.Kind] = []
        let switcher = PaneKindSwitcher(slotId: "s", switchKind: { kindOnly.append($0) }, switchView: { _, _ in })
        PaneKindMenu.choose(kind: .models, view: nil, with: switcher)
        #expect(kindOnly == [.models])
    }

    @Test("the label reads Kind > View, and the kind alone when the pane names no view")
    func theLabel() {
        #expect(PaneKindMenu.label(kind: "Items", view: "List") == "Items > List")
        #expect(PaneKindMenu.label(kind: "Items", view: nil) == "Items")
        #expect(PaneKindMenu.label(kind: "Items", view: "") == "Items")
    }

    @Test("only the current kind's current view is checked")
    func theTicks() {
        let views = PaneSpec.Kind.library.viewChoices
        let current = views[0]
        #expect(PaneKindMenu.isChecked(view: current, of: .library, currentKind: .library, currentViewTitle: current.title))
        #expect(!PaneKindMenu.isChecked(view: views[1], of: .library, currentKind: .library, currentViewTitle: current.title))
        #expect(!PaneKindMenu.isChecked(view: current, of: .library, currentKind: .reading, currentViewTitle: current.title))
    }
}
