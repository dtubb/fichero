import Foundation

/// What a person types into a card's edit field becomes the engine's value for it (`models.card.editable`, #6588).
public enum ModelsCardEditRules {
    public static let numberFields: Set<String> = ["cer_published", "memory_gb"]
    public static let listFields: Set<String> = ["languages", "scripts", "handwriting_scripts", "material"]

    /// The engine's value for what the person typed: a list of words, a number or text; nil leaves the field as it is.
    public static func value(_ key: String, typed: String) -> Any? {
        let text = typed.trimmingCharacters(in: .whitespaces)
        if listFields.contains(key) {
            return text.split(separator: ",").map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
        }
        if numberFields.contains(key) { return Double(text) }
        return text
    }

    /// The engine's values for the words a card's edit was read back as: a list field a list, a number field a number, so the
    /// PUT that undoes an edit is accepted (a field whose words are not a number is left out).
    public static func fields(_ words: [String: String]) -> [String: Any] {
        words.reduce(into: [:]) { result, pair in
            if let typed = value(pair.key, typed: pair.value) { result[pair.key] = typed }
        }
    }
}
