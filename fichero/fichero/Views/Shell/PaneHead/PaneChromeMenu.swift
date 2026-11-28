import SwiftUI
#if os(macOS)
import AppKit
#endif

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
    /// What Full Screen does in a pane with a full-screen view of its own: a Source page opens full screen, as ⌃⌘R
    /// does. Nil: the pane is focused and the window goes full screen.
    @Entry var paneFullScreenAction: (() -> Void)?

    /// Whether this pane draws transcription text, so its menu offers the Font choice (#5438).
    var offersTranscriptionFont: Bool {
        get { self[OffersTranscriptionFontKey.self] }
        set { self[OffersTranscriptionFontKey.self] = newValue }
    }
}

struct PaneChromeMenu: View {
    var viewAs: AnyView?
    /// The current view's icon, word and full name (the head's view chooser's); nil: the pane's kind icon alone.
    var viewIcon: String?
    var viewName: String?
    var viewTitle: String?
    var splitActions: SplitAxisActions?
    var isPinned: Binding<Bool>?
    var closeTitle: String?
    var onClose: (() -> Void)?
    @Environment(\.paneKindSwitcher) private var kindSwitcher
    @Environment(\.paneLeafId) private var leafId

    var body: some View {
        if viewAs != nil || splitActions != nil || isPinned != nil || onClose != nil || kindSwitcher != nil || leafId != nil {
            Menu {
                PaneMenuEntries(
                    viewAs: viewAs, splitActions: splitActions, isPinned: isPinned, closeTitle: closeTitle, onClose: onClose
                )
            } label: {
                // The current view's icon with a chevron, never a + (owner 2026-11-13), so the head still says how the
                // pane is shown now its view chooser is gone (#6458).
                HStack(spacing: 3) {
                    Image(systemName: PaneMenuEntries.buttonIcon(view: viewIcon, kind: kindSwitcher?.currentKind))
                    // A word for what the pane is showing (owner 2026-11-28: "Canvas", "Read").
                    if let viewName { Text(viewName).font(.callout).lineLimit(1) }
                    Image(systemName: "chevron.down").font(.caption2.weight(.semibold))
                }
                .foregroundStyle(Color.secondary)
            }
            .paneBarMenuStyle()
            .menuIndicator(.hidden)
            .fixedSize()
            .help(viewTitle.map { "\($0) — pane menu" } ?? "Pane menu")
            .accessibilityLabel("Pane menu")
        }
    }
}

/// The pane menu's rows, shared by the head's button and its right-click so both list the same entries in the
/// same order (`panes.chrome.one-pane-menu`): Pane ▸, View As ▸, Pane Options ▸, Split Right ▸, Split Below ▸, Focus on Pane,
/// Full Screen, Pin Pane, Follow Focus ▸, Close Pane (`PaneMenuItem`).
struct PaneMenuEntries: View {
    /// View As ▸, the pane's own views (`PaneViewChooser`); nil for a head without a view chooser.
    var viewAs: AnyView?
    var splitActions: SplitAxisActions?
    var isPinned: Binding<Bool>?
    var closeTitle: String?
    var onClose: (() -> Void)?
    @Environment(\.offersTranscriptionFont) private var offersFont
    @Environment(TranscriptionFontStore.self) private var fontStore: TranscriptionFontStore?
    @Environment(WindowSteps.self) private var windowSteps: WindowSteps?
    @Environment(\.paneKindSwitcher) private var kindSwitcher
    @Environment(\.paneLeafId) private var leafId
    @Environment(WindowState.self) private var windowState: WindowState?
    @Environment(\.paneOrderOptions) private var orderOptions
    @Environment(\.paneFullScreenAction) private var fullScreenAction

    /// What Pane Options ▸ may hold, in its one order (`panes.head.one-menu-button`).
    enum PaneOption: Equatable { case font, order }

