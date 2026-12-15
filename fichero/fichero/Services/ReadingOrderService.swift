import FicheroAPIClient
import Foundation
import Observation

/// Reading orders through the generated client (`source.editor.reorder`, ruled 2026-09-27, Q5).
/// A plain transport wrapper, like `SegmentService`: no cache -- `ReadingOrderStore` owns the state.
@MainActor
@Observable
final class ReadingOrderService: ReadingOrderTransport {
    let client: FicheroClient

    init(ficheroClient: FicheroClient) {
        self.client = ficheroClient
    }

    func orders(documentId: String) async throws -> [ReadingOrderSummary] {
        let response = try await client.api.listDocumentOrdersApiReadingOrdersDocumentDocumentIdGet(
            path: .init(documentId: documentId)
        )
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.orders.map {
                ReadingOrderSummary(
                    id: $0.id, name: $0.name, kind: $0.kind, passId: $0.passId, provenanceKind: $0.provenanceKind,
                    entryCount: $0.entryCount, isDefault: $0.isDefault ?? false
                )
            }
        case .unprocessableContent:
            throw ReadingOrderError.refused("Fichero Server refused the document id")
        case .undocumented(let status, _):
            throw ReadingOrderError.unexpected(status)
        }
    }

    /// One LEVEL of an order: the top with `parentEntryId` nil, else the entries under that one.
    func entries(orderId: String, parentEntryId: String?) async throws -> [ReadingOrderMove.Entry] {
        let response = try await client.api.listOrderEntriesApiReadingOrdersOrderIdEntriesGet(
            path: .init(orderId: orderId),
            query: .init(parentEntryId: parentEntryId)
        )
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.entries.map {
                ReadingOrderMove.Entry(
                    entryId: $0.id, segmentId: $0.segmentId, version: $0.version, parentEntryId: $0.parentEntryId
                )
            }
        case .unprocessableContent:
            throw ReadingOrderError.refused("Fichero Server refused the order id")
        case .undocumented(let status, _):
            throw ReadingOrderError.unexpected(status)
        }
    }

    /// The ONE reorder call, by drag or by key; answers the audit id ⌘Z inverts.
    func place(_ place: ReadingOrderMove.Place) async throws -> String? {
        let response = try await client.api.placeInReadingOrderApiReadingOrdersOrderIdPlacePost(
            path: .init(orderId: place.orderId),
            body: .json(.init(
                segmentId: place.segmentId,
                afterEntryId: place.afterEntryId,
                parentEntryId: place.parentEntryId,
                expectedVersion: place.expectedVersion
            ))
        )
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.auditId
        case .unprocessableContent:
            throw ReadingOrderError.refused("Fichero Server refused the move")
        case .undocumented(let status, _):
            // 409: somebody moved it first. Said, never retried with a fresh version, which would
            // overwrite their move with ours.
            throw status == 409 ? ReadingOrderError.movedMeanwhile : ReadingOrderError.unexpected(status)
        }
    }
}

extension ReadingOrderService {
    /// What reads before and after one segment IN ONE NAMED ORDER (`source.order.next-previous`,
    /// #5160). In a flow the next may be on another page.
    func neighbours(orderId: String, segmentId: String) async throws -> ReadingOrderChoice.Neighbours {
        let response = try await client.api.orderNeighboursApiReadingOrdersOrderIdNeighboursGet(
            path: .init(orderId: orderId), query: .init(segmentId: segmentId)
        )
        switch response {
        case .ok(let okResponse):
            let body = try okResponse.body.json
            return ReadingOrderChoice.Neighbours(previous: body.previousSegmentId, next: body.nextSegmentId)
        case .unprocessableContent:
            throw ReadingOrderError.refused("Fichero Server refused the segment")
        case .undocumented(let status, _):
            // 404: the segment is not in this order -- no neighbours to go to, said as a refusal.
            throw status == 404 ? ReadingOrderError.refused("this segment is not in the order") : ReadingOrderError.unexpected(status)
        }
    }
}

