import FicheroAPIClient
import Foundation
import Observation
import OpenAPIRuntime
import OSLog

extension EntityService {
    // MARK: - Claims, entities, registries, and multilingual wiring (#1424)

    func getClaimLink(_ linkId: String) async throws -> Components.Schemas.KnowledgeClaimLink {
        let response = try await client.api.getClaimLinkApiClaimLinksLinkIdGet(path: .init(linkId: linkId))
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    func updateClaimLink(
        _ linkId: String,
        patch: Components.Schemas.ClaimLinkUpdateRequest
    ) async throws -> Components.Schemas.KnowledgeClaimLink {
        let response = try await client.api.updateClaimLinkApiClaimLinksLinkIdPatch(
            path: .init(linkId: linkId),
            body: .json(patch)
        )
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    @discardableResult
    func deleteClaimLink(_ linkId: String) async throws -> Components.Schemas.ClaimLinkDeletedResponse {
        let response = try await client.api.deleteClaimLinkApiClaimLinksLinkIdDelete(path: .init(linkId: linkId))
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    func assignClaimTimePeriod(
        _ request: Components.Schemas.ClaimAssignTimePeriodRequest
    ) async throws -> Components.Schemas.ClaimAssignTimePeriodResponse {
        let response = try await client.api.assignTimePeriodApiClaimsAssignTimePeriodPost(body: .json(request))
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    func unreviewedClaimsQueue(
        limit: Int = 100,
        offset: Int = 0
    ) async throws -> Components.Schemas.QueueListResponse {
        let response = try await client.api.getUnreviewedQueueApiClaimsQueuesUnreviewedGet(
            query: .init(limit: limit, offset: offset)
        )
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    func shortlistedClaimsQueue(
        limit: Int = 100,
        offset: Int = 0
    ) async throws -> Components.Schemas.QueueListResponse {
        let response = try await client.api.getShortlistedQueueApiClaimsQueuesShortlistedGet(
            query: .init(limit: limit, offset: offset)
        )
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    func curatedClaimsQueue(
        limit: Int = 100,
        offset: Int = 0
    ) async throws -> Components.Schemas.QueueListResponse {
        let response = try await client.api.getCuratedQueueApiClaimsQueuesCuratedGet(
            query: .init(limit: limit, offset: offset)
        )
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    func rejectedClaimsQueue(
        limit: Int = 100,
        offset: Int = 0
    ) async throws -> Components.Schemas.QueueListResponse {
        let response = try await client.api.getRejectedQueueApiClaimsQueuesRejectedGet(
            query: .init(limit: limit, offset: offset)
        )
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    func resolveClaimSource(claimId: String) async throws -> Components.Schemas.ClaimSourceResolveResponse {
        let response = try await client.api.resolveClaimSourceApiClaimsResolveSourcePost(
            body: .json(.init(claimId: claimId))
        )
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    func relatedClaims(
        claimId: String,
        relationType: Components.Schemas.ClaimRelationType? = nil
    ) async throws -> Components.Schemas.ClaimListResponse {
        let response = try await client.api.getRelatedClaimsApiClaimsClaimIdRelatedGet(
            path: .init(claimId: claimId),
            query: .init(relationType: relationType)
        )
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    func listClassifications(
        dimension: Components.Schemas.ClassificationDimension? = nil
    ) async throws -> Components.Schemas.ClassificationListResponse {
        let response = try await client.api.listValuesApiClassificationsGet(query: .init(dimension: dimension))
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    func createClassification(
        _ body: Components.Schemas.ClassificationCreateRequest
    ) async throws -> Components.Schemas.ClassificationValue {
        let response = try await client.api.createValueApiClassificationsPost(body: .json(body))
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    func patchClassification(
        _ valueId: String,
        patch: Components.Schemas.ClassificationPatchRequest
    ) async throws -> Components.Schemas.ClassificationValue {
        let response = try await client.api.patchValueApiClassificationsValueIdPatch(
            path: .init(valueId: valueId),
            body: .json(patch)
        )
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    func deleteClassification(_ valueId: String) async throws {
        let response = try await client.api.deleteValueApiClassificationsValueIdDelete(path: .init(valueId: valueId))
        switch response {
        case .noContent:
            return
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    func addEntityAliases(_ entityId: String, aliases: [String]) async throws -> Data {
        try await endpointData(
            path: "/api/entities/\(entityId)/aliases",
            method: "POST",
            jsonBody: ["aliases": aliases]
        )
    }

    func entityBiography(_ entityId: String) async throws -> Data {
        try await endpointData(path: "/api/entities/\(entityId)/biography")
    }

    func entityCoOccurrence(_ entityId: String, limit: Int = 25) async throws -> Data {
        try await endpointData(
            path: "/api/entities/\(entityId)/co-occurrence",
            queryItems: [URLQueryItem(name: "limit", value: "\(limit)")]
        )
    }

    func entityDocuments(_ entityId: String, limit: Int = 50) async throws -> Data {
        try await endpointData(
            path: "/api/entities/\(entityId)/documents",
            queryItems: [URLQueryItem(name: "limit", value: "\(limit)")]
        )
    }

    func entityDrillDown(_ entityId: String) async throws -> Data {
        try await endpointData(path: "/api/entities/\(entityId)/drill-down")
    }

    func multilingualClaims(language: String, limit: Int = 100) async throws -> Data {
        try await endpointData(
            path: "/api/multilingual/claims",
            queryItems: [
                URLQueryItem(name: "source_language", value: language),
                URLQueryItem(name: "limit", value: "\(limit)")
            ]
        )
    }

    func detectLanguage(text: String) async throws -> Data {
        try await endpointData(
            path: "/api/multilingual/detect",
            method: "POST",
            jsonBody: ["text": text]
        )
    }

    func multilingualEntities(language: String, limit: Int = 100) async throws -> Data {
        try await endpointData(
            path: "/api/multilingual/entities",
            queryItems: [
                URLQueryItem(name: "language", value: language),
                URLQueryItem(name: "limit", value: "\(limit)")
            ]
        )
    }

    func searchMultilingualEntities(query: String, entityType: String? = nil, limit: Int = 20) async throws -> Data {
        var body: [String: Any] = ["query": query, "limit": limit]
        if let entityType {
            body["entity_type"] = entityType
        }
        return try await endpointData(
            path: "/api/multilingual/entities/search",
            method: "POST",
            jsonBody: body
        )
    }

    func normalizeMultilingualText(_ text: String, language: String? = nil, stemming: Bool = false) async throws -> Data {
        var body: [String: Any] = ["text": text, "stemming": stemming]
        if let language {
            body["language"] = language
        }
        return try await endpointData(
            path: "/api/multilingual/normalize",
            method: "POST",
            jsonBody: body
        )
    }

    /// The engine requires the source language (ISO 639-1) and answers 422 without it.
    func transliterateMultilingualText(_ text: String, language: String) async throws -> Data {
        try await endpointData(
            path: "/api/multilingual/transliterate",
            method: "POST",
            jsonBody: ["text": text, "language": language]
        )
    }

    func listClaimKinds() async throws -> Data {
        try await endpointData(path: "/api/registries/claim-kinds")
    }

    func createClaimKind(_ body: [String: Any]) async throws -> Data {
        try await endpointData(path: "/api/registries/claim-kinds", method: "POST", jsonBody: body)
    }

    func patchClaimKind(_ valueId: String, patch: [String: Any]) async throws -> Data {
        try await endpointData(
            path: "/api/registries/claim-kinds/\(valueId)",
            method: "PATCH",
            jsonBody: patch
        )
    }

    func deleteClaimKind(_ valueId: String) async throws {
        _ = try await endpointData(path: "/api/registries/claim-kinds/\(valueId)", method: "DELETE")
    }

    func listEpistemicStatuses() async throws -> Data {
        try await endpointData(path: "/api/registries/epistemic-statuses")
    }

    func createEpistemicStatus(_ body: [String: Any]) async throws -> Data {
        try await endpointData(path: "/api/registries/epistemic-statuses", method: "POST", jsonBody: body)
    }

    func patchEpistemicStatus(_ valueId: String, patch: [String: Any]) async throws -> Data {
        try await endpointData(
            path: "/api/registries/epistemic-statuses/\(valueId)",
            method: "PATCH",
            jsonBody: patch
        )
    }

    func deleteEpistemicStatus(_ valueId: String) async throws {
        _ = try await endpointData(
            path: "/api/registries/epistemic-statuses/\(valueId)",
            method: "DELETE"
        )
    }

    private func claimsQueue(path: String, limit: Int, offset: Int) async throws -> Data {
        try await endpointData(
            path: path,
            queryItems: [
                URLQueryItem(name: "limit", value: "\(limit)"),
                URLQueryItem(name: "offset", value: "\(offset)")
            ]
        )
    }

    /// Generate cheap candidate links via embedding similarity. Requires
    /// claims to have been embedded first via the claim-search embed
    /// endpoint. Backed by `/api/kg/predictions/heuristic`.
    func generateHeuristicPredictions(
        topK: Int = 10,
        entityId: String? = nil
    ) async throws -> Components.Schemas.HeuristicPredictionsResponse {
        let body = Components.Schemas.HeuristicRequest(topK: topK, entityId: entityId)
        let response = try await client.api.generateHeuristicPredictionsApiKgPredictionsHeuristicPost(
            body: .json(body)
        )
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }
}
