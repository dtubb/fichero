import FicheroAPIClient
import Foundation
import Observation
import OSLog

private let changeStreamLogger = Logger(
    subsystem: "app.fichero.fichero",
    category: "LibraryChangeStream"
)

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
    /// Note rows touched (`note.*`, and `note_link` events), so `NoteStore` splices the named rows.
    let noteIds: [String]
    /// Annotation rows touched (`annotation.*`).
    let annotationIds: [String]
    /// Action rows touched (`action.*`).
    let actionIds: [String]
    /// Research rows touched (`research.*`, and a research note's `note.*` events).
    let researchIds: [String]
    /// The row kind the ids belong to when one domain keeps several lists (`citation`; `project`, `plan`, `task`, `step`,
    /// `source`, `note`, `checklist` for research). nil when the domain has one kind.
    let rowKind: String?
    let runId: String?
    let actor: String
    let originWindow: String?
    /// The account that made the change and the paired Mac it came from (nil for the host's own
    /// edit), so a window can say who edited (`sharing.names-on-edits`, #5735).
    let person: String?
    let device: String?
    /// The agent session that made the change; nil for a person's own (#9433).
    let agent: String?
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
        case noteIds = "note_ids"
        case annotationIds = "annotation_ids"
        case actionIds = "action_ids"
        case researchIds = "research_ids"
        case rowKind = "row_kind"
        case runId = "run_id"
        case actor
        case originWindow = "origin_window"
        case person
        case device
        case agent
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
        noteIds = try container.decodeIfPresent([String].self, forKey: .noteIds) ?? []
        annotationIds = try container.decodeIfPresent([String].self, forKey: .annotationIds) ?? []
        actionIds = try container.decodeIfPresent([String].self, forKey: .actionIds) ?? []
        researchIds = try container.decodeIfPresent([String].self, forKey: .researchIds) ?? []
        rowKind = try container.decodeIfPresent(String.self, forKey: .rowKind)
        runId = try container.decodeIfPresent(String.self, forKey: .runId)
        actor = try container.decodeIfPresent(String.self, forKey: .actor) ?? "system"
        originWindow = try container.decodeIfPresent(String.self, forKey: .originWindow)
        person = try container.decodeIfPresent(String.self, forKey: .person)
        device = try container.decodeIfPresent(String.self, forKey: .device)
        agent = try container.decodeIfPresent(String.self, forKey: .agent)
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
        noteIds = ids("note_ids")
        annotationIds = ids("annotation_ids")
        actionIds = ids("action_ids")
        researchIds = ids("research_ids")
        rowKind = metadata["row_kind"]
        runId = nil
        actor = metadata["actor"] ?? "system"
        // The folded activity frame carries no origin-window tag, so window-level
        // self-echo de-dup (route) is a no-op here; the store-level own-write
        // guard (#2478) still drops a device's echo of its own writes.
        originWindow = nil
        person = nil
        device = nil
        agent = nil
        timestamp = metadata["ts"]
    }
}

/// The host's typed "Sharing is off" event and the one sentence a guest shows for it.
enum SharingStopped {
    static let eventType = "sharing.stopped"

    static func sentence(host: String) -> String {
        let name = host.trimmingCharacters(in: .whitespaces)
        return "\(name.isEmpty ? "The host" : name) stopped sharing this library."
    }
}

// MARK: - ChangeEventConsumer

/// A domain store the change-stream fans events to (EntityStore, ClaimStore, …).
@MainActor
protocol ChangeEventConsumer: AnyObject {
    /// Event domains this consumer handles, e.g. `["entity"]`. The stream only
    /// delivers events whose `domain` is in this set.
    nonisolated var changeDomains: Set<String> { get }

    /// Apply one change event (already domain-filtered and self-echo-deduped).
    func apply(_ event: ChangeEvent)

    /// Re-fetch current scope after a reconnect — covers events missed while
    /// the SSE connection was down (spec §5.5, in-process queue has no replay).
    func resync() async
}

// MARK: - LibraryChangeStream

/// Per-library change-event SSE consumer (#1863). The generalization of
/// `WorkflowStreamService` from one workflow thread to one library: it drives the
/// SSE loop on `GET /api/changes/stream` through the injected transport, decodes
/// `data:` lines into `ChangeEvent`, and fans each to the registered stores by
/// domain.
///
/// One per library (registered on `LibraryReference`, shared across that
/// library's windows). Reconnects with backoff on drop and resyncs its stores
/// after each reconnect. `start()` is idempotent.
@MainActor
@Observable
final class LibraryChangeStream {
    private let baseURLProvider: @MainActor () -> URL
    private var baseURL: URL { baseURLProvider() }
    private let libraryPath: String

