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
/// A pane's own Full Screen, compared by the page it opens (`id`) and not by its closure, so the environment does not
/// change on every update (#6741).
struct PaneFullScreenAction: Equatable {
    let id: String
    let run: () -> Void

    static func == (lhs: Self, rhs: Self) -> Bool { lhs.id == rhs.id }
}

extension EnvironmentValues {
    /// The Layout Order pane's order menu, which Pane Options ▸ Order ▸ holds (#6741); nil for every other pane.
    @Entry var paneOrderOptions: AnyView?
    /// What Full Screen does in a pane with a full-screen view of its own: a Source page opens full screen, as ⌃⌘R
    /// does. Nil: the pane is focused and the window goes full screen.
    @Entry var paneFullScreenAction: PaneFullScreenAction?
}

struct PaneChromeMenu: View {
    /// The pane's name and icon, shown on the button before the chevron (#7103). nil: the slot's kind names it.
    var title: String?
    var icon: String?
    /// What the pane is showing (its view, the reading or artifact), for the tooltip and VoiceOver.
    var shown: String?
    var viewAs: AnyView?
    /// The view the pane shows, for "Kind > View" and the tick in Pane ▸ (#7041).
    var viewTitle: String?
    var splitActions: SplitAxisActions?
    var isPinned: Binding<Bool>?
    var closeTitle: String?
    var onClose: (() -> Void)?
    @Environment(\.paneKindSwitcher) private var kindSwitcher
    @Environment(\.paneLeafId) private var leafId

    /// The pane's name on the button, "Kind > View": the head's own kind name, else the slot's kind; nil shows the icon alone.
    private var name: String? { (title ?? kindSwitcher?.currentKind?.title).map { PaneKindMenu.label(kind: $0, view: viewTitle) } }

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
                viewAs: viewAs, currentViewTitle: viewTitle, splitActions: splitActions, isPinned: isPinned,
                closeTitle: closeTitle, onClose: onClose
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
/// same order (`panes.chrome.one-pane-menu`): Pane ▸, View As ▸, Pane Options ▸, Split Right ▸, Split Below ▸, Focus on Pane,
/// Full Screen, Pin Pane, Follow Focus ▸, Close Pane (`PaneMenuItem`).
struct PaneMenuEntries: View {
    /// View As ▸, the pane's own views (`PaneViewChooser`); nil for a head without a view chooser.
    var viewAs: AnyView?
    /// The view the pane shows; Pane ▸ ticks it under the current kind (#7041).
    var currentViewTitle: String?
    var splitActions: SplitAxisActions?
    var isPinned: Binding<Bool>?
    var closeTitle: String?
    var onClose: (() -> Void)?
    @Environment(\.paneKindSwitcher) private var kindSwitcher
    @Environment(\.paneLeafId) private var leafId
    @Environment(WindowState.self) private var windowState: WindowState?
    @Environment(\.paneOrderOptions) private var orderOptions
    @Environment(\.paneFullScreenAction) private var fullScreenAction

    /// What Pane Options ▸ may hold, in its one order (`panes.head.one-menu-button`). Font is not one: the display font
    /// is the material's, cascading from project to line (owner, #7041).
    enum PaneOption: Equatable { case order }

