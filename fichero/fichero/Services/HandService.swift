import FicheroAPIClient
import Foundation

/// The project's hands and a segment's attributions (#5161; `source.hand.*`), through the generated
/// client. Reads only: every write is an audited action (`hand.create`, `hand.attribute`,
/// `hand.unattribute`) sent through `ActionsService.invokeAction` by `AuditedAction`.
@MainActor
struct HandService {
    let client: FicheroClient

    /// Every hand in the project, withdrawn ones left out.
    func hands() async throws -> [InspectorHands.ListedHand] {
        let response = try await client.api.listHandsApiHandsGet()
        switch response {
        case .ok(let okResponse):
            // The schema lets `id` be absent (the engine fills it by default); a row without one
            // could not be attributed to, so it is not offered.
            return try okResponse.body.json.items.filter { $0.deletedAt == nil }.compactMap { hand in
                hand.id.map {
                    InspectorHands.ListedHand(id: $0, label: hand.label, scribe: hand.scribe, date: hand.date, style: hand.style)
                }
            }
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// Every live attribution of one segment: which hand, how sure, who judged it, and whether the
    /// FILE said so (an imported `<handShift>`).
    func attributions(segmentId: String) async throws -> [InspectorHands.Attribution] {
        let response = try await client.api.handsOfSegmentApiHandsSegmentSegmentIdGet(path: .init(segmentId: segmentId))
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.items.filter { $0.withdrawnAt == nil }.compactMap { attribution in
                attribution.id.map {
                    InspectorHands.Attribution(
                        id: $0, handId: attribution.handId, certainty: attribution.certainty,
                        judgedBy: attribution.createdBy, fromFile: attribution.source
                    )
                }
            }
        case .unprocessableContent:
            return []
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// The attributions of many segments, at most `limit` reads in flight at once; a segment whose read fails has none.
    func attributions(segmentIds: [String], limit: Int = 8) async -> [String: [InspectorHands.Attribution]] {
        var found: [String: [InspectorHands.Attribution]] = [:]
        await withTaskGroup(of: (String, [InspectorHands.Attribution]).self) { group in
            var next = segmentIds.makeIterator()
            func start() {
                guard let id = next.next() else { return }
                group.addTask { (id, (try? await self.attributions(segmentId: id)) ?? []) }
            }
            for _ in 0..<min(limit, segmentIds.count) { start() }
            while let (id, items) = await group.next() {
                found[id] = items
                start()
            }
        }
        return found
    }

    /// Everything attributed to one hand across sources, that this reader may read, and how many
    /// were left out (#5180). The segment ids are what the Segments pane gathers (#4942).
    func everything(handId: String) async throws -> (attributions: [InspectorHands.Attribution], withheld: Int) {
        let response = try await client.api.everythingInAHandApiHandsHandIdAttributionsGet(path: .init(handId: handId))
        switch response {
        case .ok(let okResponse):
            let body = try okResponse.body.json
            let attributions: [InspectorHands.Attribution] = body.items.filter { $0.withdrawnAt == nil }.compactMap { item in
                item.id.map {
                    InspectorHands.Attribution(
                        id: $0, handId: item.handId, certainty: item.certainty, judgedBy: item.createdBy,
                        fromFile: item.source, segmentId: item.segmentId
                    )
                }
            }
            return (attributions, body.withheld ?? 0)
        case .unprocessableContent:
            return ([], 0)
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }
}
