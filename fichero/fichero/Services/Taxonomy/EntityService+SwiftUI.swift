import FicheroAPIClient
import FicheroCore
import Foundation

// MARK: - Kinds, categories and memberships (`proto.taxonomy.*`, #7936)
//
// The tree, its counts and every rule are the engine's; the app reads them and sends a person's choice. A change
// answers with the audit row it wrote, which is filed on the window's UndoManager stack as one step
// (`UndoableChange.register`), so ⌘Z takes the change back (`undo.one-path`).

extension EntityService {
    /// The tree ("thing_category" or "person_category") as table rows, with counts.
    func taxonomyRows(tree: String) async throws -> [TaxonomyRow] {
        let read = try await taxonomyTree(tree)
        return TaxonomyTable.rows(from: read.categories.map {
            TaxonomyCategoryWire(
                key: $0.key, label: $0.label, parentKey: $0.parentKey, retired: $0.retired,
                own: $0.own, beneath: $0.beneath, proposed: $0.proposed)
        })
    }

    /// The tree as the engine sends it.
    func taxonomyTree(_ tree: String) async throws -> Components.Schemas.TreeWithCounts {
        let response = try await client.api.treeWithCountsApiTaxonomyTreesTreeGet(path: .init(tree: tree))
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

    /// The closed list of kinds.
    func taxonomyKinds() async throws -> Components.Schemas.KindList {
        let response = try await client.api.listKindsApiTaxonomyKindsGet()
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    /// The starter trees the app offers.
    func starterTrees() async throws -> Components.Schemas.StarterTreeList {
        let response = try await client.api.listStarterTreesApiTaxonomyStarterTreesGet()
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    /// Copy a starter tree into the project, on a person's asking. One undo step for all its categories.
    @MainActor
    @discardableResult
    func importStarterTree(
        _ id: String, language: String = "en", undo: (any UndoSetEngine)?, steps: WindowSteps?
    ) async throws -> Components.Schemas.ImportedTree {
        let response = try await client.api.importStarterTreeApiTaxonomyStarterTreesTreeIdImportPost(
            path: .init(treeId: id), query: .init(lang: language))
        switch response {
        case .ok(let okResponse):
            let imported = try okResponse.body.json
            UndoableChange.register(imported.auditIds, named: "Import Categories", service: undo, steps: steps)
            return imported
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    /// Propose an entity into a category; a person decides it later.
    @MainActor
    @discardableResult
    func proposeMembership(
        entityId: String, categoryKey: String, undo: (any UndoSetEngine)?, steps: WindowSteps?
    ) async throws -> Components.Schemas.EntityTaxonomy {
        let response = try await client.api.postMembershipApiTaxonomyEntitiesEntityIdMembershipsPost(
            path: .init(entityId: entityId), body: .json(.init(categoryKey: categoryKey)))
        switch response {
        case .ok(let okResponse):
            return filed(try okResponse.body.json, named: "Propose Category", undo: undo, steps: steps)
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    /// Accept or reject a proposed membership.
    @MainActor
    @discardableResult
    func decideMembership(
        entityId: String, categoryKey: String, accept: Bool, undo: (any UndoSetEngine)?, steps: WindowSteps?
    ) async throws -> Components.Schemas.EntityTaxonomy {
        let response = try await client.api.postDecisionApiTaxonomyEntitiesEntityIdMembershipsDecisionPost(
            path: .init(entityId: entityId), body: .json(.init(categoryKey: categoryKey, accept: accept)))
        switch response {
        case .ok(let okResponse):
            return filed(
                try okResponse.body.json, named: accept ? "Accept Category" : "Reject Category",
                undo: undo, steps: steps)
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    /// One decision over every proposal in a category and beneath it; one undo step.
    @MainActor
    @discardableResult
    func decideCategory(
        _ key: String, accept: Bool, undo: (any UndoSetEngine)?, steps: WindowSteps?
    ) async throws -> Components.Schemas.CategoryDecision {
        let response = try await client.api.decideCategoryApiTaxonomyCategoryDecisionPost(
            body: .json(.init(categoryKey: key, accept: accept)))
        switch response {
        case .ok(let okResponse):
            let decision = try okResponse.body.json
            UndoableChange.register(decision.auditIds, named: accept ? "Accept Categories" : "Reject Categories",
                                    service: undo, steps: steps)
            return decision
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    /// Set an entity's kinds (a subset of the closed list).
    @MainActor
    @discardableResult
    func setKinds(
        entityId: String, kinds: Components.Schemas.KindsBody, undo: (any UndoSetEngine)?, steps: WindowSteps?
    ) async throws -> Components.Schemas.EntityTaxonomy {
        let response = try await client.api.putKindsApiTaxonomyEntitiesEntityIdKindsPut(
            path: .init(entityId: entityId), body: .json(kinds))
        switch response {
        case .ok(let okResponse):
            return filed(try okResponse.body.json, named: "Set Kinds", undo: undo, steps: steps)
        case .unprocessableContent(let error):
            let detail = try? error.body.json
            throw ServiceError.validationError(detail?.detail?.description ?? "Validation error")
        case .undocumented(let code, _):
            throw ServiceError.unexpectedResponse(code)
        }
    }

    @MainActor
    private func filed(
        _ taxonomy: Components.Schemas.EntityTaxonomy,
        named name: String,
        undo: (any UndoSetEngine)?,
        steps: WindowSteps?
    ) -> Components.Schemas.EntityTaxonomy {
        UndoableChange.register([taxonomy.auditId], named: name, service: undo, steps: steps)
        return taxonomy
    }
}
