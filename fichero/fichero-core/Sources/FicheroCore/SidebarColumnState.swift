import Foundation

/// The left column's two parts and the two far-left toolbar buttons that drive them (Xcode-style).
/// The first button shows the folder tree, the second the chat conversations below it. Each lights
/// only while the column is up AND its part is on, and the column hides when neither is.
/// `treeHidden` is true while the chat stands alone in the column.
public struct SidebarColumnState: Equatable {
    public init(columnShown: Bool, treeHidden: Bool, chatOn: Bool) {
        self.columnShown = columnShown
        self.treeHidden = treeHidden
        self.chatOn = chatOn
    }

    public var columnShown: Bool
    public var treeHidden: Bool
    public var chatOn: Bool

    public var treeLit: Bool { columnShown && !treeHidden }
    public var chatLit: Bool { columnShown && chatOn }

    /// The tree button: hide the tree (the whole column when chat is not up), or bring the tree back.
    public func togglingTree() -> SidebarColumnState {
        var next = self
        if treeLit {
            if chatLit {
                next.treeHidden = true
            } else {
                next.columnShown = false
                next.treeHidden = false
            }
        } else {
            next.columnShown = true
            next.treeHidden = false
        }
        return next
    }

    /// The chat button: hide the chat (the whole column when the tree is not up), or show it below
    /// the tree, or alone when the column was closed.
    public func togglingChat() -> SidebarColumnState {
        var next = self
        if chatLit {
            next.chatOn = false
            if !treeLit {
                next.columnShown = false
                next.treeHidden = false
            }
        } else {
            if !columnShown { next.treeHidden = true }
            next.columnShown = true
            next.chatOn = true
        }
        return next
    }
}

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
