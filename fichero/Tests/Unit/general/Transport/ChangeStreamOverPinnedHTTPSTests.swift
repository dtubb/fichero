@testable import Fichero
import FicheroAPIClient
import Foundation
import Network
import Security
import XCTest

/// #8884 — spec: transport-http-uds (`transport.event-delivery-over-pinned-https`).
///
/// A `claim.updated` event served over HTTPS reaches a registered `ClaimStore` and moves its
/// `changeToken`, when the client dials the server with that server's SPKI pin. The server is an
/// in-test TLS `NWListener` with a self-signed certificate made by `openssl`. The pin is derived from
/// that certificate the same way `RemoteCertificatePinningTests` and `EngineTLSMaterialCacheTests`
/// derive it, so the pinned session accepts it only when the pin is right.
@MainActor
final class ChangeStreamOverPinnedHTTPSTests: XCTestCase {
    private let libraryPath = "/tmp/test.fichero"
    private var scratch: URL!

    override func setUp() async throws {
        try await super.setUp()
        scratch = FileManager.default.temporaryDirectory
            .appendingPathComponent("fichero-pinned-sse-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: scratch, withIntermediateDirectories: true)
    }

    override func tearDown() async throws {
        try? FileManager.default.removeItem(at: scratch)
        try await super.tearDown()
    }

    func testAClaimUpdatedEventServedOverPinnedHTTPSReachesTheStoreAndMovesItsToken() async throws {
        let certificate = try makeTestCertificate()
        let server = PinnedEventServer(identity: certificate.identity, frame: Self.claimUpdatedFrame)
        defer { server.stop() }
        let port = try await server.start()

        let baseURL = URL(string: "https://127.0.0.1:\(port)")!
        let client = try FicheroClient(
            baseURL: baseURL,
            libraryPath: libraryPath,
            expectedSPKIPin: certificate.spkiPin
        )
        let store = makeClaimStore(client: client)
        let stream = LibraryChangeStream(
            baseURL: baseURL,
            libraryPath: libraryPath,
            windowId: "window-under-test",
            transport: FicheroClientChangeStreamTransport(client: client)
        )
        stream.register(store)
        let before = store.changeToken

        stream.start()
        defer { stream.stop() }
        // The stream connects on its own task; poll the token rather than sleeping a fixed time.
        for _ in 0..<200 where store.changeToken == before {
            try await Task.sleep(for: .milliseconds(50))
        }

        XCTAssertEqual(
            store.changeToken, before &+ 1,
            "a claim.updated served over the pinned HTTPS transport must reach ClaimStore.apply"
        )
    }

    // MARK: - Fixtures

    /// One SSE frame, in the shape the engine's `/changes/stream` sends, which the unit tests decode.
    /// Ends in a blank line: an SSE frame is terminated by one.
    private static let claimUpdatedFrame =
        #"data:{"type":"claim.updated","entity_ids":[],"claim_ids":["claim-1"],"document_ids":[],"#
            + #""citation_ids":[],"reference_ids":[],"actor":"someone"}"#
            + "\n\n"

    private func makeClaimStore(client: FicheroClient) -> ClaimStore {
        ClaimStore(
            entityService: EntityService(ficheroClient: client),
            kgCurationService: KGCurationService(ficheroClient: client),
            libraryPath: libraryPath
        )
    }

    private struct TestCertificate {
        let identity: SecIdentity
        let spkiPin: String
    }

    /// Makes a self-signed certificate with `openssl`, packs it into a PKCS#12 bundle and imports that
    /// as a `SecIdentity` for the server. Any failure throws, so the test fails rather than skips.
    private func makeTestCertificate() throws -> TestCertificate {
        let keyPath = scratch.appendingPathComponent("server.key").path
        let certPath = scratch.appendingPathComponent("server.crt").path
        let p12Path = scratch.appendingPathComponent("server.p12").path

        try runOpenSSL([
            "req", "-x509", "-newkey", "rsa:2048", "-nodes",
            "-keyout", keyPath, "-out", certPath,
            "-days", "1", "-subj", "/CN=localhost"
        ])
        try runOpenSSL([
            "pkcs12", "-export", "-inkey", keyPath, "-in", certPath,
            "-out", p12Path, "-passout", "pass:test"
        ])

        let p12 = try Data(contentsOf: URL(fileURLWithPath: p12Path))
        var items: CFArray?
        let status = SecPKCS12Import(
            p12 as CFData,
            [kSecImportExportPassphrase as String: "test"] as CFDictionary,
            &items
        )
        XCTAssertEqual(status, errSecSuccess, "SecPKCS12Import failed for the test certificate")
        let first = try XCTUnwrap((items as? [[String: Any]])?.first)
        let rawIdentity = try XCTUnwrap(first[kSecImportItemIdentity as String])
        // A CoreFoundation value cannot be downcast with `as?` (the compiler rejects it), so check its type ID.
        guard CFGetTypeID(rawIdentity as CFTypeRef) == SecIdentityGetTypeID() else {
            throw TestServerError.identityNotUsable
        }
        // The type-ID check above guarantees this cast; a CF type cannot use `as?` (the compiler rejects it).
        // swiftlint:disable:next force_cast
        let identity = rawIdentity as! SecIdentity

        return TestCertificate(
            identity: identity,
            spkiPin: try EmbeddedBackendService.spkiPin(ofCertificateAtPath: certPath)
        )
    }

    private func runOpenSSL(_ arguments: [String]) throws {
        let process = Process()
        process.executableURL = URL(fileURLWithPath: "/usr/bin/openssl")
        process.arguments = arguments
        process.standardOutput = FileHandle.nullDevice
        process.standardError = FileHandle.nullDevice
        try process.run()
        process.waitUntilExit()
        guard process.terminationStatus == 0 else {
            throw TestServerError.openSSLFailed(arguments.first ?? "")
        }
    }
}

private enum TestServerError: Error {
    case openSSLFailed(String)
    case listenerNoPort
    case identityNotUsable
}

/// A TLS server that answers every request with a text/event-stream response carrying one frame, then
/// holds the connection open, as `/changes/stream` does. All state is touched only on `queue`.
private final class PinnedEventServer: @unchecked Sendable {
    private let queue = DispatchQueue(label: "pinned-event-server")
    private let identity: SecIdentity
    private let frame: String
    private var listener: NWListener?
    private var connections: [NWConnection] = []

