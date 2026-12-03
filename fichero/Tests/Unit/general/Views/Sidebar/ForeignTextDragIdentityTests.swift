@testable import Fichero
import UniformTypeIdentifiers
import XCTest

/// #4530 — a plain-text drag from another app (a selected sentence) is not
/// taken as one of our own drags: it registers no `ficheroDragItem`, carries no
/// row id, and the classifier calls it unsupported, never "couldn't read what
/// was dragged".
final class ForeignTextDragIdentityTests: XCTestCase {
    private let foreignText = SidebarDropProviderCapabilities(
        canLoadURL: false,
        canLoadString: true,
        registeredTypeIdentifiers: [UTType.utf8PlainText.identifier, UTType.plainText.identifier]
    )

    func testPlainTextRegistrationIsNotOurFlavor() {
        XCTAssertFalse(foreignText.registersInternalFlavor)
        XCTAssertFalse(foreignText.isUnidentifiedBareData)
        XCTAssertFalse(sidebarDropMightCarryInternalID([foreignText]))
    }

    func testAForeignSentenceClassifiesAsUnsupported() {
        XCTAssertEqual(
            classifySidebarDropPayload(
                loadedIDs: ["buy milk and doc: eggs"],
                hasExternalPayload: foreignText.registersExternalPayload,
                carriesOwnProcessFlavor: sidebarDropMightCarryInternalID([foreignText])
            ),
            .unsupported
        )
    }

    func testOurNamedFlavorIsStillInternal() {
        let ours = SidebarDropProviderCapabilities(
            canLoadURL: false,
            canLoadString: true,
            registeredTypeIdentifiers: [UTType.ficheroDragItem.identifier, UTType.utf8PlainText.identifier]
        )
        XCTAssertTrue(ours.registersInternalFlavor)
        XCTAssertEqual(
            classifySidebarDropPayload(loadedIDs: [], hasExternalPayload: false, carriesOwnProcessFlavor: true),
            .unreadableInternal
        )
    }
}
