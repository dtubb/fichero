import FicheroAPIClient
import FicheroCore
import Foundation
import Observation
import OSLog
import SwiftUI

private let logger = Logger(subsystem: "app.fichero.fichero", category: "MCPService")

/// Service for managing MCP (Model Context Protocol) servers and tools.
@MainActor
@Observable
class MCPService {
    private let api: APIClient

    init(apiClient: APIClient) {
        self.api = apiClient
    }

    // MARK: - MCP Server Management

    /// List all MCP servers.
    func listServers() async throws -> [MCPServerResponse] {
        let response = try await api.api.listMcpServersApiMcpServersGet()
        switch response {
        case .ok(let okResponse):
            return try okResponse.body.json.items.map { MCPServerResponse(response: $0) }
        default:
            throw MCPServiceError.unexpectedResponse
        }
    }

    /// Get a specific MCP server by ID.
    func getServer(_ id: String) async throws -> MCPServerResponse {
        let response = try await api.api.getMcpServerApiMcpServersServerIdGet(
            .init(path: .init(serverId: id))
        )
        switch response {
        case .ok(let okResponse):
            return MCPServerResponse(response: try okResponse.body.json)
        case .unprocessableContent(let error):
            throw MCPServiceError.validationError(
                (try? error.body.json)?.detail?.description ?? "Validation error"
            )
        default:
            throw MCPServiceError.unexpectedResponse
        }
    }

    /// Create a new MCP server.
    func createServer(_ request: CreateMCPServerRequest) async throws -> MCPServerResponse {
        let response = try await api.api.createMcpServerApiMcpServersPost(
            .init(body: .json(.init(app: request)))
        )
        switch response {
        case .ok(let okResponse):
            let created = MCPServerResponse(response: try okResponse.body.json)
            // The engine holds the values in memory only; the Keychain is where they rest (#8071).
            MCPSecretStore.save(.init(env: request.env, headers: request.headers), for: created.id)
            return created
        case .unprocessableContent(let error):
            throw MCPServiceError.validationError(
                (try? error.body.json)?.detail?.description ?? "Validation error"
            )
        default:
            throw MCPServiceError.unexpectedResponse
        }
    }

    /// Update an existing MCP server.
    func updateServer(_ id: String, request: UpdateMCPServerRequest) async throws -> MCPServerResponse {
        let response = try await api.api.updateMcpServerApiMcpServersServerIdPut(
            .init(path: .init(serverId: id), body: .json(.init(app: request)))
        )
        switch response {
        case .ok(let okResponse):
            if request.env != nil || request.headers != nil {
                var held = MCPSecretStore.values(for: id) ?? .init()
                if let env = request.env { held.env = env }
                if let headers = request.headers { held.headers = headers }
                MCPSecretStore.save(held, for: id)
            }
            return MCPServerResponse(response: try okResponse.body.json)
        case .unprocessableContent(let error):
            throw MCPServiceError.validationError(
                (try? error.body.json)?.detail?.description ?? "Validation error"
            )
        default:
            throw MCPServiceError.unexpectedResponse
        }
    }

    /// Hand the engine the values the app holds for one server (#8071). The engine keeps them in memory only.
    func supplySecrets(_ id: String, values: MCPSecretStore.Values) async throws {
        let response = try await api.api.supplyMcpServerSecretsApiMcpServersServerIdSecretsPut(
            .init(
                path: .init(serverId: id),
                body: .json(.init(env: .init(additionalProperties: values.env), headers: .init(additionalProperties: values.headers)))
            )
        )
        switch response {
        case .ok:
            return
        case .unprocessableContent(let error):
            throw MCPServiceError.validationError(
                (try? error.body.json)?.detail?.description ?? "Validation error"
            )
        default:
            throw MCPServiceError.unexpectedResponse
        }
    }

    /// The values of rows saved before the engine stopped storing them: server id -> values (#8071).
    func takeMigratedSecrets() async throws -> [String: MCPSecretStore.Values] {
        let response = try await api.api.takeMigratedMcpSecretsApiMcpServersSecretsTakeMigratedPost()
        guard case .ok(let okResponse) = response else { throw MCPServiceError.unexpectedResponse }
        // Through the wire form, so the generated payload type's name does not matter here.
        struct Wire: Decodable { let servers: [String: MCPSecretStore.Values] }
        let data = try JSONEncoder().encode(try okResponse.body.json)
        return try JSONDecoder().decode(Wire.self, from: data).servers
    }

    /// Delete an MCP server.
    func deleteServer(_ id: String) async throws {
        let response = try await api.api.deleteMcpServerApiMcpServersServerIdDelete(
            .init(path: .init(serverId: id))
        )
        switch response {
        case .ok:
            MCPSecretStore.remove(for: id)
            return
        case .unprocessableContent(let error):
            throw MCPServiceError.validationError(
                (try? error.body.json)?.detail?.description ?? "Validation error"
            )
        default:
            throw MCPServiceError.unexpectedResponse
        }
    }

    // MARK: - Tool Loading

    /// Load tools from a specific server.
    func loadServerTools(_ serverId: String, forceReload: Bool = false) async throws -> LoadToolsResponse {
        let response = try await api.api.loadServerToolsApiMcpServersServerIdLoadToolsPost(
            .init(path: .init(serverId: serverId), query: .init(forceReload: forceReload))
        )
        switch response {
        case .ok(let okResponse):
            return LoadToolsResponse(response: try okResponse.body.json)
        case .unprocessableContent(let error):
            throw MCPServiceError.validationError(
                (try? error.body.json)?.detail?.description ?? "Validation error"
            )
        default:
            throw MCPServiceError.unexpectedResponse
        }
    }

    /// Get all tools from all enabled servers.
    func getAllTools() async throws -> AllToolsResponse {
        let response = try await api.api.getAllMcpToolsApiMcpServersToolsAllGet()
        switch response {
        case .ok(let okResponse):
            return AllToolsResponse(response: try okResponse.body.json)
        default:
            throw MCPServiceError.unexpectedResponse
        }
    }

    /// Load all MCP tools into the workflow registry.
    func loadToolsIntoWorkflowRegistry() async throws -> RegistryLoadResponse {
        let response = try await api.api
            .loadMcpToolsIntoWorkflowRegistryApiMcpServersToolsLoadIntoWorkflowRegistryPost()
        switch response {
        case .ok(let okResponse):
            return RegistryLoadResponse(response: try okResponse.body.json)
        default:
            throw MCPServiceError.unexpectedResponse
        }
    }

    /// Reload MCP tools in the workflow registry.
    func reloadToolsInWorkflowRegistry() async throws -> RegistryLoadResponse {
        let response = try await api.api
            .reloadMcpToolsInWorkflowRegistryApiMcpServersToolsReloadWorkflowRegistryPost()
        switch response {
        case .ok(let okResponse):
            return RegistryLoadResponse(response: try okResponse.body.json)
        default:
            throw MCPServiceError.unexpectedResponse
        }
    }
}

enum MCPServiceError: LocalizedError {
    case validationError(String)
    case unexpectedResponse

    var errorDescription: String? {
        switch self {
        case .validationError(let message):
            return "Validation error: \(message)"
        case .unexpectedResponse:
            return "Unexpected response from the MCP service."
        }
    }
}