    /// Only what this pane's kind has: Order ▸ for Layout Order. What a page shows is the bottom bar's Metadata (owner
    /// 2026-11-28). Pure, so each kind's options are tested without a head.
    static func paneOptions(offersOrder: Bool) -> [PaneOption] {
        offersOrder ? [.order] : []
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

    /// What this pane has of the menu's entries; what it lacks is shown disabled.
    struct Has: Equatable {
        var kindSwitcher = false, viewAs = false, paneOptions = false, split = false
        var focus = false, fullScreen = false, pin = false, link = false, close = false
    }

    struct Row: Equatable {
        let item: PaneMenuItem
        let enabled: Bool
    }

    /// Link… waits on `panes.link.from-the-pane-menu` (#5436): no pane can be linked yet, so it is shown, disabled.
    static let linkingIsBuilt = false

    /// Every entry, in the one order, enabled where this pane has it (`panes.chrome.one-pane-menu`: a kind that lacks an
    /// entry shows it disabled, never a different menu). Pure, so the order is tested for every pane.
    static func rows(_ has: Has) -> [Row] {
        PaneMenuItem.allCases.map { item in
            Row(item: item, enabled: has[keyPath: item.needs] && (item != .link || linkingIsBuilt))
        }
    }

    private var options: [PaneOption] {
        Self.paneOptions(offersOrder: orderOptions != nil)
    }

    private var has: Has {
        Has(kindSwitcher: kindSwitcher != nil, viewAs: viewAs != nil, paneOptions: !options.isEmpty,
            split: splitActions != nil, focus: leafId != nil && windowState != nil,
            fullScreen: fullScreenAction != nil || (leafId != nil && windowState != nil), pin: isPinned != nil,
            link: leafId != nil, close: onClose != nil && closeTitle != nil)
    }

    var body: some View {
        ForEach(Self.rows(has), id: \.item) { row in
            if row.item == .splitRight || row.item == .close { Divider() }
            entry(row.item).disabled(!row.enabled)
        }
    }

    /// One entry, live when this pane has it; its title alone (and disabled, by `body`) when it does not.
    @ViewBuilder
    private func entry(_ item: PaneMenuItem) -> some View {
        if item.control == .submenu { submenu(item) } else { action(item) }
    }

    @ViewBuilder
    private func submenu(_ item: PaneMenuItem) -> some View {
        switch item {
        case .pane:
            Menu(item.title) {
                if let kindSwitcher {
                    ForEach(PaneSpec.Kind.selectableKinds, id: \.rawValue) { kind in paneKindRow(kind, kindSwitcher) }
                }
            }
        case .viewAs:
            if let viewAs { viewAs } else { Menu(item.title) {} }
        case .paneOptions:
            // Only what this kind has (`panes.head.one-menu-button`).
            Menu(item.title) { ForEach(options, id: \.self) { option in paneOption(option) } }
        case .splitRight, .splitBelow:
            // Each a submenu of kinds: splitting ADDS that pane beside or below in one step (`panes.head.one-menu-button`).
            Menu(item.title) {
                if let actions = splitActions {
                    ForEach(PaneSpec.Kind.selectableKinds, id: \.rawValue) { kind in
                        splitKindRow(kind) { item == .splitRight ? actions.onSplitRight(kind) : actions.onSplitBelow(kind) }
                    }
                }
            }
        case .link:
            // Follow Focus (owner 2026-11-28: a submenu, so it is clear): link this pane to another so it follows that
            // pane's selection and place. Not built yet (`panes.link.from-the-pane-menu`), so it says what it will do.
            Menu(item.title) {
                Text("Follow another pane: show what it selects, where it is")
                Text("Not built yet")
            }
            .help("Follow Focus: this pane follows another pane's selection (not built yet)")
        default:
            EmptyView()
        }
    }

    @ViewBuilder
    private func action(_ item: PaneMenuItem) -> some View {
        switch item {
        case .focus:
            // ⌃⌘R from the keyboard; here for the pane it is chosen on (`panes.focus.any-pane-fills-the-screen`).
            Button {
                if let leafId { windowState?.focusedPaneLeaf = Self.focusToggled(leaf: leafId, focused: windowState?.focusedPaneLeaf) }
            } label: {
                Label(Self.focusTitle(leaf: leafId, focused: windowState?.focusedPaneLeaf), systemImage: "rectangle.inset.filled")
            }
            .help("This pane alone in the window; choose again to bring the others back")
        case .fullScreen:
            Button {
                if let fullScreenAction {
                    fullScreenAction.run()
                } else {
                    windowState?.focusedPaneLeaf = leafId
                    #if os(macOS)
                    NSApp.keyWindow?.toggleFullScreen(nil)
                    #endif
                }
            } label: {
                Label(item.title, systemImage: "arrow.up.left.and.arrow.down.right")
            }
            .help("This pane full screen (a Source page opens as ⌃⌘R does)")
        case .pin:
            // A plain button with a label so the menu draws its icon (#7103): a pin, filled while the pane is pinned.
            // One title; the head has no pin button of its own. The state is the entry's value for VoiceOver.
            let pinned = isPinned?.wrappedValue ?? false
            Button { isPinned?.wrappedValue.toggle() } label: {
                Label(item.title, systemImage: Self.pinIcon(isPinned: pinned))
            }
            .accessibilityValue(Self.pinSpoken(isPinned: pinned))
        case .close:
            Button { onClose?() } label: { Label(closeTitle ?? item.title, systemImage: Self.closeIcon) }
        default:
            EmptyView()
        }
    }
}

/// The pane menu's entries, in the one order every pane's menu has (`panes.head.one-menu-button`, #6741).
enum PaneMenuItem: CaseIterable, Hashable {
    case pane, viewAs, paneOptions, splitRight, splitBelow, focus, fullScreen, pin, link, close

