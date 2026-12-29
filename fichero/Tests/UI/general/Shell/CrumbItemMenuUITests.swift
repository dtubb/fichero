//
//  CrumbItemMenuUITests.swift
//  FicheroUITests
//
//  A right-click on the toolbar title and on the Inspector's "Page" crumb opens the item's menu, built from the
//  shared item verbs (#8404): Open and Export a Copy… are both in it.
//
//  Reuses the shared-session harness (FicheroUISessionTests, #4246), which opens a seeded document with the
//  inspector shown.
//

import XCTest

@MainActor
final class CrumbItemMenuUITests: FicheroUISessionTests {

    private func assertItemMenu(after target: XCUIElement, _ what: String) {
        XCTAssertTrue(target.waitForExistence(timeout: readyTimeout), "\(what) is not on screen.")
        target.rightClick()
        let open = app.menuItems["Open"]
        XCTAssertTrue(open.waitForExistence(timeout: 5), "Right-click on \(what) gave no Open item.")
        XCTAssertTrue(
            app.menuItems["Export a Copy…"].exists,
            "Right-click on \(what) gave a menu without Export a Copy…."
        )
        app.typeKey(.escape, modifierFlags: [])
    }

    func testToolbarTitleOpensTheItemMenu() throws {
        waitForLibraryReady()
        assertItemMenu(after: app.toolbars.descendants(matching: .any)["Status"].firstMatch, "the toolbar title")
    }

    func testInspectorPageCrumbOpensTheItemMenu() throws {
        waitForLibraryReady()
        let path = app.groups["Path"].firstMatch
        assertItemMenu(after: path.buttons["Page"].firstMatch, "the Inspector's Page crumb")
    }
}
