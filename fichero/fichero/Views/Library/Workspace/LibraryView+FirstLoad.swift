extension LibraryView {
    /// The library has never loaded and nothing has failed — startup, not an
    /// outage (#3937).
    var isAwaitingFirstLoad: Bool {
        guard !isShowingEntitiesCollection else { return false }
        return Self.isAwaitingFirstLoad(hasLoadedSuccessfully: isConnected, error: documentStore.error)
    }

    /// A store that has never loaded is starting up, not offline (#3937).
    ///
    /// `DocumentStore.isConnected` only flips true once a load SUCCEEDS, so on its
    /// own it cannot tell "healthy but not asked for data yet" from "offline". The
    /// absence of an error is what separates the two — which is why this can never
    /// mask a real outage: the instant a load fails, `error` is set and the
    /// failure branches win.
    ///
    /// Pure so the invariant is testable without a live engine, the same reason
    /// `ConnectionPresentation.failureTitle` is pure (#3341).
    /// `nonisolated` is LOAD-BEARING: a static on a `View` inherits the type's
    /// MainActor isolation under the macOS 26 SDK, and the Swift Testing suite
    /// that calls this runs on a cooperative thread — the off-main call
    /// SIGTRAPs the whole test process, nondeterministically and misattributed
    /// to whichever test happened to be running (#4201).
    nonisolated static func isAwaitingFirstLoad(hasLoadedSuccessfully: Bool, error: Error?) -> Bool {
        !hasLoadedSuccessfully && error == nil
    }

    /// True only when a load failed because the engine could not be REACHED
    /// (#3937) — the one state that earns the outage pane. Every other failure
    /// keeps its own message via `errorState`, and no failure at all is not an
    /// outage. Reuses the one `AccessError` classifier instead of re-reading
    /// `URLError` codes here. An already-typed `AccessError` never arrives: the
    /// access-denied branch above claims it first.
    /// `nonisolated` for the same load-bearing reason as `isAwaitingFirstLoad`
    /// above — and it must stay that way transitively: everything this reads
    /// (`AccessError.classify`) has to be callable off-main too (#4201).
    nonisolated static func isEngineOutage(_ error: Error?) -> Bool {
        guard let error else { return false }
        return AccessError.classify(error) == .engineUnreachable
    }
}
