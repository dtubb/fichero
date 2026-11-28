import SwiftUI

/// The pane head's SPLIT control (Daniel, 2026-08-23: the "+" that lets us
/// "split it vertical, horizontal").
///
/// It carried the pin row too until 2026-09-02, when Daniel reported that
/// with splits open "there is no way to pin a pane to what it currently
/// shows": pinning is a MODE the pane is in, and a mode needs a control that
/// shows its state closed. The pin is now a one-click toggle in `PaneHead`
/// beside this menu; this stays the additive split menu it is named for.
///
/// `panes.chrome.one-pane-menu` (#5435): this is now the pane menu. Its entries (`PaneMenuEntries`) are
/// split, pin and close, and the head's right-click shows the same list. Show In This Pane, View and
/// What to Show join them as each kind hands its closures to the head.
///
/// Renders from what the pane actually has: split actions arrive via the head's environment, the pin
/// and close from the head itself; with none, nothing renders.
private struct OffersTranscriptionFontKey: EnvironmentKey {
    static let defaultValue = false
}

extension EnvironmentValues {
    /// The Layout Order pane's order menu, which Pane Options ▸ Order ▸ holds (#6741); nil for every other pane.
    @Entry var paneOrderOptions: AnyView?

    /// Whether this pane draws transcription text, so its menu offers the Font choice (#5438).
    var offersTranscriptionFont: Bool {
        get { self[OffersTranscriptionFontKey.self] }
        set { self[OffersTranscriptionFontKey.self] = newValue }
    }
}

struct PaneChromeMenu: View {
    /// The pane's name and icon, shown on the button before the chevron (#7103). nil: the slot's kind names it.
    var title: String?
    var icon: String?
    /// What the pane is showing (its view, the reading or artifact), for the tooltip and VoiceOver.
    var shown: String?
    var viewAs: AnyView?
    var splitActions: SplitAxisActions?
    var isPinned: Binding<Bool>?
    var closeTitle: String?
    var onClose: (() -> Void)?
    @Environment(\.paneKindSwitcher) private var kindSwitcher
    @Environment(\.paneLeafId) private var leafId

    /// The pane's name on the button: the head's own, else the slot's kind; nil shows the icon alone.
    private var name: String? { title ?? kindSwitcher?.currentKind?.title }

    var body: some View {
        if viewAs != nil || splitActions != nil || isPinned != nil || onClose != nil || kindSwitcher != nil || leafId != nil {
            // The pane's icon, its name and a chevron (#7103); too narrow for the name, the icon and chevron.
            if name != nil {
                ViewThatFits(in: .horizontal) {
                    menu(named: true)
                    menu(named: false)
                }
            } else {
                menu(named: false)
            }
        }
    }

    private func menu(named: Bool) -> some View {
        Menu {
            PaneMenuEntries(
                viewAs: viewAs, splitActions: splitActions, isPinned: isPinned, closeTitle: closeTitle, onClose: onClose
            )
        } label: {
            // The pane's own icon, never a + (owner 2026-11-13), so the head says what the pane is.
            HStack(spacing: 4) {
                Image(systemName: icon ?? PaneMenuEntries.buttonIcon(kindSwitcher?.currentKind))
                if named, let name {
                    Text(name).font(.callout.weight(.medium)).lineLimit(1)
                }
                Image(systemName: "chevron.down").font(.caption2.weight(.semibold))
            }
            .foregroundStyle(Color.secondary)
        }
        .paneBarMenuStyle()
        .menuIndicator(.hidden)
        .fixedSize()
        .help(PaneMenuEntries.buttonHelp(name: name, shown: shown))
        // The label stays "Pane menu" in every pane (the UI tests and VoiceOver find the button by it); the pane's
        // name and what it shows are its value.
        .accessibilityLabel("Pane menu")
        .accessibilityValue([name, shown].compactMap { $0 }.joined(separator: ", "))
    }
}

/// The pane menu's rows, shared by the head's button and its right-click so both list the same entries in the
/// same order (`panes.chrome.one-pane-menu`): Pane ▸, View As ▸, Split Right ▸, Split Below ▸, Focus on Pane, Pin, Close.
struct PaneMenuEntries: View {
    /// View As ▸, the pane's own views (`PaneViewChooser`); nil for a head without a view chooser.
    var viewAs: AnyView?
    var splitActions: SplitAxisActions?
    var isPinned: Binding<Bool>?
    var closeTitle: String?
    var onClose: (() -> Void)?
    @Environment(\.offersTranscriptionFont) private var offersFont
    @Environment(TranscriptionFontStore.self) private var fontStore: TranscriptionFontStore?
    @Environment(\.paneKindSwitcher) private var kindSwitcher
    @Environment(\.paneLeafId) private var leafId
    @Environment(WindowState.self) private var windowState: WindowState?
    /// The Source canvas's display switches, for Show ▸; only the Source pane's head has this seam in its environment.
    @Environment(PreviewPaneChrome.self) private var previewChrome: PreviewPaneChrome?
    @Environment(\.paneOrderOptions) private var orderOptions

    /// What Pane Options ▸ may hold, in its one order (`panes.head.one-menu-button`).
    enum PaneOption: Equatable { case font, show, order }

