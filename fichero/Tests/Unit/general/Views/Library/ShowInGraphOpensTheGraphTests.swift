@testable import Fichero
import Foundation
import Testing

struct ShowInGraphOpensTheGraphTests {

    @Test("with a reading pane, Show in Graph goes to that pane's Graph lens")
    func readerGraph() {
        let leaf = UUID()
        #expect(GraphRevealTarget.target(readingLeaves: [leaf, UUID()]) == .readerGraph(leaf: leaf))
        #expect(ReaderLens(rawValue: ReaderLens.graph.rawValue) == .graph)
    }

    @Test("with no reading pane, Show in Graph opens the Entities table")
    func noReader() {
        #expect(GraphRevealTarget.target(readingLeaves: []) == .entitiesTable)
    }

    @Test("the reveal handler asks the reading pane for the Graph lens")
    func handlerRoutesThroughTheTarget() throws {
        let source = try String(
            contentsOf: AppSource.root().appendingPathComponent(
                "Views/Shell/ContentView/Layout/ContentView+RootLayout.swift"),
            encoding: .utf8)
        #expect(source.contains("GraphRevealTarget.target(readingLeaves: activePaneList.leafIDs(of: .reading))"))
        #expect(source.contains("paneViewRequests.byLeaf[leaf] = ReaderLens.graph.rawValue"))
    }
}
