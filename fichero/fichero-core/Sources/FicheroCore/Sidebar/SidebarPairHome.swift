import Foundation

/// Where the Sidebar/Chat pair is drawn (#6563). While the column is up it is an item of the sidebar column's own bar,
/// beside the window controls on the Mac and at the top of the iPad's sidebar; while the column is hidden it moves to
/// the content's bar, ahead of Back/Forward, so it can bring the column back. A compact iPhone, whose split view is a
/// single stack, has no pair: the column is the stack's root and Back returns to it.
public enum SidebarPairHome: Equatable {
    case sidebarColumn
    case contentBar

    public static func home(columnShown: Bool, isCompact: Bool) -> SidebarPairHome? {
        if isCompact { return nil }
        return columnShown ? .sidebarColumn : .contentBar
    }

    /// Whether the sidebar column's own bar declares the pair. The Mac declares it only while the column is its home
    /// (#6558: the Mac removes a hidden column from the window, and the content bar carries the pair then). The iPad
    /// declares it whenever the window has a pair, so a column hidden and shown again still has it at its top (#6563).
    public nonisolated static func declaredInColumn(_ home: SidebarPairHome?, onIOS: Bool) -> Bool {
        onIOS ? home != nil : home == .sidebarColumn
    }
}
