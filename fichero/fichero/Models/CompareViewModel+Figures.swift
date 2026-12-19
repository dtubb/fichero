import FicheroAPIClient
import Foundation

/// What the compare views say about a reader's figure, a difference and a wait (#8124, rules 2, 3 and 7 of "How a score is
/// shown"). Words and marks only: the engine's numbers are not worked out here.
extension CompareViewModel {
    /// The sentence under a spinner while the engine lists the readers; Stop sits beside it (rule 7).
    static let waitingWords = "Asking which readers can take part…"

    /// A reader's figure in a column head, in words (rule 2); nil where the engine sent none.
    func headFigure(reader id: String) -> String? {
        readers.first { $0.id == id }?.measure?.cer.map { MeasureWords.wrongCharacters(rate: $0) }
    }

    /// The offsets of the characters of `text` that `other` does not have, in order (a longest-common-subsequence diff).
    /// The views mark them (bold and underlined), so a difference is never carried by colour alone.
    static func differingOffsets(of text: String, against other: String) -> Set<Int> {
        let removed = Array(text).difference(from: Array(other))
        var offsets = Set<Int>()
        for change in removed { if case .insert(let offset, _, _) = change { offsets.insert(offset) } }
        return offsets
    }

    /// Wipe's one line: reader A's own text up to the handle, reader B's own text from it. Two texts, each as its reader wrote
    /// it, never one text joined from the two.
    func wipeSides(of row: Row) -> (left: String, right: String) {
        let first = row.texts.first.flatMap { $0 } ?? ""
        let second = row.texts.dropFirst().first.flatMap { $0 } ?? ""
        return (String(first.prefix(charactersOnA(of: first))), String(second.dropFirst(charactersOnA(of: second))))
    }
}
