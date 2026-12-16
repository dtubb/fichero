import FicheroAPIClient
import Foundation
import Observation

/// The precision of each maker on the names a person reviewed (`kg.teach.precision-from-review-decisions`, #5545, #7758),
/// as the Models window shows it. The engine works the figures out and answers `GET /api/kg/review-precision`: per maker
/// (provider, model, prompt version) and per kind of name, how many of the reviewed names a person verified, and how many
/// were reviewed. The app only words them; it never counts or divides.
enum ReviewedNames {
    static let title = "Names a person reviewed"
    /// What a maker with none of its names reviewed reads, in place of a figure.
    static let notReviewed = "not reviewed"

    /// The block is shown on the dev tier only.
    static func isShown(on tier: FeatureTier) -> Bool { tier == .dev }
    /// What a maker whose steps carry no prompt version reads.
    static let noPromptVersion = "no prompt version"

    /// One maker's line for one kind of name.
    struct Row: Equatable, Identifiable {
        let id: String
        /// "provider · model · prompt version", the maker as the person knows it.
        let maker: String
        let kind: String
        /// "80% of 10 reviewed" or "not reviewed".
        let figure: String
        /// The engine's words that the figure is of the reviewed names only ("of the reviewed, not of all"); nil with no figure.
        let caveat: String?

        init(id: String, maker: String, kind: String, figure: String, caveat: String?) {
            self.id = id
            self.maker = maker
            self.kind = kind
            self.figure = figure
            self.caveat = caveat
        }

        init(_ row: Components.Schemas.MakerPrecision) {
            let provider = row.provider ?? "unknown provider"
            let model = row.model ?? "unknown model"
            maker = [provider, model, row.promptVersion ?? ReviewedNames.noPromptVersion].joined(separator: " · ")
            kind = row.category
            id = [maker, row.runId ?? "", row.category].joined(separator: "|")
            if row.reviewed > 0, let precision = row.precision {
                figure = "\(Int((precision * 100).rounded()))% of \(row.reviewed) reviewed"
                caveat = row.note
            } else {
                figure = ReviewedNames.notReviewed
                caveat = nil
            }
        }
    }

    /// The rows for names (statements are not shown here), as the engine answered, sorted as it sorted them.
    static func rows(_ answer: Components.Schemas.ReviewPrecision) -> [Row] {
        answer.makers.filter { $0.kind == "name" }.map(Row.init)
    }

    @MainActor
    @Observable
    final class Model {
        private(set) var rows: [Row] = []
        private(set) var errorMessage: String?

        /// Read the figures again; a failed read says so and keeps the rows that were showing.
        func load(using client: FicheroClient?) async {
            guard let client else { rows = []; return }
            do {
                rows = ReviewedNames.rows(try await client.api.getReviewPrecisionApiKgReviewPrecisionGet().ok.body.json)
                errorMessage = nil
            } catch {
                if error.isCancellationError { return }
                errorMessage = "Could not read the reviewed names: \(error.localizedDescription)"
            }
        }
    }
}
