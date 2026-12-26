import FicheroAPIClient
import Foundation
@testable import Fichero
import Testing

/// #2116: a candidate shows its band, its measured score, its cost per page and where it runs. What breaks without this: a model
/// tested on the project's pages looks like one never tested, or a cloud model does not say it sends the pages away.
@MainActor
@Suite("A candidate's evidence (#2116)")
struct CandidateEvidenceTests {
    private static func candidate(runs: String, cost: String = "", coverage: String = "Covers the script (Loove)", measurement: String? = nil) throws -> Components.Schemas.ModelCandidate {
        let json = """
        {"id":"x","name":"X","source":"remote","offered_because":"","pin":{},"jobs":["read-a-page"],"open_licence":true,"size":"",
         "measured":"","in_recipe_rules":true,"runs_where":"\(runs)","availability":"download","availability_words":"","chosen":false,
         "cost":"\(cost)","coverage":"covered","coverage_source":"loove","coverage_words":"\(coverage)"\(measurement.map { ",\"measurement\":\($0)" } ?? "")}
        """
        return try JSONDecoder().decode(Components.Schemas.ModelCandidate.self, from: Data(json.utf8))
    }

    @Test("an untested model shows its band and its own cost words, and says where it runs")
    func untested() throws {
        let e = CandidateEvidence.of(try Self.candidate(runs: "provider", cost: "About $0.01 a page"))
        #expect(e.band == "Covers the script (Loove)" && e.measured == nil)
        #expect(e.cost == "About $0.01 a page" && e.privacy == "Sent to the provider")
        #expect(CandidateEvidence.of(try Self.candidate(runs: "this_mac")).privacy == "Stays on this Mac")
    }

    @Test("a measurement on the project's pages is shown with its score, cost and any penalty's reason")
    func measured() throws {
        let m = #"{"score":0.042,"cer":0.03,"penalty":0.012,"penalty_reason":"3 lines with Latin letters","pages":6,"cost_per_page":0.004,"seconds_per_page":2.0,"reference":"corrected","date":"2026-12-24"}"#
        let e = CandidateEvidence.of(try Self.candidate(runs: "provider", cost: "About $0.01 a page", measurement: m))
        #expect(e.measured == "Measured on 6 pages: 4% errors (3 lines with Latin letters)")
        #expect(e.cost == "$0.0040 a page")
    }

    @Test("the row says the measurement first, then the band, then the cost and where it runs")
    func lines() throws {
        let m = #"{"score":0.042,"cer":0.03,"penalty":0.012,"penalty_reason":"","pages":1,"cost_per_page":0.004,"seconds_per_page":2.0,"reference":"corrected","date":"2026-12-24"}"#
        let tested = CandidateEvidence.of(try Self.candidate(runs: "provider", measurement: m)).lines
        #expect(tested == ["Measured on 1 page: 4% errors", "Covers the script (Loove)", "$0.0040 a page · Sent to the provider"])
        let untested = CandidateEvidence.of(try Self.candidate(runs: "this_mac")).lines
        #expect(untested == ["Covers the script (Loove)", "Stays on this Mac"])
    }
}
