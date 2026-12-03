@testable import Fichero
import Foundation
import SwiftUI
import Testing

/// #4192 — the Canvas (2D) and Spatial (3D) library view modes must behave like
/// the other view modes, including selection.
///
/// They did not: `LibraryView` handed both canvases a private
/// `@State spatialSelectedNodeId` that nothing else read or wrote. So selecting
/// a row in List and switching to Canvas showed nothing selected, and clicking
/// a card on the Canvas never reached `selection` — which drives the inspector,
/// the toolbar buttons, and every selection-scoped command. Two pieces of state
/// for one idea.
///
/// `canvasSelectedNodeIds` is now a projection of the SAME `selection` set, and
/// these tests pin the translation in both directions.
@Suite("Canvas selection is the library selection (#4192)")
struct CanvasSelectionBridgeTests {

    // MARK: - Library selection → canvas node

    @Test("a selected document becomes its spatial node id")
    func singleSelectionMapsToNode() {
        #expect(LibraryView.canvasNodeIds(forSelection: ["doc-1"]) == ["doc:doc-1"])
    }

    @Test("no selection means no selected node")
    func emptySelectionMapsToNil() {
        #expect(LibraryView.canvasNodeIds(forSelection: []).isEmpty)
    }

    /// The canvas carries every selected node, not an arbitrary one. Showing
    /// a single member of a five-row selection would be a lie about what is
    /// selected, and the full set is still there when the user switches back
    /// to a list mode.
    @Test("a multi-selection maps to every one of its nodes")
    func multiSelectionMapsToAllNodes() {
        // #4409: this test used to assert the DEFECT — a multi-selection
        // mapped to nil/a single node, so the canvas showed nothing selected
        // when several rows were. The bridge now carries every member; the
        // name and title said the opposite of the body for a while (caught
        // during the #4421 guardrail-fires audit — a test whose name asserts
        // the fix's predecessor misleads the next reader).
        #expect(LibraryView.canvasNodeIds(forSelection: ["doc-1", "doc-2"]).count == 2)
        #expect(LibraryView.canvasNodeIds(forSelection: ["a", "b", "c"]).count == 3)
    }

    // MARK: - Canvas node → library selection

    @Test("clicking a document card selects that document")
    func nodeMapsToSelection() {
        #expect(LibraryView.librarySelection(forCanvasNodeIds: ["doc:doc-1"]) == ["doc-1"])
    }

    @Test("clicking the background clears the selection")
    func nilNodeClearsSelection() {
        #expect(LibraryView.librarySelection(forCanvasNodeIds: []).isEmpty)
    }

    /// Entity orbs and standalone canvas items have no row in any list mode, so
    /// they select no document — they must not be coerced into one.
    @Test("a non-document node selects no document")
    func nonDocumentNodesSelectNothing() {
        #expect(LibraryView.librarySelection(forCanvasNodeIds: ["entity:e-1"]).isEmpty)
        #expect(LibraryView.librarySelection(forCanvasNodeIds: ["item-42"]).isEmpty)
        #expect(LibraryView.librarySelection(forCanvasNodeIds: [""]).isEmpty)
    }

    // MARK: - Round trips

    @Test("document → node → document is the identity")
    func documentRoundTrip() {
        for documentId in ["doc-1", "abc-123", "a", "doc:weird"] {
            let nodeIds = LibraryView.canvasNodeIds(forSelection: [documentId])
            #expect(LibraryView.librarySelection(forCanvasNodeIds: nodeIds) == [documentId])
        }
    }

    /// The bridge agrees with the id scheme the projector actually emits — the
    /// canvas renders nodes built by `SpatialLibraryProjector`, so a mismatch
    /// here means clicking a card selects nothing.
    @Test("the bridge uses the projector's own node ids")
    func agreesWithTheProjector() {
        let projected = SpatialLibraryProjector.nodeId(forDocument: "doc-9")
        #expect(LibraryView.canvasNodeIds(forSelection: ["doc-9"]) == [projected])
        #expect(LibraryView.librarySelection(forCanvasNodeIds: [projected]) == ["doc-9"])
    }

    /// Clearing on the canvas must not be mistaken for "keep the old selection".
    @Test("clearing on the canvas clears the library selection")
    func clearingPropagates() {
        let selection = LibraryView.librarySelection(forCanvasNodeIds: [])
        #expect(selection == Set<String>())
        #expect(LibraryView.canvasNodeIds(forSelection: selection).isEmpty)
    }

    // MARK: - The user-visible bug (#4409)

    /// Select several rows in a list mode, switch to canvas, switch back: the
    /// selection must be exactly what it was.
    ///
    /// This is the round trip the old bridge broke. `canvasNodeId` mapped any
    /// multi-selection to nil, so the canvas showed nothing selected — and
    /// anything the canvas then wrote back replaced the set with one id or
    /// none. A five-row selection did not survive looking at it.
    @Test("a multi-selection survives a switch to canvas and back")
    func multiSelectionSurvivesTheRoundTrip() {
        for selection in [
            Set(["doc-1"]),
            Set(["doc-1", "doc-2"]),
            Set(["a", "b", "c", "d", "e"])
        ] {
            let onCanvas = LibraryView.canvasNodeIds(forSelection: selection)
            let backInList = LibraryView.librarySelection(forCanvasNodeIds: onCanvas)

            #expect(onCanvas.count == selection.count, Comment(rawValue: "\(selection)"))
            #expect(backInList == selection, Comment(rawValue: "\(selection) -> \(backInList)"))
        }
    }