    /// This stream's origin tag — used for self-echo de-dup (spec §3.5) once
    /// optimistic local updates and the `X-Fichero-Origin-Window` header land.
    let windowId: String

    private struct WeakConsumer {
        weak var value: (any ChangeEventConsumer)?
    }
    private var consumers: [WeakConsumer] = []

    // Plumbing, not observed UI state — exclude from @Observable tracking, and
    // `nonisolated(unsafe)` so `deinit` (nonisolated in Swift 6) can cancel it
    // (only mutated on the main actor; `Task.cancel()` is safe from anywhere).
    @ObservationIgnored nonisolated(unsafe) private var task: Task<Void, Never>?
    private var started = false

    private(set) var isConnected = false

    /// True once a connect/stream attempt has failed and live updates are NOT
    /// arriving — the UI can surface a "live updates unavailable" affordance
    /// instead of silently showing stale data while the run completes server-side
    /// (#2518 — no-silent-fallback). Cleared on every successful (re)connect.
    /// Observed (not `@ObservationIgnored`) so views react to it.
    private(set) var liveUpdatesUnavailable = false

    /// True once the host sent the typed `sharing.stopped` event: the host turned Sharing off, so
    /// this stream ends for good and never reconnects (`sharing.off-closes-the-guest`, #5731).
    private(set) var sharingStopped = false

    /// Called once, on the main actor, when `sharing.stopped` arrives.
    @ObservationIgnored var onSharingStopped: (() -> Void)?

    /// The SSE transport. Production injects `FicheroClientChangeStreamTransport`
    /// (routing through the shared `FicheroClient` transport so the stream works
    /// over `.https` / `.uds` / in-process); tests inject a stub so canned frames
    /// can drive the classify loop without a socket.
    private let transport: any ChangeStreamTransport

    /// Runs before every REconnect attempt (never the first connect). Production registers
    /// this library with the engine again (#5468): an engine that restarted while the app kept
    /// running has forgotten the open libraries and refuses them (403, `failed_check=roots`)
    /// until they are registered again, so this must land BEFORE the stream asks.
    private let beforeReconnect: (@MainActor () async -> Void)?

    init(
        baseURL: URL,
        libraryPath: String,
        windowId: String = UUID().uuidString,
        transport: any ChangeStreamTransport,
        beforeReconnect: (@MainActor () async -> Void)? = nil
    ) {
        self.baseURLProvider = { baseURL }
        self.libraryPath = libraryPath
        self.windowId = windowId
        self.transport = transport
        self.beforeReconnect = beforeReconnect
    }

    init(
        baseURLProvider: @escaping @MainActor () -> URL,
        libraryPath: String,
        windowId: String = UUID().uuidString,
        transport: any ChangeStreamTransport,
        beforeReconnect: (@MainActor () async -> Void)? = nil
    ) {
        self.baseURLProvider = baseURLProvider
        self.libraryPath = libraryPath
        self.windowId = windowId
        self.transport = transport
        self.beforeReconnect = beforeReconnect
    }

    deinit {
        task?.cancel()
    }

    /// True after a 403 on connect — the caller has no role on this library.
    /// Retrying cannot mint authorization, so the run loop stops and the UI
    /// shows an access-denied state instead of a perpetual reconnect spinner
    /// (#2479). Cleared on `stop()`.
    private(set) var accessDenied = false

    /// The engine's OWN explanation for the 403, or `nil` if it sent none.
    /// Never a guess — this reaches the user (#4532).
    private(set) var accessDeniedMessage: String?

    /// Register a store to receive events for its `changeDomains`. Held weakly —
    /// the store's owner (`LibraryReference`) keeps it alive.
    func register(_ consumer: any ChangeEventConsumer) {
        consumers.append(WeakConsumer(value: consumer))
    }

    /// Fan a change event that arrived OUT OF BAND — reconstructed from the
    /// activity stream on a remote host (#3159 / #2479) — through the same
    /// domain-filtered, self-echo-deduped path as a native `/changes/stream`
    /// event, so remote and local change delivery share one apply path.
    func ingest(_ event: ChangeEvent) {
        route(event)
    }

    /// Open the SSE subscription (idempotent — safe to call from every window's
    /// `.task`; only the first call connects).
    func start() {
        guard !started else { return }
        started = true
        task = Task { [weak self] in
            await self?.runLoop()
        }
    }

