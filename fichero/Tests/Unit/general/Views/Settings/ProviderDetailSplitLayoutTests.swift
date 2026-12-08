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

    func testALongNameAndKeyPaneLaysOutRepeatedlyInTheSplitView() async throws {
        let long = String(repeating: "a-very-long-provider-name-", count: 12)
        let service = ProviderAPIService(ficheroClient: FicheroClient(libraryPath: nil))
        func detail(_ name: String) throws -> some View {
            ProviderDetailView(provider: try provider(name: name), catalogEntry: nil, onUpdate: {})
                .environment(service)
                .environment(AppState())
                .frame(minWidth: 350, idealWidth: 520, maxWidth: .infinity, maxHeight: .infinity)
        }
        let list = NSHostingView(rootView: Color.clear.frame(minWidth: 200, idealWidth: 280, maxWidth: 420))
        let host = NSHostingView(rootView: try detail(long))
        let split = NSSplitView(frame: CGRect(x: 0, y: 0, width: 900, height: 600))
        split.isVertical = true
        split.addArrangedSubview(list)
        split.addArrangedSubview(host)
        let window = NSWindow(contentRect: split.frame, styleMask: [.titled, .resizable], backing: .buffered, defer: false)
        window.contentView = split
        defer { window.contentView = nil }

        for round in 0..<20 {
            host.rootView = try detail(round.isMultiple(of: 2) ? long : "OpenRouter")
            split.setFrameSize(NSSize(width: round.isMultiple(of: 2) ? 900 : 700, height: 600))
            split.layoutSubtreeIfNeeded()
            window.layoutIfNeeded()
            await spin(0.02)
        }
        XCTAssertGreaterThanOrEqual(host.frame.width, 350, "the detail pane keeps its minimum width")
    }

    /// Every split child that is a content-sized pane is pinned by an ideal and a maximum, not only a minimum.
    func testNoSplitChildHasOnlyAMinimumWidth() throws {
        for path in ["Views/Settings/AI/AIProviders/ProvidersView.swift", "Views/Settings/MCP/MCPServersView.swift",
                     "Views/Library/Automation/ScheduleEditorView.swift", "Views/Library/Automation/TriggerEditorView.swift",
                     "Views/Workflow/Canvas/WorkflowDiagramPreview.swift"] {
            let source = try AppSource.text(path)
            for line in source.split(separator: "\n") where line.contains(".frame(minWidth:") && !line.contains("minHeight") {
                XCTAssertTrue(line.contains("maxWidth"), "\(path): \(line.trimmingCharacters(in: .whitespaces)) has a minimum without a maximum")
            }
        }
    }
}
#endif
