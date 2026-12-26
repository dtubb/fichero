#if os(macOS)
import AppKit
@testable import Fichero
import XCTest

/// `open node` and its sibling UI verbs answer within seconds, never wait on the main thread they run on (#8371).
@MainActor
final class AppleScriptOpenNodeTests: XCTestCase {
    private static let budget: TimeInterval = 5

    /// Runs one script line against this app and answers (the descriptor, the error, the seconds it took).
    private struct Answer { let error: NSDictionary?; let seconds: TimeInterval }

    private func run(_ line: String) -> Answer {
        let script = NSAppleScript(source: "tell current application to \(line)")
        var error: NSDictionary?
        let start = Date()
        _ = script?.executeAndReturnError(&error)
        return Answer(error: error, seconds: Date().timeIntervalSince(start))
    }

    /// WHY: a hang on a node id froze the app for minutes; an unknown id must come back, quickly, as an error.
    func testOpenNodeOnAnUnknownIdReturnsWithinTheBudget() {
        executionTimeAllowance = 30
        let answer = run("open node \"no-such-node-8371\"")
        XCTAssertLessThan(answer.seconds, Self.budget, "open node on an unknown id did not return within \(Self.budget)s")
        XCTAssertNotNil(answer.error, "an unknown node id must be a script error, not true")
    }

    /// WHY: the same promise for the other window verbs the exercise harness drives.
    func testWindowVerbsReturnWithinTheBudget() {
        executionTimeAllowance = 30
        let lines = ["select nodes {\"no-such-node-8371\"}", "show pane \"reader\"",
                     "reveal segments {\"s\"} in page \"no-such-node-8371\""]
        for line in lines {
            let answer = run(line)
            XCTAssertLessThan(answer.seconds, Self.budget, "\(line) did not return within \(Self.budget)s")
        }
    }
}
#endif
