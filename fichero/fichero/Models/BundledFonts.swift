import CoreText
import FicheroAPIClient
import Observation
import OpenAPIRuntime
import OSLog
import SwiftUI

/// The fonts the engine bundles for scripts the system lacks (#5210, #5206): Junicode for MUFI's
/// private-use letters, Noto Sans for Syriac, Mongolian, Coptic and Cherokee. They are the SAME files the
/// Reader's `@font-face` names, listed by the engine's `GET /api/fonts` and fetched from each entry's `url`, so the app vendors
/// nothing of its own and a remote engine serves them too.
///
/// Registering a font with the process does NOT put it in the system's fallback (U+F1AC stays a box), so
/// the faces are added as a CASCADE after the system font: a character the system font lacks is looked
/// up in the system's own cascade first, then in these, so the Chinese, Syriac and Latin the system
/// already draws keep their fonts. Text in the Inspector, the Segments rows and on the image reads its
/// font from here.
@MainActor
@Observable
final class BundledFonts {
    static let shared = BundledFonts()

    /// Where to fetch each font, in the engine's fallback order (fonts.py `BundledFontList`, #5263).
    nonisolated static func fontURLs(in list: Components.Schemas.BundledFontList) -> [String] {
        list.items.map(\.url)
    }

    /// The faces fetched so far; empty until an engine has answered.
    private(set) var cascade: [CTFontDescriptor] = [] {
        didSet { Self.loadedCascade = cascade }
    }

    /// The same cascade for drawing code that runs off the main actor (the Canvas that fits text
    /// into boxes). ponytail: written once on the main actor when the faces load; CTFontDescriptor
    /// is immutable and thread-safe, so a reader sees either the empty list or the loaded one.
    nonisolated(unsafe) static private(set) var loadedCascade: [CTFontDescriptor] = []

    /// The font files the last `load` could not fetch; empty when every face came.
    private(set) var failedFaces: [String] = []

    private enum FaceFetchError: Error { case notOK }

    private let log = Logger(subsystem: "app.fichero.fichero", category: "BundledFonts")

    /// The bundled family names, for a pane's font choice.
    var familyNames: [String] {
        cascade.compactMap { CTFontDescriptorCopyAttribute($0, kCTFontFamilyNameAttribute) as? String }
    }

    /// Fetch the faces once, from the first engine that serves them. A face the engine does not serve is
    /// left out (an older engine has no route): the text still draws, with the system's fonts.
    func load(from client: FicheroClient) async {
        guard cascade.isEmpty else { return }
        // The list through the generated client (#5263), never a hand-built path. An older engine
        // with no route answers 404, which is not `.ok`: no fonts, no crash.
        guard case .ok(let okResponse)? = try? await client.api.listFontsApiFontsGet(.init()),
              let list = try? okResponse.body.json else { return }
        var found: [CTFontDescriptor] = []
        var failed: [String] = []
        // Each file is fetched through the generated operation, named by the last component of the url the
        // engine's list gives (#5263). A face that does not answer 200 is left out, logged and kept in
        // `failedFaces`; nothing is remembered between launches, so the next launch fetches it again (#8802).
        for url in Self.fontURLs(in: list) {
            guard let name = url.split(separator: "/").last.map(String.init) else { continue }
            do {
                guard case .ok(let file) = try await client.api.fontFileApiFontsNameGet(path: .init(name: name)) else {
                    throw FaceFetchError.notOK
                }
                let data = try await Data(collecting: try file.body.fontOtf, upTo: 1 << 25)
                found += Self.descriptors(in: data)
            } catch {
                failed.append(name)
                log.error("Bundled font \(name, privacy: .public) was not fetched: \(error.localizedDescription, privacy: .public)")
            }
        }
        failedFaces = failed
        cascade = found
    }

    /// A semantic style with the bundled faces after the system's own.
    func font(_ style: Font.TextStyle) -> Font {
        Self.font(style, cascade: cascade)
    }

