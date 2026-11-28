import SwiftUI

/// The order menu's state, shared by the list's picker (which holds its dialogs and does the work) and a pane head's
/// Pane Options ▸ Order ▸ (`panes.head.one-menu-button`, #6741), so both menus are the same menu.
@MainActor
@Observable
final class ReadingOrderPickerModel {
    /// New Order… / New Flow… asked for, while its name is typed.
    var naming: ReadingOrderChoice.NewKind?
    var name = ""
    /// The pass a "Delete This Order…" asks to delete, while its confirmation shows.
    var confirmingPassDelete: String?
    /// Flows from earlier pages (or the project) this page could continue (#5160 residue).
    var flowsOnto = ReadingOrderChoice.FlowsOnto()
    /// A Continue a Flow Here chosen from a menu; the picker places the segments and clears it.
    var continuing: ReadingOrderChoice.ContinuableFlow?
}

/// The order menu's rows (#5160): the page's orders (this pass's, then other passes'), New Order…, New Flow…,
/// Continue a Flow Here ▸, Delete This Order…. One list for the list's own picker and the pane menu's Order ▸.
struct ReadingOrderMenuItems: View {
    let documentId: String
    let store: ReadingOrderStore
    let model: ReadingOrderPickerModel
    @Environment(SegmentService.self) private var segmentService: SegmentService?

    private var shown: ReadingOrderSummary? { store.orders.first { $0.id == store.orderId } }

    /// The working pass's orders, then the other passes', each titled with its pass (#6421).
    var sections: ReadingOrderChoice.PickerSections {
        ReadingOrderChoice.sections(
            store.orders, workingPassId: store.workingPassId,
            passes: segmentService.map { SegmentStore.shared(for: $0).passes(documentId: documentId) } ?? []
        )
    }

    var body: some View {
        let sections = sections
        ForEach(sections.thisPass) { orderButton($0) }
        if !sections.otherPasses.isEmpty {
            Section("From other passes") {
                ForEach(sections.otherPasses) { orderButton($0) }
            }
        }
        Divider()
        Button("New Order…") { model.name = ""; model.naming = .named }
        Button("New Flow…") { model.name = ""; model.naming = .flow }
        Divider()
        Menu("Continue a Flow Here") {
            if model.flowsOnto.flows.isEmpty {
                Text("No flow ends before this page").foregroundStyle(.secondary)
            }
            ForEach(model.flowsOnto.flows) { candidate in
                Button(candidate.title) { model.continuing = candidate }
            }
            if let withheld = SegmentsGathered.withheldNote(model.flowsOnto.withheld) {
                Text(withheld).foregroundStyle(.secondary)
            }
        }
        if let passId = ReadingOrderChoice.deletablePass(shown) {
            Divider()
            Button("Delete This Order…", role: .destructive) { model.confirmingPassDelete = passId }
        }
    }

    private func orderButton(_ item: ReadingOrderChoice.PickerItem) -> some View {
        Button { Task { try? await store.choose(item.id) } } label: {
            if item.id == store.orderId {
                Label(item.title, systemImage: "checkmark")
            } else {
                Text(item.title)
            }
        }
    }
}
