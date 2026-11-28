import Foundation

/// The rules of the Manage Orders sheet (`source.editor.orders.managed-in-one-sheet`,
/// `source.editor.orders.flows-listed-changed-and-removed`, #7109). Pure: the sheet and the Inspector's Outline
/// rows read it, and the audited `reading_order.*` / `reading_order.flow_*` actions it names are sent by the views.
struct ManageOrdersModel: Equatable {
    /// The page's orders in their own order, as the engine lists them.
    var orders: [ReadingOrderSummary]
    var flows = Flows()

    /// The name a pass's own order carries; the engine finds it by that name, so the sheet never edits it.
    static let asWrittenName = "as-written"

    struct Row: Equatable, Identifiable {
        let id: String
        let name: String
        /// "as written", "imported", "made by hand" or "by a step".
        let origin: String
        let count: Int
        let isDefault: Bool
        let nameEditable: Bool
    }

    /// One crossing of a flow between two pages (`GET /api/reading-orders/flows/document/{page}`).
    struct Continuation: Equatable, Identifiable {
        let orderId: String
        let orderName: String
        let outgoing: Bool
        let entryId: String
        let fromSegmentId: String
        let toSegmentId: String
        let fromPageId: String
        let toPageId: String
        let fromPageName: String
        let toPageName: String
        let fromLabel: String
        let toLabel: String
        var id: String { entryId }

        /// "Region 3 → continues on 3v, Region 1" leaving the page; "Region 1 ← continues from 3r, Region 3" arriving.
        var sentence: String {
            outgoing
                ? "\(fromLabel) → continues on \(toPageName), \(toLabel)"
                : "\(toLabel) ← continues from \(fromPageName), \(fromLabel)"
        }

        /// Why Change Target… is not offered, or nil: only a crossing that arrives on this page can be re-pointed here.
        var changeTargetReason: String? { outgoing ? "Open \(toPageName) to change where it arrives" : nil }
    }

    struct Flows: Equatable {
        var continuations: [Continuation] = []
        /// Crossings onto pages this reader may not read, left out and counted.
        var withheld = 0
    }

    /// `reading_order.reorder`'s params.
    struct Reorder: Encodable, Equatable {
        let documentId: String
        let orderIds: [String]

        func encode(to encoder: Encoder) throws {
            var container = encoder.container(keyedBy: AnyKey.self)
            try container.encode(documentId, forKey: AnyKey("document_id"))
            try container.encode(orderIds, forKey: AnyKey("order_ids"))
        }
    }

    // MARK: Rows

    static func origin(_ order: ReadingOrderSummary) -> String {
        if order.name == asWrittenName { return "as written" }
        switch order.provenanceKind {
        case "external_import": return "imported"
        case "workflow", "agent": return "by a step"
        default: return "made by hand"
        }
    }

    var rows: [Row] {
        orders.map {
            Row(id: $0.id, name: $0.name, origin: Self.origin($0), count: $0.entryCount, isDefault: $0.isDefault,
                nameEditable: $0.name != Self.asWrittenName)
        }
    }

    /// The Inspector's read-only Outline rows: each order with its origin and badge, then each continuation's sentence.
    var outlineLines: [String] {
        rows.map { "\($0.name) · \($0.origin)\($0.isDefault ? " · Default" : "")" } + flows.continuations.map(\.sentence)
    }

    // MARK: Verbs

    /// Why Delete is disabled for `id`, or nil when it can go.
    func deleteDisabledReason(_ id: String?) -> String? {
        guard let order = orders.first(where: { $0.id == id }) else { return "Select an order" }
        return order.name == Self.asWrittenName ? "The as-written order is the page's own order and cannot be deleted" : nil
    }

    /// The `reading_order.rename` params a committed edit sends, or nil when nothing changes: a blank name, the
    /// name it has, or the as-written order (Escape and these leave the old name).
    func renameParams(_ id: String, to name: String) -> [String: String]? {
        let wanted = name.trimmingCharacters(in: .whitespacesAndNewlines)
        guard let order = orders.first(where: { $0.id == id }), order.name != Self.asWrittenName,
              !wanted.isEmpty, wanted != order.name else { return nil }
        return ["order_id": id, "name": wanted]
    }

    /// `base`, or `base 2`, `base 3` … : the first name no order of the page has.
    func freshName(_ base: String) -> String {
        let taken = Set(orders.map { $0.name.lowercased() })
        var candidate = base
        var number = 2
        while taken.contains(candidate.lowercased()) {
            candidate = "\(base) \(number)"
            number += 1
        }
        return candidate
    }

    /// Set as Default as the sheet shows it at once: the row has the badge and no other row has.
    func settingDefault(_ id: String) -> ManageOrdersModel {
        var copy = self
        copy.orders = orders.map { order in
            var order = order
            order.isDefault = order.id == id
            return order
        }
        return copy
    }

    /// A drag of the rows at `offsets` to `destination` (the `List.onMove` pair): the new `reading_order.reorder`.
    func reorder(documentId: String, from offsets: IndexSet, to destination: Int) -> Reorder {
        var ids = orders.map(\.id)
        let moving = offsets.sorted().map { ids[$0] }
        let before = offsets.filter { $0 < destination }.count
        for index in offsets.sorted(by: >) { ids.remove(at: index) }
        ids.insert(contentsOf: moving, at: destination - before)
        return Reorder(documentId: documentId, orderIds: ids)
    }
}

private struct AnyKey: CodingKey {
    let stringValue: String
    var intValue: Int? { nil }
    init(_ value: String) { stringValue = value }
    init?(stringValue: String) { self.stringValue = stringValue }
    init?(intValue: Int) { return nil }
}
