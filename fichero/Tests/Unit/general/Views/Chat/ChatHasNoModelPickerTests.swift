@testable import Fichero
import XCTest

/// `research.models-come-from-the-models-system` (#6954): the chat names the model the AI
/// defaults give it and never picks one or loads the provider list.
final class ChatHasNoModelPickerTests: XCTestCase {
    func testNoViewUnderChatConstructsAModelPickerOrLoadsProviders() throws {
        let root = try AppSource.root().appendingPathComponent("Views/Chat")
        let files = try XCTUnwrap(FileManager.default.enumerator(at: root, includingPropertiesForKeys: nil))
        var checked = 0
        for case let url as URL in files where url.pathExtension == "swift" {
            let source = try String(contentsOf: url, encoding: .utf8)
            checked += 1
            XCTAssertFalse(source.contains("ChatModelPicker"), "\(url.lastPathComponent)")
            XCTAssertFalse(source.contains("loadProviders"), "\(url.lastPathComponent)")
            XCTAssertFalse(source.contains("listProviders"), "\(url.lastPathComponent)")
            XCTAssertFalse(source.contains("selectedProvider"), "\(url.lastPathComponent)")
        }
        XCTAssertGreaterThan(checked, 0)
    }

    func testChatSendsNoProviderOrModelSoTheEngineUsesTheTextDefault() throws {
        let source = try String(
            contentsOf: AppSource.root().appendingPathComponent("Views/Chat/ChatView+Extensions.swift"),
            encoding: .utf8)
        XCTAssertFalse(source.contains("provider: selected"))
        XCTAssertFalse(source.contains("model: selected"))
    }

    func testTheNameReadsTheTextDefaultAndOpensTheAIModelsSettings() throws {
        let source = try String(
            contentsOf: AppSource.root().appendingPathComponent("Views/Chat/ChatView+PaneChrome.swift"),
            encoding: .utf8)
        XCTAssertTrue(source.contains("fetchAIDefaults"))
        XCTAssertTrue(source.contains("openSettings(tab: .aiModels)"))
    }
}
