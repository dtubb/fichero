import Foundation

/// The part of the sidebar's selection one row draws from (#9399).
///
/// A row used to take the whole `Set<SidebarDestination>` and the selected id, so a click changed an input of every row
/// and every row re-evaluated its body. A row now takes only this value and is `Equatable` on it: a click changes it
/// for the row that lost the highlight, the row that gained it and, for a row with children, the child set it holds
/// (the ancestors of those two); every other row compares equal and SwiftUI skips its body.
struct SidebarRowSelection: Equatable, Sendable {
    /// This row is in the highlighted set.
    var isSelected = false
    /// This row is the routed primary (`selectedItemId`).
    var isAnchor = false
    /// The highlighted rows among this row's descendants, so a row can square the edges of its own children's block.
    var selectedBelow: Set<SidebarDestination> = []
    /// The routed primary's id when it is among this row's descendants, so a child can tell it is the anchor.
    var anchorBelow: String?

    static func make(for item: SidebarItem, selection: Set<SidebarDestination>, anchorId: String?) -> Self {
        Self(
            isSelected: selection.contains(item.destination),
            isAnchor: anchorId == item.id,
            selectedBelow: selection.isEmpty ? [] : selectedDescendants(of: item, in: selection),
            anchorBelow: anchorId.flatMap { contains(id: $0, below: item) ? $0 : nil }
        )
    }

    private static func contains(id: String, below item: SidebarItem) -> Bool {
        (item.children ?? []).contains { $0.id == id || contains(id: id, below: $0) }
    }

    private static func selectedDescendants(of item: SidebarItem, in selection: Set<SidebarDestination>)
        -> Set<SidebarDestination> {
        var found: Set<SidebarDestination> = []
        for child in item.children ?? [] {
            if selection.contains(child.destination) { found.insert(child.destination) }
            found.formUnion(selectedDescendants(of: child, in: selection))
        }
        return found
    }

    /// The row a child of this one reads from: its own flags, cut from the set this row holds.
    func forChild(_ child: SidebarItem) -> Self {
        Self(
            isSelected: selectedBelow.contains(child.destination),
            isAnchor: anchorBelow == child.id,
            selectedBelow: selectedBelow.isEmpty ? [] : Self.selectedDescendants(of: child, in: selectedBelow),
            anchorBelow: anchorBelow.flatMap { Self.contains(id: $0, below: child) ? $0 : nil }
        )
    }
}
