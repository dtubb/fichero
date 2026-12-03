@testable import Fichero
import Testing

/// Each place the run sheet opens from gives the right scope, and nothing selected gives none (#7112).
@Suite("The run sheet's entry points (#7112)")
struct RunSheetScopeTests {
    @Test("segments and pages")
    func scopes() {
        #expect(RunSheetScope.selectedSegments(["a", "b"]) == .segments(["a", "b"]))
        #expect(RunSheetScope.selectedPages(["p"]) == .pages(["p"]))
    }

    @Test("nothing to run on gives no scope")
    func empty() {
        #expect(RunSheetScope.selectedSegments([]) == nil)
        #expect(RunSheetScope.selectedPages([]) == nil)
    }

    @Test("the title counts what the run covers, singular for one")
    func runOnLine() {
        #expect(RunSheetScope.segments(["a"]).runOnLine == "Run on 1 segment")
        #expect(RunSheetScope.pages(["a", "b"]).runOnLine == "Run on 2 pages")
    }
}
