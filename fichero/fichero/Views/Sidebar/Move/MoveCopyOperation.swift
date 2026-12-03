import Foundation

/// Move To ▸ and Copy To ▸ (#6543): the context menus' and Edit's way to do what a drop does, to the whole
/// selection, through the drop's own executors (`applyLibraryDrop`: ONE audited batch, one undo step).
/// Refusals come back in the drop's own words.
enum MoveCopyOperation: Equatable {
    case move, copy

    var title: String { self == .move ? "Move To" : "Copy To" }
    var dropOperation: SidebarDropOperation { self == .move ? .move : .copy }
    var pastTense: String { self == .move ? "moved" : "copied" }
}
