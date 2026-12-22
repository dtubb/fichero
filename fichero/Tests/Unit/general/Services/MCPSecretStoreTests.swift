@testable import Fichero
import FicheroCore
import XCTest

/// #8071 — the app holds MCP env and header values in the Keychain; the engine keeps references.
/// Real keychain, a test-only service, ids unique per run (as `ProviderKeyStoreTests`).
final class MCPSecretStoreTests: XCTestCase {

    private var original = ""
    private var id = ""
    private var other = ""

    override func setUp() {
        super.setUp()
        original = MCPSecretStore.service
        MCPSecretStore.service = "app.fichero.fichero.mcp-secrets-test-\(UUID().uuidString)"
        id = "server-\(UUID().uuidString)"
        other = "server-\(UUID().uuidString)"
    }

    override func tearDown() {
        MCPSecretStore.remove(for: id)
        MCPSecretStore.remove(for: other)
        MCPSecretStore.service = original
        super.tearDown()
    }

    func testSaveThenReadReturnsTheValues() {
        let values = MCPSecretStore.Values(env: ["TOKEN": "t-1"], headers: ["Authorization": "Bearer t-1"])
        XCTAssertTrue(MCPSecretStore.save(values, for: id))
        XCTAssertEqual(MCPSecretStore.values(for: id), values)
    }

    func testSaveAgainReplaces() {
        MCPSecretStore.save(.init(env: ["A": "1"]), for: id)
        MCPSecretStore.save(.init(env: ["A": "2"]), for: id)
        XCTAssertEqual(MCPSecretStore.values(for: id)?.env["A"], "2")
    }

    func testAbsentIsNil() {
        XCTAssertNil(MCPSecretStore.values(for: id))
    }

    func testDeleteRemovesTheValues() {
        MCPSecretStore.save(.init(env: ["A": "1"]), for: id)
        XCTAssertTrue(MCPSecretStore.remove(for: id))
        XCTAssertNil(MCPSecretStore.values(for: id))
    }

    func testSavingNothingDeletes() {
        MCPSecretStore.save(.init(env: ["A": "1"]), for: id)
        MCPSecretStore.save(.init(), for: id)
        XCTAssertNil(MCPSecretStore.values(for: id))
    }

    func testMigrationKeepsTheEnginesValuesButNeverOverwritesTheApps() {
        MCPSecretStore.save(.init(env: ["A": "app"]), for: id)
        let adopted = MCPSecretStore.adopt(migrated: [
            id: .init(env: ["A": "engine"]),
            other: .init(headers: ["H": "engine-h"])
        ])
        XCTAssertEqual(adopted, [other])
        XCTAssertEqual(MCPSecretStore.values(for: id)?.env["A"], "app")
        XCTAssertEqual(MCPSecretStore.values(for: other)?.headers["H"], "engine-h")
    }
}
