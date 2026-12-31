//
//  SidebarRowSelectionTests.swift
//  FicheroTests
//
//  #9399: a click on a sidebar row changes the render input of the row that lost the
//  highlight and the row that gained it, and of nothing else. Every row is `Equatable` on
//  that input, so SwiftUI skips the body of the rest.
//

@testable import Fichero
import Foundation
import Testing

struct SidebarRowSelectionTests {

    private let libraryId = UUID()

    private func item(_ id: String, children: [SidebarItem]? = nil) -> SidebarItem {
        SidebarItem(
            id: id,
            name: id,
            icon: "folder",
            category: .folder,
            itemType: .document(Document(id: id, docType: .folder, name: id)),
            children: children,
            progress: nil,
            showProgress: false,
            libraryId: libraryId,
            folderPath: "/",
            sortOrder: 0,
            isFolder: children != nil
        )
    }

    /// 40 leaves and 5 folders of 3 children, flattened the way the sidebar walks them.
    private func forest() -> [SidebarItem] {
        let leaves = (0..<40).map { item("doc:leaf\($0)") }
        let folders = (0..<5).map { index in
            item("doc:folder\(index)", children: (0..<3).map { item("doc:folder\(index)-child\($0)") })
        }
        return leaves + folders
    }

    /// The input each row (at any depth) would get for a highlight set and a primary.
    private func inputs(_ roots: [SidebarItem], selection: Set<SidebarDestination>, anchor: String?)
        -> [String: SidebarRowSelection] {
        var out: [String: SidebarRowSelection] = [:]
        func walk(_ row: SidebarItem, _ input: SidebarRowSelection) {
            out[row.id] = input
            for child in row.children ?? [] { walk(child, input.forChild(child)) }
        }
        for root in roots { walk(root, .make(for: root, selection: selection, anchorId: anchor)) }
        return out
    }

    private func changedRows(from: String, target: String) -> Set<String> {
        let roots = forest()
        let before = inputs(roots, selection: [SidebarDestination(serializedID: from)!], anchor: from)
        let after = inputs(roots, selection: [SidebarDestination(serializedID: target)!], anchor: target)
        return Set(before.keys.filter { before[$0] != after[$0] })
    }

    @Test("moving the highlight between two top-level rows changes exactly those two rows")
    func topLevelFlipChangesTwoRows() {
        #expect(changedRows(from: "doc:leaf3", target: "doc:leaf31") == ["doc:leaf3", "doc:leaf31"])
    }

    @Test("moving the highlight to a child changes that child, the old row and the child's folder only")
    func childFlipChangesTheRowsOnThePath() {
        #expect(
            changedRows(from: "doc:leaf3", target: "doc:folder2-child1")
                == ["doc:leaf3", "doc:folder2-child1", "doc:folder2"]
        )
    }

    @Test("a child knows it is selected and the anchor from its parent's input")
    func childInputComesFromParent() {
        let roots = forest()
        let all = inputs(roots, selection: [.document("folder1-child2")], anchor: "doc:folder1-child2")
        #expect(all["doc:folder1-child2"]?.isSelected == true)
        #expect(all["doc:folder1-child2"]?.isAnchor == true)
        #expect(all["doc:folder1"]?.isSelected == false)
        #expect(all["doc:folder0-child2"]?.isSelected == false)
    }

    @Test("SidebarItemRow is Equatable on its selection input and holds no whole selection set")
    func rowSourceIsEquatableWithoutTheSet() throws {
        let repoRoot = try AppSource.root().deletingLastPathComponent().deletingLastPathComponent()
        let row = try String(
            contentsOf: repoRoot.appendingPathComponent("fichero/fichero/Views/Sidebar/ItemRow/SidebarItemRow.swift"),
            encoding: .utf8
        )
        #expect(row.contains("struct SidebarItemRow: View, Equatable"))
        #expect(!row.contains("let selectedDestinations"))
        let rows = try String(
            contentsOf: repoRoot.appendingPathComponent(
                "fichero/fichero/Views/Sidebar/Sections/SidebarView+UnifiedRows.swift"
            ),
            encoding: .utf8
        )
        #expect(rows.contains(".equatable()"))
    }
}
