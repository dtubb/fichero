@testable import Fichero
import XCTest

/// #8469 / #8428: the File menu's New items re-entered the scene update at launch (stack exhaustion in
/// ContentSceneCommands.NewItemCommands.newMenuItems). Seven `@FocusedValue` reads in each of three File command
/// groups made SwiftUI rebuild the items on every focus change; the window now publishes ONE bundle and each group reads it once.
@MainActor
final class FileMenuFocusedActionsTests: XCTestCase {
    private func appSource(_ path: String) throws -> String {
        try AppSource.text(path)
    }

    func testFileMenuCommandsReadsOneFocusedValue() throws {
        let source = try appSource("App/Menus/FileMenuCommands.swift")
        XCTAssertEqual(source.components(separatedBy: "@FocusedValue(").count - 1, 1)
        XCTAssertTrue(source.contains("@FocusedValue(\\.fileMenuActions)"))
    }

    func testTheWindowPublishesTheFileActionsOnce() throws {
        let source = try appSource("App/LibraryWindow.swift")
        XCTAssertEqual(source.components(separatedBy: "\\.fileMenuActions").count - 1, 1)
        for old in ["openLibraryAction", "newLibraryAction", "newWindowAction", "newTabAction", "saveLibraryAction"] {
            XCTAssertFalse(source.contains("focusedSceneValue(\\.\(old)"), old)
        }
    }

    func testBundleCarriesEachActionAndNilMeansAbsent() {
        let empty = FileMenuActions()
        XCTAssertNil(empty.openLibrary)
        XCTAssertNil(empty.closeLibrary)
        var ran = 0
        let bundle = FileMenuActions(newTab: FocusedLibraryAction(isEnabled: true, run: { ran += 1 }))
        bundle.newTab?.run()
        XCTAssertEqual(ran, 1)
        XCTAssertNil(bundle.newWindow)
    }
}
