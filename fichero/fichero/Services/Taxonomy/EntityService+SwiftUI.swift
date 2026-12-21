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
        try TaxonomyTable.rows(from: try await endpointData(path: "/api/taxonomy/trees/\(tree)"))
    }

    /// The closed list of kinds.
    func taxonomyKinds() async throws -> [String] {
        let data = try await endpointData(path: "/api/taxonomy/kinds")
        let object = try JSONSerialization.jsonObject(with: data) as? [String: Any]
        return (object?["kinds"] as? [[String: Any]])?.compactMap { $0["kind"] as? String } ?? []
    }

    /// The starter trees the app offers: id and title.
    func starterTrees() async throws -> [(id: String, title: String)] {
        let data = try await endpointData(path: "/api/taxonomy/starter-trees")
        let object = try JSONSerialization.jsonObject(with: data) as? [String: Any]
        return (object?["trees"] as? [[String: Any]])?.compactMap { tree -> (id: String, title: String)? in
            guard let id = tree["id"] as? String else { return nil }
            return (id, (tree["title"] as? [String: String])?["en"] ?? id)
        } ?? []
    }

    /// Copy a starter tree into the project, on a person's asking. One undo step for all its categories.
    @MainActor
    func importStarterTree(
        _ id: String, language: String = "en", undo: (any UndoSetEngine)?, steps: WindowSteps?
    ) async throws -> [String] {
        let data = try await endpointData(
            path: "/api/taxonomy/starter-trees/\(id)/import", method: "POST",
            queryItems: [URLQueryItem(name: "lang", value: language)])
        let object = try JSONSerialization.jsonObject(with: data) as? [String: Any]
        UndoableChange.register(object?["audit_ids"] as? [String] ?? [], named: "Import Categories",
                                service: undo, steps: steps)
        return object?["created"] as? [String] ?? []
    }

    /// Propose an entity into a category; a person decides it later.
    @MainActor
    func proposeMembership(
        entityId: String, categoryKey: String, undo: (any UndoSetEngine)?, steps: WindowSteps?
    ) async throws {
        let data = try await endpointData(
            path: "/api/taxonomy/entities/\(entityId)/memberships", method: "POST",
            jsonBody: ["category_key": categoryKey])
        filed(data, named: "Propose Category", undo: undo, steps: steps)
    }

    /// Accept or reject a proposed membership.
    @MainActor
    func decideMembership(
        entityId: String, categoryKey: String, accept: Bool, undo: (any UndoSetEngine)?, steps: WindowSteps?
    ) async throws {
        let data = try await endpointData(
            path: "/api/taxonomy/entities/\(entityId)/memberships/decision", method: "POST",
            jsonBody: ["category_key": categoryKey, "accept": accept])
        filed(data, named: accept ? "Accept Category" : "Reject Category", undo: undo, steps: steps)
    }

    /// One decision over every proposal in a category and beneath it; one undo step.
    @MainActor
    func decideCategory(_ key: String, accept: Bool, undo: (any UndoSetEngine)?, steps: WindowSteps?) async throws {
        let data = try await endpointData(
            path: "/api/taxonomy/categories/\(key)/decision", method: "POST",
            queryItems: [URLQueryItem(name: "accept", value: accept ? "true" : "false")])
        let object = try JSONSerialization.jsonObject(with: data) as? [String: Any]
        UndoableChange.register(object?["audit_ids"] as? [String] ?? [],
                                named: accept ? "Accept Categories" : "Reject Categories",
                                service: undo, steps: steps)
    }

    /// Set an entity's kinds (a subset of the closed list).
    @MainActor
    func setKinds(entityId: String, kinds: [String], undo: (any UndoSetEngine)?, steps: WindowSteps?) async throws {
        let (status, data) = try await client.requestData(
            path: "/api/taxonomy/entities/\(entityId)/kinds", method: "PUT", queryItems: [],
            jsonBody: try JSONSerialization.data(withJSONObject: kinds))
        guard (200..<300).contains(status) else { throw ServiceError.unexpectedResponse(status) }
        filed(data, named: "Set Kinds", undo: undo, steps: steps)
    }

    @MainActor
    private func filed(_ data: Data, named name: String, undo: (any UndoSetEngine)?, steps: WindowSteps?) {
        let object = try? JSONSerialization.jsonObject(with: data) as? [String: Any]
        UndoableChange.register([object?["audit_id"] as? String].compactMap { $0 }, named: name,
                                service: undo, steps: steps)
    }
}
