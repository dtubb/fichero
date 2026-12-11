import XCTest
import AsyncHTTPClient
import NIOPosix
import OpenAPIRuntime
import OpenAPIURLSession
import OpenAPIAsyncHTTPClient
@testable import FicheroAPIClient

/// Verifies the pluggable-transport seam: `.https` keeps the existing
/// URLSession behavior byte-for-byte, and `.uds(path:)` selects the
/// AsyncHTTPClient transport pointed at the given AF_UNIX socket.
@MainActor
final class TransportModeTests: XCTestCase {
    override func setUp() {
        super.setUp()
        TestHostTransportGuard.liveTransportsAllowedForTest = true
    }

    override func tearDown() {
        TestHostTransportGuard.liveTransportsAllowedForTest = false
        super.tearDown()
    }


    // MARK: - Transport selection

    func testHTTPSModeYieldsURLSessionTransport() {
        let transport = FicheroClient.liveTransport(session: nil, transportMode: .https)
        XCTAssertTrue(
            transport is URLSessionTransport,
            "`.https` must stay on URLSessionTransport (unchanged behavior)"
        )
    }

    func testDefaultModeIsHTTPS() {
        // Default argument must preserve the pre-existing URLSession path.
        let transport = FicheroClient.liveTransport()
        XCTAssertTrue(transport is URLSessionTransport)
    }

    func testUDSModeYieldsAsyncHTTPClientTransport() {
        let transport = FicheroClient.liveTransport(
            session: nil,
            transportMode: .uds(path: "/tmp/fichero-test.sock")
        )
        // #4349 wraps the concrete transport in pool-pressure accounting; unwrap
        // before asserting which transport was actually selected.
        XCTAssertTrue(
            FicheroClient.underlyingTransport(transport) is AsyncHTTPClientTransport,
            "`.uds` must select the AsyncHTTPClient transport"
        )
    }

    func testUDSTransportDialsOverNIOPosixNotNetworkFramework() {
        // The regression this guards (the readiness-gate hang): AsyncHTTPClient's
        // default `HTTPClient.shared` uses `NIOTSEventLoopGroup` (Network.framework
        // NWConnection) on macOS, whose AF_UNIX flows intermittently fail to
        // establish under Xcode's debug launch. The UDS client MUST dial over a
        // NIOPosix (BSD-sockets) event loop — a plain POSIX connect(), like
        // `curl --unix-socket` and the engine. If someone reverts to `.shared`,
        // the loop becomes NIOTSEventLoopGroup and this fails.
        XCTAssertTrue(
            FicheroClient.udsHTTPClient.eventLoopGroup is MultiThreadedEventLoopGroup,
            "UDS must dial over NIOPosix (BSD sockets), not Network.framework — "
                + "else AF_UNIX connect starves under the Xcode debug launch"
        )
    }

    // MARK: - Server URL construction

    func testHTTPSServerURLIsUnchanged() {
        let base = URL(string: "https://127.0.0.1:8765")!
        let url = FicheroClient.makeServerURL(baseURL: base, transportMode: .https)
        XCTAssertEqual(url, base, "`.https` must leave the base URL untouched")
    }

    func testUDSServerURLEncodesSocketPathIntoAuthority() {
        let base = URL(string: "https://127.0.0.1:8765")!
        let socket = "/tmp/fichero-test.sock"
        let url = FicheroClient.makeServerURL(baseURL: base, transportMode: .uds(path: socket))

        XCTAssertEqual(url.scheme, "http+unix", "AsyncHTTPClient UDS scheme")
        // The socket path is percent-encoded into the authority ("/" -> "%2F"),
        // exactly like AsyncHTTPClient's URL(httpURLWithSocketPath:).
        XCTAssertEqual(url.absoluteString, "http+unix://%2Ftmp%2Ffichero-test.sock")
        // No path component, so the transport appends `/api/...` without a
        // stray leading double slash.
        XCTAssertTrue(url.path.isEmpty, "UDS base URL must carry an empty path")
    }

    // MARK: - Re-resolving the endpoint (activity.reconnects-after-engine-restart)

