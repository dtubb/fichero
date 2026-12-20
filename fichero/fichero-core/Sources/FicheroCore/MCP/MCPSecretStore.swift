import Foundation
import OSLog
import Security

/// The app owns the values of an MCP server's `env` and `headers` (#8071); the engine keeps only a
/// reference per name and is handed the values at connect, the way it is handed provider keys
/// (`ProviderKeyStore`, #4534). Same `SecItem` shape: one generic-password item per server.
public enum MCPSecretStore {

    private static let logger = Logger(subsystem: "app.fichero.fichero", category: "MCPSecrets")

    /// App-owned service, one item per server id, the value a JSON `Values`.
    nonisolated(unsafe) public static var service = "app.fichero.fichero.mcp-secrets"

    /// The values of one server.
    public struct Values: Codable, Equatable, Sendable {
        public var env: [String: String] = [:]
        public var headers: [String: String] = [:]

        public init(env: [String: String] = [:], headers: [String: String] = [:]) {
            self.env = env
            self.headers = headers
        }

        var isEmpty: Bool { env.isEmpty && headers.isEmpty }
    }

    private static func query(_ serverID: String) -> [String: Any] {
        [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: serverID
        ]
    }

    /// The values held for `serverID`, or nil when the app holds none (or the item is unreadable, which is logged).
    public static func values(for serverID: String) -> Values? {
        var query = query(serverID)
        query[kSecReturnData as String] = true
        query[kSecMatchLimit as String] = kSecMatchLimitOne
        var item: CFTypeRef?
        let status = SecItemCopyMatching(query as CFDictionary, &item)
        switch status {
        case errSecSuccess:
            guard let data = item as? Data, let values = try? JSONDecoder().decode(Values.self, from: data) else {
                logger.error("MCP secrets for \(serverID, privacy: .public) are not decodable")
                return nil
            }
            return values
        case errSecItemNotFound:
            return nil
        default:
            logger.error("Could not read MCP secrets for \(serverID, privacy: .public): OSStatus \(status)")
            return nil
        }
    }

    /// Store (or replace) the values for `serverID`. Empty values delete the item. Values are never logged.
    @discardableResult
    public static func save(_ values: Values, for serverID: String) -> Bool {
        guard !values.isEmpty else { return remove(for: serverID) }
        guard let data = try? JSONEncoder().encode(values) else { return false }

        let query = query(serverID)
        let status: OSStatus
        if SecItemCopyMatching(query as CFDictionary, nil) == errSecSuccess {
            status = SecItemUpdate(query as CFDictionary, [
                kSecValueData as String: data,
                kSecAttrAccessible as String: kSecAttrAccessibleAfterFirstUnlock
            ] as CFDictionary)
        } else {
            var add = query
            add[kSecValueData as String] = data
            add[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlock
            status = SecItemAdd(add as CFDictionary, nil)
        }
        guard status == errSecSuccess else {
            logger.error("Failed to store MCP secrets for \(serverID, privacy: .public): OSStatus \(status)")
            return false
        }
        return true
    }

    @discardableResult
    public static func remove(for serverID: String) -> Bool {
        let status = SecItemDelete(query(serverID) as CFDictionary)
        return status == errSecSuccess || status == errSecItemNotFound
    }

    /// Keep the values the engine still held in rows saved before it moved them out. A server the app
    /// already holds is left alone: the app's copy is the newer one. Returns the ids now held.
    public static func adopt(migrated: [String: Values]) -> [String] {
        var adopted: [String] = []
        for (serverID, migratedValues) in migrated.sorted(by: { $0.key < $1.key }) where values(for: serverID) == nil {
            if save(migratedValues, for: serverID) { adopted.append(serverID) }
        }
        return adopted
    }
}
