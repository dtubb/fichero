import SwiftUI

// MARK: - Page › Names Checked on This Page (`kg.teach.page-is-checked-for-names`, #5545)

extension FocusedValues {
    /// The open page's names mark and the call that sets or clears it, published by the focused Reader.
    @Entry var pageNamesChecked: PageNamesCheckedTarget?
}

/// What Page › Names Checked on This Page acts on: the page, whether it carries the mark, and the toggle.
struct PageNamesCheckedTarget: Equatable {
    let documentId: String
    let isMarked: Bool
    let toggle: () -> Void

    static func == (lhs: Self, rhs: Self) -> Bool {
        lhs.documentId == rhs.documentId && lhs.isMarked == rhs.isMarked
    }
}
