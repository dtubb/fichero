import Foundation
import Observation

/// The statement review queue's rules (#4828): read one engine queue, filter it, and move a statement
/// to Accepted, Rejected or Shortlisted through the audited `claim.transition` action. The seams are
/// closures so the rules are tested without an engine; the sheet wires them to `EntityService` and the
/// window's undo stack, so Edit › Undo takes a decision back.
@MainActor @Observable
final class StatementReviewQueueModel {
    enum Phase: Equatable { case idle, loading, loaded, failed(String) }

    private(set) var items: [StatementQueueItem] = []
    private(set) var total = 0
    private(set) var phase: Phase = .idle
    var queue: StatementQueueState = .unreviewed
    var filter = ""
    /// A refused or failed decision, shown as an alert (`affordances.failure.no-silent-catch`).
    var decisionError: String?
    /// The last decision, said in words ("Accepted: …").
    private(set) var statusMessage: String?

    private let fetch: (StatementQueueState) async throws -> Data
    private let transition: (StatementQueueItem, StatementQueueState) async throws -> Void

    init(
        fetch: @escaping (StatementQueueState) async throws -> Data,
        transition: @escaping (StatementQueueItem, StatementQueueState) async throws -> Void
    ) {
        self.fetch = fetch
        self.transition = transition
    }

    /// The items the filter keeps: its words match the statement's text or the names it is about.
    var visibleItems: [StatementQueueItem] {
        let words = filter.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !words.isEmpty else { return items }
        return items.filter { item in
            item.text.localizedCaseInsensitiveContains(words)
                || item.entityNames.contains { $0.localizedCaseInsensitiveContains(words) }
        }
    }

    var emptyLine: String? {
        guard visibleItems.isEmpty else { return nil }
        switch phase {
        case .idle: return nil
        case .loading: return "Asking the Fichero Server…"
        case .failed(let reason): return reason
        case .loaded: return items.isEmpty ? "Nothing in \(queue.title)." : "No statements match the filter."
        }
    }

    func load() async {
        phase = .loading
        do {
            let parsed = try Self.parse(try await fetch(queue))
            items = parsed.items
            total = parsed.total
            phase = .loaded
        } catch {
            items = []
            total = 0
            phase = .failed("Couldn't read the queue: \(error.localizedDescription)")
        }
    }

    /// Moves one statement; a refusal leaves the row where it is and is said in `decisionError`.
    func move(_ item: StatementQueueItem, to state: StatementQueueState) async {
        do {
            try await transition(item, state)
            items.removeAll { $0.id == item.id }
            total = max(0, total - 1)
            statusMessage = "\(state.title): \(item.text)"
        } catch {
            decisionError = "Couldn't move this statement to \(state.title): \(error.localizedDescription)"
        }
    }

    static func parse(_ data: Data) throws -> (items: [StatementQueueItem], total: Int) {
        guard let root = try JSONSerialization.jsonObject(with: data) as? [String: Any],
              let claims = root["claims"] as? [[String: Any]] else {
            throw CocoaError(.coderReadCorrupt)
        }
        let items = try claims.map { claim -> StatementQueueItem in
            guard let id = claim["claim_id"] as? String, let text = claim["text"] as? String else {
                throw CocoaError(.coderReadCorrupt)
            }
            return StatementQueueItem(
                claimId: id, text: text, curationState: claim["curation_state"] as? String ?? "unreviewed",
                entityNames: claim["entity_names"] as? [String] ?? [], confidence: claim["confidence"] as? Double
            )
        }
        return (items, root["total"] as? Int ?? items.count)
    }
}
