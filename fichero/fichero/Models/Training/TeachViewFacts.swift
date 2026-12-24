import Foundation

/// What a step's Teach view says, worded from `GET /api/training/tree` and `GET /api/training/steps/{id}/trend`
/// (`training-window.stage.truth-listed-with-links`, `.measure-fits-the-stage`, `.trend`, #7714). Pure, so each line the
/// person reads is testable without a rendered view. A figure the engine did not give is a sentence, never a dash.
struct TeachViewFacts: Equatable {
    /// One kept evaluation: the model, when, how many examples and the range around its error per step.
    struct Point: Equatable {
        let model: String
        let date: String
        let pages: Int
        let errorPerStep: Double
        let range: ClosedRange<Double>?
        /// The worst held-out examples of this evaluation, when the engine kept them.
        let worst: [WorstLine]
        /// What hovering the point names: its model, date, examples and range.
        var help: String {
            "\(model), \(date), \(Self.examples(pages)), \(TeachViewFacts.rangeWords(range))"
        }
        static func examples(_ pages: Int) -> String { pages == 1 ? "1 page" : "\(pages) pages" }
    }

    /// The points on one held-out set; a later line says why it began.
    struct Line: Equatable {
        let points: [Point]
        let newBecause: String?
    }

    /// A switch of the step's model, shown as a mark on the trend.
    struct Switch: Equatable {
        let date: String
        let from: String
        let replacement: String
        let madeBy: String
    }

    let stepName: String
    /// The tree row's id, the path of the trend read.
    let stepId: String
    let unit: String?
    let stateText: String
    let reason: String?
    /// The editors' ground truth counted, and the answers other people gave.
    let truthPages: Int
    let truthLines: Int
    let othersCount: Int
    let measureName: String?
    let lines: [Line]
    let switches: [Switch]

    static let noTruthSentence = "No corrected examples yet, so nothing can be scored."
    static let noEvaluationSentence = "Not measured yet: this step has no kept evaluation."

    /// The tree's row for this step by name, with the project's truth; nil when the tree has no such step.
    init?(tree: [String: Any], trend: [String: Any]?, stepName: String) {
        let rows = tree["rows"] as? [[String: Any]] ?? []
        guard let row = rows.first(where: { ($0["name"] as? String)?.lowercased() == stepName.lowercased() }) else { return nil }
        self.stepName = stepName
        stepId = row["id"] as? String ?? ""
        unit = row["unit"] as? String
        let state = row["state"] as? [String: Any]
        stateText = state?["text"] as? String ?? ""
        reason = row["reason"] as? String
        let truth = tree["truth"] as? [String: Any]
        truthPages = truth?["pages"] as? Int ?? 0
        truthLines = truth?["lines"] as? Int ?? 0
        othersCount = (truth?["others"] as? [String: Any])?["count"] as? Int ?? 0
        measureName = (row["contract"] as? [String: Any])?["measure"] as? String
        lines = (trend?["lines"] as? [[String: Any]] ?? []).map { line in
            Line(points: (line["points"] as? [[String: Any]] ?? []).compactMap(Self.point), newBecause: line["new_because"] as? String)
        }
        switches = (trend?["switches"] as? [[String: Any]] ?? []).map {
            Switch(date: $0["at"] as? String ?? "", from: Self.modelName($0["from"]),
                   replacement: Self.modelName($0["to"]), madeBy: $0["by"] as? String ?? "")
        }
    }

    /// A model pin as the engine sends it: `{"trained": "<model>"}`, or a bare name.
    private static func modelName(_ pin: Any?) -> String {
        if let name = pin as? String { return name }
        return (pin as? [String: Any])?.values.compactMap { $0 as? String }.first ?? ""
    }

    private static func point(_ json: [String: Any]) -> Point? {
        guard let model = json["model"] as? String, let error = json["error_per_step"] as? Double else { return nil }
        let band = json["range"] as? [Double]
        return Point(model: model, date: json["at"] as? String ?? "", pages: json["pages"] as? Int ?? 0, errorPerStep: error,
                     range: band.flatMap { $0.count == 2 && $0[0] <= $0[1] ? $0[0]...$0[1] : nil },
                     worst: (json["worst_lines"] as? [[String: Any]] ?? []).map {
                         WorstLine(segment: $0["segment"] as? String ?? "", truth: $0["truth"] as? String ?? "",
                                   reading: $0["reading"] as? String ?? "")
                     })
    }

    static func rangeWords(_ range: ClosedRange<Double>?) -> String {
        guard let range else { return "too few pages to give a range" }
        return "between \(percent(range.lowerBound)) and \(percent(range.upperBound))"
    }

    private static func percent(_ value: Double) -> String { String(format: "%.1f%%", value * 100) }

    /// The ground truth in the step's unit, the editors' only; the others are one line beneath.
    var truthLine: String {
        guard truthPages > 0 else { return Self.noTruthSentence }
        return "\(truthLines) corrected lines on \(truthPages) pages, by the project's editors"
    }

    /// "Kept, not ground truth" with the count; nil when nobody else answered.
    var othersLine: String? {
        othersCount > 0 ? "\(othersCount) answers from other people: kept, not ground truth" : nil
    }

    /// The latest kept evaluation said in plain words with what it rests on, or the sentence for a step never measured.
    var measureLine: String {
        guard let last = lines.last?.points.last else { return Self.noEvaluationSentence }
        let name = measureName ?? "Error per step"
        return "\(name): \(Self.percent(last.errorPerStep)) for \(last.model), \(Self.rangeWords(last.range)), "
            + "on \(Point.examples(last.pages)) held out, \(last.date)"
    }
}
