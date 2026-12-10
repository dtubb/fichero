import Foundation

/// The app's source tree, resolved once, with a floor (#4493).
///
/// ## The bug this replaces
///
/// 99 test files resolve the app source themselves, in **10 different depth
/// shapes**, by counting `deletingLastPathComponent()` calls from `#filePath`
/// and appending a hand-written suffix. Two of those counts are wrong today:
///
/// - `WorkflowStreamEndReconciliationTests` deletes three then appends
///   `"../fichero"`, landing on `<repo>/fichero` — one level SHORT;
/// - `ClaimStoreRoutingTests` deletes three then appends `"fichero/fichero"`,
///   landing on `<repo>/fichero/fichero/fichero` — one level DEEP.
///
/// Same copied idiom, wrong in opposite directions, in files written by
/// different people on different days. That is what makes it a class rather
/// than two typos.
///
/// ## Why this one cannot be wrong the same way
///
/// **It does not count anything.** It walks UP from `#filePath` until it finds
/// a directory containing the landmark, so the answer does not depend on how
/// deep the calling test happens to sit. Move a test file into a new
/// subdirectory and it keeps working — which is precisely the edit that breaks
/// a hardcoded depth, and precisely the edit nobody remembers to check.
///
/// ## The floor
///
/// If the walk finds nothing, this throws with the path it started from and
/// the landmark it wanted — it does not return a plausible-looking URL that
/// then fails later as a file-not-found inside an unrelated assertion.
///
/// That is the #4487 rule in the test suite: a helper that reads source and
/// cannot find it is BLIND, and blind must be legible. The copies fail as a
/// thrown `NSCocoaErrorDomain` read error naming a path nobody recognises,
/// three tests at a time, with no statement of what was being looked for.
enum AppSource {

    /// A path that exists in the app target and nowhere else, used to
    /// recognise the root. Deliberately a directory that has been stable for
    /// the life of the project rather than a single file, which a rename would
    /// silently invalidate.
    static let landmark = "Models"

    /// Thrown instead of returning a wrong-but-plausible root.
    struct NotFound: Error, CustomStringConvertible {
        let startedFrom: String
        let landmark: String

        var description: String {
            """
            AppSource: BLIND — could not locate the app source root.
              walked up from: \(startedFrom)
              looking for a directory containing: fichero/\(landmark)
            The test tree moved relative to the app target. This is not a \
            missing file — it is a missing ROOT, and every source-reading \
            assertion below it would otherwise fail as an unrelated read error.
            """
        }
    }

    /// The `fichero/fichero` directory, found by walking up rather than by
    /// counting path components.
    /// `String`, not `StaticString`. `#filePath` satisfies both, but only
    /// `String` also accepts a synthesised path — and the test that proves
    /// depth-independence has to synthesise one, because there is no real file
    /// at every nesting level to call from.
    ///
    /// A `StaticString` parameter would make the walk untestable at the exact
    /// property it exists to guarantee.
    static func root(
        from filePath: String = #filePath,
        environment: [String: String] = ProcessInfo.processInfo.environment
    ) throws -> URL {
        // Resolve symlinks FIRST (2026-08-22): on macOS /tmp is a symlink to
        // /private/tmp, so a checkout gated from a snapshot worktree under
        // /tmp handed #filePath one spelling while directory sweeps produced
        // the other — prefix-stripping then mangled paths ("/privateViews/…")
        // and sweep tests failed on location, not on code. One resolution
        // here makes every path-scanning test snapshot-safe.
        let start = URL(fileURLWithPath: filePath).resolvingSymlinksInPath()
        var directory = start.deletingLastPathComponent()

        while directory.path != "/" {
            let candidate = directory.appendingPathComponent("fichero")
            var isDirectory: ObjCBool = false
            if FileManager.default.fileExists(
                atPath: candidate.appendingPathComponent(landmark).path,
                isDirectory: &isDirectory
            ), isDirectory.boolValue {
                return candidate
            }
            directory = directory.deletingLastPathComponent()
        }

        // Only when the walk found nothing: Xcode Cloud checks the repo out at
        // $CI_PRIMARY_REPOSITORY_PATH and can run the tests from a copy whose
        // #filePath has no `fichero/Models` above it. The walk goes first so a
        // runner that sets the variable to a tree the test account cannot read
        // never redirects a checkout that holds the test file itself.
        if let checkout = environment["CI_PRIMARY_REPOSITORY_PATH"], !checkout.isEmpty {
            // The app target sits at <repo>/fichero/fichero (the Xcode project
            // directory is itself named fichero).
            let candidate = URL(fileURLWithPath: checkout).appendingPathComponent("fichero/fichero")
            var isDirectory: ObjCBool = false
            if FileManager.default.fileExists(
                atPath: candidate.appendingPathComponent(landmark).path,
                isDirectory: &isDirectory
            ), isDirectory.boolValue {
                return candidate.resolvingSymlinksInPath()
            }
        }
        throw NotFound(startedFrom: start.path, landmark: landmark)
    }

    /// A SIBLING target's root — `fichero-api-client`, `fichero-ui-tests` —
    /// anchored on the same landmark walk rather than counted separately.
    ///
    /// Without this, a test that needs the generated client goes straight back
    /// to `deletingLastPathComponent()` chains, because `root()` alone cannot
    /// express "next to the app target". One resolver with two shapes beats two
    /// resolvers, which is how the class came back the first time.
    static func sibling(
        _ name: String,
        from filePath: String = #filePath
    ) throws -> URL {
        try root(from: filePath)
            .deletingLastPathComponent()
            .appendingPathComponent(name)
    }

