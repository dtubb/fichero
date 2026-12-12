import Foundation

/// The model of the pane menu's Kind > View choice (#7041, `panes.head.one-menu-button`): every selectable kind with its
/// views, from the one list per kind (`PaneSpec.Kind.viewChoices`), the "Kind > View" label, and what choosing a child does.
enum PaneKindMenu {
    struct Group: Equatable {
        let kind: PaneSpec.Kind
        let views: [PaneViewChoice]
    }

    /// Each kind a person can switch to, with its views; a kind without views has an empty list and is one choice.
    static var groups: [Group] {
        PaneSpec.Kind.selectableKinds.map { Group(kind: $0, views: $0.viewChoices) }
    }

    /// The button's name: "Items > List"; the kind alone when the pane names no view.
    static func label(kind: String, view: String?) -> String {
        guard let view, !view.isEmpty else { return kind }
        return "\(kind) > \(view)"
    }

    /// Whether a view row is ticked: the pane's current kind and the view it shows. The head names its view by title.
    static func isChecked(view: PaneViewChoice, of kind: PaneSpec.Kind, currentKind: PaneSpec.Kind?, currentViewTitle: String?) -> Bool {
        kind == currentKind && view.title == currentViewTitle
    }

    /// Choosing a child switches the kind and its view in one step; a kind without views, or a slot that cannot set a
    /// view, switches the kind alone.
    @MainActor
    static func choose(kind: PaneSpec.Kind, view: PaneViewChoice?, with switcher: PaneKindSwitcher) {
        if let view, let switchView = switcher.switchView {
            switchView(kind, view.id)
        } else {
            switcher.switchKind(kind)
        }
    }
}
