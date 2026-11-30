import SwiftUI

/// The Pass menu on the Source's and the Reader's heads (#6670, `source.editor.pass-shown-is-picked`): which of
/// the page's passes (a Kraken run, a model's read, an import) the page shows. Picking one shows its segments at
/// once without promoting it; promoting stays the way to set the default. Always shown where the page has a reading
/// (owner 2026-11-28), greyed "No Reading Yet" where it has none.
struct PassPickerMenu: View {
    let documentId: String?

    @Environment(SegmentService.self) private var segmentService: SegmentService?

    var body: some View {
        if let documentId, let segmentService {
            let store = SegmentStore.shared(for: segmentService)
            let passes = store.passes(documentId: documentId)
            if !PassChoice.showsMenu(passes) {
                Text("No Reading Yet")
                    .font(.caption)
                    .foregroundStyle(.tertiary)
                    .help("Reading: no pass has read this page yet. Run a recipe's Read step, or import a reading.")
            } else {
                let picked = store.pickedPassByDocument[documentId]
                Menu {
                    ForEach(PassChoice.items(passes: passes, pickedId: picked)) { item in
                        Button { store.pickPass(item.id, documentId: documentId) } label: {
                            if item.isShown {
                                Label(item.title, systemImage: "checkmark")
                            } else {
                                Text(item.title)
                            }
                        }
                    }
                    if picked != nil {
                        Divider()
                        Button("Show the Promoted Pass") { store.pickPass(nil, documentId: documentId) }
                    }
                } label: {
                    // Named, as the renditions menu names its rendition: an icon alone was missed (owner 2026-11-17).
                    let title = PassChoice.shownTitle(passes: passes, pickedId: picked) ?? "Pass"
                    Label(title, systemImage: "square.stack.3d.up")
                        .labelStyle(.titleAndIcon)
                        .font(.caption)
                        .foregroundStyle(.secondary)
                }
                .paneBarMenuStyle()
                .fixedSize()
                .help("""
                    Reading: which pass of this page's segments and text is shown -- an import, a Kraken run, a model's \
                    read. Picking one shows it without promoting it.
                    """)
                .accessibilityLabel("Pass shown")
                .accessibilityIdentifier("paneHeadPassMenu")
            }
        }
    }
}

// No SegmentService in the environment: the menu is shown only when a page has a choice of passes, so it renders empty.
#Preview("Pass picker menu, no passes") {
    PassPickerMenu(documentId: nil)
        .padding()
}
