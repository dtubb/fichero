@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// #7239 — `UsersStore` mutators change the one row the server answered about and start no list re-fetch.
private final class UsersSpliceMockURLProtocol: URLProtocol {
    nonisolated(unsafe) static var handler: ((URLRequest) -> Data)?
    nonisolated(unsafe) static var requests: [String] = []

    override static func canInit(with request: URLRequest) -> Bool { true }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        Self.requests.append("\(request.httpMethod ?? "") \(request.url?.path ?? "")")
        let body = Self.handler?(request) ?? Data("{}".utf8)
        let response = HTTPURLResponse(
            url: request.url!, statusCode: 200, httpVersion: nil,
            headerFields: ["Content-Type": "application/json"]
        )!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: body)
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}
}

@MainActor
@Suite("UsersStore splice", .serialized)
struct UsersStoreSpliceTests {

    private static func store() -> UsersStore {
        UsersSpliceMockURLProtocol.requests = []
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [UsersSpliceMockURLProtocol.self]
        return UsersStore(client: FicheroClient(
            baseURL: URL(string: "https://test.fichero")!,
            libraryPath: "/tmp/test.fichero",
            session: URLSession(configuration: configuration)
        ))
    }

    private static func json(_ object: [String: Any]) -> Data {
        (try? JSONSerialization.data(withJSONObject: object)) ?? Data()
    }

    private static func user(_ id: String, active: Bool = true) -> [String: Any] {
        [
            "id": id, "username": id, "display_name": id, "is_owner": false, "active": active,
            "created_at": "2026-01-01T00:00:00Z"
        ]
    }

    private static func invite(_ id: String) -> [String: Any] {
        [
            "id": id, "username": id, "display_name": id, "created_at": "2026-01-01T00:00:00Z",
            "expires_at": "2026-02-01T00:00:00Z", "channel": "link"
        ]
    }

    @Test("createUser appends the returned user and setActive replaces its row, with no list GET")
    func createUserAndSetActiveSplice() async throws {
        defer { UsersSpliceMockURLProtocol.handler = nil }
        let store = Self.store()
        UsersSpliceMockURLProtocol.handler = { request in
            Self.json(Self.user("u1", active: request.httpMethod == "POST"))
        }

        try await store.createUser(username: "u1", displayName: "u1", password: "pw", isOwner: false)
        #expect(store.users.map(\.id) == ["u1"])

        try await store.setActive(userId: "u1", active: false)
        #expect(store.users.first?.active == false)
        #expect(!UsersSpliceMockURLProtocol.requests.contains { $0.hasPrefix("GET") }, "no list re-fetch")
    }

    @Test("createInvite appends the minted invite and revokeInvite removes its row, with no list GET")
    func inviteSplice() async throws {
        defer { UsersSpliceMockURLProtocol.handler = nil }
        let store = Self.store()
        UsersSpliceMockURLProtocol.handler = { request in
            if request.url?.path.hasSuffix("/revoke") == true { return Self.json(["status": "revoked"]) }
            return Self.json([
                "invite": Self.invite("i1"), "invite_token": "t", "redemption_url": "fichero://invite?token=t"
            ])
        }

        _ = try await store.createInvite(username: "i1", displayName: nil)
        #expect(store.invites.map(\.id) == ["i1"])

        try await store.revokeInvite(id: "i1")
        #expect(store.invites.isEmpty)
        #expect(!UsersSpliceMockURLProtocol.requests.contains { $0.hasPrefix("GET") }, "no list re-fetch")
    }
}