    func testReconfigureWithANewSocketPathDialsTheNewSocket() {
        // An engine that restarted under another socket path: the client must dial that, not the first connect's.
        let base = URL(string: "https://127.0.0.1:8765")!
        let client = FicheroClient(baseURL: base, transportMode: .uds(path: "/tmp/fichero-first.sock"))
        client.reconfigure(baseURL: base, transportMode: .uds(path: "/tmp/fichero-second.sock"))
        XCTAssertEqual(client.transportMode, .uds(path: "/tmp/fichero-second.sock"))
    }

    func testReconfigureBetweenTheSocketAndHTTPSSwitchesTheTransport() {
        let base = URL(string: "https://127.0.0.1:8765")!
        let client = FicheroClient(baseURL: base, transportMode: .uds(path: "/tmp/fichero-first.sock"))
        client.reconfigure(baseURL: base, transportMode: .https)
        XCTAssertEqual(client.transportMode, .https)
        XCTAssertTrue(client.transport is URLSessionTransport, "the https mode dials with URLSession again")
    }

    func testReconfigureWithNothingChangedKeepsTheTransport() {
        let base = URL(string: "https://127.0.0.1:8765")!
        let client = FicheroClient(baseURL: base, transportMode: .uds(path: "/tmp/fichero-first.sock"))
        let before = (client.transport as? PoolMonitoringTransport)?.pressure
        XCTAssertNotNil(before, "the UDS request transport is pool-accounted")
        client.reconfigure(baseURL: base, transportMode: .uds(path: "/tmp/fichero-first.sock"))
        XCTAssertTrue((client.transport as? PoolMonitoringTransport)?.pressure === before, "the same pool is kept when nothing differs")
    }

    // MARK: - Per-instance wiring (mixed transports in one app)

    func testConcurrentClientsCanUseDifferentTransports() {
        // A local UDS client and a remote HTTPS client must coexist; neither
        // construction should throw or share transport state.
        let local = FicheroClient(
            baseURL: URL(string: "https://127.0.0.1:8765")!,
            transportMode: .uds(path: "/tmp/fichero-local.sock")
        )
        let remote = FicheroClient(
            baseURL: URL(string: "https://remote.example:8765")!,
            transportMode: .https
        )
        // `api` is non-optional; a successful construction is the assertion.
        XCTAssertEqual(local.baseURL.absoluteString, "https://127.0.0.1:8765")
        XCTAssertEqual(remote.baseURL.absoluteString, "https://remote.example:8765")
    }

    func testDefaultClientInitIsHTTPS() {
        // Existing call sites that don't pass a mode keep HTTPS behavior.
        let client = FicheroClient()
        XCTAssertEqual(client.baseURL.absoluteString, "https://127.0.0.1:8765")
    }

    // MARK: - UDS auth (review CRITICAL-1)

    func testUDSHostPrefersBootstrapToken() {
        // A UDS `http+unix://…` connection is local-owner → must authenticate
        // with the bootstrap token. Without this it is treated as a remote host,
        // which attaches no token and 401s every authenticated endpoint.
        XCTAssertTrue(
            AuthTokenMiddleware.prefersLocalhostEngineToken(
                hostString: "http+unix://%2Ftmp%2Ffichero.sock"
            ),
            "UDS (http+unix) must prefer the local bootstrap token"
        )
    }

    func testRemoteHTTPSHostStaysRemote() {
        // Preserve existing behavior: a genuine remote host is not bootstrap.
        XCTAssertFalse(
            AuthTokenMiddleware.prefersLocalhostEngineToken(
                hostString: "https://remote.example:8765"
            ),
            "A remote HTTPS host must not use the bootstrap token"
        )
    }

    func testLoopbackHTTPSHostStillPrefersBootstrapToken() {
        // Regression guard: the http+unix addition must not disturb loopback.
        XCTAssertTrue(
            AuthTokenMiddleware.prefersLocalhostEngineToken(
                hostString: "https://127.0.0.1:8765"
            )
        )
    }
}