    /// Revival after a "terminal" denial — a 403 IS terminal for retry loops,
    /// but a granted bookmark changes the answer (2026-08-08: launch-time
    /// denials preceded the post-ready grant sweep; the stream stayed dead
    /// for the session).
    private var accessChangeObserver: (any NSObjectProtocol)?

    private func armRevivalOnAccessChange() {
        guard accessChangeObserver == nil else { return }
        accessChangeObserver = NotificationCenter.default.addObserver(
            forName: .ficheroEngineAccessChanged, object: nil, queue: .main
        ) { [weak self] _ in
            Task { @MainActor in self?.reviveAfterAccessChange() }
        }
    }

    private func reviveAfterAccessChange() {
        if let observer = accessChangeObserver {
            NotificationCenter.default.removeObserver(observer)
            accessChangeObserver = nil
        }
        guard accessDenied else { return }
        changeStreamLogger.info("change-stream reviving — a grant changed the engine's answer")
        accessDenied = false
        accessDeniedMessage = nil
        liveUpdatesUnavailable = false
        started = false
        start()
    }

    func stop() {
        task?.cancel()
        task = nil
        started = false
        isConnected = false
        accessDenied = false
    }

    // MARK: - Backoff (pure — unit-testable without timing)

    /// First reconnect delay, reset after every clean connect.
    static let initialBackoffNanos: UInt64 = 1_000_000_000  // 1s

    /// Next reconnect delay: double, capped at 30s.
    static func nextBackoffNanos(after current: UInt64) -> UInt64 {
        min(current * 2, 30_000_000_000)
    }

    // nonisolated: pure failure-count logic, no main-actor state (see ActivityStreamService, #3902).
    nonisolated static func shouldSurfaceUnavailable(failureCount: Int) -> Bool {
        failureCount >= 2
    }

    /// Whether a transient drop should surface the per-surface paused pill.
    /// Only AFTER a successful connect — never during the initial connect window
    /// (never connected yet), where the app-level BackendConnectionView already
    /// owns "not connected yet". This is what stops the pill flashing on launch
    /// (#3874). Once connected, the usual two-strike debounce applies.
    nonisolated static func shouldSurfaceAfterDrop(failureCount: Int, hasConnectedBefore: Bool) -> Bool {
        hasConnectedBefore && shouldSurfaceUnavailable(failureCount: failureCount)
    }

    // MARK: - Internals

    /// Distinguishes an authorization failure (terminal — don't retry) from a
    /// transient drop (retry with backoff).
    private enum StreamError: Error { case accessDenied(String?), outsideAllowedLocations(String?) }

    private func runLoop() async {
        var backoffNanos = Self.initialBackoffNanos
        var hasConnectedBefore = false
        var consecutiveUnavailableCycles = 0
        while !Task.isCancelled && !sharingStopped {
            do {
                if hasConnectedBefore, let beforeReconnect {
                    await beforeReconnect()
                }
                try await subscribeOnce(resyncOnConnect: hasConnectedBefore)
                hasConnectedBefore = true
                consecutiveUnavailableCycles = 0
                backoffNanos = Self.initialBackoffNanos  // clean end → reset backoff
            } catch StreamError.outsideAllowedLocations(let detail) {
                // 403 "outside every allowed root": the project's folder grant has not reached the engine yet (#7092). Not
                // a role refusal: never terminal, tried again with backoff, and the pill offers Reconnect meanwhile.
                if !Task.isCancelled {
                    changeStreamLogger.info(
                        "change-stream asked before the grant landed, trying again — \(detail ?? "no reason", privacy: .public)")
                    consecutiveUnavailableCycles += 1
                    liveUpdatesUnavailable = consecutiveUnavailableCycles >= 2
                }
            } catch StreamError.accessDenied(let detail) {
                // 403: terminal, retrying cannot change an authorization answer
                // (#2479). It no longer NAMES the cause: this logged "no role on
                // library", a guess, and usually the wrong one — the denial that
                // actually fires is the library-path allowlist (#4532).
                if !Task.isCancelled {
                    let reason = detail ?? "engine gave no reason"
                    changeStreamLogger.error("change-stream denied (403), not retrying — \(reason, privacy: .public)")
                    accessDeniedMessage = detail
                    accessDenied = true
                    liveUpdatesUnavailable = true
                    armRevivalOnAccessChange()
                }
                isConnected = false
                return
            } catch {
                if !Task.isCancelled {
                    // ponytail: require a second consecutive miss before surfacing
                    // the paused pill; one dropped cycle often self-heals on the
                    // next backoff tick and should stay invisible to the user.
                    changeStreamLogger.error(
                        "change-stream dropped: \(error.localizedDescription, privacy: .public)"
                    )
                    consecutiveUnavailableCycles += 1
                    // Surface the paused pill only for a drop AFTER a successful
                    // connect; during the initial connect window the app-level
                    // BackendConnectionView owns "not connected yet", so the pill
                    // stays hidden and doesn't flash on launch (#3874).
                    liveUpdatesUnavailable = Self.shouldSurfaceAfterDrop(
                        failureCount: consecutiveUnavailableCycles,
                        hasConnectedBefore: hasConnectedBefore
                    )
                }
            }
            isConnected = false
            // A CLEAN end (subscribeOnce returned without throwing) is a healthy
            // server-side connection rotation, NOT a failure (#3351): the loop
            // reconnects on the next tick, and `liveUpdatesUnavailable` was already
            // cleared to false on connect. Counting it as an unavailable cycle made
            // a normal rotation followed by a single transient error surface the
            // reconnect pill prematurely — the spurious "Reconnect" prompt while the
            // backend is healthy. Only genuine errors (the catch above) count.
            if Task.isCancelled { break }
            try? await Task.sleep(nanoseconds: backoffNanos)
            backoffNanos = Self.nextBackoffNanos(after: backoffNanos)
        }
    }

