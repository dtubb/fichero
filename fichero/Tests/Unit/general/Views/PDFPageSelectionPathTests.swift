//
//  PDFPageSelectionPathTests.swift
//  FicheroTests
//
//  #8108: a page selected in the sidebar showed page 1 while the same page in the item list stayed on its page.
//  The sidebar's folder-change handler rewrote `detailDocument` to the page, re-rooting the reader; the item list
//  moves the page-focus cursor only. Both paths now decide the same way, and the reader's page follows the cursor.
//

@testable import Fichero
import Foundation
import Testing

struct PDFPageSelectionPathTests {

    private let pdf = Document(id: "book", docType: .file, fileType: .pdf, name: "book")

    private func page(_ number: Int) -> Document {
        Document(id: "p\(number)", parentId: "book", docType: .page, name: "p\(number)", sequence: number)
    }

    @Test("sidebar selection of page 5 moves the cursor only: the detail is not rewritten, the view shows page 5")
    func sidebarSelectionShowsPageNAndDoesNotReload() {
        let clicked = page(5)
        let cursorOnly = pageClickMovesCursorOnly(clicked: clicked, detailDocument: pdf, isShowingSearchResults: false)
        let plan = SidebarFolderDetail.plan(
            currentDetailId: pdf.id, folderId: clicked.id, inHand: true, isPageOfRootedPDF: cursorOnly
        )
        #expect(plan == .moveCursor)
        // The detail stays the PDF (no reload); the reader's page comes from the cursor.
        #expect(ContentView.pdfPageIndex(for: clicked) == 4)
    }

    @Test("item-list selection of page 5 moves the cursor only: the detail is not rewritten, the view shows page 5")
    func itemListSelectionShowsPageNAndDoesNotReload() {
        let clicked = page(5)
        #expect(pageClickMovesCursorOnly(clicked: clicked, detailDocument: pdf, isShowingSearchResults: false))
        #expect(ContentView.pdfPageIndex(for: clicked) == 4)
    }

    @Test("a page of another PDF, or a page not in hand, still takes the detail path")
    func otherPagesStillReRoot() {
        let other = Document(id: "x1", parentId: "other", docType: .page, name: "x1", sequence: 1)
        let cursorOnly = pageClickMovesCursorOnly(clicked: other, detailDocument: pdf, isShowingSearchResults: false)
        #expect(!cursorOnly)
        #expect(SidebarFolderDetail.plan(
            currentDetailId: pdf.id, folderId: other.id, inHand: true, isPageOfRootedPDF: cursorOnly
        ) == .apply)
        #expect(SidebarFolderDetail.plan(
            currentDetailId: pdf.id, folderId: "p5", inHand: false, isPageOfRootedPDF: true
        ) == .clearThenFetch)
    }
}
