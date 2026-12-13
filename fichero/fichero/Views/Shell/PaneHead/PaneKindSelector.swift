import SwiftUI

// MARK: - The head's far-left pane menu button (R3, #7103)

/// What a pane head knows about its pane: the KIND's name and icon, and the LENSES (views) within it. It draws the
/// head's far-left button, the pane's icon, its name and a chevron, which opens the pane menu (`PaneChromeMenu`).
///
/// The kind choice is that menu's Pane ▸ (#6741) and the lenses are its View As ▸ (#7103): a lens is meaningless
/// without its kind ("Map" is the reader's entity map here and the dataset's geo view there), so the views are
/// listed under the pane they belong to, never as a second switcher beside the button.
struct PaneKindSelector<Lens: Hashable & Identifiable>: View {
    let kindTitle: String
    let kindIcon: String
    /// This slot's own kind (#4880; the tick now lives in the pane menu's Pane ▸ —
    /// the row list already covers every real kind via `PaneSpec.Kind.
    /// selectableKinds`, so the control needs to know which one it IS to mark
    /// it).
    let currentKind: PaneSpec.Kind
    let lenses: [Lens]
    let lensTitle: (Lens) -> String
    let lensIcon: (Lens) -> String
    /// Optional section grouping (title, members) — the library's view menu
    /// keeps its browse/dataset/canvas sections (Daniel, 2026-08-23). Empty →
    /// one flat list.
    var lensSections: [(String, [Lens])] = []
    /// What the pane is actually SHOWING (Daniel, 2026-09-02: the reader head "never says WHAT is displayed —
    /// document content, or which artifact"). The lens TITLE is not always the answer: the Content lens can be
    /// pointed at a transcription, a translation or one named artifact. Said in the button's tooltip and VoiceOver
    /// value since #7103 took the view switcher off the head. nil = nothing more specific than the lens.
    var shownLabel: String?
    /// #6458: the lens title's forms; the full form (`tooltip`) is what the button's tooltip says. nil = the lens
    /// name plus `shownLabel`.
    var titleForms: PaneTitleForms?
    /// Extra rows appended to the LENS menu below a divider — the reader's
    /// "Showing" submenu of representations and artifacts (Daniel,
    /// 2026-09-02: the View menu "should gain a submenu listing the artifacts
    /// available for the current document"). `AnyView` deliberately: a fourth
    /// generic parameter on this type multiplies into every head that
    /// composes it, which is the #4331 stall class.
    var extraLensMenu: (() -> AnyView)?
    @Binding var lens: Lens

    /// The split, pin and close of the head this sits in (`PaneHead` sets it).
    @Environment(\.paneMenuContext) private var menuContext

    /// The head's far left (#7103): ONE button, the pane's icon, its name and a chevron, opening the pane menu. The
    /// views this type lists are that menu's View As ▸; there is no separate view switcher beside it.
    var body: some View {
        BodyCount.tick("PaneKindSelector")
        return PaneChromeMenu(
            title: kindTitle, icon: kindIcon, shown: shownDescription, viewAs: viewAsMenu, viewTitle: lensTitle(lens),
            splitActions: menuContext.splitActions, isPinned: menuContext.isPinned,
            closeTitle: menuContext.closeTitle, onClose: menuContext.onClose
        )
    }

    /// The view on screen and, when the pane says more, what it shows (the reading, the artifact): for the tooltip.
    private var shownDescription: String {
        titleForms?.tooltip ?? shownLabel.map { "\(lensTitle(lens)), \($0)" } ?? lensTitle(lens)
    }

    /// One lens row: icon, title, and a trailing tick on the current lens
    /// (#4880) — shared by the sectioned lens menu below.
    private func lensRow(_ option: Lens) -> some View {
        Label {
            HStack(spacing: 4) {
                Text(lensTitle(option))
                if option == lens {
                    Image(systemName: "checkmark")
                }
            }
        } icon: {
            Image(systemName: lensIcon(option))
        }
    }

    /// The rows of the view menu, shared by the head's chooser and the pane menu's View As ▸.
    @ViewBuilder
    private var lensMenuItems: some View {
        if lensSections.isEmpty {
            Picker("View", selection: $lens) {
                ForEach(lenses) { option in
                    Label(lensTitle(option), systemImage: lensIcon(option)).tag(option)
                }
            }
            .pickerStyle(.inline)
        } else {
            // Plain checkmarked Buttons, not inline Pickers: each
            // inline Picker drew its OWN separator chrome inside the
            // section, so every group rendered with a stray line
            // under its header (Daniel, 2026-08-29: "a line between
            // each group — weird").
            ForEach(Array(lensSections.enumerated()), id: \.offset) { _, section in
                Section(section.0) {
                    ForEach(section.1) { option in
                        Button {
                            lens = option
                        } label: {
                            // Icon AND tick together (#4880: "every
                            // row with its icon, a tick on the
                            // current view") — the checkmark no
                            // longer replaces the row's own glyph.
                            lensRow(option)
                        }
                    }
                }
            }
        }
        // The pane's own extra rows — the reader's "Showing" submenu
        // of representations and artifacts. Below a divider, so the
        // lens list above stays the same list it always was.
        if let extraLensMenu {
            Divider()
            extraLensMenu()
        }
    }
}

/// A head's view chooser that hands its view list to the pane menu as View As ▸ (`panes.head.one-menu-button`).
@MainActor
protocol PaneViewChooser {
    var viewAsMenu: AnyView { get }
    /// The title of the view on screen, for "Kind > View" and the tick in Pane ▸.
    var currentViewTitle: String { get }
}

extension PaneKindSelector: PaneViewChooser {
    var viewAsMenu: AnyView { AnyView(Menu("View As") { lensMenuItems }) }
    var currentViewTitle: String { lensTitle(lens) }
}
