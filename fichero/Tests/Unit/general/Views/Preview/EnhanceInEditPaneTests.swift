//
//  EnhanceInEditPaneTests.swift
//  FicheroTests
//
//  SPEC-BEHAVIOR (#6436, Step 1.6): `prep.enhance-lives-in-the-edit-pane-and-runs-on-the-selection`,
//  `prep.enhance-default-scope-is-this-image`. Enhance is a verb of the Edit pane's toolbar only. Its default scope is the
//  page in view; the selection (several pages) and the folder are one menu choice away; the button names the scope it runs on;
//  several pages are one `image.enhance` per page registered as ONE ⌘Z step.
//

@testable import Fichero
import Foundation
import Testing

@MainActor
struct EnhanceInEditPaneTests {
    @Test func theDefaultIsThisImageAndTheButtonSaysSo() {
        let scope = EnhanceScope.effective(chosen: nil, selectionCount: 0, inFolder: true)
        #expect(scope == .thisImage)
        #expect(scope.buttonTitle(selectionCount: 0) == "Enhance This Image")
    }

    @Test func theMenuOffersTheSelectionOnlyForSeveralPagesAndTheFolderOnlyForAPageInOne() {
        #expect(EnhanceScope.offered(selectionCount: 12, inFolder: true) == [.thisImage, .selection, .folder])
        #expect(EnhanceScope.offered(selectionCount: 1, inFolder: true) == [.thisImage, .folder])
        #expect(EnhanceScope.offered(selectionCount: 3, inFolder: false) == [.thisImage, .selection])
    }

    @Test func theScopeWordsComeFromTheSelection() {
        #expect(EnhanceScope.selection.buttonTitle(selectionCount: 12) == "Enhance 12 Pages")
        #expect(EnhanceScope.selection.menuTitle(selectionCount: 12, folderCount: 40) == "Selection (12 Pages)")
        #expect(EnhanceScope.folder.buttonTitle(selectionCount: 12) == "Enhance the Folder…")
        #expect(EnhanceScope.folder.menuTitle(selectionCount: 12, folderCount: 40) == "This Folder (40 Pages)…")
        #expect(EnhanceScope.thisImage.menuTitle(selectionCount: 12, folderCount: 40) == "This Image")
    }

    @Test func aChosenScopeThatNoLongerAppliesRunsOnThisImage() {
        #expect(EnhanceScope.effective(chosen: .selection, selectionCount: 1, inFolder: true) == .thisImage)
        #expect(EnhanceScope.effective(chosen: .selection, selectionCount: 4, inFolder: true) == .selection)
        #expect(EnhanceScope.effective(chosen: .folder, selectionCount: 0, inFolder: false) == .thisImage)
    }

    @Test func threeSelectedPagesAreThreeEnhanceActionsAndOneUndoStep() async throws {
        let engine = UndoableChangeTests.FakeEngine()
        let steps = WindowSteps()
        var sent: [ImageEnhanceRequest] = []
        try await EnhanceScope.enhance(pages: ["a", "b", "c"], service: engine, steps: steps) { request in
            sent.append(request)
            return "audit-\(request.documentId)"
        }
        #expect(sent.map(\.documentId) == ["a", "b", "c"])
        #expect(sent.allSatisfy { $0.method == "clahe" && $0.profile == "handwritten" })
        #expect(steps.undoName == "Enhance 3 Pages")

        steps.undo()
        for _ in 0..<500 where steps.inFlight > 0 { try? await Task.sleep(nanoseconds: 2_000_000) }
        #expect(engine.sets == [["audit-a", "audit-b", "audit-c"]], "one ⌘Z takes the three back as one set")
    }

    @Test func enhanceWithNothingTouchedIsTheClaheCleanupOnTheEnginesActionNames() throws {
        let sent = try JSONSerialization.jsonObject(
            with: JSONEncoder().encode(ImageEnhanceRequest(documentId: "d1"))) as? [String: Any]
        #expect(sent?["document_id"] as? String == "d1")
        #expect(sent?["method"] as? String == "clahe" && sent?["profile"] as? String == "handwritten")
    }
}
