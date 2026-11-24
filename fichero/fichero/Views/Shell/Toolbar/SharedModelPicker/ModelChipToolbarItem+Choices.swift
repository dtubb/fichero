extension ModelChipToolbarItem {
    /// Every configured model, NEVER filtered — only marked (Daniel,
    /// 2026-09-01: "cannot select a model like Opus or Google — maybe it's
    /// not got the right vision toggle"). Hiding a model because a capability
    /// flag says it lacks vision makes a metadata gap indistinguishable from
    /// a provider that ships no such model, and the flag is exactly the thing
    /// that goes missing for a model newer than the catalog. A greyed row
    /// with a reason can be argued with; an absent row cannot.
    ///
    /// Built by the ONE shared list-builder (spec RATIFIED 2026-09-15,
    /// docs/contributor_manual/specs/ai/ai-settings.md, section M) so this
    /// surface can never drift from the workflow bar's tier-first,
    /// provider+model-deduped list.
    var pickableModels: [SharedModelChoice] {
        SharedModelListBuilder.build(
            providers: WorkflowRunProviderCache.shared.providers,
            tierDefaults: []
        )
    }

    /// What the popover says when it has no rows — THREE answers, not two
    /// (#4560).
    ///
    /// `loadFailed` describes the AI-DEFAULTS fetch. The rows come from
    /// `WorkflowRunProviderCache`, a separate load with its own outcome, and
    /// this view never read it. So both "the provider list failed" and "the
    /// provider list loaded and holds no models" rendered as `Loading
    /// models…` — a spinner for work that had already finished. Daniel hit
    /// exactly that (2026-09-03): the popover sat on "Loading models…"
    /// indefinitely while the rest of the app stayed responsive, which is the
    /// signature of a finished load being drawn as an unfinished one rather
    /// than of anything actually hanging.
    ///
    /// A spinner is a PROMISE that something is still coming. It may only be
    /// shown while that is true.
    var emptyState: (text: String, spinning: Bool) {
        let cache = WorkflowRunProviderCache.shared
        if loadFailed || cache.lastLoadFailed {
            return ("The engine did not answer.", false)
        }
        if cache.loaded {
            return ("No models available. Add a provider in AI Settings.", false)
        }
        return ("Loading models…", true)
    }

    /// Why this row cannot be picked for the tier the chip resolves, or nil
    /// when it can. The ONLY gate, and it states itself.
    ///
    /// `supportsVision == false` is a definite catalog "no"; `nil` means the
    /// catalog does not say, which is NOT a "no" (Daniel, 2026-09-01) — only a
    /// definite false may grey a row.
    func disabledReason(for choice: SharedModelChoice) -> String? {
        guard prefersVision, choice.supportsVision == false else { return nil }
        return "This selection is a page, so the run needs a model that can "
            + "read images. The catalog does not list image input for this model."
    }
}
