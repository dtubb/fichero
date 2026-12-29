import FicheroAPIClient

/// One answer from the language or script search, as a chooser shows it.
public struct CodeChoice: Hashable, Sendable {
    public let code: String
    public let name: String
    /// Where it came from, shown under the name: a dialect's language, a Glottolog code.
    public let detail: String?
    /// For a language, the script it is usually written in (ISO 15924) and that script's name (#5626).
    public var usualScript: String?
    public var usualScriptName: String?

    public init(
        code: String, name: String, detail: String?, usualScript: String? = nil, usualScriptName: String? = nil
    ) {
        self.code = code
        self.name = name
        self.detail = detail
        self.usualScript = usualScript
        self.usualScriptName = usualScriptName
    }
}

/// The engine's language and script search (`GET /api/recipes/languages`, `/scripts`): ISO 639-3 joined with
/// Glottolog, ISO 15924. The one search every language or script chooser asks (#8401); no surface keeps a list.
@MainActor
public struct CodeSearch {
    public let client: FicheroClient

    public init(client: FicheroClient) { self.client = client }

    /// A languoid with no BCP 47 tag becomes a private-use tag carrying its glottocode, so nothing picked is lost.
    public func languages(_ query: String) async throws -> [CodeChoice] {
        guard case .ok(let okResponse) = try await client.api.searchLanguagesApiRecipesLanguagesGet(
            query: .init(q: query, limit: 8)) else { return [] }
        return try okResponse.body.json.items.map { match in
            let code = match.code ?? match.glottocode.map { "und-x-\($0)" } ?? match.name
            let detail = [match.language.map { "dialect of \($0)" }, match.glottocode.map { "Glottolog \($0)" }]
                .compactMap { $0 }.joined(separator: " · ")
            return CodeChoice(
                code: code, name: match.name, detail: detail.isEmpty ? nil : detail,
                usualScript: match.script, usualScriptName: match.scriptName)
        }
    }

    public func scripts(_ query: String) async throws -> [CodeChoice] {
        guard case .ok(let okResponse) = try await client.api.searchScriptsApiRecipesScriptsGet(
            query: .init(q: query, limit: 8)) else { return [] }
        return try okResponse.body.json.items.map { CodeChoice(code: $0.code, name: $0.name, detail: nil) }
    }
}
