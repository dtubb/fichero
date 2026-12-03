import Foundation
import XCTest

/// #4124: library grid/list folder cells are REAL drop targets. Before this,
/// cells only had drag sources; the container-level handler imported into the
/// VIEWED folder and every cell highlighted at once.
final class LibraryGridDropTests: XCTestCase {
    private static func appSource(_ relativePath: String) throws -> String {
        let url = try AppSource.root()
            .appendingPathComponent(relativePath)
        return try String(contentsOf: url, encoding: .utf8)
    }

    // #4474/#4475 UPDATED these three. What #4124 established — folder cells
    // are real drop targets, only the hovered one highlights, self-drops and
    // non-document payloads are refused — is all still true and still pinned.
    // What changed is HOW, and the old assertions pinned the how:
    //
    //   - `.dropDestination(for: LibraryItemDrag.self)` was the #4474 bug. A
    //     destination typed on the library's payload matches a sidebar drag not
    //     at all, so dragging a sidebar row onto a folder cell did nothing.
    //   - `moveDraggedItems` always moved, which is the #4475 B bug.
    //   - the non-document exclusion moved into the shared classifier, so it is
    //     now made once for every surface instead of once per destination.
    //
    // The behavioural replacements live in `LibraryDropPairingTests`.

    func testFolderCellsAreDropTargetsInEveryViewMode() throws {
        for file in [
            "Views/Library/ViewModes/Icon/LibraryView+IconMode.swift",
            "Views/Library/ViewModes/List/LibraryView+ListView.swift",
            "Views/Library/ViewModes/Table/LibraryView+TableColumns.swift",
            "Views/Library/ViewModes/Columns/LibraryView+ColumnsView.swift"
        ] {
            let source = try Self.appSource(file)
            XCTAssertTrue(source.contains("LibraryFolderCellDrop("), file)
            XCTAssertTrue(source.contains("handleFolderCellDrop(providers"), file)
        }
    }

    func testDropTargetHighlightsOnlyTheHoveredCell() throws {
        let source = try Self.appSource("Views/Library/ViewModes/LibraryView+CellDrop.swift")
        // Per-cell @State — the whole-pane isTargeted was the all-cells
        // highlight bug. Unchanged by #4474.
        XCTAssertTrue(source.contains("@State private var isTargeted"))
        // Untyped now, so BOTH in-app drag shapes reach it. The types moved to
        // the next line when the cell took a `DropDelegate` (#4401 reopened:
        // the closure form cannot propose `.move`, so the cursor showed `+`).
        XCTAssertTrue(source.contains("of: SidebarItemRow.dropTypes"))
        // Moves route through the ONE shared executor, and failures are now
        // REPORTED, not merely logged.
        XCTAssertTrue(source.contains("applyLibraryDrop("))
        XCTAssertTrue(source.contains("windowState.dropErrorMessage ="))
    }

    func testSelfDropsAndNonFolderTargetsAreRejected() throws {
        let source = try Self.appSource("Views/Library/ViewModes/LibraryView+CellDrop.swift")
        // The inline `$0 != folder.id` became the shared self-target predicate (SidebarDropFeedback.swift),
        // applied by the shared batch executor (Move/LibraryDropResult.swift) that the cell calls.
        let batch = try Self.appSource("Views/Sidebar/Move/LibraryDropResult.swift")
        XCTAssertTrue(batch.contains("!sidebarDropIsSelfTarget(draggedId: $0, targetId: intoFolderId)"))
        let feedback = try Self.appSource("Views/Sidebar/ItemRow/SidebarDropFeedback.swift")
        XCTAssertTrue(feedback.contains("func sidebarDropIsSelfTarget(draggedId: String, targetId: String) -> Bool {\n    draggedId == targetId\n}"))
        // #4514 (9dce01288): the bare docType check became the ONE shared
        // predicate — `acceptsItemDrops` is `.folder && !isReadOnly`, so a
        // locked system folder now refuses drops here too, not just in the
        // sidebar. The predicate itself is pinned below so a future edit
        // cannot quietly widen it back to every folder.
        XCTAssertTrue(source.contains("guard folder.acceptsItemDrops"))
        // Moved from Document.swift into Document+Behaviour.swift in a file split.
        let document = try Self.appSource("Models/Document+Behaviour.swift")
        XCTAssertTrue(
            document.contains("var acceptsItemDrops: Bool { docType == .folder && !isReadOnly }")
        )
        // The artifact/note/annotation exclusion now lives in the shared
        // classifier — one exclusion for every surface, not one per destination.
        let classifier = try Self.appSource("Views/Sidebar/ItemRow/SidebarDropClassification.swift")
        XCTAssertTrue(classifier.contains("case .artifact, .note, .annotation:"))
    }
}

