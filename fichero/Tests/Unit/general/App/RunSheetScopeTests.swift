@testable import Fichero
import Testing

/// Each place the run sheet opens from gives the right scope, and nothing selected gives none (#7112).
@Suite("The run sheet's entry points (#7112)")
struct RunSheetScopeTests {
    @Test("segments and pages")
    func scopes() {
        #expect(RunSheetEntry.selectedSegments(["a", "b"]).scope == .segments(["a", "b"]))
        #expect(RunSheetEntry.selectedPages(["p"]).scope == .pages(["p"]))
    }

    @Test("nothing to run on gives no scope")
    func empty() {
        #expect(RunSheetEntry.selectedSegments([]).scope == nil)
        #expect(RunSheetEntry.selectedPages([]).scope == nil)
    }

    @Test("the title counts what the run covers, singular for one")
    func runOnLine() {
        #expect(RunSheetScope.segments(["a"]).runOnLine == "Run on 1 segment")
        #expect(RunSheetScope.pages(["a", "b"]).runOnLine == "Run on 2 pages")
    }
}
