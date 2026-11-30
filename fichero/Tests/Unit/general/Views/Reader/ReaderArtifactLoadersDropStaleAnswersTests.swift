@testable import Fichero
import Foundation
import Testing

/// The reader's artifact loaders await the engine, and the pane may show another document by the
/// time the answer lands. Each must compare the document it asked about with the one now shown
/// before it writes pane state (source pin: the loaders are `ReadingPaneView` extensions that
/// need a live window to run).
struct ReaderArtifactLoadersDropStaleAnswersTests {
    private func loaderSource() throws -> String {
        let repoRoot = try AppSource.root()
            .deletingLastPathComponent()
            .deletingLastPathComponent()
        return try String(
            contentsOf: repoRoot.appendingPathComponent(
                "fichero/fichero/Views/Reader/Page/Lenses/ReaderArtifactLensContent.swift"
            ),
            encoding: .utf8
        )
    }

    private func body(of function: String, in text: String) throws -> Substring {
        let start = try #require(text.range(of: "func \(function)"))
        let rest = text[start.upperBound...]
        let end = rest.range(of: "\n    func ")?.lowerBound ?? rest.endIndex
        return rest[..<end]
    }

    @Test("the table export drops an answer for a document no longer shown")
    func tableExportChecksDocument() throws {
        let text = try loaderSource()
        let fn = try body(of: "loadReaderTableExport", in: text)
        let afterFetch = try #require(fn.range(of: "getArtifact(id:"))
        #expect(fn[afterFetch.upperBound...].contains("doc.id == effectiveDocument?.id"))
    }

    @Test("the Showing menu choices drop an answer for a document no longer shown")
    func lensChoicesCheckDocument() throws {
        let text = try loaderSource()
        let fn = try body(of: "loadArtifactLensChoices", in: text)
        let afterFetch = try #require(fn.range(of: "forceRefresh: true"))
        let tail = fn[afterFetch.upperBound...]
        #expect(tail.components(separatedBy: "doc.id == effectiveDocument?.id").count - 1 >= 3)
    }
}
