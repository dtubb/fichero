import FicheroAPIClient
import Foundation

extension EntityService {
    // MARK: - Entity lookups (alias map, claim counts, resolve, top)

    func entityAliasMap() async throws -> Components.Schemas.EntityAliasMapResponse {
        let response = try await client.api.getEntityAliasMapApiEntitiesAliasMapGet()
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    func entityClaimCounts() async throws -> Components.Schemas.ClaimCountsResponse {
        let response = try await client.api.entityClaimCountsApiEntitiesClaimCountsGet()
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    func resolveEntityValue(_ value: String) async throws -> Components.Schemas.EntityResolutionResponse {
        let response = try await client.api.resolveEntityApiEntitiesResolveValueGet(path: .init(value: value))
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

    func topEntities(limit: Int = 25) async throws -> Components.Schemas.TopEntityListResponse {
        let response = try await client.api.topEntitiesApiEntitiesTopGet(query: .init(limit: limit))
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
