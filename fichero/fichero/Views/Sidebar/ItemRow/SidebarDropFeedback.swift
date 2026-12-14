import Foundation

/// Is `draggedId` the same item as `targetId`? The one check every drop site
/// asks first — pulled out to a single pure function (#4980) so the sidebar
/// row drop and the Library cell drop share ONE answer to "did this land on
/// itself" instead of each spelling the comparison inline. A self-drop is
/// refused HERE, before any move is attempted, and is never treated as a
/// failure: it was a drag that slipped, not a request (Finder does the same).
func sidebarDropIsSelfTarget(draggedId: String, targetId: String) -> Bool {
    draggedId == targetId
}

/// Per-reason counts for rows a multi-item drop skipped. A drop applies the
/// valid subset and skips the rest; these counts feed the user-facing summary
/// so partial application is never silent (prefer-raise-over-silent-fallback).
struct SidebarDropSkipSummary: Equatable {
    var crossSection = 0
    var selfDrop = 0
    var circular = 0
    var total: Int { crossSection + selfDrop + circular }
}

/// User-facing summary for a multi-item drop built from REAL outcomes —
/// `applied` counts operations that actually completed (moves are optimistic,
/// copies/aliases are awaited), `failed` counts async failures. Returns nil
/// when everything applied cleanly — clean drops stay silent. Wording is
/// operation-neutral ("dropped") because a drop can mix move/copy/alias.
///
/// A folder dropped onto itself or into its own descendant is a refusal the
/// message names in words (`selfDrop`, `circular`): a drop that moves nothing
/// and says nothing looks like a broken drag (#6543).
func sidebarDropOutcomeMessage(
    applied: Int, failed: Int, notTried: Int = 0, skips: SidebarDropSkipSummary, verb: SidebarDropVerb = .drop
) -> String? {
    let reportableSkips = skips.total
    guard failed > 0 || notTried > 0 || reportableSkips > 0 else { return nil }
    var reasons: [String] = []
    if skips.crossSection > 0 {
        reasons.append("\(skips.crossSection) in a different section")
    }
    if skips.selfDrop > 0 {
        reasons.append("\(skips.selfDrop) can’t be moved into itself")
    }
    if skips.circular > 0 {
        reasons.append("\(skips.circular) would nest a folder inside itself")
    }
    if failed > 0 {
        reasons.append("\(failed) failed")
    }
    if notTried > 0 {
        reasons.append("\(notTried) not tried")
    }
    let detail = reasons.joined(separator: ", ")
    let total = applied + failed + notTried + reportableSkips
    if applied == 0 { return nothingAppliedMessage(verb, total: total, detail: detail) }
    return partialMessage(verb, applied: applied, total: total, detail: detail)
}

private func nothingAppliedMessage(_ verb: SidebarDropVerb, total: Int, detail: String) -> String {
    switch (verb, total == 1) {
    case (.drop, true): String(
        localized: "Nothing was dropped (\(total) item: \(detail)).",
        comment: "Banner when a drop or Move To/Copy To did nothing: item count, then why."
    )
    case (.drop, false): String(
        localized: "Nothing was dropped (\(total) items: \(detail)).",
        comment: "Banner when a drop or Move To/Copy To did nothing: item count, then why."
    )
    case (.move, true): String(
        localized: "Nothing was moved (\(total) item: \(detail)).",
        comment: "Banner when a drop or Move To/Copy To did nothing: item count, then why."
    )
    case (.move, false): String(
        localized: "Nothing was moved (\(total) items: \(detail)).",
        comment: "Banner when a drop or Move To/Copy To did nothing: item count, then why."
    )
    case (.copy, true): String(
        localized: "Nothing was copied (\(total) item: \(detail)).",
        comment: "Banner when a drop or Move To/Copy To did nothing: item count, then why."
    )
    case (.copy, false): String(
        localized: "Nothing was copied (\(total) items: \(detail)).",
        comment: "Banner when a drop or Move To/Copy To did nothing: item count, then why."
    )
    }
}

private func partialMessage(_ verb: SidebarDropVerb, applied: Int, total: Int, detail: String) -> String {
    switch verb {
    case .drop: String(
        localized: "Dropped \(applied) of \(total) items (\(detail)).",
        comment: "Banner when a drop or Move To/Copy To did part: done of total, then why."
    )
    case .move: String(
        localized: "Moved \(applied) of \(total) items (\(detail)).",
        comment: "Banner when a drop or Move To/Copy To did part: done of total, then why."
    )
    case .copy: String(
        localized: "Copied \(applied) of \(total) items (\(detail)).",
        comment: "Banner when a drop or Move To/Copy To did part: done of total, then why."
    )
    }
}
