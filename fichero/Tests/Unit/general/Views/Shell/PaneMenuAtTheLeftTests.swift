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
            == ["Items", "Source", "Reader", "Segments", "Activity", "Activity Graphs", "Models & Cluster"])
    }

    @Test("the button names the pane, and says what is shown in its tooltip")
    func buttonHelp() {
        #expect(PaneMenuEntries.buttonHelp(name: "Reader", shown: "Content, Transcription")
            == "Reader — Content, Transcription — Pane menu")
        #expect(PaneMenuEntries.buttonHelp(name: "Items", shown: nil) == "Items — Pane menu")
        #expect(PaneMenuEntries.buttonHelp(name: nil, shown: nil) == "Pane menu")
    }

    @Test("the selector draws the pane menu button with the pane's name and icon, not a view switcher")
    func selectorIsThePaneMenuButton() throws {
        let selector = try AppSource.code("Views/Shell/PaneHead/PaneKindSelector.swift")
        #expect(selector.contains("PaneChromeMenu("))
        #expect(selector.contains("title: kindTitle, icon: kindIcon"))
        #expect(selector.contains("viewAs: viewAsMenu"), "the views left the head and did not reach View As ▸")
        #expect(!selector.contains(".menuStyle(.borderlessButton)"), "the separate view switcher is back on the head")
        #expect(!selector.contains("lensMenu(iconOnly"))
        let menu = try AppSource.code("Views/Shell/PaneHead/PaneChromeMenu.swift")
        #expect(menu.contains("Text(name)"))
        #expect(menu.contains("Image(systemName: \"chevron.down\")"))
        #expect(menu.contains(".accessibilityLabel(\"Pane menu\")"), "the UI tests find the button by this label")
    }

    @Test("the menu is the head's far-left capsule and nowhere else")
    func menuIsTheIdentityCapsule() throws {
        let head = try AppSource.code("Views/Shell/PaneHead/PaneHead.swift")
        let identity = try #require(
            head.components(separatedBy: "private var identityCapsule: some View {").dropFirst().first
        )
        let scope = try #require(identity.components(separatedBy: "\n    }").first)
        #expect(scope.contains("selector().environment(\\.paneMenuContext, menuContext)"))
        #expect(head.components(separatedBy: "PaneChromeMenu(").count - 1 == 1,
                "a second pane menu, outside the far-left capsule")
        let row = try #require(
            head.components(separatedBy: "HStack(spacing: PaneHeadMetrics.capsuleSpacing) {").dropFirst().first
        )
        #expect(row.trimmingCharacters(in: .whitespacesAndNewlines).hasPrefix("identityCapsule"),
                "the menu is not first in the row")
    }

    @Test("Pin Pane and Close Pane are plain labelled buttons, so the menu draws their icons")
    func pinAndCloseHaveIcons() throws {
        #expect(PaneMenuEntries.pinIcon(isPinned: false) == "pin")
        #expect(PaneMenuEntries.pinIcon(isPinned: true) == "pin.fill")
        #expect(PaneMenuEntries.closeIcon == "xmark")
        let menu = try AppSource.code("Views/Shell/PaneHead/PaneChromeMenu.swift")
        #expect(menu.contains("Label(closeTitle, systemImage: Self.closeIcon)"))
        #expect(!menu.contains("Toggle(isOn: isPinned)"), "a menu toggle draws a check and no icon")
        #expect(!menu.contains("role: .destructive"))
    }
}
