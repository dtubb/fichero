@testable import Fichero
import FicheroAPIClient
import SwiftUI
import XCTest

#if os(macOS)
/// #7337 (family of #6447, #5628): typing a key in Models > Providers aborted the app with AppKit's "too many
/// Update Constraints passes". The detail child of the `HSplitView` had `.frame(minWidth: 350)` and nothing
/// else, so its minimum size followed its content; when the key field's captions or the test status changed,
/// `SplitViewChildController.hostingView(_:didUpdateMinSize:maxSize:)` invalidated layout again, forever.
///
/// What breaks without the fix: the detail pane's min size follows its text, and laying it out in a real
/// `NSSplitView` raises (the exception aborts the test process) or never settles.
@MainActor
final class ProviderDetailSplitLayoutTests: XCTestCase {
    private func provider(name: String) throws -> Components.Schemas.ProviderResponse {
        let json = """
        {"id": "p-1", "name": "\(name)", "provider_type": "openrouter", "api_base": "https://openrouter.ai/api/v1",
         "enabled": true, "sort_order": 5, "has_api_key": false, "created_at": "2026-12-08T10:00:00Z"}
        """
        return try JSONDecoder().decode(Components.Schemas.ProviderResponse.self, from: Data(json.utf8))
    }

    private func spin(_ seconds: TimeInterval) async {
        try? await Task.sleep(nanoseconds: UInt64(seconds * 1_000_000_000))
    }

    func testTheRealProvidersViewLaysOutRepeatedlyWithALongNameInItsSplitView() async throws {
        let long = String(repeating: "a-very-long-provider-name-", count: 12)
        let service = ProviderAPIService(ficheroClient: FicheroClient(libraryPath: nil))
        func providersView(_ name: String) throws -> some View {
            ProvidersView(selected: try provider(name: name))
                .environment(service)
                .environment(AppState())
        }
        let host = NSHostingView(rootView: try providersView(long))
        host.frame = CGRect(x: 0, y: 0, width: 900, height: 600)
        let window = NSWindow(contentRect: host.frame, styleMask: [.titled, .resizable], backing: .buffered, defer: false)
        window.contentView = host
        defer { window.contentView = nil }

        for round in 0..<20 {
            host.rootView = try providersView(round.isMultiple(of: 2) ? long : "OpenRouter")
            host.setFrameSize(NSSize(width: round.isMultiple(of: 2) ? 900 : 700, height: 600))
            host.layoutSubtreeIfNeeded()
            window.layoutIfNeeded()
            await spin(0.02)
        }
        XCTAssertGreaterThanOrEqual(host.frame.width, 550, "the split view keeps both panes at their minimum widths")
    }
}
#endif
