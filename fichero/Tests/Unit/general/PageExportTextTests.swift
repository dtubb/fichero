import Testing

@testable import Fichero

/// The pure half of page export: the report it shows. No engine, no window, no build destination — which is the point of
/// keeping `PageExportRunner.Text` free of UI.
@Suite("Page export text")
struct PageExportTextTests {
    @Test("the summary names the pass, the order and the reading kind")
    func summaryNamesTheChoices() {
        let line = PageExportRunner.Text.summary(formatTitle: "TEI", stated: PageExportChoice.Stated(
            passName: "Kraken 4.3", passBasis: "working pass",
            orderName: "as-written", readingKind: "transcription", segmentCount: 24
        ))
        #expect(line.contains("TEI"))
        #expect(line.contains("Kraken 4.3"))
        #expect(line.contains("working pass"))
        #expect(line.contains("as-written"))
        #expect(line.contains("transcription"))
        #expect(line.contains("24 segments"))
    }

    @Test("one segment is not pluralised")
    func summaryCountsOne() {
        let line = PageExportRunner.Text.summary(formatTitle: "ALTO", stated: PageExportChoice.Stated(
            passName: nil, passBasis: nil, orderName: nil, readingKind: nil, segmentCount: 1
        ))
        #expect(line.contains("1 segment"))
        #expect(!line.contains("1 segments"))
    }

    @Test("nothing lost is SAID, not shown as an empty list")
    func nothingLostIsStated() {
        // An empty list reads as "no report". This is a report, and its
        // finding is that there was nothing to report.
        let text = PageExportRunner.Text.losses([])
        #expect(text.contains("Nothing was lost"))
        #expect(!text.contains("Not carried"))
    }

    @Test("every loss is named, with its count and its reason")
    func lossesAreNamedWithReasons() {
        let text = PageExportRunner.Text.losses([
            PageExportRunner.Loss(what: "named reading orders", why: "PAGE XML holds one per page", count: 2),
            PageExportRunner.Loss(what: "which reading counts", why: "TextEquiv indexes but cannot say", count: 1),
        ])
        #expect(text.contains("named reading orders ×2"))
        #expect(text.contains("PAGE XML holds one per page"))
        // A single loss is not given a count: "×1" is noise a reader has to
        // decode, and the line already names one thing.
        #expect(text.contains("which reading counts —"))
        #expect(!text.contains("which reading counts ×1"))
    }
    /// Spec: docs/contributor_manual/specs/ui/segment-editor.md -- `segment-editor.validate-before-export`. The export
    /// checks the page first and shows the count with each kind in words; a page with nothing wrong says nothing.
    @Test("the problems before an export are counted per kind, in words, in the order met; none says nothing")
    func problemsBeforeExport() {
        #expect(PageExportRunner.Text.problems([]) == nil)
        let text = PageExportRunner.Text.problems(["no-baseline", "overlap", "no-baseline", "made-up"])
        #expect(text == """
            4 segment problems on this page:
            • a line with no baseline ×2
            • outlines overlapping by more than a tenth
            • made-up
            """)
        #expect(PageExportRunner.Text.problems(["empty-region"])?.hasPrefix("1 segment problem on this page") == true)
    }
}
