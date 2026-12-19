#if canImport(AppKit)
import Foundation
import OSLog

extension EngineLifecycleController {

    /// Hand the engine the MCP env and header values the Keychain holds (#8071), at every connect: the
    /// engine keeps them in memory only. Values an older engine row still held are taken into the
    /// Keychain first, so they move out of the database once the app supplies them.
    ///
    /// Not for a remote engine, for the reason `supplyProviderKeysToEngine` gives. A failure for one
    /// server never blocks the others or the connect.
    func supplyMCPSecretsToEngine() async {
        guard !EngineConfig.engineProvisioningStrategy().connectsToRemoteHost else { return }
        let service = appState.mcpService
        do {
            let migrated = try await service.takeMigratedSecrets()
            let adopted = await Task.detached(priority: .userInitiated) { MCPSecretStore.adopt(migrated: migrated) }.value
            logger.info("Took \(adopted.count) MCP server's values from the engine into the Keychain (#8071)")
        } catch {
            logger.error("Could not take migrated MCP values: \(error.localizedDescription, privacy: .public)")
        }
        do {
            for server in try await service.listServers() { try await supply(server.id, service) }
        } catch {
            logger.error("Could not list MCP servers to supply values: \(error.localizedDescription, privacy: .public)")
        }
    }

    private func supply(_ id: String, _ service: MCPService) async throws {
        let held = await Task.detached(priority: .userInitiated) { MCPSecretStore.values(for: id) }.value
        guard let held else { return }
        try await service.supplySecrets(id, values: held)
    }
}
#endif
