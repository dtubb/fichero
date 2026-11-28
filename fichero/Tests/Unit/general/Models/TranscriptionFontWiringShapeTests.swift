@testable import Fichero
import XCTest

/// `layers.text.font-from-script-and-period` (#5438): the transcription family belongs to the LIBRARY (two windows
/// on libraries with different scripts keep their own face), is asked of the engine when a workspace opens, and
/// both transcription surfaces and the pane menu read it from the environment. No app-wide or unsafe static copy.
/// Source-shape guard.
@MainActor
final class TranscriptionFontWiringShapeTests: XCTestCase {
    func testTheFamilyIsOwnedPerLibraryAndInjectedByTheWorkspace() throws {
        XCTAssertTrue(try AppSource.code("Models/LibraryManager.swift").contains("lazy var transcriptionFontStore = TranscriptionFontStore("))
        let root = try AppSource.code("Views/Library/Workspace/LibraryWorkspaceRoot.swift")
        XCTAssertTrue(root.contains("await library.transcriptionFontStore.load()"))
        XCTAssertTrue(root.contains(".environment(library.transcriptionFontStore)"))
    }

    func testNoAppWideOrUnsafeStaticHoldsTheFamily() throws {
        let fonts = try AppSource.code("Models/BundledFonts.swift")
        XCTAssertFalse(fonts.contains("transcriptionFamily"), "BundledFonts went back to one app-wide family")
        XCTAssertFalse(fonts.contains("loadedTranscriptionFamily"))
        let inline = try AppSource.code("Views/Preview/ImageViewer/Regions/InlineWords.swift")
        XCTAssertFalse(inline.contains("loadedTranscriptionFamily"), "the off-main drawer reads a static again")
        XCTAssertTrue(inline.contains("family: String?"), "the family is passed in")
    }

    func testSurfacesReadTheLibrarysFamily() throws {
        XCTAssertTrue(try AppSource.code("Views/Reader/Page/Lines/ReaderLinesView.swift").contains("family: transcriptionFont?.family"))
        XCTAssertTrue(try AppSource.code("Views/Preview/ImageViewer/Regions/Zoomable/ZoomableImagePreviewMac+Regions.swift")
            .contains("overlay.transcriptionFamily = transcriptionFont?.family"))
        XCTAssertTrue(try AppSource.code("Views/Preview/ImageViewer/Regions/DocumentOverlayView.swift")
            .contains("family: overlay.transcriptionFamily"))
    }

    /// #7103: Pane Options left the pane menu; the Font choice it held stays reachable from the bars' options menus.
    func testTheFontChoiceIsInTheBarsOptionsMenusNotThePaneMenu() throws {
        let menu = try AppSource.code("Views/Shell/PaneHead/PaneChromeMenu.swift")
        XCTAssertFalse(menu.contains("Menu(\"Pane Options\")"), "Pane Options is back in the pane menu")
        XCTAssertFalse(menu.contains("Menu(\"Font\")"))
        XCTAssertTrue(try AppSource.code("Views/Components/TranscriptionFontMenu.swift").contains("Menu(\"Font\")"))
        XCTAssertTrue(try AppSource.code("Views/Reader/ReaderToolbar.swift").contains("TranscriptionFontMenu()"),
                      "the Source bar's What to Show menu lost the Font choice")
        XCTAssertTrue(try AppSource.code("Views/Reader/Page/ReadingPaneView+Tabs.swift")
            .contains("PaneMetadataButton { TranscriptionFontMenu() }"), "the Reader's bar lost the Font choice")
    }

    func testTheScriptIsTheFirstOfTheSavedAnswers() {
        let data = Data(#"{"scripts":["Latn","Grek"],"period":"1250"}"#.utf8)
        XCTAssertEqual(TranscriptionFontStore.firstScript(inAnswers: data), "Latn")
        XCTAssertNil(TranscriptionFontStore.firstScript(inAnswers: Data("{}".utf8)))
    }
}