/// #4125: the first pinch on a PDF must not snap back to fit. autoScales is
/// disabled at pinch BEGIN (PinchOwningPDFView.magnify), not on the first
/// scale-change notification — by then PDFKit had already re-fit mid-gesture.
final class PDFFirstPinchTests: XCTestCase {
    func testPinchDisablesAutoScalesAtGestureStart() throws {
        let url = try AppSource.root().appendingPathComponent("Views/Preview/PDFViewer/PDFPageView.swift")
        let source = try String(contentsOf: url, encoding: .utf8)
        XCTAssertTrue(source.contains("class PinchOwningPDFView: PDFView"))
        XCTAssertTrue(source.contains("override func magnify(with event: NSEvent)"))
        XCTAssertTrue(source.contains("let view = PinchOwningPDFView()"))
    }
}

/// #4121 parity: the same document offers the same actions in the grid menu
/// as in the sidebar row menu.
final class LibraryContextMenuParityTests: XCTestCase {
    func testGridMenuGainsSidebarParityActions() throws {
        let url = try AppSource.root().appendingPathComponent("Views/Library/LibraryView+ContextMenu.swift")
        let source = try String(contentsOf: url, encoding: .utf8)
        XCTAssertTrue(source.contains("AddToChatMenuItem(add:"))
        // The shared items File and Edit render (#5652).
        XCTAssertTrue(source.contains("DuplicateItemMenuItem(target: clicked)"))
        XCTAssertTrue(source.contains("MakeAliasMenuItem(target: clicked)"))
        XCTAssertTrue(source.contains("DeleteItemsMenuItem(target:"))
        // Same audited action + alias semantics as the sidebar row.
        // Through the one undo helper since #5658: the same audited action, now a step ⌘Z takes back.
        XCTAssertNotNil(source.range(of: #"UndoableChange\.invoke\(\s*"document\.duplicate""#, options: .regularExpression))
        XCTAssertTrue(source.contains("document.isAlias ? (document.aliasTargetId ?? document.id) : document.id"))
        // Delete honors the multi-selection when the clicked row is in it.
        XCTAssertTrue(source.contains("selection.contains(document.id)"))
    }

    /// Reverse parity (#4121): the grid's Bookmark…/Add to Workspace… picker
    /// actions on the sidebar row, presented per-row so the clicked row's OWN
    /// library services back the sheet (sidebar rows span libraries).
    func testSidebarRowGainsGridPickerActions() throws {
        let url = try AppSource.root()
            .appendingPathComponent("Views/Sidebar/ItemRow/SidebarItemRow+Presentation.swift")
        let source = try String(contentsOf: url, encoding: .utf8)
        // The shared items (#5652), on this row's own target.
        XCTAssertTrue(source.contains("BookmarkItemMenuItem(target: verbs)"))
        XCTAssertTrue(source.contains("AddToWorkspaceMenuItem(target: verbs)"))
        XCTAssertTrue(source.contains("ExportCopyMenuItem(target: verbs)"))

        let bodyURL = try AppSource.root()
            .appendingPathComponent("Views/Sidebar/ItemRow/SidebarItemRow+Presentation+Body.swift")
        let body = try String(contentsOf: bodyURL, encoding: .utf8)
        XCTAssertTrue(body.contains(".sheet(item: $workspacePickerDocument)"))
        XCTAssertTrue(body.contains(".sheet(item: $bookmarkPickerDocument)"))
        // The sheet must inject the ROW's library services, not inherit
        // whatever library happens to be active in the window.
        XCTAssertTrue(body.contains(".environment(library.bookmarkService)"))
    }

    /// Export… (#4121) exists on BOTH surfaces and both funnel through
    /// DocumentExporter → SidebarItemRow.exportSourceFile — the storage-service
    /// path drag-out uses. One implementation, no divergent naming/auth.
    func testExportSharesTheDragOutPath() throws {
        let root = try AppSource.root()
        let grid = try String(
            contentsOf: root.appendingPathComponent("Views/Library/LibraryView+ContextMenu.swift"),
            encoding: .utf8
        )
        XCTAssertTrue(grid.contains("DocumentExporter.exportViaSavePanel"))
        XCTAssertTrue(grid.contains("ExportCopyMenuItem(target:"))
        let exporter = try String(
            contentsOf: root.appendingPathComponent("Views/Library/Export/DocumentExporter.swift"),
            encoding: .utf8
        )
        XCTAssertTrue(exporter.contains("SidebarDragID.exportSourceFile"))
    }

    /// The Run Workflow submenu body is ONE shared implementation (#4121):
    /// both context menus render RunWorkflowSubmenuItems, and neither keeps
    /// a private copy of the grouping logic.
    func testRunWorkflowSubmenuIsShared() throws {
        let root = try AppSource.root()
        // The sidebar submenu moved to +WorkflowMenu.swift at the 400-line
        // split (2026-08-15) — the parity contract follows the code.
        let sidebar = try String(
            contentsOf: root.appendingPathComponent("Views/Sidebar/ItemRow/SidebarItemRow+WorkflowMenu.swift"),
            encoding: .utf8
        )
        let grid = try String(
            contentsOf: root.appendingPathComponent("Views/Library/LibraryView+ContextMenu.swift"),
            encoding: .utf8
        )
        // Matched on the call name alone — the grid call site wraps its
        // arguments across lines since the run-scope work (2026-08-21).
        XCTAssertTrue(sidebar.contains("RunWorkflowSubmenuItems("))
        XCTAssertTrue(grid.contains("RunWorkflowSubmenuItems("))
        XCTAssertFalse(sidebar.contains("func workflowMenuItems("))
        XCTAssertFalse(grid.contains("func workflowSubmenuItems("))
    }
}

/// Default Workflows rows read as locked (the user, 2026-07-27): a trailing
/// lock badge on the container, its preset subfolders, and mirrored rows.
final class SidebarLockedRowBadgeTests: XCTestCase {
    func testLockedRowsShowTrailingLockBadge() throws {
        let url = try AppSource.root()
            .appendingPathComponent("Views/Sidebar/ItemRow/SidebarItemRow+Label.swift")
        let source = try String(contentsOf: url, encoding: .utf8)
        // #4514: the predicate moved onto `Document.isLockedSystemNode` so the
        // library views read the SAME one. The item's ancestry answer stays
        // OR-ed in for a re-homed legacy folder, which keeps its old id and
        // may predate the engine's `read_only` backfill (#4200).
        //
        // The predicate's own behaviour is tested in
        // `DefaultWorkflowLockTests`, not by this string — a contains-check
        // kept passing while the library views had no lock concept at all.
        XCTAssertTrue(source.contains("item.isDefaultWorkflowFolder || doc.isLockedSystemNode"))
        XCTAssertTrue(source.contains("Image(systemName: \"lock.fill\")"))
        XCTAssertTrue(source.contains("accessibilityLabel(\"Read-only\")"))
    }
}