    enum Control: Equatable { case submenu, button }

    var title: String {
        switch self {
        case .pane: "Pane"
        case .viewAs: "View As"
        case .paneOptions: "Pane Options"
        case .splitRight: "Split Right"
        case .splitBelow: "Split Below"
        case .focus: "Focus on Pane"
        case .fullScreen: "Full Screen"
        case .pin: "Pin Pane"
        case .link: "Follow Focus"
        case .close: "Close Pane"
        }
    }

    /// What a pane must have for the entry to be live.
    var needs: KeyPath<PaneMenuEntries.Has, Bool> {
        switch self {
        case .pane: \.kindSwitcher
        case .viewAs: \.viewAs
        case .paneOptions: \.paneOptions
        case .splitRight, .splitBelow: \.split
        case .focus: \.focus
        case .fullScreen: \.fullScreen
        case .pin: \.pin
        case .link: \.link
        case .close: \.close
        }
    }

    /// How the entry is drawn.
    var control: Control {
        switch self {
        case .pane, .viewAs, .paneOptions, .splitRight, .splitBelow, .link: .submenu
        case .focus, .fullScreen, .pin, .close: .button
        }
    }
}

extension PaneMenuEntries {
    /// One kind under Pane ▸ (the current one ticked): a submenu of its views where it has views the menu can set
    /// (owner 2026-11-28: Pane ▸ Items ▸ List), else the kind itself.
    @ViewBuilder
    fileprivate func paneKindRow(_ kind: PaneSpec.Kind, _ switcher: PaneKindSwitcher) -> some View {
        let label = Label(kind.title, systemImage: kind == switcher.currentKind ? "checkmark" : kind.icon)
        if switcher.switchView != nil, !kind.viewChoices.isEmpty {
            Menu {
                ForEach(kind.viewChoices) { view in
                    let checked = PaneKindMenu.isChecked(
                        view: view, of: kind, currentKind: switcher.currentKind, currentViewTitle: currentViewTitle
                    )
                    Button { PaneKindMenu.choose(kind: kind, view: view, with: switcher) } label: {
                        Label(view.title, systemImage: checked ? "checkmark" : view.icon)
                    }
                }
            } label: { label }
        } else {
            Button { PaneKindMenu.choose(kind: kind, view: nil, with: switcher) } label: { label }
        }
    }

    /// One kind under Split Right ▸ / Split Below ▸: a submenu of its views where it has views, so the split adds that
    /// pane already in that view (owner 2026-11-28); else the kind itself.
    @ViewBuilder
    fileprivate func splitKindRow(_ kind: PaneSpec.Kind, split: @escaping () -> Void) -> some View {
        let label = Label(kind.title, systemImage: kind.icon)
        if kind.viewChoices.isEmpty {
            Button(action: split) { label }
        } else {
            Menu {
                ForEach(kind.viewChoices) { view in
                    Button {
                        windowState?.paneViewRequests.split = PaneSplitView(kind: kind, view: view.id)
                        split()
                    } label: { Label(view.title, systemImage: view.icon) }
                }
            } label: { label }
        }
    }

    @ViewBuilder
    fileprivate func paneOption(_ option: PaneOption) -> some View {
        switch option {
        case .order:
            if let orderOptions { Menu("Order") { orderOptions } }
        }
    }
}
