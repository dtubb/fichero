import Foundation
import Observation

// MARK: - ReloadDebouncer

/// Coalesces a burst of change events into a single trailing async action — the
/// #1973 beachball fix, extracted so every `ObservableDomainStore` shares ONE
/// implementation instead of re-copying the `pendingReload` task + 300ms sleep.
///
/// A store holds one of these as a stored `let` (protocol extensions can't add
/// stored properties, so the one piece of genuinely-shared *state* lives here)
/// and calls `schedule { … }` on every event whose granular patch isn't cheap
/// to reconstruct from ids alone. A workflow-run event storm then fires the
/// expensive trailing work exactly once, never once-per-event.
@MainActor
final class ReloadDebouncer {
    private var pending: Task<Void, Never>?
    private let delay: Duration
    private let maxWait: Duration
    /// When the current uninterrupted burst began; nil between bursts.
    private var burstStart: ContinuousClock.Instant?

    /// `delay` defaults to the 300ms window the hand-written stores used (#1973,
    /// tuned up from 150ms in commit 2809d9d2 to coalesce extraction bursts).
    ///
    /// `maxWait` caps how long a burst can postpone the action. A pure trailing
    /// debounce is STARVED by an event stream that never pauses: an import
    /// committing 400-900 files/sec emits `document.created` every 1-2ms, so
    /// every event cancelled the pending flush and the sidebar populated only
    /// once the import finished — the user-visible complaint in #4203.
    init(delay: Duration = .milliseconds(300), maxWait: Duration = .seconds(1)) {
        self.delay = delay
        self.maxWait = maxWait
    }

    /// Cancel any in-flight trailing action and schedule a fresh one. Only the
    /// last call in a burst survives to run `action` — unless the burst has run
    /// longer than `maxWait`, which forces a flush so a continuous stream makes
    /// visible progress instead of waiting for silence that never comes.
    func schedule(_ action: @escaping @Sendable () async -> Void) {
        let now = ContinuousClock.now
        let start = burstStart ?? now
        burstStart = start
        let wait = Self.wait(delay: delay, maxWait: maxWait, sinceBurstStart: now - start)

        // Once the burst is past `maxWait` a flush is OVERDUE, and the pending
        // task must be left alone to run. Cancelling and rescheduling it — even
        // with a zero wait — reintroduces the exact starvation this class exists
        // to prevent: `Task.sleep` suspends even for `.zero`, so at the 1-2ms
        // event spacing of an import the next event always cancels the task
        // before it resumes, and the flush never happens until the stream stops.
        // That shipped in the first version of this fix and looked like batching.
        if Self.yieldsToPendingFlush(wait: wait, hasPending: pending != nil) { return }

        pending?.cancel()
        pending = Task { [weak self] in
            try? await Task.sleep(for: wait)
            guard !Task.isCancelled else { return }
            // The burst ends when its action actually runs, so the next event
            // starts a fresh window rather than flushing immediately forever.
            // CLEAR `pending` before running: once the action is IN FLIGHT it
            // must never be cancelled by the next event's reschedule. Leaving
            // the task in `pending` meant a long flush (per-document fetches
            // during a corpus import) was cancelled mid-loop by the very next
            // event — the 2026-08-18 four-folder drop: only the first corpus
            // ever reached the sidebar, every later patch died in a
            // CancellationError storm. With `pending` nil the next event just
            // arms the NEXT flush, which picks up whatever this one left.
            self?.pending = nil
            self?.burstStart = nil
            await action()
        }
    }

    /// Whether `schedule` must LEAVE the pending flush alone instead of
    /// cancelling and rescheduling it.
    ///
    /// True once the burst is overdue (`wait == .zero`) and a flush is already
    /// pending. This is the rule whose absence made the maxWait ceiling
    /// decorative: `Task.sleep` suspends even for `.zero`, so under a 1-2ms
    /// event stream every rescheduled task was cancelled before it resumed and
    /// the flush only ran once the stream stopped — indistinguishable from the
    /// starvation bug maxWait was added to fix.
    ///
    /// Pure and `nonisolated` for the same reasons as `wait(delay:maxWait:_:)`:
    /// testable without sleeping, and callable from a Swift Testing suite.
    nonisolated static func yieldsToPendingFlush(wait: Duration, hasPending: Bool) -> Bool {
        wait == .zero && hasPending
    }

