import FicheroAPIClient
import Foundation
@testable import Fichero
import Testing

/// #2116: what the "Test on these pages" button says once the engine has planned the run. What breaks without this: a run that
/// can spend money does not say how much, or the cap it was held to.
@MainActor
@Suite("Test on these pages (#2116)")
struct MaterialTestStoreTests {
    private static func started(candidates: [String], pages: Int, cost: Double, cap: Double) throws -> Components.Schemas.MaterialTestStarted {
        let names = candidates.map { "\"\($0)\"" }.joined(separator: ",")
        let json = #"{"job_id":"j1","candidates":[\#(names)],"spares":[],"estimated_cost_usd":\#(cost),"cap_usd":\#(cap),"pages":\#(pages)}"#
        return try JSONDecoder().decode(Components.Schemas.MaterialTestStarted.self, from: Data(json.utf8))
    }

    @Test("the summary names the models, the pages, the estimate and the cap the run is held to")
    func summary() throws {
        let one = try Self.started(candidates: ["a"], pages: 1, cost: 0.04, cap: 1)
        #expect(MaterialTestStore.summary(one) == "Testing 1 model on 1 page; about $0.04 of at most $1.00. It runs in Activity.")
        let many = try Self.started(candidates: ["a", "b", "c"], pages: 6, cost: 0.5, cap: 2)
        #expect(MaterialTestStore.summary(many) == "Testing 3 models on 6 pages; about $0.50 of at most $2.00. It runs in Activity.")
    }

    @Test("a run is always offered with a cap")
    func capDefault() {
        #expect(MaterialTestStore.defaultCapUSD > 0)
        let store = MaterialTestStore(client: FicheroClient(libraryPath: "/tmp/test-material-cap.fichero"))
        #expect(store.capUSD == MaterialTestStore.defaultCapUSD)
        #expect(!store.acceptUnpriced, "an unpriced model is never tested unless the person says so")
    }

    @Test("a run is followed until it is done, failed, cancelled or cleared")
    func finalStates() {
        #expect(MaterialTestStore.finalStates == ["done", "failed", "cancelled", "cleared"])
        #expect(!MaterialTestStore.finalStates.contains("running"))
    }
}
