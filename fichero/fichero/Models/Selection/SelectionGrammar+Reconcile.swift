extension SelectionGrammar {
    /// Recover the anchor and cursor after something OTHER than this grammar
    /// wrote the selection (#4436).
    ///
    /// This exists for exactly one caller: the native `Table`, which owns its
    /// own clicks. That is deliberate — `NSTableView` already implements these
    /// same Finder rules, and taking the clicks back would cost column
    /// drag-reorder, the native keyboard loop and its accessibility. What the
    /// Table does NOT own is `selectionAnchor` / `selectionCursor`, which the
    /// SHARED arrow-key path reads. So the anchor is reconstructed from the
    /// set change rather than re-derived from the new selection alone.
    ///
    /// Deriving it from `current` alone is what the old table code did, and it
    /// cannot express rule 1: a ⌘-click that DESELECTED a row must still move
    /// the anchor there, and that row is by definition ABSENT from `current`.
    /// The symmetric difference is the only place it survives.
    ///
    /// When many rows changed at once (a ⇧-range, ⌘A) the anchor is held still
    /// per rule 2 as long as it is still selected, and the cursor goes to the
    /// selected row FURTHEST from it in visual order — which for a contiguous
    /// range is exactly the moving end, growing or shrinking. For a
    /// discontiguous ⌘-built set "furthest" is a convention rather than a
    /// truth, but it is a deterministic, visual-order convention, which is more
    /// than `Set` iteration offered.
    ///
    /// ## Why `modifiers` is threaded in (#4531)
    ///
    /// The set delta ALONE cannot arbitrate between the two anchor rules: a
    /// one-row ⇧-shrink (⇧↑ after ⇧↓⇧↓, or a ⇧-click one row back) and a
    /// one-row ⌘-deselect produce the IDENTICAL before/after pair, and the
    /// rules demand opposite answers — hold the anchor (rule 2) versus follow
    /// the acted row (rule 1). Two shipped pins asked for both at once. So the
    /// Table's caller now passes the modifiers that were down when the
    /// selection changed: ⇧ present means a range operation and the anchor
    /// holds, whatever the count; otherwise a single-row change is a click and
    /// the anchor follows it. Callers with no gesture context pass nothing and
    /// get the old click-leaning defaults.
    static func reconcile(
        from previous: Set<String>,
        to current: Set<String>,
        anchor: String?,
        in ids: [String],
        modifiers: Modifiers = []
    ) -> Result {
        if current.isEmpty { return clear() }

        let changed = previous.symmetricDifference(current)

        // ⇧ was down: this is a range operation, whatever the delta's size —
        // rule 2 says the anchor holds and only the cursor end moves. Skips
        // both click-shaped branches below, because with ⇧ known they would
        // both be wrong answers.
        // ⌥ outranks ⇧ here for the same reason it does in `click`: ⌥⇧ is a
        // toggle, so the range branch below must not claim it.
        if !modifiers.contains(.shift) || modifiers.contains(.option) {
            // ⌘ (or ⌥) was down and exactly one row changed: that is a toggle,
            // and rule 1 says the anchor follows the acted row EVEN when the
            // toggle deselected it — including deselecting down to a single
            // survivor, which without the modifier is indistinguishable from
            // a plain click on that survivor.
            if modifiers.togglesOneRow, changed.count == 1, let acted = changed.first {
                return Result(selection: current, anchor: acted, cursor: acted)
            }

            // ONE NAMED AMBIGUITY when no gesture context arrived, because a
            // set difference cannot resolve it and pretending otherwise is how
            // a "fix" ships a new wrong answer.
            //
            // Collapsing a multi-selection with a PLAIN click ({a,b} → {a})
            // and ⌘-clicking the second row of a pair OFF ({a,c} → {a})
            // produce the IDENTICAL before/after pair. Resolved toward the
            // plain click, which is far more frequent, and whose wrong answer
            // would be worse: it would leave the anchor on a row the user just
            // DESELECTED. A caller that DOES pass modifiers never reaches this
            // compromise for the ⌘ case — the branch above claims it.
            if current.count == 1, let survivor = current.first, previous.contains(survivor) {
                return Result(selection: current, anchor: survivor, cursor: survivor)
            }

            if changed.count == 1, let acted = changed.first {
                return Result(selection: current, anchor: acted, cursor: acted)
            }
        }

        let topmost = current.compactMap { ids.firstIndex(of: $0) }.min().map { ids[$0] }
        let heldAnchor = anchor.flatMap { current.contains($0) ? $0 : nil } ?? topmost
        guard let heldAnchor, let anchorIndex = ids.firstIndex(of: heldAnchor) else {
            // Nothing selected is in `ids` — outline child rows, say, whose ids
            // are not document ids. Fall back to the lexical minimum so the
            // result is at least deterministic instead of hash-ordered.
            let fallback = current.min()
            return Result(selection: current, anchor: fallback, cursor: fallback)
        }
        let cursor = current
            .compactMap { ids.firstIndex(of: $0) }
            .max { abs($0 - anchorIndex) < abs($1 - anchorIndex) }
            .map { ids[$0] }
        return Result(selection: current, anchor: heldAnchor, cursor: cursor ?? heldAnchor)
    }
}
