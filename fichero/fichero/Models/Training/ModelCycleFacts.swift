import Foundation

/// What the Model Cycle section says, worded from one answer of `GET /api/training/cycle`
/// (`compute.tune.loop-is-one-visible-cycle`, #5941): the six facts in the engine's order (teacher, set, place, cost,
/// score, the switch) and the offer waiting for the model. Pure, so each line the person reads is testable without a
/// rendered view. A fact the card does not hold reads `notRecorded`, never a figure.
struct ModelCycleFacts: Equatable {
    struct Row: Equatable {
        let label: String
        let value: String
    }

    /// A trained model that beat the step's reader past the noise band, with the A/B table.
    struct Offer: Equatable {
        let stepId: String
        let model: String
        let words: String
        /// The step's current reader, then the trained one, each with its error per step.
        let table: [Row]
    }

    static let notRecorded = "Not recorded"
    static let offered = "Offered"
    static let notOffered = "Not offered"

    let modelId: String
    let rows: [Row]
    let offer: Offer?
    /// When the engine gave this answer: shown beside it when a later read fails.
    let readAt: Date

    /// From the engine's answer as the generated client decoded it, read by its wire names.
    init?<Answer: Encodable>(answer: Answer, readAt: Date) {
        guard let data = try? JSONEncoder().encode(answer),
              let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return nil }
        self.init(json: json, readAt: readAt)
    }

    init?(json: [String: Any], readAt: Date) {
        guard let modelId = json["model"] as? String, let facts = json["facts"] as? [String: Any] else { return nil }
        self.modelId = modelId
        self.readAt = readAt
        rows = [
            Row(label: "Teacher", value: facts["teacher"] as? String ?? Self.notRecorded),
            Row(label: "Training Set", value: Self.setSize(facts["set"] as? [String: Any])),
            Row(label: "Trained On", value: (facts["place"] as? String).map { ModelNodeFacts.whereName($0) }
                ?? Self.notRecorded),
            Row(label: "Cost", value: (facts["cost"] as? Double).map { $0.formatted(.currency(code: "USD")) }
                ?? Self.notRecorded),
            Row(label: "Error per Step", value: Self.score(facts["score"] as? [String: Any])),
            Row(label: "Switch", value: facts["switch"] as? String == "offered" ? Self.offered : Self.notOffered)
        ]
        offer = (json["offer"] as? [String: Any]).flatMap { offer in
            guard let stepId = offer["step"] as? String, let model = offer["model"] as? String else { return nil }
            let table = (offer["table"] as? [[String: Any]] ?? []).compactMap { row in
                (row["model"] as? String).map {
                    Row(label: $0, value: ModelNodeFacts.percent(row["error_per_step"] as? Double))
                }
            }
            return Offer(stepId: stepId, model: model, words: offer["words"] as? String ?? "", table: table)
        }
    }

    /// "8 pages, 210 lines" or "1 page, 1 line", from the counts the card wrote: one localized sentence, each noun
    /// agreeing with its count by Foundation's inflection.
    static func setSize(_ set: [String: Any]?) -> String {
        guard let pages = set?["pages"] as? Int, let lines = set?["lines"] as? Int else { return notRecorded }
        let said = AttributedString(
            localized: "^[\(pages) page](inflect: true), ^[\(lines) line](inflect: true)",
            comment: "The size of a training set: its pages, then its lines")
        return String(said.characters)
    }

    /// The error per step with its range, then the base's beside it: "5.0% (4.0% to 6.0%); kraken-mccatmus 8.0%".
    /// One localized sentence for each shape of score, its figures as arguments.
    static func score(_ score: [String: Any]?) -> String {
        guard let score, let error = score["error_per_step"] as? Double else { return ModelNodeFacts.notEvaluated }
        let said = ModelNodeFacts.percent(error)
        let range = (score["range"] as? [Double]).flatMap { ends in
            ends.count == 2 ? ends.map { ModelNodeFacts.percent($0) } : nil
        }
        let base = (score["base"] as? [String: Any]).flatMap { base in
            (base["model"] as? String).map { ($0, ModelNodeFacts.percent(base["error_per_step"] as? Double)) }
        }
        switch (range, base) {
        case let (range?, base?):
            return String(
                localized: "\(said) (\(range[0]) to \(range[1])); \(base.0) \(base.1)",
                comment: "Error per step, its range, then the base model's name and its error per step")
        case let (range?, nil):
            return String(localized: "\(said) (\(range[0]) to \(range[1]))", comment: "Error per step, then its range")
        case let (nil, base?):
            return String(
                localized: "\(said); \(base.0) \(base.1)",
                comment: "Error per step, then the base model's name and its error per step")
        case (nil, nil):
            return said
        }
    }
}
