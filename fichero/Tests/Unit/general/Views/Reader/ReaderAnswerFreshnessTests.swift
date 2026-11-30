@testable import Fichero
import Testing

struct ReaderAnswerFreshnessTests {
    @Test("an answer is current only while the pane shows the document it was asked about")
    func currentOnlyForSameDocument() {
        #expect(ReaderAnswerFreshness.isCurrent(asked: "a", shown: "a"))
        #expect(!ReaderAnswerFreshness.isCurrent(asked: "a", shown: "b"))
        #expect(!ReaderAnswerFreshness.isCurrent(asked: "a", shown: nil))
    }
}
