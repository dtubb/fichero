import Foundation
import Observation

/// One suggested link for the selected entity: a triple the link-suggestion model proposes, never a
/// statement a source makes (`kg.predict.inspector-suggested-section`, #7369).
struct SuggestedLink: Identifiable, Equatable {
    let subjectId: String
    let predicate: String
    let objectId: String
    let score: Double
    /// 1-based position in the engine's answer, strongest first.
    let rank: Int
    /// Set when the engine already holds a (pending) review row for this triple, so a decision reuses it.
    var reviewId: String?

    var id: String { "\(subjectId)|\(predicate)|\(objectId)" }
}

/// How a suggestion is decided. `Not Now` is the engine's `deferred`.
enum SuggestionDecision: String {
    case accepted, rejected, deferred

    var verb: String {
        switch self {
        case .accepted: "Accept"
        case .rejected: "Reject"
        case .deferred: "Not Now"
        }
    }
}

/// Reads a selected entity's suggestions and decides them through the audited actions
/// (`pykeen.create_review`, `pykeen.decide_review`). The seams are closures so the rules are tested
/// without an engine; the view wires them to `EntityService` and the window's undo stack.
@MainActor @Observable
final class SuggestedLinksModel {
    enum Phase: Equatable { case idle, loading, loaded, failed(String) }

    /// The one honest strength word until the engine measures the model on the project's own
    /// held-out statements (`kg.predict.measured-on-held-out`, #7368): nothing is offered as Strong.
    static let strengthWord = "Not yet measured"
    static let methodName = "Link-suggestion model"

    private(set) var rows: [SuggestedLink] = []
    private(set) var phase: Phase = .idle
    /// A refused or failed decision, shown as an alert (`affordances.failure.no-silent-catch`).
    var decisionError: String?

    private let predictions: (String) async throws -> Data
    private let reviews: () async throws -> Data
    private let decideAction: (SuggestedLink, SuggestionDecision, String?) async throws -> Void

    init(
        predictions: @escaping (String) async throws -> Data,
        reviews: @escaping () async throws -> Data,
        decide: @escaping (SuggestedLink, SuggestionDecision, String?) async throws -> Void
    ) {
        self.predictions = predictions
        self.reviews = reviews
        self.decideAction = decide
    }

    /// The section header: "Suggested (2)".
    var header: String { rows.isEmpty ? "Suggested" : "Suggested (\(rows.count))" }

    /// What the section says when there is nothing to list; nil while rows are shown.
    var emptyLine: String? {
        guard rows.isEmpty else { return nil }
        switch phase {
        case .loading: return "Asking the Fichero Server…"
        case .failed(let reason): return reason
        case .idle: return nil
        case .loaded: return "Nothing suggested for this name."
        }
    }

    func load(entityId: String) async {
        phase = .loading
        do {
            let predicted = try Self.parsePredictions(try await predictions(entityId))
            let decided = Self.parseReviews(try await reviews())
            rows = Self.open(predicted, reviews: decided)
            phase = .loaded
        } catch {
            rows = []
            phase = .failed("Couldn't read suggestions: \(error.localizedDescription)")
        }
    }

    /// Decides one suggestion. A refusal leaves the row where it is and is said in `decisionError`.
    func decide(_ link: SuggestedLink, as decision: SuggestionDecision, note: String? = nil) async {
        do {
            try await decideAction(link, decision, note)
            rows.removeAll { $0.id == link.id }
        } catch {
            decisionError = "Couldn't \(decision.verb.lowercased()) this suggestion: \(error.localizedDescription)"
        }
    }

    // MARK: - Reading the engine's answers

    struct ReviewRow: Equatable {
        let id: String
        let source: String
        let relation: String
        let target: String
        let state: String
    }

    static func parsePredictions(_ data: Data) throws -> [SuggestedLink] {
        guard let root = try JSONSerialization.jsonObject(with: data) as? [String: Any],
              let items = root["items"] as? [[String: Any]] else {
            throw CocoaError(.coderReadCorrupt)
        }
        let rows = try items.map { item -> SuggestedLink in
            guard let subject = item["subject_id"] as? String, let predicate = item["predicate"] as? String,
                  let object = item["object_id"] as? String, let score = item["score"] as? Double else {
                throw CocoaError(.coderReadCorrupt)
            }
            return SuggestedLink(subjectId: subject, predicate: predicate, objectId: object, score: score, rank: 0)
        }
        return rows.sorted { $0.score > $1.score }.enumerated().map {
            SuggestedLink(subjectId: $1.subjectId, predicate: $1.predicate, objectId: $1.objectId,
                          score: $1.score, rank: $0 + 1)
        }
    }

    static func parseReviews(_ data: Data) -> [ReviewRow] {
        guard let root = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let items = root["items"] as? [[String: Any]] else { return [] }
        return items.compactMap { item in
            guard let id = item["id"] as? String, let source = item["source_entity_id"] as? String,
                  let relation = item["relation"] as? String, let target = item["target_entity_id"] as? String
            else { return nil }
            return ReviewRow(id: id, source: source, relation: relation, target: target,
                             state: item["state"] as? String ?? "pending")
        }
    }

    /// Open suggestions: those with no decided review. The engine still returns rejected and accepted
    /// triples (`kg.predict` server gap), so they are dropped here; a pending or deferred (Not Now)
    /// review stays open and is reused.
    static func open(_ predicted: [SuggestedLink], reviews: [ReviewRow]) -> [SuggestedLink] {
        predicted.compactMap { link in
            let same = reviews.filter {
                $0.source == link.subjectId && $0.relation == link.predicate && $0.target == link.objectId
            }
            if same.contains(where: { $0.state == "accepted" || $0.state == "rejected" }) {
                return nil
            }
            var open = link
            open.reviewId = same.first?.id
            return open
        }
    }
}

/// `pykeen.create_review`: the pending row a first decision writes (not undoable by itself).
struct PredictionReviewCreateParams: Encodable {
    let id: String
    let sourceEntityId: String
    let relation: String
    let targetEntityId: String
    let score: Double
    let rank: Int
    var state = "pending"

    enum CodingKeys: String, CodingKey {
        case id, relation, score, rank, state
        case sourceEntityId = "source_entity_id", targetEntityId = "target_entity_id"
    }
}

/// `pykeen.decide_review`: one undoable decision.
struct PredictionReviewDecideParams: Encodable {
    let reviewId: String
    let state: String
    let note: String?

    enum CodingKeys: String, CodingKey { case reviewId = "review_id", state, note }
}
