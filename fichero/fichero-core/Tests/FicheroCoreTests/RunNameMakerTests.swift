import FicheroCore
import Testing

/// `runs.name.no-raw-ids` (#9546): a maker's stored kind is never shown; it is said in words.
struct RunNameMakerTests {
    @Test("runs.name.no-raw-ids: each stored maker kind reads as words")
    func eachKindInWords() {
        #expect(RunNameMaker.words(kind: "human") == "Person")
        #expect(RunNameMaker.words(kind: "agent") == "Agent")
        #expect(RunNameMaker.words(kind: "workflow") == "Recipe step")
        #expect(RunNameMaker.words(kind: "external_import") == "Import")
        #expect(RunNameMaker.words(kind: "unknown") == "Unknown maker")
    }

    @Test("runs.name.no-raw-ids: a kind the app does not know yet is not shown raw")
    func unknownKindIsNotRaw() {
        #expect(RunNameMaker.words(kind: "file-import") == "Unknown maker")
    }
}