    /// How long the next trailing action should wait: the usual `delay`, minus
    /// nothing while the burst is young, but shortened — to zero — as the burst
    /// approaches `maxWait`.
    ///
    /// Pure, so tests assert the rule directly instead of sleeping —
    /// sleep-based debounce tests are flaky by construction.
    ///
    /// `nonisolated` is LOAD-BEARING: this class is `@MainActor`, and a static
    /// on it inherits that isolation, so a Swift Testing suite (cooperative
    /// thread, not main) cannot call it. Same hazard as the #4201 View statics,
    /// with one important difference — an EXPLICIT `@MainActor` makes the
    /// off-main call a COMPILE error, while a `View`'s implicit isolation
    /// compiles and SIGTRAPs at runtime. The loud failure is the good one.
    nonisolated static func wait(delay: Duration, maxWait: Duration, sinceBurstStart elapsed: Duration) -> Duration {
        let remaining = maxWait - elapsed
        if remaining <= .zero { return .zero }
        return min(delay, remaining)
    }

    /// Drop any pending trailing action (teardown / explicit stop).
    func cancel() {
        pending?.cancel()
        pending = nil
        burstStart = nil
    }
}

// MARK: - Failed-fetch policy

/// What a scope-backed store must do with the rows already on screen when a
/// re-fetch fails (#4348).
///
/// The defect this exists to prevent: a store emptied its collection in every
/// non-cancellation `catch`, so an engine that died mid-fetch turned a correct
/// list into "nothing here" under an error banner. The list was never wrong —
/// the app simply stopped being able to ask. Reporting absence when the truth
/// is ignorance is the same lie #4283 fixed for the library.
///
/// But keeping the rows is only honest while they still describe the scope
/// being *looked at*. Every store here assigns its new scope BEFORE awaiting
/// the fetch, so a failure right after a document switch would leave document
/// A's rows sitting under document B's heading. That is a worse failure than
/// emptiness, because it looks correct. Hence the decision needs the loaded
/// scope, not just the error:
///
///   - superseded by a newer request      → touch nothing
///   - failed, rows describe THIS scope   → keep them, show the error
///   - failed, rows describe another      → clear them, show the error
///
/// Pure and `nonisolated` so the rule is testable without a store, an actor or
/// a live transport — the same shape as `ReloadDebouncer.wait`.
enum StaleDataPolicy: Equatable {
    /// A newer request already owns this store; leave all state alone.
    case ignore
    /// Keep the rows on screen: they are true, merely old. Surface the error.
    case keepStale
    /// Clear the rows: they belong to a scope nobody is looking at any more.
    case clear

    /// - Parameters:
    ///   - isCancellation: the fetch was superseded, not failed.
    ///   - loadedScope: the scope the current rows were fetched for, or `nil`
    ///     when nothing has ever loaded successfully.
    ///   - requestedScope: the scope whose fetch just failed.
    nonisolated static func onFailure(
        isCancellation: Bool,
        loadedScope: String?,
        requestedScope: String
    ) -> StaleDataPolicy {
        if isCancellation { return .ignore }
        return loadedScope == requestedScope ? .keepStale : .clear
    }
}

// MARK: - ObservableDomainStore

