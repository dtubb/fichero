@testable import FicheroCore
import Foundation
import XCTest

/// `proto.taxonomy.browser-is-a-table-with-counts` (#7936): the tree read as indented rows with the engine's counts.
final class TaxonomyBrowserTests: XCTestCase {
    private func tree(_ rows: [[String: Any]]) throws -> Data {
        try JSONSerialization.data(withJSONObject: ["tree": "thing_category", "categories": rows])
    }

    private func row(_ key: String, _ parent: String?, own: Int, beneath: Int, proposed: Int = 0) -> [String: Any] {
        ["key": key, "label": key.capitalized, "parent_key": parent.map { $0 as Any } ?? NSNull(), "retired": false,
         "own": own, "beneath": beneath, "proposed": proposed]
    }

    func testChildrenFollowTheirParentAtTheirDepth() throws {
        let data = try tree([row("albs", "vestments", own: 4, beneath: 4), row("vestments", nil, own: 0, beneath: 7),
                             row("chasubles", "vestments", own: 3, beneath: 3)])
        let rows = try TaxonomyTable.rows(from: data)
        XCTAssertEqual(rows.map(\.key), ["vestments", "albs", "chasubles"])
        XCTAssertEqual(rows.map(\.depth), [0, 1, 1])
        XCTAssertEqual(rows[0].beneath, 7)
    }

    func testAProposalIsItsOwnColumnAndAnOrphanIsNotDropped() throws {
        let data = try tree([row("lamps", "gone", own: 1, beneath: 1, proposed: 2)])
        let rows = try TaxonomyTable.rows(from: data)
        XCTAssertEqual(rows.count, 1)
        XCTAssertEqual(rows[0].depth, 0)
        XCTAssertEqual(rows[0].proposed, 2)
    }
}
