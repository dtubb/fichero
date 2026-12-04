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
}
