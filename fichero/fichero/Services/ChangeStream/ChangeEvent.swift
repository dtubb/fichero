import FicheroAPIClient
import Foundation

// MARK: - ChangeEvent

/// A single data-layer change broadcast to a library's windows (#1863).
///
/// The Swift mirror of the backend `ChangeEvent`
/// (`api/change_stream.py`). `type` is `"{domain}.{verb}"` —
/// e.g. `entity.created`, `entity.updated`, `entity.deleted`, `entity.merged`,
/// `claim.updated`, `document.updated`. The id lists are domain-typed so a
/// document-scoped store can cheaply decide whether it cares.
struct ChangeEvent: Decodable, Sendable {
    let type: String
    let entityIds: [String]
    let claimIds: [String]
    let documentIds: [String]
    /// Artifact rows touched (`artifact.*`). The engine has always sent
    /// `artifact_ids`; Swift never decoded it until now (source-model slice
    /// 2, #4920, `source.events.segment-ids`).
    let artifactIds: [String]
    /// Citation rows touched (`citation.*`). The citation routes emit both
    /// `citation_ids` and the owning `document_ids`, so a document-scoped
    /// store filters on `documentIds` while a granular delete uses these.
    let citationIds: [String]
    /// Bibliography reference rows touched (`reference.*`). References are
    /// library-wide — `reference.*` carries only `reference_ids`, no
    /// `document_ids` — so a document-scoped bibliography store reloads its
    /// current scope on any reference event (the empty-`documentIds` path).
    let referenceIds: [String]
    /// Interpretation rows touched. Same dropped-until-now history as
    /// `artifactIds` above.
    let interpretationIds: [String]
    /// Segment rows touched (`segment.*`). Nothing emits these yet — no
    /// segment action exists until slice 4 — so every event today carries
    /// `[]`. Decoded now so `CHANGE_ID_LISTS` is complete on the app side
    /// from the start, matching the engine's own comment for the field.
    /// NOT consumed by any store yet — `SegmentStore` gains
    /// `ChangeEventConsumer` conformance in stage 2, not here.
    let segmentIds: [String]
    /// Pass rows touched (`pass.*`). Same as `segmentIds` above.
    let passIds: [String]
    let runId: String?
    let actor: String
    let originWindow: String?
    /// The account that made the change and the paired Mac it came from (nil for the host's own
    /// edit), so a window can say who edited (`sharing.names-on-edits`, #5735).
    let person: String?
    let device: String?
    let timestamp: String?

    /// `"entity"` from `"entity.updated"`.
    var domain: String {
        type.split(separator: ".").first.map(String.init) ?? type
    }

    /// `"updated"` from `"entity.updated"` (`"merged"`, `"deleted"`, …).
    var verb: String {
        type.split(separator: ".").dropFirst().joined(separator: ".")
    }

    enum CodingKeys: String, CodingKey {
        case type
        case entityIds = "entity_ids"
        case claimIds = "claim_ids"
        case documentIds = "document_ids"
        case artifactIds = "artifact_ids"
        case citationIds = "citation_ids"
        case referenceIds = "reference_ids"
        case interpretationIds = "interpretation_ids"
        case segmentIds = "segment_ids"
        case passIds = "pass_ids"
        case runId = "run_id"
        case actor
        case originWindow = "origin_window"
        case person
        case device
        case timestamp = "ts"
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        type = try container.decode(String.self, forKey: .type)
        entityIds = try container.decodeIfPresent([String].self, forKey: .entityIds) ?? []
        claimIds = try container.decodeIfPresent([String].self, forKey: .claimIds) ?? []
        documentIds = try container.decodeIfPresent([String].self, forKey: .documentIds) ?? []
        artifactIds = try container.decodeIfPresent([String].self, forKey: .artifactIds) ?? []
        citationIds = try container.decodeIfPresent([String].self, forKey: .citationIds) ?? []
        referenceIds = try container.decodeIfPresent([String].self, forKey: .referenceIds) ?? []
        interpretationIds = try container.decodeIfPresent([String].self, forKey: .interpretationIds) ?? []
        segmentIds = try container.decodeIfPresent([String].self, forKey: .segmentIds) ?? []
        passIds = try container.decodeIfPresent([String].self, forKey: .passIds) ?? []
        runId = try container.decodeIfPresent(String.self, forKey: .runId)
        actor = try container.decodeIfPresent(String.self, forKey: .actor) ?? "system"
        originWindow = try container.decodeIfPresent(String.self, forKey: .originWindow)
        person = try container.decodeIfPresent(String.self, forKey: .person)
        device = try container.decodeIfPresent(String.self, forKey: .device)
        timestamp = try container.decodeIfPresent(String.self, forKey: .timestamp)
    }

    /// Reconstruct a change event from a `/api/activity/stream` frame that folds
    /// a mutation onto the activity stream for REMOTE subscribers (#3159 / #2479).
    /// The backend wraps each `ChangeEvent` as an activity response whose
    /// `metadata` carries `change_type` plus JSON-encoded id lists. Returns nil
    /// for an ordinary activity frame (no `change_type`), so the caller can tell
    /// a folded change apart from a real run/activity event.
    init?(activityMetadata metadata: [String: String]) {
        guard let changeType = metadata["change_type"], !changeType.isEmpty else { return nil }
        func ids(_ key: String) -> [String] {
            guard let raw = metadata[key],
                  let data = raw.data(using: .utf8),
                  let list = try? JSONDecoder().decode([String].self, from: data)
            else { return [] }
            return list
        }
        type = changeType
        entityIds = ids("entity_ids")
        claimIds = ids("claim_ids")
        documentIds = ids("document_ids")
        artifactIds = ids("artifact_ids")
        citationIds = ids("citation_ids")
        referenceIds = ids("reference_ids")
        interpretationIds = ids("interpretation_ids")
        segmentIds = ids("segment_ids")
        passIds = ids("pass_ids")
        runId = nil
        actor = metadata["actor"] ?? "system"
        // The folded activity frame carries no origin-window tag, so window-level
        // self-echo de-dup (route) is a no-op here; the store-level own-write
        // guard (#2478) still drops a device's echo of its own writes.
        originWindow = nil
        person = nil
        device = nil
        timestamp = metadata["ts"]
    }
}
