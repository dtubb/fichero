import FicheroAPIClient
import Foundation

/// What the Recipes model choice shows for one candidate beside its name (`source.try.test-on-your-material`, #2116): the
/// coverage band and who judged it, the measured score on this project's pages, the cost per page, and where it runs (its
/// privacy). The engine decides every figure and word; this only picks what to say. A measurement on the project's pages is
/// shown before the band, as it outranks it. Pure, so each surface says the same and a test can check it.
nonisolated struct CandidateEvidence: Equatable {
    /// "Covers the script (Loove)", "Covers the script (character set)", "Not known to cover the script", ... in the engine's words.
    let band: String
    /// "Measured on 6 pages: 4% errors", with a penalty's reason appended; nil when it was never tested here.
    let measured: String?
    /// "$0.0040 a page" from the measurement, else the card's own cost words; nil when neither is stated.
    let cost: String?
    /// "Stays on this Mac", "Runs on your own machine" or "Sent to the provider".
    let privacy: String

    static func of(_ candidate: Components.Schemas.ModelCandidate) -> CandidateEvidence {
        let band = candidate.coverage_words.isEmpty ? "Coverage not known" : candidate.coverage_words
        let measurement = candidate.measurement
        let measured = measurement.map { m -> String in
            let percent = Int((m.score * 100).rounded())
            let pages = m.pages == 1 ? "1 page" : "\(m.pages) pages"
            let base = "Measured on \(pages): \(percent)% errors"
            return m.penalty_reason.isEmpty ? base : "\(base) (\(m.penalty_reason))"
        }
        let cost: String? = measurement.map { String(format: "$%.4f a page", $0.cost_per_page) }
            ?? (candidate.cost.isEmpty ? nil : candidate.cost)
        let privacy: String = switch candidate.runs_where {
        case .this_mac: "Stays on this Mac"
        case .own_machine: "Runs on your own machine"
        case .provider: "Sent to the provider"
        }
        return CandidateEvidence(band: band, measured: measured, cost: cost, privacy: privacy)
    }
}
