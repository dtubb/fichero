import Foundation
import Observation

/// The same-person review's rules (#5340, #5545, #7003): read the engine's pending pairs and decide each as
/// Same person (the audited `review.accept` merge), Different (the audited `review.reject`) or Not sure
/// (the pair is set aside until the sheet is closed; the engine keeps no "cannot tell" state yet). The seams are
/// closures so the rules are tested without an engine; the sheet wires them to `EntityService` and the
/// window's undo stack, so Edit › Undo takes a decision back.
@MainActor @Observable
final class SamePersonPairsModel {
    enum Phase: Equatable { case idle, loading, loaded, failed(String) }
    enum Decision { case same, different }

    private(set) var pairs: [SamePersonPair] = []
    private(set) var phase: Phase = .idle
    /// A refused or failed decision, shown as an alert (`affordances.failure.no-silent-catch`).
    var decisionError: String?
    private(set) var statusMessage: String?
    private var setAside: Set<String> = []

    private let fetch: () async throws -> Data
    private let decide: (SamePersonPair, Decision) async throws -> Void

    init(
        fetch: @escaping () async throws -> Data,
        decide: @escaping (SamePersonPair, Decision) async throws -> Void
    ) {
        self.fetch = fetch
        self.decide = decide
    }

    /// The pairs still to decide: those set aside as Not sure are hidden until the sheet is closed.
    var visiblePairs: [SamePersonPair] { pairs.filter { !setAside.contains($0.id) } }

    var emptyLine: String? {
        guard visiblePairs.isEmpty else { return nil }
        switch phase {
        case .idle: return nil
        case .loading: return "Asking the Fichero Server…"
        case .failed(let reason): return reason
        case .loaded: return pairs.isEmpty ? "No names are waiting to be checked." : "The rest are set aside as not sure."
        }
    }

    func load() async {
        phase = .loading
        do {
            pairs = try Self.parse(try await fetch())
            phase = .loaded
        } catch {
            pairs = []
            phase = .failed("Couldn't read the pairs: \(error.localizedDescription)")
        }
    }

    /// Decides one pair; a refusal leaves it in the list and is said in `decisionError`.
    func decide(_ pair: SamePersonPair, _ decision: Decision) async {
        do {
            try await decide(pair, decision)
            pairs.removeAll { $0.id == pair.id }
            statusMessage = decision == .same
                ? "Merged \(pair.candidateName) into \(pair.survivorName)"
                : "Kept \(pair.candidateName) and \(pair.survivorName) apart"
        } catch {
            decisionError = "Couldn't decide this pair: \(error.localizedDescription)"
        }
    }

    func notSure(_ pair: SamePersonPair) {
        setAside.insert(pair.id)
        statusMessage = "Set aside: \(pair.candidateName) and \(pair.survivorName)"
    }

    static func parse(_ data: Data) throws -> [SamePersonPair] {
        guard let root = try JSONSerialization.jsonObject(with: data) as? [String: Any],
              let items = root["items"] as? [[String: Any]] else {
            throw CocoaError(.coderReadCorrupt)
        }
        return try items.map { item in
            guard let id = item["id"] as? String,
                  let survivor = item["survivor_name"] as? String,
                  let candidate = item["candidate_name"] as? String else {
                throw CocoaError(.coderReadCorrupt)
            }
            return SamePersonPair(
                id: id, survivorName: survivor, candidateName: candidate,
                survivorType: item["survivor_type"] as? String ?? "",
                candidateType: item["candidate_type"] as? String ?? "",
                score: item["score"] as? Double ?? 0, method: item["method"] as? String ?? "",
                reason: item["reason"] as? String
            )
        }
    }
}
