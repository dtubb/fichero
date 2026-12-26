/// What the Reader's Characters and Out of script views show for one reading (#8597; `GET /api/characters`):
/// the engine's counts, never recomputed here.
public struct CharactersReport: Equatable, Sendable {
    public struct Finding: Equatable, Sendable {
        public let kind: String
        public let codePoint: String
        public let name: String
        public let line: Int
        public let column: Int

        public init(kind: String, codePoint: String, name: String, line: Int, column: Int) {
            self.kind = kind
            self.codePoint = codePoint
            self.name = name
            self.line = line
            self.column = column
        }
    }

    public let script: String?
    public let totalLetters: Int
    public let counts: [String: Int]
    public let findings: [Finding]
    /// The count the Out of script tab shows.
    public var findingCount: Int { counts.values.reduce(0, +) }

    public init(script: String?, totalLetters: Int, counts: [String: Int], findings: [Finding]) {
        self.script = script
        self.totalLetters = totalLetters
        self.counts = counts
        self.findings = findings
    }
}
