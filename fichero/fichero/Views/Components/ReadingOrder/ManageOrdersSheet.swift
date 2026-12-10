import SwiftUI

/// Manage Orders… (`source.editor.orders.managed-in-one-sheet`, #7109): the ONE place a page's orders are renamed,
/// duplicated, deleted, defaulted and reordered, and its flow continuations followed, re-pointed and removed.
/// Every verb is one audited action through `AuditedAction` (so one ⌘Z); the rules are `ManageOrdersModel`'s.
struct ManageOrdersSheet: View {
    let documentId: String
    let store: ReadingOrderStore

    @Environment(\.dismiss) private var dismiss
    @Environment(ReadingOrderService.self) private var service: ReadingOrderService?
    @Environment(SegmentService.self) private var segmentService: SegmentService?
    @Environment(ActionStore.self) private var actionStore: ActionStore?
    @Environment(WindowState.self) private var windowState: WindowState?
    @Environment(WindowSteps.self) private var windowSteps: WindowSteps?
    @State private var model = ManageOrdersModel(orders: [])
    @State private var selection: String?
    /// The name being typed in a row, by order id; absent while the row shows its own name.
    @State private var drafts: [String: String] = [:]
    /// The segments each flow holds, so Change Target… offers only the page's others.
    @State private var held: [String: Set<String>] = [:]
    @State private var note: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("Manage Orders").font(.headline)
            List(selection: $selection) {
                ForEach(model.rows) { row in orderRow(row) }
                    .onMove { offsets, destination in
                        let moved = model.reorder(documentId: documentId, from: offsets, to: destination)
                        Task { await run("reading_order.reorder", "Reorder Orders", moved) }
                    }
            }
            .frame(minHeight: 150)
            .accessibilityIdentifier("manageOrdersList")
            buttons
            if let reason = model.deleteDisabledReason(selection), selection != nil {
                Text(reason).font(.caption).foregroundStyle(.secondary)
            }
            Divider()
            Text("Flows").font(.headline)
            flowRows
            if let note { Text(note).font(.caption).foregroundStyle(.red) }
            HStack {
                Spacer()
                Button("Done") { dismiss() }.keyboardShortcut(.defaultAction)
            }
        }
        .padding(16)
        .frame(minWidth: 520, minHeight: 420)
        .accessibilityIdentifier("manageOrdersSheet")
        .task(id: documentId) { await load() }
    }

    private func orderRow(_ row: ManageOrdersModel.Row) -> some View {
        HStack {
            if row.nameEditable {
                TextField("Name", text: Binding(get: { drafts[row.id] ?? row.name }, set: { drafts[row.id] = $0 }))
                    .textFieldStyle(.plain)
                    .accessibilityIdentifier("manageOrderName-\(row.name)")
                    .onSubmit { commitRename(row) }
                    #if os(macOS)
                    .onExitCommand { drafts[row.id] = nil }
                    #endif
            } else {
                Text(row.name)
                    .help("The as-written order keeps its name: the engine finds the page's own order by it")
            }
            Spacer()
            Text(row.origin).foregroundStyle(.secondary)
            Text("\(row.count)").monospacedDigit().foregroundStyle(.secondary)
            if row.isDefault {
                Text("Default").font(.caption).padding(.horizontal, 6)
                    .background(.quaternary, in: Capsule())
            }
        }
        .tag(row.id)
    }

    private var buttons: some View {
        HStack {
            Menu("+") {
                Button("New Empty Order") { Task { await makeEmpty() } }
                if let chosen = model.orders.first(where: { $0.id == selection }) {
                    Button("New From “\(chosen.name)”") { Task { await duplicate() } }
                }
            }
            .fixedSize()
            .accessibilityLabel("New Order")
            .accessibilityIdentifier("manageOrdersNew")
            Button("Duplicate") { Task { await duplicate() } }.disabled(selection == nil)
            Button("Delete") {
                if let id = selection { Task { await run("reading_order.delete", "Delete Order", ["order_id": id]) } }
            }
            .disabled(model.deleteDisabledReason(selection) != nil)
            Button("Move Up") { move(-1) }.disabled(!canMove(-1))
            Button("Move Down") { move(1) }.disabled(!canMove(1))
            Button("Set as Default") {
                if let id = selection {
                    model = model.settingDefault(id)
                    Task { await run("reading_order.set_default", "Set as Default", ["order_id": id]) }
                }
            }
            .disabled(selection == nil)
        }
    }

    @ViewBuilder
    private var flowRows: some View {
        if model.flows.continuations.isEmpty {
            Text("No flow leaves or arrives on this page").foregroundStyle(.secondary)
        }
        ForEach(model.flows.continuations) { crossing in
            HStack {
                Text(crossing.sentence)
                Text("(\(crossing.orderName))").foregroundStyle(.secondary)
                Spacer()
                Button("Follow") { follow(crossing) }
                changeTarget(crossing)
                Button("Remove") {
                    Task {
                        await run("reading_order.flow_remove", "Remove Flow Continuation",
                                  ["order_id": crossing.orderId, "entry_id": crossing.entryId])
                    }
                }
            }
        }
        if let withheld = SegmentsGathered.withheldNote(model.flows.withheld) {
            Text(withheld).foregroundStyle(.secondary)
        }
    }

    /// Change Target…: for a crossing arriving here, this page's segments the flow does not hold; for one leaving
    /// here, disabled with where to go.
    @ViewBuilder
    private func changeTarget(_ crossing: ManageOrdersModel.Continuation) -> some View {
        if let reason = crossing.changeTargetReason {
            Button("Change Target…") {}.disabled(true).help(reason)
        } else {
            Menu("Change Target…") {
                ForEach(candidates(for: crossing), id: \.id) { candidate in
                    Button(candidate.label) {
                        Task {
                            await run("reading_order.flow_update", "Change Flow Target",
                                      ["order_id": crossing.orderId, "entry_id": crossing.entryId, "segment_id": candidate.id])
                        }
                    }
                }
            }
            .fixedSize()
        }
    }

    private func candidates(for crossing: ManageOrdersModel.Continuation) -> [(id: String, label: String)] {
        guard let segmentService else { return [] }
        let page = SegmentStore.shared(for: segmentService).segments(documentId: documentId)
            .filter { !$0.provisional }
            .sorted { ($0.boxIndex ?? .max, $0.id) < ($1.boxIndex ?? .max, $1.id) }
        var counts: [String: Int] = [:]
        return page.compactMap { segment in
            counts[segment.kind, default: 0] += 1
            guard !(held[crossing.orderId] ?? []).contains(segment.id) else { return nil }
            return (segment.id, ManageOrdersModel.Continuation.label(kind: segment.kind, number: counts[segment.kind] ?? 0))
        }
    }

    /// Follow: open the other page of the crossing and select its segment there.
    private func follow(_ crossing: ManageOrdersModel.Continuation) {
        let page = crossing.outgoing ? crossing.toPageId : crossing.fromPageId
        let segment = crossing.outgoing ? crossing.toSegmentId : crossing.fromSegmentId
        windowState?.pendingSegmentSelection = .init(documentId: page, segmentId: segment)
        NotificationCenter.default.post(name: .sidebarRevealDocument, object: nil, userInfo: ["documentId": page])
        dismiss()
    }

    private func canMove(_ step: Int) -> Bool {
        selection.map { model.moving($0, by: step, documentId: documentId) != nil } ?? false
    }

    /// Move Up / Move Down: the keyboard path to the same `reading_order.reorder` a drag sends.
    private func move(_ step: Int) {
        guard let id = selection, let moved = model.moving(id, by: step, documentId: documentId) else { return }
        Task { await run("reading_order.reorder", "Reorder Orders", moved) }
    }

    private func commitRename(_ row: ManageOrdersModel.Row) {
        guard let typed = drafts[row.id] else { return }
        drafts[row.id] = nil
        guard let params = model.renameParams(row.id, to: typed) else { return }
        Task { await run("reading_order.rename", "Rename Order", params) }
    }

    private func duplicate() async {
        guard let id = selection else { return }
        await run("reading_order.duplicate", "Duplicate Order", ["order_id": id])
    }

    private func makeEmpty() async {
        guard let passId = model.orders.first(where: { $0.id == selection })?.passId ?? store.workingPassId else {
            note = "This page has no pass to make an order over."
            return
        }
        let request = ReadingOrderCreateRequest(
            documentId: documentId, passId: passId, name: model.freshName("New Order"), kind: "imposed", seedFromPass: false
        )
        await run("reading_order.create", "New Order", request)
    }

    /// One audited action, then the lists are re-read; the engine's refusal is shown in its words.
    private func run<Params: Encodable>(_ name: String, _ title: String, _ params: Params) async {
        guard let actionsService = actionStore?.actionsService else { return }
        do {
            try await AuditedAction.run(
                name, params: params, actionName: title, actionsService: actionsService, steps: windowSteps,
                afterChange: { await load() }
            )
            note = nil
        } catch {
            note = error.localizedDescription
            await load()
        }
    }

    private func load() async {
        guard let service else { return }
        model = await ManageOrdersModel.load(service: service, store: store, documentId: documentId)
        for orderId in Set(model.flows.continuations.map(\.orderId)) {
            let entries = (try? await service.entries(orderId: orderId, parentEntryId: nil)) ?? []
            held[orderId] = Set(entries.map(\.segmentId))
        }
    }
}

#if DEBUG
#Preview("Manage Orders") {
    ManageOrdersSheet(documentId: "page-1", store: ReadingOrderStore(transport: PreviewOrderTransport()))
        .frame(width: 520, height: 420)
}
#endif