    /// Only what this pane's kind has: Font ▸ for a pane of transcription text, Show ▸ for a Source page's overlays,
    /// Order ▸ for Layout Order. Pure, so each kind's options are tested without a head.
    static func paneOptions(offersFont: Bool, show: SourceShowSwitches?, offersOrder: Bool) -> [PaneOption] {
        (offersFont ? [.font] : []) + (show != nil ? [.show] : []) + (offersOrder ? [.order] : [])
    }

    /// The menu button's glyph: the pane's kind icon; a generic pane glyph when the kind is not known.
    static func buttonIcon(_ kind: PaneSpec.Kind?) -> String { kind?.icon ?? "rectangle.split.2x1" }

    /// The button's tooltip: the pane's name, what it is showing, and that it is the pane menu.
    static func buttonHelp(name: String?, shown: String?) -> String {
        ([name, shown].compactMap { $0 }.filter { !$0.isEmpty } + ["Pane menu"]).joined(separator: " — ")
    }

    /// What Focus becomes when the entry (or the head's Focus button) is chosen on a pane: that pane, or none when
    /// it is the one in Focus.
    static func focusToggled(leaf: UUID, focused: UUID?) -> UUID? { focused == leaf ? nil : leaf }

    /// Pin Pane's icon: a pin, filled while the pane is pinned (the entry's state, since it has one title).
    static func pinIcon(isPinned: Bool) -> String { isPinned ? "pin.fill" : "pin" }
    /// Pin Pane's state as VoiceOver reads it.
    static func pinSpoken(isPinned: Bool) -> String { isPinned ? "Pinned" : "Not pinned" }
    /// Close Pane's icon.
    static var closeIcon: String { "xmark" }

    /// The Focus entry's title: Focus on Pane, or Leave Focus while this pane is the one in Focus.
    static func focusTitle(leaf: UUID?, focused: UUID?) -> String {
        leaf != nil && leaf == focused ? "Leave Focus" : "Focus on Pane"
    }

    var body: some View {
        if let kindSwitcher {
            Menu("Pane") {
                ForEach(PaneSpec.Kind.selectableKinds, id: \.rawValue) { kind in
                    Button { kindSwitcher.switchKind(kind) } label: {
                        // The current kind ticked, as the menu's other choices are.
                        Label(kind.title, systemImage: kind == kindSwitcher.currentKind ? "checkmark" : kind.icon)
                    }
                }
            }
        }
        if let viewAs { viewAs }
        let options = Self.paneOptions(offersFont: offersFont && fontStore != nil, show: previewChrome?.showSwitches,
                                       offersOrder: orderOptions != nil)
        if !options.isEmpty {
            // Pane Options ▸: only what this kind has (`panes.head.one-menu-button`).
            Menu("Pane Options") {
                ForEach(options, id: \.self) { option in paneOption(option) }
            }
        }
        if kindSwitcher != nil || viewAs != nil || !options.isEmpty { Divider() }
        if let actions = splitActions {
            // Each a submenu of kinds: splitting ADDS that pane beside or below in one step (`panes.head.one-menu-button`).
            Menu("Split Right") {
                ForEach(PaneSpec.Kind.selectableKinds, id: \.rawValue) { kind in
                    Button { actions.onSplitRight(kind) } label: { Label(kind.title, systemImage: kind.icon) }
                }
            }
            Menu("Split Below") {
                ForEach(PaneSpec.Kind.selectableKinds, id: \.rawValue) { kind in
                    Button { actions.onSplitBelow(kind) } label: { Label(kind.title, systemImage: kind.icon) }
                }
            }
        }
        if let leafId, let windowState {
            // ⌃⌘R from the keyboard; here for the pane it is chosen on (`panes.focus.any-pane-fills-the-screen`).
            Button {
                windowState.focusedPaneLeaf = Self.focusToggled(leaf: leafId, focused: windowState.focusedPaneLeaf)
            } label: {
                Label(Self.focusTitle(leaf: leafId, focused: windowState.focusedPaneLeaf), systemImage: "viewfinder")
            }
        }
        if let isPinned {
            // A plain button with a label, as Focus on Pane is, so the menu draws its icon (#7103): a pin, filled
            // while the pane is pinned. One title; the head has no pin button of its own.
            Button { isPinned.wrappedValue.toggle() } label: {
                Label("Pin Pane", systemImage: Self.pinIcon(isPinned: isPinned.wrappedValue))
            }
            // The filled pin is seen, not spoken: VoiceOver reads the state as the entry's value.
            .accessibilityValue(Self.pinSpoken(isPinned: isPinned.wrappedValue))
        }
        if let onClose, let closeTitle {
            Divider()
            // A plain button too, for its icon (#7103).
            Button(action: onClose) {
                Label(closeTitle, systemImage: Self.closeIcon)
            }
        }
    }
}

extension PaneMenuEntries {
    @ViewBuilder
    fileprivate func paneOption(_ option: PaneOption) -> some View {
        switch option {
        case .font:
            TranscriptionFontMenu()
        case .show:
            if let switches = previewChrome?.showSwitches {
                Menu("Show") { SourceShowMenuItems(switches: switches) }
            }
        case .order:
            if let orderOptions { Menu("Order") { orderOptions } }
        }
    }
}
