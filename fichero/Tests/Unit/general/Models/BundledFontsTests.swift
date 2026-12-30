import CoreText
@testable import Fichero
import FicheroAPIClient
import SwiftUI
import XCTest

/// The engine's bundled fonts as the app uses them (#5210, #5206). Daniel's clm 13027 page drew MUFI's
/// U+F1AC as ⍰ in the Inspector, the Segments rows and on the image: no system font has it, and registering
/// a font with the process does not add it to the system's fallback. What breaks without these: the
/// cascade is dropped or built wrong, MUFI goes back to boxes, or the bundled faces shadow a script the
/// system already draws.
@MainActor
final class BundledFontsTests: XCTestCase {
    /// The faces from the SAME files the engine serves, so this cannot pass on a copy that drifted.
    private func cascade() throws -> [CTFontDescriptor] {
        let fonts = try AppSource.sibling("../fichero-server/src/fichero_server/resources/fonts").standardized
        let otf = try FileManager.default.contentsOfDirectory(atPath: fonts.path).filter { $0.hasSuffix(".otf") }.sorted()
        let files = otf.filter { $0.hasPrefix("Junicode") } + otf.filter { !$0.hasPrefix("Junicode") }
        XCTAssertFalse(files.isEmpty, "the engine bundles its fonts under resources/fonts")
        let faces = try files.flatMap { name in
            BundledFonts.descriptors(in: try Data(contentsOf: fonts.appendingPathComponent(name)))
        }
        XCTAssertEqual(faces.count, files.count, "every font file the engine serves loads as a face")
        return faces
    }

    private func family(of text: String, in font: CTFont) -> String {
        let used = CTFontCreateForString(font, text as CFString, CFRange(location: 0, length: (text as NSString).length))
        return CTFontCopyFamilyName(used) as String
    }

    func testAMufiLetterFindsJunicodeThroughTheCascade() throws {
        let base = BundledFonts.systemDescriptor(.body)
        let font = BundledFonts.ctFont(base: base, size: 0, cascade: try cascade())
        XCTAssertEqual(family(of: "\u{F1AC}", in: font), "Junicode", "MUFI U+F1AC must not fall to LastResort (⍰)")
        XCTAssertNotEqual(
            family(of: "\u{F1AC}", in: BundledFonts.ctFont(base: base, size: 0, cascade: [])), "Junicode",
            "without the cascade the system has no MUFI font: this is the defect the cascade fixes"
        )
    }

    func testTheSystemsOwnScriptsKeepTheirFonts() throws {
        let font = BundledFonts.ctFont(base: BundledFonts.systemDescriptor(.body), size: 0, cascade: try cascade())
        XCTAssertNotEqual(family(of: "登", in: font), "Junicode", "Chinese keeps the system's font")
        XCTAssertNotEqual(family(of: "a", in: font), "Junicode", "Latin keeps the system font")
    }

    /// #5438: a chosen family is the base, so Latin the system draws comes out in it; an unloaded family is nil.
    func testAChosenFamilyDrawsLatinInItself() throws {
        let faces = try cascade()
        let junicode = try XCTUnwrap(BundledFonts.face(family: "Junicode", in: faces))
        XCTAssertEqual(family(of: "a", in: BundledFonts.ctFont(base: junicode, size: 12, cascade: faces)), "Junicode")
        XCTAssertNil(BundledFonts.face(family: "Comic Sans", in: faces), "a family that is not loaded is not invented")
        XCTAssertEqual(BundledFonts.font(size: 12, cascade: [], family: "Junicode"), Font.system(size: 12),
                       "nothing fetched: the system font stands")
    }

    func testWithNoEngineTheFontIsTheSystemsStyle() {
        XCTAssertEqual(BundledFonts.font(.body, cascade: []), Font.system(.body), "no faces fetched: nothing changes")
    }

    /// The app reads the engine's own list (`GET /api/fonts`, fonts.py `BundledFont`), never a hard-coded one:
    /// the list names each font's url, so a font the engine adds reaches the app with no app change.
    /// Since #5263 the list is the `{items, count}` envelope, read through the generated client.
    func testTheEnginesFontListIsReadInItsOrder() {
        let list = Components.Schemas.BundledFontList(
            items: [
                .init(family: "Junicode", url: "/api/fonts/Junicode-Regular.otf", covers: "MUFI", licenceUrl: "/api/fonts/OFL-Junicode.txt"),
                .init(family: "Noto Sans Syriac", url: "/api/fonts/NotoSansSyriac-Regular.otf", covers: "Syriac", licenceUrl: "/api/fonts/OFL-NotoSansSyriac.txt")
            ],
            count: 2
        )
        XCTAssertEqual(
            BundledFonts.fontURLs(in: list),
            ["/api/fonts/Junicode-Regular.otf", "/api/fonts/NotoSansSyriac-Regular.otf"]
        )
    }

    /// #8802: the fonts come through the generated operations; a hand-built path would bypass the client.
    func testBundledFontsNamesNoHandBuiltRequestPath() throws {
        let source = try String(
            contentsOf: AppSource.root().appendingPathComponent("Models/BundledFonts.swift"), encoding: .utf8)
        let handBuilt = ["request", "Data(path:"].joined())
        XCTAssertNil(source.range(of: handBuilt), "BundledFonts fetches through the generated client")
    }

    /// #8802: a face that does not answer is logged in `failedFaces`, left out, and fetched again by the next launch.
    func testAFailedFaceFetchIsRecordedAndTheNextLaunchRetriesIt() async throws {
        let list = #"{"items":[{"family":"Junicode","url":"/api/fonts/Bad.otf","covers":"MUFI","#
            + #""licence_url":"/api/fonts/OFL.txt"}],"count":1}"#
        SpliceTransport.StubProtocol.reset([
            SpliceTransport.Stub(pathContains: "/api/fonts/Bad", body: Data("not a font".utf8)),
            SpliceTransport.Stub(pathContains: "/api/fonts", body: Data(list.utf8))
        ])
        let client = SpliceTransport.client()

        let first = BundledFonts()
        await first.load(from: client)
        XCTAssertEqual(first.failedFaces, ["Bad.otf"], "the failed face is recorded, not swallowed")
        XCTAssertTrue(first.cascade.isEmpty)
        let fileRequests = { SpliceTransport.StubProtocol.recorded().filter { $0.url?.path.hasSuffix("/Bad.otf") == true }.count }
        XCTAssertEqual(fileRequests(), 1)

        let nextLaunch = BundledFonts()
        await nextLaunch.load(from: client)
        XCTAssertEqual(fileRequests(), 2, "nothing remembers the failure: the next launch fetches the face again")
    }
}
