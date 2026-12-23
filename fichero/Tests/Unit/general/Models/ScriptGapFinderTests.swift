@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// `source.recipe.candidates-by-script.no-reader-on-file` (#8373): the finder carries the engine's script gap and
/// bake-off offer when no card states or measures the asked script, and carries none when a card covers it.
@Suite struct ScriptGapFinderTests {
    private static func list(coverage: String?, gap: String?, offer: String?) throws -> Components.Schemas.ModelCandidateList {
        func field(_ name: String, _ value: String?) -> String {
            value.map { "\"\(name)\":\"\($0)\"," } ?? "\"\(name)\":null,"
        }
        let json = """
        {"job":"read-a-line","items":[],"count":0,"sources":[],\(field("coverage", coverage))\
        \(field("script_gap", gap))\(field("bakeoff_offer", offer))"search_job":null}
        """
        return try JSONDecoder().decode(Components.Schemas.ModelCandidateList.self, from: Data(json.utf8))
    }

    @Test("No reader on file: the finder says which script, and offers the bake-off")
    func noReaderOnFile() throws {
        let gap = "no reader on file reads Mong script; general vision models may: measure them on 5 pages"
        let offer = "measure them on a sample: the results update the cards"
        let store = ModelFinderStore(client: FicheroClient(libraryPath: nil),
                                     list: try Self.list(coverage: "none", gap: gap, offer: offer))
        #expect(store.scriptGap == gap)
        #expect(store.bakeoffOffer == offer)
    }

    @Test("A card covers the script: no gap and no offer")
    func coveredHasNoGap() throws {
        let store = ModelFinderStore(client: FicheroClient(libraryPath: nil),
                                     list: try Self.list(coverage: "read", gap: nil, offer: nil))
        #expect(store.scriptGap == nil)
        #expect(store.bakeoffOffer == nil)
    }
}
