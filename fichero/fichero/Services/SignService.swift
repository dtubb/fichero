import FicheroAPIClient
import Foundation

/// The project's declared signs, one sign's uses, and a segment's letterform (`source.sign.*`,
/// `source.letterform.*`), through the generated client. Reads only.
@MainActor
struct SignService {
    let client: FicheroClient

    /// The project's sign list, withdrawn signs left out.
    func signs() async throws -> [InspectorSigns.Sign] {
        let response = try await client.api.listSignsApiSignsGet()
        switch response {
        case .ok(let okResponse):
            // A row without an id (the schema lets it be absent) could not be named; it is not shown.
            return try okResponse.body.json.items.filter { $0.deletedAt == nil }.compactMap { sign in
                sign.id.map {
                    InspectorSigns.Sign(
                        id: $0, name: sign.name, pictureSegmentId: sign.pictureSegmentId, codePoint: sign.codePoint,
                        listReferences: (sign.listReferences ?? []).compactMap(Self.listReference),
                        variantOf: sign.variantOf, variant: sign.variant
                    )
                }
            }
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw SegmentServiceError.serverError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// How many times the project uses one sign, across every live reading.
    func totalUses(signId: String) async throws -> Int {
        let response = try await client.api.listSignInstancesApiSignsSignIdInstancesGet(path: .init(signId: signId))
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.total
        case .unprocessableContent:
            return 0
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// Every use of one sign that this reader may read, and how many were left out (#5180) -- what
    /// "Every Instance" gathers in the Segments pane (#4942).
    func instances(signId: String) async throws -> (uses: [SegmentsGathered.SignUse], withheld: Int) {
        let response = try await client.api.listSignInstancesApiSignsSignIdInstancesGet(path: .init(signId: signId))
        switch response {
        case .ok(let okResponse):
            let body = try okResponse.body.json
            let uses = body.items.map {
                SegmentsGathered.SignUse(
                    representationId: $0.representationId, segmentId: $0.segmentId, documentId: $0.documentId, count: $0.count
                )
            }
            return (uses, body.withheld ?? 0)
        case .unprocessableContent:
            return ([], 0)
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// How often each sign occurs in the lines of these pages, most frequent first, and the pages this reader
    /// may not read (#5180) -- the sign-sequence counts (`decipher.seq.counts`, #5333).
    func sequenceCounts(documentIds: [String]) async throws -> (counts: [(sign: String, frequency: Int)], withheld: Int) {
        let response = try await client.api.signCountsApiSignsSequencesCountsGet(
            query: .init(documentIds: documentIds)
        )
        switch response {
        case .ok(let okResponse):
            let body = try okResponse.body.json
            return (body.signs.map { (sign: $0.sign, frequency: $0.frequency) }, body.withheld ?? 0)
        case .unprocessableContent:
            return ([], 0)
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// Two signs compared by position and neighbours: contrastive, overlapping or complementary, or no verdict
    /// when either has too little data (`decipher.parts.distribution-test`, #5331).
    func distribution(documentIds: [String], formA: String, formB: String) async throws -> String? {
        let response = try await client.api.signDistributionApiSignsSequencesDistributionGet(
            query: .init(documentIds: documentIds, formA: formA, formB: formB)
        )
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.verdict
        case .unprocessableContent:
            return nil
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// The imported sign lists, by authority, without their entries (`decipher.list.several`, #5330).
    func signLists() async throws -> [Components.Schemas.SignListSummary] {
        let response = try await client.api.listSignListsApiSignsListsGet()
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.items
        case .unprocessableContent:
            throw SegmentServiceError.unexpectedResponse(422)
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// How many entries one imported list holds (`decipher.list.several`, #5330).
    func signListEntryCount(listId: String) async throws -> Int {
        let response = try await client.api.getSignListApiSignsListsListIdGet(path: .init(listId: listId))
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.entries.count
        case .unprocessableContent:
            throw SegmentServiceError.unexpectedResponse(422)
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// Import a published list from CSV; whether it was kept (`decipher.list.import`, #5330). The step is one ⌘Z on the window's
    /// UndoManager (`UndoableChange.register` files the audit row the engine answered): Undo removes the list again.
    func importSignList(
        name: String, authority: String, csv: String, undo: (any UndoSetEngine)? = nil, steps: WindowSteps? = nil
    ) async throws -> Bool {
        let response = try await client.api.importSignListApiSignsListsImportPost(
            body: .json(.init(name: name, authority: authority, csv: csv))
        )
        switch response {
        case .ok(let okResponse):
            let answer = try okResponse.body.json
            let auditIds = answer.auditId.map { $0.isEmpty ? [] : [$0] } ?? []
            UndoableChange.register(auditIds, named: "Import Sign List", service: undo, steps: steps)
            return answer.ok
        case .unprocessableContent:
            return false
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// The live description of one mark, and the project's allographs by id, to name it.
    func letterforms(segmentId: String) async throws -> [InspectorSigns.Letterform] {
        let response = try await client.api.descriptionOfSegmentApiLetterformsSegmentSegmentIdGet(
            path: .init(segmentId: segmentId)
        )
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.items.filter { $0.withdrawnAt == nil }.compactMap { form in
                form.id.map {
                    InspectorSigns.Letterform(
                        id: $0, character: form.character, allographId: form.allographId, handId: form.handId,
                        features: (form.features ?? []).map { (component: $0.component, feature: $0.feature) },
                        describedBy: form.createdBy
                    )
                }
            }
        case .unprocessableContent:
            return []
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    func allographNames() async throws -> [String: String] {
        let response = try await client.api.listAllographsApiLetterformsAllographsGet()
        switch response {
        case .ok(let okResponse):
            let pairs = try okResponse.body.json.items.compactMap { item in item.id.map { ($0, item.name) } }
            return Dictionary(pairs, uniquingKeysWith: { first, _ in first })
        case .unprocessableContent:
            return [:]
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// One `{authority, number}` from the sign's open list of list references.
    private static func listReference(
        _ item: Components.Schemas.DeclaredSign.ListReferencesPayloadPayload
    ) -> InspectorSigns.ListReference? {
        let fields = item.additionalProperties.value
        guard let authority = fields["authority"] as? String else { return nil }
        let number = fields["number"] as? String ?? (fields["number"] as? Int).map(String.init) ?? ""
        return InspectorSigns.ListReference(authority: authority, number: number)
    }

    /// How many marks there are and how many nobody has identified (`decipher.mark.before-sign`, #5329).
    func markCounts() async throws -> (total: Int, unidentified: Int) {
        let response = try await client.api.listMarksApiSignsMarksGet()
        switch response {
        case .ok(let okResponse):
            let body = try okResponse.body.json
            return (body.total, body.unidentified)
        case .unprocessableContent:
            throw SegmentServiceError.unexpectedResponse(422)
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// How many identifications one mark has (`decipher.identification.several`, #5329).
    func identificationCount(markId: String) async throws -> Int {
        let response = try await client.api.markIdentificationsApiSignsMarksMarkIdIdentificationsGet(path: .init(markId: markId))
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.items.count
        case .unprocessableContent:
            throw SegmentServiceError.unexpectedResponse(422)
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// Whether a mark has a counting identification (`decipher.identification.counting`, #5329).
    func hasCountingIdentification(markId: String) async throws -> Bool {
        let response = try await client.api.markCountingApiSignsMarksMarkIdCountingGet(path: .init(markId: markId))
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.identification != nil
        case .unprocessableContent:
            throw SegmentServiceError.unexpectedResponse(422)
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// The text derived from a line's identified marks (`decipher.text.derived-from-identifications`, #5329).
    func derivedLineText(segmentId: String) async throws -> String {
        let response = try await client.api.lineTextApiSignsMarksLinesSegmentIdTextGet(path: .init(segmentId: segmentId))
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.text
        case .unprocessableContent:
            throw SegmentServiceError.unexpectedResponse(422)
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }

    /// The signs most disputed in a campaign, most-disputed first (`campaign.annotation.agreement`, #5329).
    func mostDisputedSigns(campaignId: String) async throws -> [String] {
        let response = try await client.api.campaignAgreementApiSignsCampaignsCampaignIdAgreementGet(path: .init(campaignId: campaignId))
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.mostDisputed.map(\.sign)
        case .unprocessableContent:
            throw SegmentServiceError.unexpectedResponse(422)
        case .undocumented(let statusCode, let payload):
            throw await SegmentServiceError.refused(statusCode, payload)
        }
    }
}
