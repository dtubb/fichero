import Observation

/// Self-re-arming `withObservationTracking` chains, with the one thing a bare
/// chain cannot have: a way to stop.
///
/// `withObservationTracking` is one-shot and returns no handle, so a chain that re-arms itself
/// lives for ever. the sidebar's `setupServiceObservers()` runs from the view's `.task` AND on every
/// open-library-count change, and each run used to ADD a full set of chains on top of the ones
/// already armed — with four libraries opening in turn the first library ended up with four, so
/// one store mutation rebuilt its sidebar tree four times back to back (slowdown review,
/// 2026-09-20). `reset()` bumps a generation token; a chain armed under an older generation
/// neither calls back nor re-arms when it next fires.
///
/// A reference type because the token must be shared by every chain and outlive any one copy of
/// the `View` struct that armed them.
@MainActor
final class ObserverChains {
    private var generation = 0
    private var nextChainId = 0
    /// The signature each live chain saw the last time it armed, by chain id.
    private var lastSignatures: [Int: Any] = [:]

    /// Supersede every chain armed so far. They stop at their next fire.
    func reset() {
        generation += 1
        lastSignatures.removeAll()
    }

    /// Arm one chain. `signature` reads the observed properties (that read IS the tracking
    /// registration) and folds them to the value that decides whether a change matters:
    /// `onChange` runs, with the signature the chain saw at its previous arm and the new one, only
    /// when the two differ ("skip a no-op rebuild", #3862).
    func observe<Signature: Equatable>(
        signature: @escaping @MainActor () -> Signature,
        onChange: @escaping @MainActor (_ old: Signature, _ new: Signature) -> Void
    ) {
        nextChainId += 1
        arm(chain: nextChainId, generation: generation, signature: signature, onChange: onChange)
    }

    /// `observe` for a caller that needs only to know the signature moved.
    func observe<Signature: Equatable>(
        signature: @escaping @MainActor () -> Signature,
        onChange: @escaping @MainActor () -> Void
    ) {
        observe(signature: signature, onChange: { _, _ in onChange() })
    }

    private func arm<Signature: Equatable>(
        chain: Int,
        generation armed: Int,
        signature: @escaping @MainActor () -> Signature,
        onChange: @escaping @MainActor (Signature, Signature) -> Void
    ) {
        let now = withObservationTracking {
            signature()
        } onChange: { [weak self] in
            Task { @MainActor in
                guard let self, self.generation == armed else { return }
                self.arm(chain: chain, generation: armed, signature: signature, onChange: onChange)
            }
        }
        let previous = lastSignatures.updateValue(now, forKey: chain) as? Signature
        if let previous, previous != now { onChange(previous, now) }
    }
}
