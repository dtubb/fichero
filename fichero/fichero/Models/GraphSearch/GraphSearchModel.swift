import Foundation
import Observation

/// One search across the knowledge graph (#4604, #5725, #6770): one field, names and statements as their own
/// result rows. The engine's mixed-type route answers; notes and annotations are left out (they are not names or
/// statements). The seam is a closure so the rules are tested without an engine.
@MainActor @Observable
final class GraphSearchModel {
    enum Phase: Equatable { case idle, searching, done, failed(String) }

    var query = ""
    private(set) var hits: [GraphSearchHit] = []
    private(set) var phase: Phase = .idle
    /// The answers the engine counted, so a capped list says how many it left out.
    private(set) var counts: [GraphSearchHit.Kind: Int] = [:]

    private let fetch: (String) async throws -> Data

    init(fetch: @escaping (String) async throws -> Data) { self.fetch = fetch }

    var names: [GraphSearchHit] { hits.filter { $0.kind == .name } }
    var statements: [GraphSearchHit] { hits.filter { $0.kind == .statement } }

    var emptyLine: String? {
        guard hits.isEmpty else { return nil }
        switch phase {
        case .idle: return "Type a name or some words, then press Return."
        case .searching: return "Asking the Fichero Server…"
        case .failed(let reason): return reason
        case .done: return "Nothing found."
        }
    }

    func search() async {
        let words = query.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !words.isEmpty else {
            hits = []
            phase = .idle
            return
        }
        phase = .searching
        do {
            let parsed = try Self.parse(try await fetch(words))
            // A newer query may have been typed while this one was out; its answer is not ours to show.
            guard words == query.trimmingCharacters(in: .whitespacesAndNewlines) else { return }
            hits = parsed.hits
            counts = parsed.counts
            phase = .done
        } catch {
            hits = []
            phase = .failed("Couldn't search: \(error.localizedDescription)")
        }
    }

    static func parse(_ data: Data) throws -> (hits: [GraphSearchHit], counts: [GraphSearchHit.Kind: Int]) {
        guard let root = try JSONSerialization.jsonObject(with: data) as? [String: Any],
              let rows = root["hits"] as? [[String: Any]] else {
            throw CocoaError(.coderReadCorrupt)
        }
        let hits = try rows.compactMap { row -> GraphSearchHit? in
            guard let type = row["hit_type"] as? String else { throw CocoaError(.coderReadCorrupt) }
            guard let kind = GraphSearchHit.Kind(rawValue: type) else { return nil }
            guard let id = row["id"] as? String, let title = row["title"] as? String else {
                throw CocoaError(.coderReadCorrupt)
            }
            return GraphSearchHit(
                kind: kind, hitId: id, title: title, snippet: row["snippet"] as? String ?? "",
                documentId: row["document_id"] as? String, matchedBy: row["matched_by"] as? String
            )
        }
        let raw = root["counts"] as? [String: Int] ?? [:]
        var counts: [GraphSearchHit.Kind: Int] = [:]
        for (key, value) in raw { if let kind = GraphSearchHit.Kind(rawValue: key) { counts[kind] = value } }
        return (hits, counts)
    }
}
