@testable import Fichero
import FicheroCore
import Foundation
import Testing

/// `runs.name.dates-are-absolute` (#9545): each view's row builder returns `RunNameDate.text`, never a relative phrase.
@MainActor
struct RunNameDateViewsTests {
    private let made = Date(timeIntervalSinceNow: -3 * 86_400)

    private var reading: InspectorText.Reading {
        var made = InspectorText.Reading(id: "r", kind: "transcription", content: "x", maker: "workflow", author: nil,
                                         guideline: nil, pairId: nil, pairRole: nil)
        made.createdAt = self.made
        return made
    }

    @Test("runs.name.dates-are-absolute: a line's versions caption ends with the formatter's text")
    func lineVersionsCaption() {
        #expect(ReaderLineVersions.caption(reading).hasSuffix(RunNameDate.text(made)))
    }

    @Test("runs.name.dates-are-absolute: a line's Readings row carries the formatter's text")
    func readingsRow() {
        let detail = InspectorTextSection.detail(reading, counts: false, counting: [:])
        #expect(detail.contains(RunNameDate.text(made)))
    }

    @Test("runs.name.no-raw-ids: a line's Readings row and its versions never show the stored maker kind")
    func noRawMakerKind() {
        let imported = InspectorText.Reading(id: "i", kind: "transcription", content: "x", maker: "external_import",
                                             author: nil, guideline: nil, pairId: nil, pairRole: nil)
        let detail = InspectorTextSection.detail(imported, counts: false, counting: [:])
        let caption = ReaderLineVersions.caption(imported)
        #expect(detail.hasPrefix("Import"))
        #expect(caption.contains("Import"))
        #expect(!detail.contains("External_Import") && !detail.contains("external_import"))
        #expect(!caption.contains("external_import"))
    }

    @Test("runs.name.dates-are-absolute: the Artifacts list row and the panel share the artifact's one date text")
    func artifactRowAndPanel() {
        let artifact = Artifact(id: "a", documentId: "d", sourceArtifactId: nil, version: 1, artifactType: "transcript",
                                content: nil, data: nil, runId: nil, provider: nil, model: nil, stepName: "transcript",
                                confidence: nil, reviewed: false, createdAt: made)
        #expect(artifact.createdText == RunNameDate.text(made))
    }

    @Test("runs.name.dates-are-absolute: the run history parses the engine's timestamp and returns the formatter's text")
    func runHistory() throws {
        let iso = "2026-12-31T23:59:00Z"
        let parsed = try #require(parseEngineDate(iso))
        #expect(WorkflowProvenancePanel.dateText(iso) == RunNameDate.text(parsed))
        #expect(WorkflowProvenancePanel.dateText("not a date") == "not a date")
    }

    @Test("runs.name.dates-are-absolute: the scope menu's provenance time is the formatter's text")
    func provenanceTime() {
        let now = Date()
        #expect(WorkflowBarPolicy.provenanceTime(made, now: now) == RunNameDate.text(made, now: now))
    }
}
