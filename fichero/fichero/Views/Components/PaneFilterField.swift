import SwiftUI

/// The one Filter control of every bottom bar (`panes.chrome.one-filter-pattern`, owner 2026-11-13): a rounded field
/// with the filter icon and its chevron inside it, opening the pane's filter menu (what the list shows), then the text,
/// then a clear button while there is text. Never a second row, never the search loupe, never a separate button.
struct PaneFilterField<MenuContent: View>: View {
    @Binding var text: String
    var prompt = "Filter"
    var accessibilityID = "paneFilterField"
    /// ⌘F's target, where the pane has one (the Items list's `filterFieldFocused`).
    var focus: FocusState<Bool>.Binding?
    @ViewBuilder var menu: () -> MenuContent

    /// The filter icon every bar shows, Xcode's navigator filter.
    static var symbol: String { "line.3.horizontal.decrease.circle" }
    /// The field's one font, set here so no host's bar changes its size (#7102).
    static var font: Font { .body }
    /// Whether the glyph opens a menu: a pane with no filter toggles shows the glyph alone, never an empty menu.
    static var hasMenu: Bool { MenuContent.self != EmptyView.self }

    /// One size for the Filter and Metadata controls of every bar: the Items bar's small text (owner 2026-11-27), so the
    /// sidebar, Reader, Source and inspector bars read the same whatever their host sets.
    static var controlSize: ControlSize { .small }

    @ViewBuilder
    private var field: some View {
        let plain = TextField(prompt, text: $text)
            .textFieldStyle(.plain)
            .accessibilityIdentifier(accessibilityID)
        if let focus {
            plain.focused(focus)
        } else {
            plain
        }
    }

    var body: some View {
        HStack(spacing: 4) {
            if Self.hasMenu {
                Menu {
                    menu()
                } label: {
                    HStack(spacing: 1) {
                        Image(systemName: Self.symbol)
                        Image(systemName: "chevron.down").font(.caption2.weight(.semibold)).imageScale(.small)
                    }
                    .foregroundStyle(.secondary)
                }
                .menuStyle(.button)
                .buttonStyle(.plain)
                .menuIndicator(.hidden)
                .fixedSize()
                .help("What this list shows")
                .accessibilityLabel("Filter options")
            } else {
                Image(systemName: Self.symbol)
                    .foregroundStyle(.secondary)
                    .accessibilityHidden(true)
            }
            field
            if !text.isEmpty {
                Button {
                    text = ""
                } label: {
                    Image(systemName: "xmark.circle.fill").foregroundStyle(.secondary)
                }
                .buttonStyle(.plain)
                .help("Clear filter")
                .accessibilityLabel("Clear filter")
            }
        }
        .font(Self.font)
        .padding(.horizontal, 6)
        .padding(.vertical, 2)
        .background(.fill.tertiary, in: RoundedRectangle(cornerRadius: 6))
        .controlSize(Self.controlSize)
    }
}

extension PaneFilterField where MenuContent == EmptyView {
    /// The field for a pane with no filter toggles: the glyph, the text and the clear button.
    init(text: Binding<String>, prompt: String = "Filter", accessibilityID: String = "paneFilterField",
         focus: FocusState<Bool>.Binding? = nil) {
        self.init(text: text, prompt: prompt, accessibilityID: accessibilityID, focus: focus) { EmptyView() }
    }
}

/// The one Metadata button of every bottom bar (`panes.chrome.one-filter-pattern`): what each row shows about an item.
/// Present in every bar; its menu may be empty where a view has nothing to show yet.
struct PaneMetadataButton<MenuContent: View>: View {
    /// The tooltip: what this bar's Metadata chooses.
    var help: LocalizedStringKey = "Metadata: what each row shows"
    @ViewBuilder var menu: () -> MenuContent

    /// The Metadata icon every bar shows (the Items bar's row-attributes menu already used it).
    static var symbol: String { "switch.2" }

    var body: some View {
        Menu {
            menu()
        } label: {
            Image(systemName: Self.symbol)
        }
        .menuStyle(.button)
        .paneBarButtonStyle()
        .menuIndicator(.hidden)
        .fixedSize()
        .help(help)
        .accessibilityLabel("Metadata")
        .controlSize(PaneFilterField<EmptyView>.controlSize)
    }
}

#Preview("Filter field and Metadata") {
    @Previewable @State var text = ""
    HStack {
        PaneMetadataButton { Toggle("Item count", isOn: .constant(true)) }
        PaneFilterField(text: $text) { Toggle("Entities and Claims", isOn: .constant(true)) }
    }
    .padding()
    .frame(width: 320)
}
