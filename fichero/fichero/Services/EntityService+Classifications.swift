import FicheroAPIClient
import Foundation

extension EntityService {
    // MARK: - Classification values (list, create, patch, delete)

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
}
