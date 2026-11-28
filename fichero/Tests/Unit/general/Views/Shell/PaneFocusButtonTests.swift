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

    @Test("every head mounts the button; the menu's entry and the button share the one toggle")
    func everyHeadHasIt() throws {
        let head = try AppSource.code("Views/Shell/PaneHead/PaneHead.swift")
        #expect(head.contains("PaneFocusButton("))
        let button = try AppSource.code("Views/Shell/PaneHead/PaneFocusButton.swift")
        #expect(button.contains("PaneMenuEntries.focusToggled(leaf: leafId, focused: windowState.focusedPaneLeaf)"))
        let menu = try AppSource.code("Views/Shell/PaneHead/PaneChromeMenu.swift")
        #expect(menu.contains("Self.focusToggled(leaf: leafId, focused: windowState.focusedPaneLeaf)"))
    }

    @Test("a Source head showing a page keeps its one full-screen button, the page reader's")
    func theSourceHeadHasOneFullScreenButton() throws {
        let source = try AppSource.code("Views/Shell/ContentView/Layout/ContentView+PreviewPaneHead.swift")
        #expect(source.contains("showsFocusButton: previewFullScreenAction(shown) == nil"))
    }
}
