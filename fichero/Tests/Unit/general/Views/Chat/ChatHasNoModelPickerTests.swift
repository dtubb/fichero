@testable import Fichero
import XCTest

/// `research.models-come-from-the-models-system` (#6954): no chat view picks a model.
final class ChatHasNoModelPickerTests: XCTestCase {
    func testNoModelPickerFileLivesUnderChat() throws {
        let root = try AppSource.root().appendingPathComponent("Views/Chat")
        let files = try XCTUnwrap(FileManager.default.enumerator(at: root, includingPropertiesForKeys: nil))
        var checked = 0
        for case let url as URL in files where url.pathExtension == "swift" {
            checked += 1
            XCTAssertNotEqual(url.lastPathComponent, "ChatModelPicker.swift")
        }
        XCTAssertGreaterThan(checked, 0)
    }
}
