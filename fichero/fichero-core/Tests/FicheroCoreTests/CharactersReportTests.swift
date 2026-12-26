import FicheroCore
import Testing

/// The Out of script tab's count is the engine's per-kind counts added up (#8597).
struct CharactersReportTests {
    @Test func theTabCountIsTheSumOfTheEnginesCountsPerKind() {
        let report = CharactersReport(
            script: "Syrc", totalLetters: 10, counts: ["another_script": 1, "private_use": 1], findings: []
        )
        #expect(report.findingCount == 2)
    }
}
