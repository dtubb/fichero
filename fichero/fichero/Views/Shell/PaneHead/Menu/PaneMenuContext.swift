import SwiftUI

/// What the pane head hands the pane menu at its far left (#7103): the split, pin and close of THIS head. The head
/// sets it on its selector, which draws the menu button (`PaneKindSelector`), so the menu's rows act on the pane the
/// head belongs to. `@unchecked Sendable` for the EnvironmentKey's `defaultValue`, as `PaneCloseAction`: the closures
/// are built and run on the MainActor only.
struct PaneMenuContext: @unchecked Sendable {
    var splitActions: SplitAxisActions?
    var isPinned: Binding<Bool>?
    var closeTitle: String?
    var onClose: (() -> Void)?
}

private struct PaneMenuContextKey: EnvironmentKey {
    static let defaultValue = PaneMenuContext()
}

extension EnvironmentValues {
    var paneMenuContext: PaneMenuContext {
        get { self[PaneMenuContextKey.self] }
        set { self[PaneMenuContextKey.self] = newValue }
    }
}