    /// The frame type the engine emits when it dropped events for an overflowing subscriber (`change_stream.py`).
    nonisolated static let gapEventType = "stream.gap"

    /// Open one SSE subscription and classify frames until it ends. `internal`
    /// (not `private`) so `@testable` tests can drive it directly with a stub
    /// transport, skipping the reconnect loop.
    func subscribeOnce(resyncOnConnect: Bool) async throws {
        let request = engineEventStreamRequest(
            baseURL: baseURL,
            pathComponents: ["changes", "stream"],
            libraryPath: libraryPath
        )

        let (status, lines) = try await transport.connect(request)
        if status == 403 {
            // 403: no role on this library — terminal, don't retry (#2479).
            // The engine's explanation is right here in `lines` (#4532).
            let denial = await AccessError.denial(fromBodyLines: lines)
            if denial.outsideAllowedLocations { throw StreamError.outsideAllowedLocations(denial.message) }
            throw StreamError.accessDenied(denial.message)
        }
        guard status == 200 else {
            throw URLError(.badServerResponse)
        }

        isConnected = true
        accessDenied = false
        liveUpdatesUnavailable = false  // (re)connected — live updates flowing (#2518)
        // On a *re*connect we may have missed events while down — resync stores.
        if resyncOnConnect {
            await resyncConsumers()
        }

        for try await line in lines {
            guard !Task.isCancelled else { break }
            if line.isEmpty || line.hasPrefix(":") || line.hasPrefix("event:") {
                continue  // keepalive comment / blank / event-type line
            }
            if sharingStopped { break }
            if line.hasPrefix("data:") { await handleData(line) }
        }
    }

    /// One `data:` line: a `stream.gap` frame resyncs every consumer once (the engine dropped events for this slow
    /// subscriber; silent apart from one log line, `observable.stream-gap-resyncs`); any other event is routed.
    private func handleData(_ line: String) async {
        let json = String(line.dropFirst(5)).trimmingCharacters(in: .whitespaces)
        guard let event = decode(json) else { return }
        if event.type == Self.gapEventType {
            changeStreamLogger.info("change-stream gap: resyncing every consumer")
            await resyncConsumers()
        } else {
            route(event)
        }
    }

    private func decode(_ json: String) -> ChangeEvent? {
        guard let data = json.data(using: .utf8) else { return nil }
        do {
            return try JSONDecoder().decode(ChangeEvent.self, from: data)
        } catch {
            changeStreamLogger.debug(
                "change-stream undecodable frame: \(error.localizedDescription, privacy: .public)"
            )
            return nil
        }
    }

    private func route(_ event: ChangeEvent) {
        if event.type == SharingStopped.eventType {
            guard !sharingStopped else { return }
            sharingStopped = true
            onSharingStopped?()
            return
        }
        // Self-echo de-dup seam (spec §3.5): drop events this window initiated.
        if let origin = event.originWindow, origin == windowId { return }
        let domain = event.domain
        for box in consumers {
            guard let consumer = box.value else { continue }
            if consumer.changeDomains.contains(domain) {
                consumer.apply(event)
            }
        }
    }

    private func resyncConsumers() async {
        for box in consumers {
            await box.value?.resync()
        }
    }
}