extension ReadingOrderService {
    /// The flows this page's segments could continue (`GET /api/reading-orders/flows/onto/{page}`):
    /// flows ending on an earlier page of its source, nearest first, then flows on a source it shares a
    /// project with. Flows on pages this reader may not read are counted, not listed.
    func flowsOnto(documentId: String) async throws -> ReadingOrderChoice.FlowsOnto {
        let response = try await client.api.flowsOntoPageApiReadingOrdersFlowsOntoDocumentIdGet(
            path: .init(documentId: documentId)
        )
        switch response {
        case .ok(let okResponse):
            let body = try okResponse.body.json
            return ReadingOrderChoice.FlowsOnto(
                flows: body.flows.map {
                    ReadingOrderChoice.ContinuableFlow(
                        order: ReadingOrderSummary(id: $0.order.id, name: $0.order.name, kind: $0.order.kind, passId: $0.order.passId),
                        lastPageId: $0.lastPageId, relation: $0.relation
                    )
                },
                withheld: body.withheld ?? 0
            )
        case .unprocessableContent:
            throw ReadingOrderError.refused("Fichero Server refused the page")
        case .undocumented(let status, _):
            throw ReadingOrderError.unexpected(status)
        }
    }

    /// One segment put at the END of an order (a flow continued onto this page); answers the audit id.
    func placeAtEnd(orderId: String, segmentId: String) async throws -> String? {
        let response = try await client.api.placeInReadingOrderApiReadingOrdersOrderIdPlacePost(
            path: .init(orderId: orderId), body: .json(.init(segmentId: segmentId, atEnd: true))
        )
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.auditId
        case .unprocessableContent:
            throw ReadingOrderError.refused("Fichero Server refused the place")
        case .undocumented(let status, _):
            throw status == 409 ? ReadingOrderError.movedMeanwhile : ReadingOrderError.unexpected(status)
        }
    }
}

enum ReadingOrderError: Error, Equatable {
    case refused(String)
    case movedMeanwhile
    case unexpected(Int)
}

struct ReadingOrderSummary: Equatable, Identifiable {
    let id: String
    let name: String
    let kind: String
    /// The pass it orders; a new order is made over the same one (#5160).
    var passId: String?
    /// Who made it (`external_import`: the file's own order), so the picker can say where it came from (#5216).
    var provenanceKind: String?
    /// How many entries it holds, for the Manage Orders sheet.
    var entryCount = 0
    /// The page's one default order (the engine names it, `source.editor.orders.managed-in-one-sheet`).
    var isDefault = false
}

/// What the store needs from the engine -- a protocol so the store is tested without one.
@MainActor
protocol ReadingOrderTransport {
    func orders(documentId: String) async throws -> [ReadingOrderSummary]
    func entries(orderId: String, parentEntryId: String?) async throws -> [ReadingOrderMove.Entry]
    func place(_ place: ReadingOrderMove.Place) async throws -> String?
}

extension ReadingOrderService {
    /// The crossings of flows that leave this page or arrive on it
    /// (`GET /api/reading-orders/flows/document/{page}`); crossings onto pages this reader may not read are counted.
    func flowContinuations(documentId: String) async throws -> ManageOrdersModel.Flows {
        let response = try await client.api.flowContinuationsApiReadingOrdersFlowsDocumentDocumentIdGet(
            path: .init(documentId: documentId)
        )
        switch response {
        case .ok(let okResponse):
            let body = try okResponse.body.json
            return ManageOrdersModel.Flows(
                continuations: body.continuations.map {
                    ManageOrdersModel.Continuation(
                        orderId: $0.orderId, orderName: $0.orderName, outgoing: $0.direction == .outgoing,
                        entryId: $0.entryId, fromSegmentId: $0.fromSegmentId, toSegmentId: $0.toSegmentId,
                        fromPageId: $0.fromPageId, toPageId: $0.toPageId,
                        fromPageName: $0.fromPageName, toPageName: $0.toPageName,
                        fromKind: $0.fromKind, fromNumber: $0.fromNumber, toKind: $0.toKind, toNumber: $0.toNumber
                    )
                },
                withheld: body.withheld ?? 0
            )
        case .notFound:
            throw ReadingOrderError.refused("the page was not found")
        case .unprocessableContent:
            throw ReadingOrderError.refused("the engine refused the page")
        case .undocumented(let status, _):
            throw ReadingOrderError.unexpected(status)
        }
    }
}
