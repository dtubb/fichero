import CryptoKit
import Foundation

// MARK: - Deterministic ids (SF6 review finding — built-in workspace stability)

extension UUID {
    /// A UUID derived deterministically from `name`: the SAME `name` always produces the SAME
    /// UUID (this process, the next launch, forever), unlike the random `UUID()` initializer.
    /// RFC 4122 name-based hashing (the same idea as a v3/v5 namespace UUID), MD5-based — MD5 is
    /// fine here, this is an IDENTITY key, not a security boundary. Used to give built-in
    /// workspace panes a stable identity (`PaneNode.stableLeaf`/`.stableSplit`) instead of a fresh
    /// random one on every access.
    public init(stableName name: String) {
        let digest = Insecure.MD5.hash(data: Data(name.utf8))
        var bytes = Array(digest)
        bytes[6] = (bytes[6] & 0x0F) | 0x30 // version 3 (name-based, MD5) — cosmetic, not load-bearing
        bytes[8] = (bytes[8] & 0x3F) | 0x80 // RFC 4122 variant — likewise cosmetic
        self = NSUUID(uuidBytes: bytes) as UUID
    }
}

// MARK: - Pane-list model (F7)
//
// spec: docs/contributor_manual/specs/ui/panes-workspaces.md §F7.
//
// The reliable, composable replacement for `WidescreenPanePlan`'s four `showsXPane`
// Bools. A window's centre is an ORDERED LIST of panes; each pane carries a KIND
// and a SCOPE (which library / document / folder it shows), and can be split
// (asymmetrically, by nesting). This is the single source of truth for composition:
//   - toggles mutate the list (so a toggle always does something, in every mode);
//   - two entries of the same kind with different scopes give "different previews /
//     different libraries side by side";
//   - nested splits give "2 over 1" instead of a symmetric 2×2.
//
// This file is the PURE model only — Codable, value-typed, no SwiftUI. Nothing wires
// it into the renderer yet (that is the next F7 step, done with the design lead); it
// exists so the composition logic can be unit-tested off-view first.