    /// A fixed size (text fitted to a box on the image) with the bundled faces after the system's own.
    func font(size: CGFloat) -> Font {
        Self.font(size: size, cascade: cascade)
    }

    /// Text in a CHOSEN family (`layers.text.font-from-script-and-period`, #5438): the family's own face is the
    /// base, so even Latin the system draws comes out in it, and the cascade still covers what it lacks. A
    /// family that is not loaded (an older engine, nothing fetched) falls back to the system font.
    func font(size: CGFloat, family: String?) -> Font {
        Self.font(size: size, cascade: cascade, family: family)
    }

    /// A font file's first face (a variable font's default instance).
    nonisolated static func descriptors(in data: Data) -> [CTFontDescriptor] {
        let all = CTFontManagerCreateFontDescriptorsFromData(data as CFData) as? [CTFontDescriptor] ?? []
        return Array(all.prefix(1))
    }

    nonisolated static func font(_ style: Font.TextStyle, cascade: [CTFontDescriptor]) -> Font {
        guard !cascade.isEmpty else { return .system(style) }
        return Font(ctFont(base: systemDescriptor(style), size: 0, cascade: cascade))
    }

    /// The loaded face whose family is `family`, or nil.
    nonisolated static func face(family: String, in cascade: [CTFontDescriptor]) -> CTFontDescriptor? {
        cascade.first { CTFontDescriptorCopyAttribute($0, kCTFontFamilyNameAttribute) as? String == family }
    }

    nonisolated static func font(size: CGFloat, cascade: [CTFontDescriptor], family: String?) -> Font {
        guard let family, let face = face(family: family, in: cascade) else { return font(size: size, cascade: cascade) }
        return Font(ctFont(base: face, size: size, cascade: cascade))
    }

    nonisolated static func font(size: CGFloat, cascade: [CTFontDescriptor]) -> Font {
        guard !cascade.isEmpty else { return .system(size: size) }
        let base = CTFontCopyFontDescriptor(CTFontCreateUIFontForLanguage(.system, size, nil)
            ?? CTFontCreateWithName("Helvetica" as CFString, size, nil))
        return Font(ctFont(base: base, size: size, cascade: cascade))
    }

    /// The system font for `style` with `cascade` as its fallbacks. Size 0 keeps the style's own size.
    nonisolated static func ctFont(base: CTFontDescriptor, size: CGFloat, cascade: [CTFontDescriptor]) -> CTFont {
        let descriptor = CTFontDescriptorCreateCopyWithAttributes(
            base, [kCTFontCascadeListAttribute: cascade] as CFDictionary
        )
        return CTFontCreateWithFontDescriptor(descriptor, size, nil)
    }

    /// The system's descriptor for a semantic style.
    nonisolated static func systemDescriptor(_ style: Font.TextStyle) -> CTFontDescriptor {
        #if os(macOS)
        NSFont.preferredFont(forTextStyle: platformStyles[style] ?? .body).fontDescriptor as CTFontDescriptor
        #else
        UIFont.preferredFont(forTextStyle: platformStyles[style] ?? .body).fontDescriptor as CTFontDescriptor
        #endif
    }

    #if os(macOS)
    private nonisolated static let platformStyles: [Font.TextStyle: NSFont.TextStyle] = [
        .largeTitle: .largeTitle, .title: .title1, .title2: .title2, .title3: .title3, .headline: .headline,
        .subheadline: .subheadline, .callout: .callout, .footnote: .footnote, .caption: .caption1, .caption2: .caption2
    ]
    #else
    private nonisolated static let platformStyles: [Font.TextStyle: UIFont.TextStyle] = [
        .largeTitle: .largeTitle, .title: .title1, .title2: .title2, .title3: .title3, .headline: .headline,
        .subheadline: .subheadline, .callout: .callout, .footnote: .footnote, .caption: .caption1, .caption2: .caption2
    ]
    #endif
}
