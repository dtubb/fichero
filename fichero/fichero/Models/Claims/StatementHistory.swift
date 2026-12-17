import Foundation

/// A statement's history in the Inspector (`etp.screen.a-statements-history-is-seen-and-reverted`, #7972):
/// its versions in order, each with what changed (the old value and the new), who or what made the change
/// (a model drawn as a machine, a person by name), the verdict, the reason, and the time; the one a person
/// may go back to; and the mark on a statement whose evidence changed. Pure: the engine's answer in, rows out.
enum StatementHistory {
    /// A JSON value, kept whole so a version's old and new values can be compared and shown.
    enum JSONValue: Decodable, Equatable {
        case string(String), number(Double), bool(Bool), array([JSONValue]), object([String: JSONValue]), null

        init(from decoder: Decoder) throws {
            let box = try decoder.singleValueContainer()
            if box.decodeNil() {
                self = .null
            } else if let value = try? box.decode(Bool.self) {
                self = .bool(value)
            } else if let value = try? box.decode(Double.self) {
                self = .number(value)
            } else if let value = try? box.decode(String.self) {
                self = .string(value)
            } else if let value = try? box.decode([JSONValue].self) {
                self = .array(value)
            } else {
                self = .object(try box.decode([String: JSONValue].self))
            }
        }

        private static func shownNumber(_ value: Double) -> String {
            if value == value.rounded() { return String(Int(value)) }
            return String(value)
        }

        /// What a reader sees for the value: the words as they are, numbers without a trailing ".0".
        var shown: String {
            switch self {
            case .string(let value): value
            case .number(let value): Self.shownNumber(value)
            case .bool(let value): value ? "yes" : "no"
            case .null: "none"
            case .array(let values): values.map(\.shown).joined(separator: ", ")
            case .object(let values): values.keys.sorted().map { "\($0): \(values[$0]?.shown ?? "")" }.joined(separator: ", ")
            }
        }
    }

    struct Revision: Decodable, Equatable, Identifiable {
        let id: String
        let claimId: String
        let kind: String
        let before: [String: JSONValue]
        let changedBy: String?
        let changedByKind: String?
        let model: String?
        let promptVersion: String?
        let verdict: String?
        let reasonCode: String?
        let reasonText: String?
        let createdAt: String
    }

    struct Answer: Decodable, Equatable {
        let items: [Revision]
    }

    /// Fields that move without the statement changing: counts, scores, clocks.
    static let quietFields: Set<String> = [
        "updated_at", "created_at", "mention_count", "corroboration_count", "weighted_corroboration_count",
        "corroborating_source_ids", "evidential_confidence", "evidential_confidence_source",
        "predicted_confidence", "predicted_by", "prediction"
    ]

    struct Change: Equatable {
        let field: String
        let oldValue: String
        let newValue: String
    }

    /// Who or what made a change: a model is drawn as a machine, a person by name.
    enum Actor: Equatable {
        case model(String)
        case person(String)
        case unrecorded

        var symbol: String {
            switch self {
            case .model: "cpu"
            case .person: "person.fill"
            case .unrecorded: "questionmark.circle"
            }
        }

        var name: String {
            switch self {
            case .model(let name), .person(let name): name
            case .unrecorded: "Nobody recorded who"
            }
        }
    }

    struct Version: Equatable, Identifiable {
        /// 1 is the first reading; each change makes the next number.
        let number: Int
        /// What the change that made this version changed; empty for version 1.
        let changes: [Change]
        let actor: Actor?
        let kind: String?
        let verdict: String?
        let reason: String?
        let time: String?
        /// The revision to send to go back to this version; nil for the current one.
        let revertRevisionId: String?
        var isCurrent: Bool { revertRevisionId == nil }
        var id: Int { number }
        var rowIdentifier: String { "inspector.statement.history.version.\(number)" }
    }

    static let historyIdentifier = "inspector.statement.history"
    static let revertIdentifier = "inspector.statement.history.revert"

    /// The reader's wording for the reasons the engine itself gives; a model's own reason text is shown as it wrote it.
    static func reason(code: String?, text: String?) -> String? {
        switch code {
        case "reverted": return String(localized: "Went back to an earlier version")
        case "evidence_changed": return String(localized: "Its evidence changed: the words were not found in the new reading")
        case "re_anchored": return String(localized: "Its words were found again in the new reading")
        case "entity_merge": return String(localized: "An entity it names was merged")
        case "entity_merge_undone": return String(localized: "An entity merge was undone")
        default: return text ?? code
        }
    }

    static func actor(_ revision: Revision) -> Actor {
        switch (revision.changedByKind, revision.changedBy ?? revision.model) {
        case ("model", let name?): .model(name)
        case ("person", let name?): .person(name)
        case ("process", let name?): .model(name)
        default: .unrecorded
        }
    }

    static func changes(from old: [String: JSONValue], to new: [String: JSONValue]) -> [Change] {
        Set(old.keys).union(new.keys).subtracting(quietFields).sorted().compactMap { field in
            let was = old[field] ?? .null
            let now = new[field] ?? .null
            return was == now ? nil : Change(field: field, oldValue: was.shown, newValue: now.shown)
        }
    }

    /// The versions, oldest first. `current` is the statement as it stands.
    static func versions(revisions: [Revision], current: [String: JSONValue]) -> [Version] {
        var versions = [Version(number: 1, changes: [], actor: nil, kind: nil, verdict: nil, reason: nil, time: nil,
                                revertRevisionId: revisions.first?.id)]
        for (index, revision) in revisions.enumerated() {
            let next = index + 1 < revisions.count ? revisions[index + 1].before : current
            versions.append(Version(
                number: index + 2, changes: changes(from: revision.before, to: next), actor: actor(revision),
                kind: revision.kind, verdict: revision.verdict,
                reason: reason(code: revision.reasonCode, text: revision.reasonText),
                time: revision.createdAt,
                revertRevisionId: index + 1 < revisions.count ? revisions[index + 1].id : nil
            ))
        }
        return versions
    }

    /// "its evidence changed": the statement waits for a person.
    static func evidenceChanged(_ current: [String: JSONValue]) -> Bool {
        current["evidence_changed"] == .bool(true)
    }

    /// The engine's time as a reader sees it; the text as given when it does not parse.
    static func shownTime(_ time: String) -> String {
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        let plain = ISO8601DateFormatter()
        guard let date = formatter.date(from: time) ?? plain.date(from: time)
                ?? ISO8601DateFormatter().date(from: time + "Z") else { return time }
        return date.formatted(date: .abbreviated, time: .shortened)
    }

    static func decode(_ data: Data) throws -> Answer {
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        return try decoder.decode(Answer.self, from: data)
    }

    static func decodeStatement(_ data: Data) throws -> [String: JSONValue] {
        try JSONDecoder().decode([String: JSONValue].self, from: data)
    }
}
