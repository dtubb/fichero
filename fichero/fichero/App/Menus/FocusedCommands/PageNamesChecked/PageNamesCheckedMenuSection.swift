import SwiftUI

/// A checkmark item that is enabled when a page is open and shows the mark; choosing it sets or clears the mark.
struct PageNamesCheckedMenuSection: View {
    @FocusedValue(\.pageNamesChecked) private var target

    var body: some View {
        Toggle(PageNamesChecked.menuTitle, isOn: Binding(
            get: { target?.isMarked ?? false }, set: { _ in target?.toggle() }
        ))
        .disabled(target == nil)
    }
}
