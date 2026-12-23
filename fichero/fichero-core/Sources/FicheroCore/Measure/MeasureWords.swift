import Foundation

/// A measure's figure in words, the one way, wherever a score is drawn (`training.eval.figures-in-plain-words`, rule 2 of
/// "How a score is shown", #8124). The engine's rate in, a sentence out; no percentage and no abbreviation stands in a cell.
public enum MeasureWords {
    /// "about 4 wrong characters in 100": the rate (0...1) times 100, rounded to a whole number.
    /// Below 1 it reads "fewer than 1 wrong character in 100"; with no edit, "no wrong characters".
    public static func wrongCharacters(rate: Double) -> String {
        if rate <= 0 { return "no wrong characters" }
        let per100 = (rate * 100).rounded()
        if per100 < 1 { return "fewer than 1 wrong character in 100" }
        return "about \(Int(per100)) wrong characters in 100"
    }

    /// The same figure for a column that already says what it measures: "about 4" (the whole words are its help).
    public static func shortForm(rate: Double) -> String {
        if rate <= 0 { return "none" }
        let per100 = (rate * 100).rounded()
        return per100 < 1 ? "fewer than 1" : "about \(Int(per100))"
    }

    /// The detail (a cell's help): the abbreviation and the percentage live here and nowhere else.
    public static func detail(rate: Double) -> String {
        "CER \(String(format: "%.1f", rate * 100))%"
    }
}
