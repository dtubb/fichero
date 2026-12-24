import Foundation

/// The Teach view's one table and its worst examples (`training-window.stage.teacher-and-students`, `.worst-first`,
/// `.switch.offered-within-the-margin`, #7715). Pure, worded from the trend's latest held-out line and the offers the
/// engine holds; nothing here knows a kind of step, so a reader, a segmenter or a step the app has never seen draws the
/// same (`training-window.one-mechanism`).
struct TeachTableFacts: Equatable {
    /// A model offered for the step: the engine writes one only when its gate passed (`distill.gate.one-rule`).
    struct Offer: Equatable {
        let stepId: String
        let model: String
        let words: String
    }

    struct Row: Equatable {
        let model: String
        let isCurrent: Bool
        /// The error in words, with its range.
        let score: String
        /// "2.1 points better than mybase", empty on the current model's own row.
        let difference: String
        /// The gate's verdict in words; for a row that can be switched to, the engine's own sentence.
        let verdict: String
        let offer: Offer?
        /// Use This is offered only on a row whose gate passed.
        var canUse: Bool { offer != nil }
        var lost: Bool { !isCurrent && offer == nil }
    }

    /// The result in one sentence, above the table.
    let headline: String
    let rows: [Row]
    /// The worst held-out examples of the latest evaluation, ten at most.
    let worst: [WorstLine]

    static let noCandidateSentence = "No candidate has been measured beside the current model yet."
    static let noWorstSentence = "No worst examples are kept for this evaluation."

    /// `current` is the model the step reads with now; nil when its history names none.
    init(facts: TeachViewFacts, offers: [Offer]) {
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

/// One held-out example the model got wrong: the editor's answer and the model's reading.
struct WorstLine: Equatable {
    let segment: String
    let truth: String
    let reading: String

    /// The two texts one above the other with every differing character in square brackets in both, so the marks do not
    /// rest on colour (rule 3 of "How a score is shown"): "the" against "tbe" gives "t[h]e" and "t[b]e".
    var marked: (truth: String, reading: String) {
        let truthText = Array(truth), readText = Array(reading)
        let steps = readText.difference(from: truthText)
        var gone = Set<Int>(), added = Set<Int>()
        for step in steps {
            switch step {
            case .remove(let offset, _, _): gone.insert(offset)
            case .insert(let offset, _, _): added.insert(offset)
            }
        }
        return (Self.bracket(truthText, gone), Self.bracket(readText, added))
    }

    private static func bracket(_ text: [Character], _ marked: Set<Int>) -> String {
        var out = "", open = false
        for (index, character) in text.enumerated() {
            if marked.contains(index) != open { out += open ? "]" : "["; open.toggle() }
            out.append(character)
        }
        return open ? out + "]" : out
    }
}
