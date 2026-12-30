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