    /// Only what this pane's kind has: Font ▸ for a pane of transcription text, Order ▸ for Layout Order. What a page
    /// shows is the bottom bar's Metadata (owner 2026-11-28). Pure, so each kind's options are tested without a head.
    static func paneOptions(offersFont: Bool, offersOrder: Bool) -> [PaneOption] {
        (offersFont ? [.font] : []) + (offersOrder ? [.order] : [])
    }

    /// The menu button's glyph: the current view's icon, else the pane's kind icon, else a generic pane glyph.
    static func buttonIcon(view: String?, kind: PaneSpec.Kind?) -> String { view ?? kind?.icon ?? "rectangle.split.2x1" }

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

    /// The pane in Focus once this pane's Focus entry is chosen: this pane, or none when it was the one in Focus.
    static func focusing(leaf: UUID?, focused: UUID?) -> UUID? {
        leaf == focused ? nil : leaf
    }

    private var options: [PaneOption] {
        Self.paneOptions(offersFont: offersFont && fontStore != nil, offersOrder: orderOptions != nil)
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
                windowState?.focusedPaneLeaf = Self.focusing(leaf: leafId, focused: windowState?.focusedPaneLeaf)
            } label: {
                Label(Self.focusTitle(leaf: leafId, focused: windowState?.focusedPaneLeaf), systemImage: "rectangle.inset.filled")
            }
            .help("This pane alone in the window; choose again to bring the others back")
        case .fullScreen:
            Button {
                if let fullScreenAction {
                    fullScreenAction()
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
            // Checked while pinned (`panes.head.one-menu-button`); the head has no pin button of its own.
            Toggle(isOn: isPinned ?? .constant(false)) { Label(item.title, systemImage: "pin") }
        case .close:
            Button(role: .destructive) { onClose?() } label: { Label(closeTitle ?? item.title, systemImage: "xmark") }
        default:
            EmptyView()
        }
    }
}

/// The pane menu's entries, in the one order every pane's menu has (`panes.head.one-menu-button`, #6741).
enum PaneMenuItem: CaseIterable, Hashable {
    case pane, viewAs, paneOptions, splitRight, splitBelow, focus, fullScreen, pin, link, close

    enum Control: Equatable { case submenu, button, toggle }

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

    /// How the entry is drawn: Pin Pane is a checked toggle (`panes.head.one-menu-button`).
    var control: Control {
        switch self {
        case .pane, .viewAs, .paneOptions, .splitRight, .splitBelow, .link: .submenu
        case .focus, .fullScreen, .close: .button
        case .pin: .toggle
        }
    }
}

extension PaneMenuEntries {
    /// One kind under Pane ▸ (the current one ticked): a submenu of its views where it has views the menu can set
    /// (owner 2026-11-28: Pane ▸ Items ▸ List), else the kind itself.
    @ViewBuilder
    fileprivate func paneKindRow(_ kind: PaneSpec.Kind, _ switcher: PaneKindSwitcher) -> some View {
        let label = Label(kind.title, systemImage: kind == switcher.currentKind ? "checkmark" : kind.icon)
        if let switchView = switcher.switchView, !kind.viewChoices.isEmpty {
            Menu {
                ForEach(kind.viewChoices) { view in
                    Button { switchView(kind, view.id) } label: { Label(view.title, systemImage: view.icon) }
                }
            } label: { label }
        } else {
            Button { switcher.switchKind(kind) } label: { label }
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
        case .font:
            if let fontStore {
                Menu("Font") {
                    Button("Automatic") { Task { await fontStore.choose(nil, steps: windowSteps) } }
                    ForEach(BundledFonts.shared.familyNames, id: \.self) { name in
                        Button {
                            Task { await fontStore.choose(name, steps: windowSteps) }
                        } label: {
                            if fontStore.family == name { Label(name, systemImage: "checkmark") } else { Text(name) }
                        }
                    }
                }
            }
        case .order:
            if let orderOptions { Menu("Order") { orderOptions } }
        }
    }
}
