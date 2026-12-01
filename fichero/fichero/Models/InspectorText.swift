import Foundation

/// The Inspector's Text section (ruled 2026-09-27, `segment-editor.md`, the Inspector ruling): every live
/// reading of the inspected segment, which one counts for each kind, and WHY.
///
/// The why is never optional here. The contract's own words for `CountingBasis`: a caller that reads
/// only which reading counts and drops the basis turns "a machine guessed this, nobody has checked
/// it" into "this is the text". So the answer and its reason travel together.
struct InspectorText: Equatable {
    struct Reading: Equatable, Identifiable {
        let id: String
        let kind: String
        let content: String
        /// Who made it, as a kind: a person, a workflow, an import.
        let maker: String
        /// Which account, when the engine knows (`source.reading.author-and-guideline`).
        let author: String?
        let guideline: String?
        /// A written / read pair (sic and corr, abbr and expan): same `pairId`, each with its role.
        let pairId: String?
        let pairRole: String?
        /// The reading this one corrects, when it is a correction (`source.reading.corrections-are-new`).
        var correctsId: String?
        /// The normalisation level it was made at (diplomatic, normalised, ...), as recorded.
        var level: String?
        /// A machine's own confidence, 0-1 -- never shown for a person's reading, which has none.
        var machineConfidence: Double?
        /// The rendition it was read from, when not the page's own image.
        var readFromRenditionId: String?
        /// Who read it and in which run (`source.inspector.reading-says-who-read-it`); all nil for a typed reading.
        var producerModel: String?
        var producerProvider: String?
        var producerRunId: String?
        var producerStep: String?
        var createdAt: Date?
        /// Still held only in its run's result (not a stored row), and the result it came from.
        var provisional = false
        var derivedFromArtifactId: String?
        /// The reading of this segment it was made FROM (a modernisation of a transcription, a translation of it):
        /// where it hangs in the line's versions tree (`source.editor.reader-line-discloses-its-versions`).
        var derivedFromId: String?
        /// The words' calibrated probabilities and bands, for a reading with character confidences (#6972).
        var bands: ReaderConfidenceBands?

        /// "gemini-3-flash-preview via OpenRouter": the model's own name (its last path part) and the provider,
        /// each said once; just the one that is known, nil when neither is.
        var whoRead: String? {
            let model = producerModel?.split(separator: "/").last.map(String.init)
            let provider = producerProvider.map(Self.providerName)
            switch (model, provider) {
            case let (model?, provider?): return "\(model) via \(provider)"
            case let (model?, nil): return model
            case let (nil, provider?): return provider
            default: return nil
            }
        }

        private static func providerName(_ raw: String) -> String {
            let known = ["openrouter": "OpenRouter", "openai": "OpenAI", "anthropic": "Anthropic"]
            return known[raw.lowercased()] ?? raw.prefix(1).uppercased() + raw.dropFirst()
        }
    }

    enum Why: Equatable {
        case chosen, newestHuman, correction, newestMachineUnchosen, noneCounts
        /// A basis this build does not know. Shown as itself, never quietly read as one we do.
        case unknown(String)

        init(basis: String?) {
            switch basis {
            case "chosen": self = .chosen
            case "newest-human": self = .newestHuman
            case "correction": self = .correction
            case "newest-machine-unchosen": self = .newestMachineUnchosen
            case "none", nil: self = .noneCounts
            case let other?: self = .unknown(other)
            }
        }

        /// What the section says beside the counting reading.
        var label: String {
            switch self {
            case .chosen: "Chosen by a person"
            case .newestHuman: "Newest reading by a person"
            // #5175: a person's correction outranks the reading it corrects.
            case .correction: "A person's correction, over the reading it corrects"
            case .newestMachineUnchosen: "Machine reading, not yet checked"
            case .noneCounts: "No reading counts yet"
            case .unknown(let basis): "Counts (\(basis))"
            }
        }
    }

    struct Counting: Equatable {
        let readingId: String?
        let why: Why
    }

    /// Live readings in the engine's order; a retracted one is history, not a reading, and is left out.
    let readings: [Reading]
    /// The retracted ones, kept apart for "Show Withdrawn Readings" (the versions tree); never in `readings`.
    let withdrawn: [Reading]
    /// Per kind: which reading counts and why.
    let counting: [String: Counting]

    init(readings: [Reading], retracted: Set<String> = [], counting: [String: Counting]) {
        self.readings = readings.filter { !retracted.contains($0.id) }
        self.withdrawn = readings.filter { retracted.contains($0.id) }
        self.counting = counting
    }

    /// Live and withdrawn together, for the versions tree.
    var allReadings: [Reading] { readings + withdrawn }

    /// The kinds present, in the order first seen.
    var kinds: [String] {
        var seen: [String] = []
        for reading in readings where !seen.contains(reading.kind) { seen.append(reading.kind) }
        return seen
    }

    /// A provisional reading whose stored twin (same artifact, kind and content) is also listed says the line twice, so
    /// it is hidden, unless counting names it (newest wins, so the twin can be the one that counts: hiding it would hide the
    /// counting reading); the API keeps listing both (`source.recipe.one-reading-a-line`).
    static func hidingProvisionalTwins(_ readings: [Reading], keeping counted: Set<String> = []) -> [Reading] {
        let stored = Set(readings.filter { !$0.provisional && $0.derivedFromArtifactId != nil }
            .map { TwinKey(artifact: $0.derivedFromArtifactId, kind: $0.kind, content: $0.content) })
        return readings.filter { reading in
            !(reading.provisional && !counted.contains(reading.id)
                && stored.contains(TwinKey(artifact: reading.derivedFromArtifactId, kind: reading.kind, content: reading.content)))
        }
    }

    private struct TwinKey: Hashable {
        let artifact: String?
        let kind: String
        let content: String
    }

    func readings(ofKind kind: String) -> [Reading] { readings.filter { $0.kind == kind } }

    func counts(_ reading: Reading) -> Bool { counting[reading.kind]?.readingId == reading.id }

    /// The text of the reading that counts for `kind`, or nil when none does -- what the Reader shows
    /// on the line, and so what its caret offsets count in (#5154).
    func countingContent(ofKind kind: String) -> String? { countingReading(ofKind: kind)?.content }

    /// The reading that counts for `kind`, or nil when none does.
    func countingReading(ofKind kind: String) -> Reading? {
        guard let id = counting[kind]?.readingId else { return nil }
        return readings.first { $0.id == id }
    }

    /// The other half of a written / read pair, shown beside it as a pair.
    func partner(of reading: Reading) -> Reading? {
        guard let pairId = reading.pairId else { return nil }
        return readings.first { $0.pairId == pairId && $0.id != reading.id }
    }
}
