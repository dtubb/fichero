@testable import Fichero
import Foundation
import XCTest

/// `.buttonStyle(.link)` does not exist on iOS, so in the models tree's row button it may only follow `#if os(macOS)` (#8549:
/// the iOS build failed on it).
final class ModelsTreeViewIOSStyleTests: XCTestCase {
    func testLinkStyleIsOnlyUsedUnderTheMacCondition() throws {
        let file = try AppSource.root().appendingPathComponent("Views/ModelsWindow/ModelsTreeView.swift")
        let text = try String(contentsOf: file, encoding: .utf8)
        let lines = text.components(separatedBy: "\n").map { $0.trimmingCharacters(in: .whitespaces) }
        let uses = lines.indices.filter { lines[$0].contains(".buttonStyle(.link)") }
        XCTAssertFalse(uses.isEmpty, "ModelsTreeView no longer uses .link; update this test")
        for index in uses {
            XCTAssertEqual(lines[index - 1], "#if os(macOS)", "line \(index + 1): .link needs #if os(macOS)")
        }
    }
}
