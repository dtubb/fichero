//
//  ManageOrdersUITests.swift
//  FicheroUITests
//
//  `source.editor.orders.managed-in-one-sheet` (#7109): open Manage Orders… from the Order mode's menu, rename an
//  order, and see the new name in that menu. Runs on the shared UI session, which opens the seeded document.
//
//  RUN REQUIREMENT: needs an interactive macOS login session, like the other UI tests.
//

import XCTest

@MainActor
final class ManageOrdersUITests: FicheroUISessionTests {

    private func openOrderMenu() -> XCUIElement {
        let picker = app.descendants(matching: .any).matching(identifier: "readingOrderPicker").firstMatch
        XCTAssertTrue(
            picker.waitForExistence(timeout: readyTimeout),
            "The Order mode's menu never appeared: the seeded document did not open into an Order list."
        )
        picker.click()
        return picker
    }

    @MainActor
    func testRenamingAnOrderInTheSheetShowsTheNewNameInTheOrderMenu() throws {
        waitForLibraryReady()

        _ = openOrderMenu()
        let manage = app.menuItems["Manage Orders…"]
        XCTAssertTrue(manage.waitForExistence(timeout: 10), "The order menu has no Manage Orders… item.")
        manage.click()

        let sheet = app.descendants(matching: .any).matching(identifier: "manageOrdersSheet").firstMatch
        XCTAssertTrue(sheet.waitForExistence(timeout: 10), "Manage Orders… did not open its sheet.")

        // A hand-made order to rename: the as-written order keeps its name.
        app.descendants(matching: .any).matching(identifier: "manageOrdersNew").firstMatch.click()
        app.menuItems["New Empty Order"].click()
        let name = app.textFields["manageOrderName-New Order"]
        XCTAssertTrue(name.waitForExistence(timeout: 10), "The new order's row never appeared in the sheet.")
        name.click()
        name.typeKey("a", modifierFlags: .command)
        name.typeText("Renamed order\n")
        XCTAssertTrue(
            app.textFields["manageOrderName-Renamed order"].waitForExistence(timeout: 10),
            "The row did not take the new name."
        )

        app.buttons["Done"].click()
        _ = openOrderMenu()
        XCTAssertTrue(
            app.menuItems["Renamed order"].waitForExistence(timeout: 10),
            "The Order mode's menu does not list the renamed order."
        )
    }
}