    /// A sweep URL made relative to a root, with BOTH sides symlink-resolved
    /// first. `root()` resolves to the `/tmp` spelling (resolution strips
    /// `/private`), but `FileManager.enumerator` hands back `/private/tmp/…` —
    /// opposite normalizations, so a plain prefix strip under a snapshot
    /// worktree mangles paths ("/privateViews/…") and every path-keyed
    /// allowlist silently misses. One relativizer, resolved on both sides,
    /// makes the strip spelling-proof.
    static func relativePath(of url: URL, under root: URL) -> String {
        url.resolvingSymlinksInPath().path.replacingOccurrences(
            of: root.resolvingSymlinksInPath().path + "/", with: ""
        )
    }

    /// Source with `//` comment bodies removed, for a guard that must test what
    /// the code DOES rather than what its comments say it used to do.
    ///
    /// ## The bug this replaces
    ///
    /// Twice in one night (2026-09-04), a source-scan guard failed on its own
    /// explanation:
    ///
    /// - the reader's passage-anchor guard asserted the preview does not call
    ///   `ReaderPassageFocus.consume`, and the doc comment beside
    ///   `adoptLatchedPassageAnchor` names that symbol to explain why it is not
    ///   called there;
    /// - `ClaimSourceLandingTests` asserted `postOpenClaimSource` contains no
    ///   `currentDocuments`, and that function opens with a comment explaining
    ///   that it USED to gate on `documentStore.currentDocuments`. That one
    ///   could never have passed: it shipped in the same commit as the comment.
    ///
    /// Both are the same shape. A guard describes a rule; the code that obeys
    /// the rule tends to explain itself in a comment using the very words the
    /// guard forbids. The better the comment, the more likely the guard fails.
    ///
    /// ## The direction that does NOT fail loudly
    ///
    /// A NEGATIVE assertion (`!contains`) breaks noisily, which is how both of
    /// these were found. A POSITIVE one (`contains`) does the opposite: a
    /// symbol mentioned only in a comment makes the guard PASS, so a guard can
    /// stop guarding silently the day its call site is deleted and its comment
    /// is not. Use this for both directions; the silent case is the one worth
    /// the habit.
    static func codeOnly(_ source: String) -> String {
        source
            .components(separatedBy: .newlines)
            .filter { !$0.trimmingCharacters(in: .whitespaces).hasPrefix("//") }
            .joined(separator: "\n")
    }

    /// `text(_:)` with the comments stripped — the one call a new source-scan
    /// guard should reach for.
    static func code(
        _ relativePath: String,
        from filePath: String = #filePath
    ) throws -> String {
        codeOnly(try text(relativePath, from: filePath))
    }

    /// The text of an app source file, relative to the app target root.
    ///
    /// Failures are separated on purpose: a missing ROOT is `NotFound` above,
    /// a missing FILE is the underlying read error. Conflating them is how the
    /// copies made a moved tree look like a deleted file.
    static func text(
        _ relativePath: String,
        from filePath: String = #filePath
    ) throws -> String {
        let url = try root(from: filePath).appendingPathComponent(relativePath)
        return try String(contentsOf: url, encoding: .utf8)
    }

    /// The root resolved but a subtree could not be walked. Distinct from
    /// `NotFound` on purpose: that one means the test tree moved, this one means
    /// the directory being swept is gone or unreadable. Reporting a moved tree
    /// when a directory was renamed sends the reader to the wrong place.
    struct CannotWalk: Error, CustomStringConvertible {
        let directory: String

        var description: String {
            "AppSource: BLIND — cannot enumerate \(directory). "
                + "A tree-wide guard that scans nothing passes every assertion it makes."
        }
    }

    /// Every Swift file under an app subdirectory, as `(relativePath, codeOnly)`.
    ///
    /// A tree-wide guard — "NO view reads this pointer" — is stronger than a list
    /// of named sites, because a new file that breaks the rule is exactly the file
    /// no list contains. But the walk itself needs `FileManager` and `URL`, and a
    /// Swift Testing file that imports Foundation to name them broke the whole
    /// build on this toolchain (2026-09-20: one added import, six builds, errors
    /// blaming Apple's own `.swiftinterface` files). Keeping the walk HERE, in a
    /// file that already imports Foundation, lets a `Testing` suite scan the tree
    /// while importing nothing but `Testing`.
    ///
    /// The count is returned rather than asserted: what a sane floor is depends on
    /// the subtree, and only the caller knows. It must be checked — a walk over a
    /// renamed directory yields zero files, and a guard that scanned nothing
    /// passes every assertion it makes.
    static func swiftFiles(
        under subdirectory: String,
        from filePath: String = #filePath,
        environment: [String: String] = ProcessInfo.processInfo.environment
    ) throws -> [(path: String, code: String)] {
        let root = try root(from: filePath, environment: environment)
        let directory = root.appendingPathComponent(subdirectory)
        // Existence is checked SEPARATELY from enumeration, because
        // `enumerator(at:)` returns a perfectly good enumerator for a directory
        // that is not there and simply yields nothing — it reports the failure to
        // a delegate nobody set. Guarding only on its `nil` return looks like
        // error handling and catches almost nothing: rename `Views/` and every
        // caller gets an empty array, which reads as "no offenders found".
        var isDirectory: ObjCBool = false
        guard FileManager.default.fileExists(atPath: directory.path, isDirectory: &isDirectory),
              isDirectory.boolValue,
              let walk = FileManager.default.enumerator(at: directory, includingPropertiesForKeys: nil)
        else {
            throw CannotWalk(directory: directory.path)
        }
        var found: [(path: String, code: String)] = []
        for case let url as URL in walk where url.pathExtension == "swift" {
            found.append((relativePath(of: url, under: root), codeOnly(try String(contentsOf: url, encoding: .utf8))))
        }
        return found
    }
}
