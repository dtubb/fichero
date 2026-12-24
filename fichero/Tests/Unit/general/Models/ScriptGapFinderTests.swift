@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// `source.recipe.candidates-by-script.no-reader-on-file` (#8373): the finder carries the engine's script gap and
/// bake-off offer when no card states or measures the asked script, and carries none when a card covers it.
@MainActor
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

    private static func card(scriptFit: String?) throws -> Components.Schemas.ModelCandidate {
        let field = scriptFit.map { ",\"script_fit\":\"\($0)\"" } ?? ""
        let json = """
        {"id":"hub:reader","name":"A reader","source":"remote","offered_because":"","pin":{},
         "jobs":["read-a-line"],"open_licence":true,"size":"","measured":"","in_recipe_rules":true,
         "runs_where":"this_mac","availability":"download","availability_words":"Download","chosen":false\(field)}
        """
        return try JSONDecoder().decode(Components.Schemas.ModelCandidate.self, from: Data(json.utf8))
    }

    @Test("script_fit is said in words on the card; no script asked says nothing")
    func scriptFitWords() throws {
        let words: [(String, String)] = [
            ("not-read", "Its card names other scripts, not this one"),
            ("measured", "Measured on this project's pages for this script"),
            ("stated", "Its card states this script (not measured)"),
            ("unstated", "Its card names no script: unknown for this one")
        ]
        for (fit, said) in words {
            #expect(ModelFinderCard.scriptFitWords(try Self.card(scriptFit: fit)) == said)
        }
        #expect(ModelFinderCard.scriptFitWords(try Self.card(scriptFit: nil)) == nil)
    }

    @Test("A card covers the script: no gap and no offer")
    func coveredHasNoGap() throws {
        let store = ModelFinderStore(client: FicheroClient(libraryPath: nil),
                                     list: try Self.list(coverage: "read", gap: nil, offer: nil))
        #expect(store.scriptGap == nil)
        #expect(store.bakeoffOffer == nil)
    }
}
