@testable import Fichero
import Testing

/// Each place the run sheet opens from gives the right scope, and nothing selected gives none (#7112).
@Suite("The run sheet's entry points (#7112)")
struct RunSheetScopeTests {
    @Test("segments, pages and the current page")
    func scopes() {
        #expect(RunSheetEntry.selectedSegments(["a", "b"]).scope == .segments(["a", "b"]))
        #expect(RunSheetEntry.selectedPages(["p"]).scope == .pages(["p"]))
        #expect(RunSheetEntry.page(current: "p", selected: []).scope == .currentPage("p"))
        #expect(RunSheetEntry.page(current: "p", selected: ["q", "r"]).scope == .pages(["q", "r"]))
    }

    @Test("nothing to run on gives no scope")
    func empty() {
        #expect(RunSheetEntry.selectedSegments([]).scope == nil)
        #expect(RunSheetEntry.selectedPages([]).scope == nil)
        #expect(RunSheetEntry.page(current: nil, selected: []).scope == nil)
    }

    @Test("the count line is singular for one")
    func countLine() {
        #expect(RunSheetScope.segments(["a"]).countLine == "1 segment")
        #expect(RunSheetScope.pages(["a", "b"]).countLine == "2 pages")
    }
}
