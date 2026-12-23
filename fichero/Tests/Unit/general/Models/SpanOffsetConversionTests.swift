@testable import Fichero
import Foundation
import Testing

/// `etp.statement.anchor-offsets-are-half-open-code-points` (#7939): the app's one UTF-16 to code-point conversion.
@Suite("A selection's offsets are the engine's code points (#7939)")
struct SpanOffsetConversionTests {
    /// A combining accent, a character outside the Basic Multilingual Plane and a right-to-left word. The engine's
    /// `test_anchor_offsets_are_code_points.py` slices the same line at the same two integers.
    private let line = "Jose\u{301} 😀 שלום"

    @Test("a selection of the right-to-left word gives the engine's two integers")
    func selectionPastAccentAndEmoji() throws {
        let selection = (line as NSString).range(of: "שלום")
        #expect(selection == NSRange(location: 9, length: 4))
        #expect(CodePointOffset.of(utf16: selection.location, in: line) == 8)
        #expect(CodePointOffset.of(utf16: NSMaxRange(selection), in: line) == 12)
    }

    @Test("an offset between the two units of an emoji, or outside the text, names no place")
    func noPlace() {
        #expect(CodePointOffset.of(utf16: 7, in: line) == nil)
        #expect(CodePointOffset.of(utf16: 8, in: line) == 7)
        #expect(CodePointOffset.of(utf16: 14, in: line) == nil)
        #expect(CodePointOffset.of(utf16: -1, in: line) == nil)
        #expect(CodePointOffset.of(utf16: 13, in: line) == 12)
    }

    @Test("the Reader's mark sends the same two integers")
    func readerMarkUsesIt() {
        let lines = [ReaderMark.Line(segmentId: "s1", representationId: "r1", text: line)]
        let made = ReaderMark.requests(.unclear, lines: lines, selection: NSRange(location: 9, length: 4))
        #expect(made.map { [$0.charStart, $0.charEnd] } == [[8, 12]])
    }
}
