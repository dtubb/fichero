import SwiftUI

/// The Outline's "Orders and Flows" rows (`source.editor.orders.outline-lists-orders-and-flows-read-only`, #7109):
/// the page's orders (name, origin, the Default badge) and its flow continuations, read-only, with Manage… beside the
/// heading. The rows are `ManageOrdersModel.outlineLines`, the sheet's own; no verb is on them.
struct OrdersAndFlowsOutlineView: View {
    let documentId: String

    @Environment(ReadingOrderService.self) private var service: ReadingOrderService?
    @State private var store: ReadingOrderStore?
    @State private var model = ManageOrdersModel(orders: [])
    @State private var managing = false

    var body: some View {
        if let service, !model.outlineLines.isEmpty || store != nil {
            VStack(alignment: .leading, spacing: 2) {
                HStack {
                    Text("Orders and Flows").font(.headline)
                    Spacer()
                    Button("Manage…") { managing = true }.buttonStyle(.link)
                }
                ForEach(model.outlineLines, id: \.self) { line in
                    Text(line).font(.caption).foregroundStyle(.secondary).lineLimit(1)
                }
            }
            .padding(8)
            .task(id: documentId) { await load(service) }
            .sheet(isPresented: $managing, onDismiss: { Task { await load(service) } }, content: {
                if let store { ManageOrdersSheet(documentId: documentId, store: store) }
            })
        }
    }

    private func load(_ service: ReadingOrderService) async {
        let store = store ?? ReadingOrderStore(transport: service)
        self.store = store
        try? await store.load(documentId: documentId)
        model.orders = store.orders
        model.flows = (try? await service.flowContinuations(documentId: documentId)) ?? ManageOrdersModel.Flows()
    }
}
