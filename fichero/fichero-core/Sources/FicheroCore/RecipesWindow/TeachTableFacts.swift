import Foundation

/// The Teach view's one table and its worst examples (`training-window.stage.teacher-and-students`, `.worst-first`,
/// `.switch.offered-within-the-margin`, #7715). Pure, worded from the trend's latest held-out line and the offers the
/// engine holds; nothing here knows a kind of step, so a reader, a segmenter or a step the app has never seen draws the
/// same (`training-window.one-mechanism`).
public struct TeachTableFacts: Equatable {
    /// A model offered for the step: the engine writes one only when its gate passed (`distill.gate.one-rule`).
    public struct Offer: Equatable {
        public let stepId: String
        public let model: String
        public let words: String

        public init(stepId: String, model: String, words: String) {
            self.stepId = stepId
            self.model = model
            self.words = words
        }
    }

    public struct Row: Equatable {
        public let model: String
        public let isCurrent: Bool
        /// The error in words, with its range.
        public let score: String
        /// "2.1 points better than mybase", empty on the current model's own row.
        public let difference: String
        /// The gate's verdict in words; for a row that can be switched to, the engine's own sentence.
        public let verdict: String
        public let offer: Offer?
        /// Use This is offered only on a row whose gate passed.
        public var canUse: Bool { offer != nil }
        public var lost: Bool { !isCurrent && offer == nil }
    }

    /// The result in one sentence, above the table.
    public let headline: String
    public let rows: [Row]
    /// The worst held-out examples of the latest evaluation, ten at most.
    public let worst: [WorstLine]

    public static let noCandidateSentence = "No candidate has been measured beside the current model yet."
    public static let noWorstSentence = "No worst examples are kept for this evaluation."

    /// `current` is the model the step reads with now; nil when its history names none.
    public init(facts: TeachViewFacts, offers: [Offer]) {
        let latest = facts.lines.last?.points ?? []
        let current = facts.switches.last?.replacement
        var newest: [String: TeachViewFacts.Point] = [:]
        for point in latest { newest[point.model] = point }
        let order = latest.map(\.model).reduce(into: [String]()) { if !$0.contains($1) { $0.append($1) } }
        let base = current.flatMap { newest[$0] }
        rows = order.compactMap { model -> Row? in
            guard let point = newest[model] else { return nil }
            let isCurrent = model == current
            let offer = isCurrent ? nil : offers.first { $0.model == model }
            return Row(model: model, isCurrent: isCurrent,
                       score: "\(Self.percent(point.errorPerStep)), \(TeachViewFacts.rangeWords(point.range))",
                       difference: Self.difference(point, against: base, currentName: current),
                       verdict: Self.verdict(point, base: base, isCurrent: isCurrent, offer: offer),
                       offer: offer)
        }
        let pages = latest.last?.pages ?? 0
        if let winner = rows.first(where: \.canUse), let offer = winner.offer {
            let beat = "\(winner.model) beat the current model on \(TeachViewFacts.Point.examples(pages))."
            headline = offer.words.isEmpty ? beat : offer.words
        } else if rows.count > 1 {
            headline = "No candidate beat the current model past the noise band on \(TeachViewFacts.Point.examples(pages))."
        } else {
            headline = Self.noCandidateSentence
        }
        worst = Array((latest.last?.worst ?? []).prefix(10))
    }

    private static func percent(_ value: Double) -> String { String(format: "%.1f%%", value * 100) }

    private static func difference(_ point: TeachViewFacts.Point, against base: TeachViewFacts.Point?, currentName: String?) -> String {
        guard let base, let currentName, point.model != currentName else { return "" }
        let points = (base.errorPerStep - point.errorPerStep) * 100
        if abs(points) < 0.05 { return "the same as \(currentName)" }
        return String(format: "%.1f points %@ than %@", abs(points), points > 0 ? "better" : "worse", currentName)
    }

    private static func verdict(_ point: TeachViewFacts.Point, base: TeachViewFacts.Point?, isCurrent: Bool, offer: Offer?) -> String {
        if isCurrent { return "The step reads with this model now." }
        if offer != nil { return "Better than the current model past the noise band: it can be switched to." }
        guard let base else { return "The step's current model has no evaluation on these examples to compare with." }
        return point.errorPerStep < base.errorPerStep
            ? "Better, but not past the noise band: not offered." : "Not better than the current model: not offered."
    }
}
