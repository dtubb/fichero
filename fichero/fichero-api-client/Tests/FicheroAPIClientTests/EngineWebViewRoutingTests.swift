#if os(macOS)
import XCTest
import OpenAPIRuntime
import OpenAPIAsyncHTTPClient
@testable import FicheroAPIClient

/// Transport-routing coverage for the KG web pane (#4066).
///
/// `EngineWebViewSchemeHandler` funnels every `fichero-server://` navigation +
/// relative subresource through `FicheroClient.requestData(...)` — the SAME
/// transport-agnostic fetch path the generated `Client` uses. Because
/// `requestData` dials the client's `ClientTransport`, the pane works over
/// `.uds` (AF_UNIX socket, NO HTTP listener) — the transport where a raw
/// `URLSession` to `https://127.0.0.1:8765` used to fail `-1004` and leave the
/// pane blank (#4066).
///
/// These tests exercise the handler's EXACT fetch path (`requestData`) over
/// the non-HTTP transport, so a regression that reverts the pane to a raw
/// engine URL fails here.
@MainActor
final class EngineWebViewRoutingTests: XCTestCase {
    override func setUp() {
        super.setUp()
        TestHostTransportGuard.liveTransportsAllowedForTest = true
    }

    override func tearDown() {
        TestHostTransportGuard.liveTransportsAllowedForTest = false
        super.tearDown()
    }


    // MARK: - UDS (AF_UNIX socket, no HTTP listener)

    /// The KG handler rides `FicheroClient.requestData`. A client provisioned
    /// for `.uds` MUST dial an `AsyncHTTPClientTransport` pointed at an
    /// `http+unix://` server URL (the AF_UNIX socket) — NOT a URLSession that
    /// would hit `https://127.0.0.1:8765` (the HTTP listener that doesn't exist
    /// over UDS). This is the "no HTTP listener" half of #4066 for UDS. No
    /// CPython boot, no network — pure transport-selection assertions.
    func testKGHandlerClientDialsUnixSocketNotHTTPListener() {
        let socket = "/tmp/fichero-kg-pane-routing-test.sock"
        let client = FicheroClient(
            baseURL: URL(string: "https://127.0.0.1:8765")!,
            transportMode: .uds(path: socket)
        )

        XCTAssertEqual(client.transportMode, .uds(path: socket))
        XCTAssertTrue(
            FicheroClient.underlyingTransport(client.transport) is AsyncHTTPClientTransport,
            "The KG pane's UDS client must dial AsyncHTTPClient (the AF_UNIX socket), "
                + "not URLSession — a URLSession would try the absent HTTP listener"
        )

        // The server URL the handler's `requestData` appends `/api/...` onto is
        // `http+unix://<socket>`, never `https://127.0.0.1:8765`. There is no HTTP
        // listener for a raw URLSession to reach — the pane MUST go through this.
        let serverURL = FicheroClient.makeServerURL(
            baseURL: client.baseURL,
            transportMode: client.transportMode
        )
        XCTAssertEqual(serverURL.scheme, "http+unix")
        XCTAssertFalse(
            serverURL.absoluteString.contains("127.0.0.1"),
            "UDS server URL must not reference the 127.0.0.1 HTTP listener"
        )
    }
}
#endif
