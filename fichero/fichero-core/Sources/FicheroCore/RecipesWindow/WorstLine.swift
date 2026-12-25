import Foundation

/// One held-out example the model got wrong: the editor's answer and the model's reading.
public struct WorstLine: Equatable {
    public let segment: String
    public let truth: String
    public let reading: String

    public init(segment: String, truth: String, reading: String) {
        self.segment = segment
        self.truth = truth
        self.reading = reading
    }

    /// The two texts one above the other with every differing character in square brackets in both, so the marks do not
    /// rest on colour (rule 3 of "How a score is shown"): "the" against "tbe" gives "t[h]e" and "t[b]e".
    public var marked: (truth: String, reading: String) {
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
