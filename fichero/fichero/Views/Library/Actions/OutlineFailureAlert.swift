import SwiftUI

/// Shows the outline model's failed read as an alert; a nil model shows nothing.
struct OutlineFailureAlert: ViewModifier {
    let model: LibraryOutlineModel?

    func body(content: Content) -> some View {
        content.failureAlert(Binding(get: { model?.failure }, set: { model?.failure = $0 }))
    }
}
