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

    /// `models.providers.detail`: the Models window's provider page with a long name, a long summary and many long
    /// model names lays out repeatedly beside a list in a real `NSSplitView`. The page is a local server's, whose models
    /// are the models answer's rows drawn as cards (`models.cards.one-card-view`); a cloud page draws its chosen models.
    func testTheModelsWindowProviderPageLaysOutRepeatedlyWithLongContent() async throws {
        let long = String(repeating: "a-very-long-provider-name-", count: 12)
        let row = ModelsProviderRules.rows(
            catalog: [.init(type: "ollama", name: long, summary: long, isLocal: true, isBuiltin: false, hasKey: true)],
            added: [.init(type: "ollama", enabled: true, hasKey: true, error: nil)]
        )[0]
        let store = ModelsProvidersStore(service: ProviderAPIService(ficheroClient: FicheroClient(libraryPath: nil)))
        func page(_ models: [String]) -> some View {
            ModelsProviderPage(row: row, store: store, rows: models.map {
                ActivityModelEntry(id: "this-mac|\(long)|\($0)", name: $0, place: .thisMac, provider: long)
            })
                .frame(minWidth: 350, idealWidth: 520, maxWidth: .infinity, maxHeight: .infinity)
        }
        let longModels = (0..<30).map { "\(long)-\($0)" }
        let list = NSHostingView(rootView: Color.clear.frame(minWidth: 200, idealWidth: 280, maxWidth: 420))
        let host = NSHostingView(rootView: page(longModels))
        let split = NSSplitView(frame: CGRect(x: 0, y: 0, width: 900, height: 600))
        split.isVertical = true
        split.addArrangedSubview(list)
        split.addArrangedSubview(host)
        let window = NSWindow(contentRect: split.frame, styleMask: [.titled, .resizable], backing: .buffered, defer: false)
        window.contentView = split
        defer { window.contentView = nil }

        for round in 0..<20 {
            host.rootView = page(round.isMultiple(of: 2) ? longModels : [])
            // The Models window never goes under `ModelsWindow`'s `minWidth: 900`; a plain NSSplitView does not
            // honour the page's SwiftUI minimum, so the widths stay inside the window's own range.
            split.setFrameSize(NSSize(width: round.isMultiple(of: 2) ? 900 : 1100, height: 600))
            split.layoutSubtreeIfNeeded()
            window.layoutIfNeeded()
            await spin(0.02)
        }
        XCTAssertGreaterThanOrEqual(host.frame.width, 350, "the provider page keeps its minimum width")
    }
}
#endif