/// Generic substrate for change-stream-backed observable domain stores (#1995).
///
/// The 8 hand-written stores (EntityStore, ClaimStore, NoteStore,
/// AnnotationStore, ActionStore, ResearchStore, SearchStore, WorkflowStore) are
/// near-identical copies of the same change-stream plumbing. This protocol
/// captures the SHARED boilerplate so they — and every future domain
/// (artifact/citation/reference/…) — can drop their copies and adopt one base.
/// It is the keystone of #1935.
///
/// **Shared here (free, via the extension below):**
///   • `changeDomains` — derived from the single `changeDomain` string.
///   • `scheduleReload()` — the 300ms-debounced trailing reload (#1973), via
///     the store's `reloadDebouncer`.
///   • `resync()` — reconnect recovery; defaults to a full `reload()`.
///
/// **Supplied by each concrete store (domain-specific, NOT in the base):**
///   • `changeDomain` — e.g. `"document"`, `"entity"`.
///   • `reloadDebouncer` — a stored `let ReloadDebouncer()`.
///   • `reload()` — the scope re-fetch (a different query per store).
///   • `apply(_:)` — the granular, O(1)/non-blocking in-place update. The base
///     deliberately provides NO default: granular patching needs the concrete
///     typed collection (`entities` / `claims` / `currentDocuments`), and
///     baking a wholesale reload here would violate the beachball rule.
///
/// **Migration candidates** (do NOT migrate as part of #1995/#1996 — separate
/// de-risked follow-up): EntityStore, ClaimStore, NoteStore, AnnotationStore,
/// ActionStore, ResearchStore, SearchStore, WorkflowStore. They already work;
/// `DocumentStore` is the first/proving consumer of this base.
///
/// Adopting it composes onto the existing `@Observable final class … :
/// ChangeEventConsumer` declaration — no superclass change, no `@Observable`
/// re-application. (See docs/contributor_manual/specs/harness/observable-data-layer.md.)
@MainActor
// `Sendable`: every adopter is a `@MainActor @Observable final class` (implicitly
// Sendable), so the `[weak self]` capture in `scheduleReload`'s `@Sendable`
// debounce closure is sound — but the generic `Self` needs this bound to prove it.
protocol ObservableDomainStore: ChangeEventConsumer, AnyObject, Sendable {
    /// The single event domain this store handles, e.g. `"document"`. The base
    /// turns it into the `changeDomains` set the change-stream filters on.
    /// `nonisolated` because `ChangeEventConsumer.changeDomains` is read off the
    /// main actor by the stream's `route(_:)`.
    nonisolated var changeDomain: String { get }

    /// Holds the pending trailing reload. Declare as `let reloadDebouncer =
    /// ReloadDebouncer()` (or with a custom delay) on the concrete store.
    var reloadDebouncer: ReloadDebouncer { get }

    /// Re-fetch the store's current scope. Domain-specific: a document-scoped
    /// query, an entity-scoped query, the whole library tree, etc.
    func reload() async
}

extension ObservableDomainStore {
    /// The change-stream delivers only events whose `domain` is in this set.
    nonisolated var changeDomains: Set<String> { [changeDomain] }

    /// Coalesce an expensive trailing reload onto the shared debouncer so an
    /// event storm fires the refetch once, not once-per-event (#1973). Concrete
    /// `apply(_:)` calls this for verbs whose granular patch isn't cheap to
    /// reconstruct from ids alone; cheap in-place updates (deletes) stay
    /// synchronous in `apply`.
    func scheduleReload() {
        reloadDebouncer.schedule { [weak self] in
            await self?.reload()
        }
    }

    /// Reconnect recovery (spec §5.5): after the SSE drops and reconnects we may
    /// have missed events, so re-fetch the current scope. Override only if a
    /// store wants something cheaper than a full reload.
    func resync() async {
        await reload()
    }
}

/// Put fetched rows into `list` in place: a held row is replaced at its index, a new row is appended. The one splice
/// every store uses for the rows a change event named (#7235); it never reassigns the list.
func spliceRows<Row>(_ rows: [Row], into list: inout [Row], id: (Row) -> String?) {
    for row in rows {
        if let index = list.firstIndex(where: { id($0) != nil && id($0) == id(row) }) {
            list[index] = row
        } else {
            list.append(row)
        }
    }
}
