@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// spec: kg-rendering — `kg.render.graph-is-usable-without-a-pointer` (#6779).
///
/// The graph is one drawn canvas. `GraphAccessibleList` turns the same nodes and edges into rows a
/// keyboard and VoiceOver can reach: one row per name, one per statement, each with a spoken label.
struct GraphAccessibleListTests {
    private let nodes = [
        GraphNode(id: "hindenburg", name: "Hindenburg", kind: .person, position: .zero, velocity: .zero),
        GraphNode(id: "papen", name: "Papen", kind: nil, position: .zero, velocity: .zero),
    ]
    private let edges = [
        GraphEdge(source: "hindenburg", target: "papen", predicate: "appointed", claimId: "c1",
                  sourceDocumentId: "d1", pageLabel: "4", weight: 2),
    ]

    @Test func everyNodeAndEveryEdgeHasARow() {
        let rows = GraphAccessibleList.rows(nodes: nodes, edges: edges, degrees: ["hindenburg": 1, "papen": 1])
        #expect(rows.count == 3)
        #expect(rows.filter { $0.target == .name("papen") }.count == 1)
        #expect(rows.filter { $0.target == .statement(claimId: "c1", entityId: "hindenburg") }.count == 1)
    }

    @Test func aNameRowSaysItsKindAndConnections() {
        let rows = GraphAccessibleList.rows(nodes: nodes, edges: edges, degrees: ["hindenburg": 3])
        #expect(rows[0].label == "Hindenburg, person, 3 connections")
        #expect(rows[1].label == "Papen, 0 connections")
    }

    @Test func aStatementRowReadsAsASentence() {
        let rows = GraphAccessibleList.rows(nodes: nodes, edges: edges, degrees: [:])
        #expect(rows[2].label == "Hindenburg appointed Papen")
    }

    @Test func aStatementWithAnUnknownEndIsLeftOut() {
        let dangling = GraphEdge(source: "hindenburg", target: "gone", predicate: "met", claimId: "c2",
                                 sourceDocumentId: "d1", pageLabel: nil, weight: 1)
        let rows = GraphAccessibleList.rows(nodes: nodes, edges: [dangling], degrees: [:])
        #expect(rows.count == 2)
    }

    @Test func oneConnectionIsSingular() {
        let rows = GraphAccessibleList.rows(nodes: nodes, edges: [], degrees: ["papen": 1])
        #expect(rows[1].label == "Papen, 1 connection")
    }
}
