@testable import Fichero
import AppKit
import FicheroAPIClient
import Foundation
import SwiftUI
import Testing

/// `models.window.shows-what-a-recipe-can-reach` and `models.search.is-the-finder` (#6588), over the engine's real
/// `GET /api/recipes/candidates` answer (`model_candidates.json`, captured from the route with a seeded store: an MLX
/// reader complete on this Mac, a bookmarked Hugging Face reader not downloaded whose licence is unstated, and the
/// built-in cards, among them Apple Vision refused for handwriting and Claude with no key).
@Suite struct ModelsWindowCandidatesAnswerTests {
    private static func answer() throws -> Components.Schemas.ModelCandidateList {
        var dir = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
        while !FileManager.default.fileExists(atPath: dir.appendingPathComponent("fichero-server/tests/contracts/fixtures").path) {
            let parent = dir.deletingLastPathComponent()
            try #require(parent.path != dir.path, "contract fixtures not found")
            dir = parent
        }
        let url = dir.appendingPathComponent("fichero-server/tests/contracts/fixtures/model_candidates.json")
        return try JSONDecoder().decode(Components.Schemas.ModelCandidateList.self, from: Data(contentsOf: url))
    }

    /// The window's store over the project's finder holding the route's answer: no other catalogue is read.
    private static func store() throws -> ModelsWindowStore {
        let client = FicheroClient(libraryPath: nil)
        return ModelsWindowStore(client: client, finder: ModelFinderStore(client: client, list: try answer()))
    }

    @Test("Usable now is the route's usable set: the reader here; never refused, bookmarked downloads or keyless cards")
    func usableNowEqualsTheRoutesUsableSet() throws {
        let store = try Self.store()
        #expect(store.cards(.usableNow, matching: "").map(\.id) == ["mlx:hf/acme/kept-reader@main"])
        let bookmarked = store.cards(.bookmarked, matching: "")
        #expect(bookmarked.map(\.id) == ["mlx:hf/acme/old-hands-reader@main"])
        #expect(ModelCandidateRules.usableWords(bookmarked[0].facts) == bookmarked[0].card.refused)
        let apple = try #require(store.finder.candidates.first { $0.id == "apple:vision/recognize-text@os" })
        #expect(ModelCandidateRules.usableWords(store.facts(apple)) == apple.refused)
    }

    @Test("Found and the Search field are the finder's kept cards in the engine's order, narrowed, drawn by the list")
    @MainActor func theSearchIsTheFinder() throws {
        let store = try Self.store()
        let kept = store.finder.candidates.filter { $0.bookmarkKey != nil }.map(\.id)
        #expect(store.cards(.found, matching: "").map(\.id) == kept)
        #expect(store.cards(.found, matching: "kept").map(\.id) == ["mlx:hf/acme/kept-reader@main"])
        #expect(store.cards(.found, matching: "nothing-has-this-name").isEmpty)

        var expansion = ModelsProviderTree.Expansion()
        let view = ModelCandidatesListView(store: store, list: .found, search: "kept", item: .found,
                                           expansion: Binding(get: { expansion }, set: { expansion = $0 }))
        let host = NSHostingView(rootView: view.frame(width: 600, height: 400))
        host.frame = CGRect(x: 0, y: 0, width: 600, height: 400)
        host.layoutSubtreeIfNeeded()
        #expect(host.fittingSize.height > 0)
    }
}
