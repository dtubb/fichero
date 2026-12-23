@testable import Fichero
import XCTest

/// #8469 / #8428: the File menu's New items re-entered the scene update at launch (stack exhaustion in
/// ContentSceneCommands.NewItemCommands.newMenuItems). Seven `@FocusedValue` reads in each of three File command
/// groups made SwiftUI rebuild the items on every focus change; the window now publishes ONE bundle and each group reads it once.
/// The read-count shape is not asserted from source; the launch UI test for it is not built yet.
@MainActor
final class FileMenuFocusedActionsTests: XCTestCase {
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
