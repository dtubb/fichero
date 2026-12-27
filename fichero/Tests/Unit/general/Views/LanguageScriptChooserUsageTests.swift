import Foundation
import XCTest

/// #8401: language and script are chosen through the engine's registry (`CodeSearch` behind `LanguageScriptChooserView`),
/// never from a list of names typed into a view. A hardcoded list is a second catalogue that drifts from the engine's
/// and stores names the registry does not validate. This fails when one returns to a surface already moved over.
final class LanguageScriptChooserUsageTests: XCTestCase {
    /// Surfaces already on the shared chooser. Each joins here as its step moves it.
    private static let moved = [
        "fichero/Views/Inspector/Source/Info/DocumentInspectorInfoTab+Language.swift"
    ]

    private func root() -> URL {
        URL(fileURLWithPath: #filePath)  // fichero/Tests/Unit/general/Views/<this file>
            .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
            .deletingLastPathComponent().deletingLastPathComponent()
    }

    func testMovedSurfacesKeepNoLanguageList() throws {
        for path in Self.moved {
            let text = try String(contentsOf: root().appendingPathComponent(path), encoding: .utf8)
            XCTAssertFalse(text.contains("commonLanguages"), "\(path) keeps a hardcoded language list")
            XCTAssertFalse(text.contains("\"Portuguese\""), "\(path) names languages in code")
            XCTAssertTrue(text.contains("LanguageScriptChooser"), "\(path) must choose through LanguageScriptChooser")
        }
    }
}
