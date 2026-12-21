/// The card's taxonomy lines on an entity (`EntityCardSection`): its kinds, the sources' word, and each category
/// with its state, so a proposal reads as proposed and not as a fact.
enum EntityCardSection {
    static func lines(kinds: [String], sourceWord: String?, memberships: [(category: String, state: String)]) -> [String] {
        var out: [String] = []
        if !kinds.isEmpty { out.append("Kind: " + kinds.joined(separator: ", ")) }
        if let sourceWord, !sourceWord.isEmpty { out.append("Sources' word: " + sourceWord) }
        for m in memberships where m.state != "rejected" {
            out.append("Category: " + m.category + (m.state == "proposed" ? " (proposed)" : ""))
        }
        return out
    }
}
