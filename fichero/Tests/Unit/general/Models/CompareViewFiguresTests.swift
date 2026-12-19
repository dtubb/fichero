@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// How the compare views say a figure, a difference and a wait (#8124, rules 2, 3 and 7 of "How a score is shown").
struct CompareViewFiguresTests {
    private func model(cer: String = "0.042") throws -> CompareViewModel {
        let json = """
        {"page_id":"p1","readers":[{"id":"a","label":"A","kind":"candidate","measure":{"cer":\(cer)}},
                                   {"id":"b","label":"B","kind":"candidate"}],
         "lines":[{"order":0,"differs":true,"picked_by_person":false,
                   "readings":[{"reader_id":"a","text":"Yten dixo"},{"reader_id":"b","text":"Item dixo"}],"words":[]}]}
        """
        let answer = try JSONDecoder().decode(Components.Schemas.CompareReadersResponse.self, from: Data(json.utf8))
        return CompareViewModel(answer: answer, platform: .mac)
    }

    @Test("a reader's column head carries its wrong characters in 100, in words, and none where the engine sent none")
    func headFigure() throws {
        let model = try model()
        #expect(model.headFigure(reader: "a") == "about 4 wrong characters in 100")
        #expect(model.headFigure(reader: "b") == nil)
    }

    @Test("a figure's words: rounded, below one, none; the percentage lives in the detail only")
    func words() {
        #expect(MeasureWords.wrongCharacters(rate: 0.042) == "about 4 wrong characters in 100")
        #expect(MeasureWords.wrongCharacters(rate: 0.004) == "fewer than 1 wrong character in 100")
        #expect(MeasureWords.wrongCharacters(rate: 0) == "no wrong characters")
        #expect(MeasureWords.shortForm(rate: 0.042) == "about 4")
        #expect(MeasureWords.detail(rate: 0.042) == "CER 4.2%")
        #expect(!MeasureWords.wrongCharacters(rate: 0.042).contains("%"))
    }

    @Test("a line that differs marks the characters that differ, not the whole line")
    func marksCharacters() {
        #expect(CompareViewModel.differingOffsets(of: "Yten dixo", against: "Item dixo") == [0, 3])
        #expect(CompareViewModel.differingOffsets(of: "que", against: "que").isEmpty)
        #expect(CompareViewModel.differingOffsets(of: "abc", against: "ac") == [1])
    }

    @Test("Wipe shows each reader's own text on its side of the handle, never one text joined from two")
    func wipeNeverJoins() throws {
        var model = try model()
        model.moveHandle(to: 0.5)
        let sides = model.wipeSides(of: model.rows[0])
        #expect(sides.left == "Yten")
        #expect(sides.right == " dixo")
        model.moveHandle(to: 1)
        #expect(model.wipeSides(of: model.rows[0]).left == "Yten dixo")
        #expect(model.wipeSides(of: model.rows[0]).right == "")
    }

    @Test("the wait names what is waited for")
    func waiting() {
        #expect(CompareViewModel.waitingWords == "Asking which readers can take part…")
    }
}
