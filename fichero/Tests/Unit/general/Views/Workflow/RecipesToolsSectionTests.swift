import XCTest

@testable import fichero

/// recipe-tools.surface.tools-section-and-page: the section and the page read only the tools answers.
final class RecipesToolsSectionTests: XCTestCase {
    private func tool(
        _ name: String, display: String, description: String = "Does a thing. Then more.",
        category: String = "llm", sortOrder: Int = 0, tested: Bool = false, modelKind: String? = "text",
        inputs: [PortInfo] = [], outputs: [PortInfo] = [], prompt: String? = nil
    ) -> ToolInfo {
        ToolInfo(
            name: name, displayName: display, description: description, category: category,
            icon: "wrench", color: "blue", inputPorts: inputs, outputPorts: outputs,
            defaultPrompt: prompt, usesLLM: modelKind != "none", supportsBatch: true, supportsStreaming: false,
            supportsStructuredOutput: false, sortOrder: sortOrder, tested: tested, modelKind: modelKind
        )
    }

    func testTranscribeAudioPageNamesASpeechModelAndSaysTested() {
        let page = RecipeToolPage(tool("audio_transcribe", display: "Transcribe Audio", tested: true, modelKind: "speech"))
        XCTAssertEqual(page.name, "Transcribe Audio")
        XCTAssertEqual(page.modelKind, "A speech model")
        XCTAssertEqual(page.testedLine, "Tested")
    }

    func testPageGivesFirstSentenceIngredientsAndWhatItMakes() {
        let input = PortInfo(id: "in", name: "Reading", portType: "input", dataType: "json", required: true)
        let optional = PortInfo(id: "o", name: "Hint", portType: "input", dataType: "json", required: false)
        let output = PortInfo(id: "out", name: "Reading", portType: "output", dataType: "json")
        let page = RecipeToolPage(tool(
            "clean_text", display: "Clean Up Text", inputs: [input, optional], outputs: [output], prompt: " Fix it. "))
        XCTAssertEqual(page.sentence, "Does a thing.")
        XCTAssertEqual(page.takes, ["Reading (required)", "Hint"])
        XCTAssertEqual(page.makes, ["Reading"])
        XCTAssertEqual(page.instructions, "Fix it.")
        XCTAssertEqual(page.testedLine, "Not tested yet")
    }

    func testModelKindsReadInAPersonsWords() {
        XCTAssertEqual(RecipeToolPage.modelKindLabel("none"), "No model")
        XCTAssertEqual(RecipeToolPage.modelKindLabel("vision"), "A model that reads images")
        XCTAssertEqual(RecipeToolPage.modelKindLabel(nil), "Not stated by this engine")
    }

    func testAToolWithNoPromptHasNoInstructions() {
        XCTAssertNil(RecipeToolPage(tool("ocr_cleanup", display: "OCR Cleanup", modelKind: "none")).instructions)
    }

    func testSectionListsEveryToolInTheEnginesGroupsAndOrder() {
        let categories = [
            CategoryTools(category: "audio", displayName: "Audio", tools: [tool("a", display: "A", category: "audio")]),
            CategoryTools(category: "empty", displayName: "Empty", tools: []),
            CategoryTools(category: "llm", displayName: "Language", tools: [
                tool("z", display: "Z", sortOrder: 2), tool("y", display: "Y", sortOrder: 1)
            ]),
        ]
        let groups = RecipeToolsSection.groups(from: categories)
        XCTAssertEqual(groups.map(\.title), ["Audio", "Language"])
        XCTAssertEqual(groups[1].toolNames, ["y", "z"])
    }

    func testANewToolAppearsWithNoAppChange() {
        let before = [CategoryTools(category: "llm", displayName: "Language", tools: [tool("a", display: "A")])]
        let after = [CategoryTools(category: "llm", displayName: "Language", tools: [
            tool("a", display: "A"), tool("brand_new", display: "Brand New", sortOrder: 5)
        ])]
        XCTAssertEqual(RecipeToolsSection.groups(from: before)[0].toolNames, ["a"])
        XCTAssertEqual(RecipeToolsSection.groups(from: after)[0].toolNames, ["a", "brand_new"])
    }

    func testToolInfoDecodesTheEnginesModelKind() throws {
        let json = """
        {"name":"audio_transcribe","display_name":"Transcribe Audio","description":"d","category":"audio","icon":"i",
         "color":"c","input_ports":[],"output_ports":[],"uses_llm":true,"supports_batch":true,"supports_streaming":false,
         "supports_structured_output":false,"sort_order":1,"model_kind":"speech"}
        """
        let tool = try JSONDecoder().decode(ToolInfo.self, from: Data(json.utf8))
        XCTAssertEqual(tool.modelKind, "speech")
    }
}
