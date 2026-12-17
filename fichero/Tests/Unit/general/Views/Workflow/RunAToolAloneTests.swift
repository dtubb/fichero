import XCTest

@testable import Fichero

/// recipe-tools.surface.run-alone-from-the-bar-and-the-menu: when Run Alone is dimmed, and the words it gives.
final class RunAToolAloneTests: XCTestCase {
    private func cleanUpText() -> ToolInfo {
        let text = PortInfo(id: "text", name: "Reading", portType: "input", dataType: "text", required: true)
        let out = PortInfo(id: "out", name: "Reading", portType: "output", dataType: "text")
        return ToolInfo(
            name: "clean_text", displayName: "Clean Up Text", description: "Fixes text.", category: "llm",
            icon: "wrench", color: "blue", inputPorts: [text], outputPorts: [out],
            usesLLM: true, supportsBatch: true, supportsStreaming: false,
            supportsStructuredOutput: false, sortOrder: 0, tested: false, modelKind: "text"
        )
    }

    func testTitle() {
        XCTAssertEqual(RunAToolAlone.title, "Run Alone")
    }

    func testCleanUpTextWithNoReadPageNeedsAReading() {
        XCTAssertEqual(RunAToolAlone.reason(tool: cleanUpText(), selectedCount: 1, readCount: 0), "Needs a reading")
    }

    func testCleanUpTextWithAReadPageCanRun() {
        XCTAssertNil(RunAToolAlone.reason(tool: cleanUpText(), selectedCount: 2, readCount: 1))
    }

    func testNothingSelectedSaysSelectAPage() {
        XCTAssertEqual(RunAToolAlone.reason(tool: cleanUpText(), selectedCount: 0, readCount: 0), "Select a page")
    }
}