    init(identity: SecIdentity, frame: String) {
        self.identity = identity
        self.frame = frame
    }

    /// Starts listening on an ephemeral port and returns it once the listener is ready.
    func start() async throws -> UInt16 {
        let tls = NWProtocolTLS.Options()
        guard let secIdentity = sec_identity_create(identity) else {
            throw TestServerError.identityNotUsable
        }
        sec_protocol_options_set_local_identity(tls.securityProtocolOptions, secIdentity)
        let parameters = NWParameters(tls: tls, tcp: NWProtocolTCP.Options())
        let listener = try NWListener(using: parameters)
        self.listener = listener

        return try await withCheckedThrowingContinuation { continuation in
            listener.stateUpdateHandler = { state in
                switch state {
                case .ready:
                    listener.stateUpdateHandler = nil
                    if let port = listener.port?.rawValue {
                        continuation.resume(returning: port)
                    } else {
                        continuation.resume(throwing: TestServerError.listenerNoPort)
                    }
                case .failed(let error):
                    listener.stateUpdateHandler = nil
                    continuation.resume(throwing: error)
                default:
                    break
                }
            }
            listener.newConnectionHandler = { [weak self] connection in
                self?.serve(connection)
            }
            listener.start(queue: queue)
        }
    }

    func stop() {
        queue.sync {
            listener?.cancel()
            connections.forEach { $0.cancel() }
            connections.removeAll()
        }
    }

    private func serve(_ connection: NWConnection) {
        connections.append(connection)
        connection.start(queue: queue)
        // Read the request head first, so the response is never written before the client has asked.
        connection.receive(minimumIncompleteLength: 1, maximumLength: 65_536) { [weak self] _, _, _, _ in
            guard let self else { return }
            let head = "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nCache-Control: no-cache\r\n\r\n"
            connection.send(content: Data((head + self.frame).utf8), completion: .contentProcessed { _ in })
        }
    }
}
