@testable import Fichero
import XCTest

/// The Artifacts tab's kind groups (`inspector.artifacts-grouped-by-kind`, #7109).
final class ArtifactKindGroupingTests: XCTestCase {
    private func artifact(_ id: String, _ kind: String) -> Artifact {
        Artifact(id: id, documentId: "d", artifactType: kind)
    }

    func testEachKindFallsInItsGroup() {
        XCTAssertEqual(ArtifactKindGroup.group(forKind: "transcription"), .readings)
        XCTAssertEqual(ArtifactKindGroup.group(forKind: "translation"), .readings)
        XCTAssertEqual(ArtifactKindGroup.group(forKind: "segmentation"), .layout)
        XCTAssertEqual(ArtifactKindGroup.group(forKind: "grouping"), .layout)
        XCTAssertEqual(ArtifactKindGroup.group(forKind: "entities"), .knowledge)
        XCTAssertEqual(ArtifactKindGroup.group(forKind: "export"), .exports)
    }

    func testAKindTheTableDoesNotNameIsOther() {
        XCTAssertEqual(ArtifactKindGroup.group(forKind: "something-new"), .other)
    }

    func testGroupsComeInTheirOwnOrderWithCountsAndAnEmptyGroupIsLeftOut() {
        let sections = ArtifactKindGroup.sections(from: [
            artifact("a", "entities"), artifact("b", "transcription"), artifact("c", "transcription"), artifact("d", "weird")
        ])
        XCTAssertEqual(sections.map(\.group), [.readings, .knowledge, .other])
        XCTAssertEqual(sections.map(\.count), [2, 1, 1])
        XCTAssertEqual(sections[0].artifacts.map(\.id), ["b", "c"])
    }
}
