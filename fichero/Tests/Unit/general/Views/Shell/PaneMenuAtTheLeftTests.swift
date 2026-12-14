@testable import Fichero
import Foundation
import Testing

/// #7103: the pane head's far left is the pane menu: the pane's icon, its name and a chevron. It opens Pane ▸,
/// View As ▸, Split Right ▸, Split Below ▸, Focus on Pane, Pin Pane and Close Pane. There is no separate view switcher.
@MainActor
struct PaneMenuAtTheLeftTests {
    @Test("Pane ▸ lists the seven panes in the owner's order")
    func paneSubmenuKinds() {
        #expect(PaneSpec.Kind.selectableKinds.map(\.title)
            == ["Items", "Source", "Reader", "Segments", "Activity", "Activity Graphs", "Models & Providers"])
    }

    @Test("the button names the pane, and says what is shown in its tooltip")
    func buttonHelp() {
        #expect(PaneMenuEntries.buttonHelp(name: "Reader", shown: "Content, Transcription")
            == "Reader — Content, Transcription — Pane menu")
        #expect(PaneMenuEntries.buttonHelp(name: "Items", shown: nil) == "Items — Pane menu")
        #expect(PaneMenuEntries.buttonHelp(name: nil, shown: nil) == "Pane menu")
    }

    @Test("Pin Pane's icon fills while pinned; Close Pane has its icon")
    func pinAndCloseHaveIcons() {
        #expect(PaneMenuEntries.pinIcon(isPinned: false) == "pin")
        #expect(PaneMenuEntries.pinIcon(isPinned: true) == "pin.fill")
        #expect(PaneMenuEntries.closeIcon == "xmark")
    }

    @Test("Pin Pane's state is spoken, since its filled pin is only seen")
    func pinStateIsSpoken() {
        #expect(PaneMenuEntries.pinSpoken(isPinned: true) == "Pinned")
        #expect(PaneMenuEntries.pinSpoken(isPinned: false) == "Not pinned")
    }
}
