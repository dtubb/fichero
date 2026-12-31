//
//  ContentViewBodyReadsNoStoresTests.swift
//  FicheroTests
//
//  #9399: `ContentView.body` is re-evaluated whenever an observable it reads changes. A store read
//  there ties the whole window to that store, so the body hands the read to the modifier that
//  needs it. A source check, like the rest of the shell guards: the body text names no store read.
//

import Foundation
import Testing
@testable import Fichero

struct ContentViewBodyReadsNoStoresTests {

    private static func appSource(_ relativePath: String) throws -> String {
        try String(contentsOf: AppSource.root().appendingPathComponent(relativePath), encoding: .utf8)
    }

    /// The text of `var body` in ContentView.swift, up to the file's closing of the struct.
    private func bodyText() throws -> Substring {
        let source = try Self.appSource("Views/Shell/ContentView/ContentView.swift")
        let start = try #require(source.range(of: "    var body: some View {"))
        let end = try #require(source.range(of: "// MARK: - Preview", range: start.upperBound..<source.endIndex))
        return source[start.lowerBound..<end.lowerBound]
    }

    @Test("the body does not read the library manager; the ask host does")
    func syncedHostAskReadsItsOwnLibrary() throws {
        let body = try bodyText()
        #expect(!body.contains("libraryManager"))
        #expect(body.contains(".modifier(SyncedHostAskHost())"))
        let host = try Self.appSource("Views/Library/SyncedHostAskSheet.swift")
        #expect(host.contains("@Environment(LibraryManager.self) private var libraryManager"))
    }

    @Test("sidebar rows and library cells are Equatable")
    func rowsAndCellsAreEquatable() throws {
        let row = try Self.appSource("Views/Sidebar/ItemRow/SidebarItemRow.swift")
        #expect(row.contains("struct SidebarItemRow: View, Equatable"))
        let cells = try Self.appSource("Views/Library/ViewModes/LibraryView+Helpers.swift")
        let generics = "<Identity: Equatable & Sendable, Content: View>: View, Equatable"
        #expect(cells.contains("struct LibraryIconCell" + generics))
        #expect(cells.contains("struct LibrarySelectableRow" + generics))
    }
}
