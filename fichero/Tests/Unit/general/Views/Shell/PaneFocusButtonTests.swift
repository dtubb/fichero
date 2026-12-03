@testable import Fichero
import Foundation
import Testing

/// #7103: the full-screen button lives in the pane. Every pane head has a Focus button that puts THAT pane in the
/// window's full screen (`panes.focus.any-pane-fills-the-screen`), the same verb as the pane menu's Focus on Pane.
@MainActor
struct PaneFocusButtonTests {
    @Test("the button focuses its own pane, and leaves Focus when its pane is the one in Focus")
    func toggles() {
        let mine = UUID(), other = UUID()
        #expect(PaneMenuEntries.focusToggled(leaf: mine, focused: nil) == mine)
        #expect(PaneMenuEntries.focusToggled(leaf: mine, focused: other) == mine)
        #expect(PaneMenuEntries.focusToggled(leaf: mine, focused: mine) == nil)
    }
}