    /// The round trip must not invent a selection either — an empty one stays
    /// empty rather than becoming "everything" or a stray node.
    @Test("an empty selection round-trips to empty")
    func emptySelectionSurvivesTheRoundTrip() {
        let onCanvas = LibraryView.canvasNodeIds(forSelection: [])
        #expect(onCanvas.isEmpty)
        #expect(LibraryView.librarySelection(forCanvasNodeIds: onCanvas).isEmpty)
    }

    /// Non-document nodes still select no document — that half of the mapping
    /// was correct and stays. A canvas holding an entity orb beside two
    /// documents round-trips to the two documents, not three ids.
    @Test("non-document nodes drop out without disturbing the rest")
    func nonDocumentNodesDropOut() {
        let mixed: Set<String> = ["doc:doc-1", "doc:doc-2", "entity:e-1", "item-42"]
        #expect(LibraryView.librarySelection(forCanvasNodeIds: mixed) == ["doc-1", "doc-2"])
    }

    // MARK: - A single canvas click roots the preview (Task 6)

    /// The gate the canvas binding uses to decide whether a click should root the
    /// preview/inspector on a document, exactly as a grid click does. Only a
    /// single selected DOCUMENT node qualifies.
    @Test("one selected document is the document to preview")
    func singleDocumentSelectionPreviews() {
        #expect(LibraryView.singleSelectedDocumentId(forCanvasNodeIds: ["doc:doc-7"]) == "doc-7")
    }

    @Test("a multi-selection previews nothing — no single document to root on")
    func multiSelectionPreviewsNothing() {
        #expect(LibraryView.singleSelectedDocumentId(forCanvasNodeIds: ["doc:doc-1", "doc:doc-2"]) == nil)
    }

    @Test("an empty canvas selection previews nothing")
    func emptySelectionPreviewsNothing() {
        #expect(LibraryView.singleSelectedDocumentId(forCanvasNodeIds: []) == nil)
    }

    /// An entity orb or standalone item is not a document, so a click on one
    /// alone roots no document preview (it has no row in any list mode).
    @Test("a lone non-document node previews nothing")
    func nonDocumentPreviewsNothing() {
        #expect(LibraryView.singleSelectedDocumentId(forCanvasNodeIds: ["entity:e-1"]) == nil)
        #expect(LibraryView.singleSelectedDocumentId(forCanvasNodeIds: ["item-42"]) == nil)
    }

    /// One document among a mix of non-document nodes still resolves — the
    /// documents are the only members that can be previewed, and there is exactly
    /// one, so it is unambiguous.
    @Test("one document among non-document nodes still previews that document")
    func oneDocumentAmongOrbsPreviews() {
        #expect(
            LibraryView.singleSelectedDocumentId(forCanvasNodeIds: ["doc:doc-3", "entity:e-1", "item-9"]) == "doc-3"
        )
    }

}

/// #7114: a click on the Canvas must do what a click in List or Icons does — set the shared
/// selection, root the Reader/Inspector/Source on the item, and claim pane focus (the Inspector
/// follows the focused pane; without the claim it kept showing the folder's selection).
@Suite("A canvas click selects like a list click (#7114)")
@MainActor
struct CanvasClickOutcomeTests {
    private struct ClickResult {
        let selection: Set<String>
        let focusClaims: Int
        let previews: [String]
    }

    private func click(_ nodeIds: Set<String>) -> ClickResult {
        var selection: Set<String> = ["old"]
        var focusClaims = 0
        var previews: [String] = []
        LibraryView.applyCanvasClick(
            nodeIds,
            selection: Binding(get: { selection }, set: { selection = $0 }),
            claimPaneFocus: { focusClaims += 1 },
            preview: { previews.append($0) }
        )
        return ClickResult(selection: selection, focusClaims: focusClaims, previews: previews)
    }

    @Test("one clicked item: the selection and the Reader's document are that item, and the pane is focused")
    func singleClick() {
        let result = click(["doc:doc-1"])
        #expect(result.selection == ["doc-1"])
        #expect(result.previews == ["doc-1"])
        #expect(result.focusClaims == 1)
    }

    @Test("a multi-select sets the whole selection, roots no single document, and claims focus")
    func multiSelect() {
        let result = click(["doc:a", "doc:b"])
        #expect(result.selection == ["a", "b"])
        #expect(result.previews.isEmpty)
        #expect(result.focusClaims == 1)
    }

    @Test("a click on empty canvas clears the item selection and still claims focus")
    func emptyClick() {
        let result = click([])
        #expect(result.selection.isEmpty)
        #expect(result.previews.isEmpty)
        #expect(result.focusClaims == 1)
    }
}
