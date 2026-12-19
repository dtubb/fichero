@testable import Fichero
import Foundation
import SwiftUI
import Testing

/// spec: panes-workspaces §"v2 workspace design" + §"Accessibility is first-class"
/// (`workspaces.one-system`, ⌘⌥1–5 reachability) AND the shortcut-collision bug the CD hit live
/// (2026-09-16): "⌘⌥1 opens the LOUPE instead of applying the Read workspace." A workspace slot and
/// a magnifier verb (or ANY two commands) sharing one chord is a defect — the wrong command fires.
///
/// Menu audit 2026-09-17 REWROTE the source scan below. The prior version only matched the
/// literal `[.command, .option]` array order, so it silently missed:
///   - `[.option, .command]` (FicheroApp.swift's Activity-window ⌥⌘0);
///   - every `toolButton(key:)` mint (PreviewHeadControls.swift's own comment claimed these were
///     "folded in separately below" — no such code existed);
///   - any bare `KeyboardShortcut(` constructor call;
///   - any modifier family OTHER than ⌘⌥ (this is how ⌃⌘F/Enter-Full-Screen, ⌃⌘S/Show-Sidebar and
///     ⌘⌥H/Hide-Others — all real macOS system chords — went unnoticed for as long as they did);
///   - there was no system-reserved denylist at all.
/// It is now ONE table-driven scan of every shortcut mint in `App/` and `Views/Shell/`, grouped by
/// (key, modifier set), checked two ways: (a) no two DIFFERENT commands claim the same chord, and
/// (b) no command claims a macOS system-reserved chord.
struct MenuShortcutUniquenessTests {

    // MARK: - 1. The workspace slots are ⌘⌥1–5, unique, and never the loupe's ⌘⌥L

    /// spec workspaces.one-system + §"the slot→workspace map": ⌘⌥1–5 map to the five built-ins in
    /// declaration order, all distinct, and NONE collides with the loupe's ⌘⌥L
    /// (ImagePreviewMenuCommands.swift). This is the model half of the "⌘⌥1 opened the loupe" bug: it
    /// pins that the workspace slot chords are exactly the digits under ⌘⌥ and share no key with the
    /// magnifier family.
    @Test("⌘⌥ workspace-slot digits map to the built-in workspaces, all distinct, none is the loupe's ⌘⌥L")
    func workspaceSlotsAreUniqueCommandOptionDigits() {
        var seen: Set<String> = []
        for layout in BuiltInWorkspaceLayout.allCases {
            guard let shortcut = WorkspaceCommandsSection.shortcut(for: layout) else {
                Issue.record("\(layout.title) has no ⌘⌥N shortcut — ⌘⌥\(layout.defaultSlot) is unreachable")
                continue
            }
            #expect(
                shortcut.modifiers == [.command, .option],
                "\(layout.title) must bind ⌘⌥, not \(shortcut.modifiers)"
            )
            #expect(
                shortcut.key.character == Character(String(layout.defaultSlot)),
                "\(layout.title) must bind ⌘⌥\(layout.defaultSlot), got \(shortcut.key.character)"
            )
            // The loupe is ⌘⌥L (ImagePreviewMenuCommands.swift). A workspace slot minted as "l" would
            // be the exact collision the CD saw; assert the slot key is never the loupe's.
            #expect(
                shortcut.key.character != "l",
                "\(layout.title) minted ⌘⌥L — the loupe's chord (the reported ⌘⌥1→loupe mis-fire)"
            )
            let token = chordToken(shortcut)
            #expect(!seen.contains(token), "\(layout.title) reuses the ⌘⌥ chord \(token)")
            seen.insert(token)
        }
        #expect(
            seen.count == BuiltInWorkspaceLayout.allCases.count,
            "every built-in workspace must have its own distinct ⌘⌥ chord"
        )
    }

    private func chordToken(_ shortcut: KeyboardShortcut) -> String {
        "\(shortcut.key.character)-\(shortcut.modifiers.rawValue)"
    }

    // MARK: - 2. One table-driven scan: no collisions, nothing system-reserved

    /// A single shortcut mint: which file + line minted it, the normalized key, the canonical
    /// (alphabetically-sorted) modifier-set token (e.g. `"command+option"`), and its conditional-
    /// compilation `branchPath` — see `branchPathsMutuallyExclusive(_:_:)`.
    private struct Mint: Hashable {
        let file: String
        let line: Int
        let key: String
        let modifiers: String
        /// Flattened `[group, branch, group, branch, …]` for every `#if`/`#elseif`/`#else` this
        /// mint's line sits inside, outermost first. Empty at file scope (never inside a directive).
        let branchPath: [Int]
    }

    /// Verbs that DELIBERATELY share one chord because their commands are gated by mutually
    /// exclusive `@FocusedValue`s — never both enabled at once, so there is no actual ambiguity
    /// about which one fires. Each entry is a `key-modifiers` chord token; document the reason at
    /// BOTH call sites, not just here.
    ///   - `"9-command"` — "Zoom to Fit": `CanvasViewSection.hasFocusedCanvas`
    ///     (CanvasMenuCommands.swift) vs `ImagePreviewMenuCommands.hasActiveImagePreview` — a pane is
    ///     never both a canvas and an image/reader preview at once (menu audit 2026-09-17). Moved off
    ///     ⌘= (review 2026-09-17, #4693): a mask without `.shift` matches on
    ///     `charactersIgnoringModifiers`, which un-shifts back to "=" even when Shift IS held, so a
    ///     bare ⌘= item also intercepts ⌘⇧= (⌘+) ahead of "Zoom In"'s own key equivalent. ⌘9 shares no
    ///     physical key with the +/- zoom chords, so it can't repeat that.
    ///
    /// `"f-command+option"` ("Find in Page", `ShowFindBarButton` in
    /// ViewMenuPaneSections.swift — ONE command declared twice inside an `#if
    /// canImport(AppKit) / #else` platform branch) used to need an entry here too, until the scan
    /// below learned to track `#if`/`#elseif`/`#else` branches itself (#4693 follow-up) and now
    /// proves the two mints mutually exclusive without help.
    private static let allowedSharedChords: Set<String> = [
        "9-command",
    ]

    /// macOS chords the app must never claim as its own `NSMenuItem` key equivalent — either because
    /// AppKit/the system already owns them UNCONDITIONALLY (a second claim races the system's, the
    /// exact ⌘⌥T/⌘⌥H/⌃⌘F bugs the menu audit found), or because the app has ruled the chord belongs
    /// to a command it hasn't wired yet (⌃⌘S — see ViewMenuLayoutSections.swift's note: freed for a
    /// future Show/Hide Sidebar command; nothing may squat on it meanwhile). Each entry below is kept
    /// because the chord is reserved REGARDLESS of what has focus:
    ///   - `h-command+option` — "Hide Others" (fixed AppKit application-menu item).
    ///   - `t-command+option` — "Show/Hide Toolbar" (fixed AppKit window-menu item).
    ///   - `d-command+option` — "Turn Dock Hiding On/Off" (fixed system chord).
    ///   - `f-command+control` — "Enter Full Screen" (fixed AppKit window-menu item).
    ///   - `s-command+control` — reserved for a not-yet-wired Show/Hide Sidebar command (see above).
    ///   - `h-command` — "Hide Fichero" (fixed AppKit application-menu item).
    ///   - `q-command` — "Quit Fichero" (fixed AppKit application-menu item).
    ///   - `,-command` — "Preferences…" (fixed AppKit application-menu item).
    ///
    /// Menu audit 2026-09-17 review (#4693): the Format-menu chords (⌘T/⌘I/⌘B/⌘U/⌘+/⌘-) used to live
    /// in this table too, but they are NOT system-reserved — they are SwiftUI's built-in
    /// `TextFormattingCommands()` (wrapped by `FormatMenuCommands`, ViewMenuPaneSections.swift), which
    /// only registers a live key equivalent while a focused text view accepts it. Denylisting them
    /// unconditionally produced false positives against always-enabled commands that happen to reuse
    /// the same physical key while NO text editor has focus — File's "New Tab" (⌘T) and Image
    /// Preview's "Zoom In"/"Zoom Out" (⌘+/⌘-) and the sidebar's "Link Files…" (⌘I) all tripped this
    /// test though none of them can ever fire at the same moment as the Format item they were flagged
    /// against. If a REAL collision between a Format chord and a non-text command turns up, it belongs
    /// in `allowedSharedChords` (documented per-site, like the Zoom-to-Fit entry below) or needs its
    /// own focus-gating fix — not a blanket reservation here.
    private static let systemReservedChords: [String: String] = [
        "h-command+option": "Hide Others",
        "t-command+option": "Show/Hide Toolbar",
        "d-command+option": "Turn Dock Hiding On/Off",
        "f-command+control": "Enter Full Screen",
        "s-command+control": "Show/Hide Sidebar (reserved, unwired — see ViewMenuLayoutSections.swift)",
        "h-command": "Hide Fichero",
        "q-command": "Quit Fichero",
        ",-command": "Preferences…",
    ]

    @Test("no two different commands claim the same shortcut, across the whole app")
    func noTwoCommandsShareAChord() throws {
        let mints = try allMints()
        #expect(!mints.isEmpty, "found no shortcut mints — the scan root or patterns are wrong")

        // Grouped by CHORD alone (not by distinct file first) — two mints of the
        // same chord in the SAME file are just as real a double-bind as two
        // mints across different files (menu audit 2026-09-17 review, #4693):
        // the toolbar's ⌘' Back button and the Go menu's ⌘' Back button are two
        // different files, but two `.keyboardShortcut` calls for the same
        // command in one file would have been invisible to a files.count-based
        // check. Every SITE counts, so `sites.count > 1` catches both shapes.
        var sitesByChord: [String: [Mint]] = [:]
        for mint in mints {
            let chord = "\(mint.key)-\(mint.modifiers)"
            sitesByChord[chord, default: []].append(mint)
        }

        // Two (or more) sites for one chord are a REAL collision only if some pair of them is not
        // proven mutually exclusive by `#if`/`#elseif`/`#else` branching (#4693 follow-up) — e.g. one
        // `#if canImport(AppKit)` body and its `#else` twin never both compile, so that pair alone
        // does not make the chord colliding even though `sites.count > 1`.
        func hasRealCollision(_ sites: [Mint]) -> Bool {
            for i in 0..<sites.count {
                for j in (i + 1)..<sites.count
                where !Self.branchPathsMutuallyExclusive(sites[i].branchPath, sites[j].branchPath) {
                    return true
                }
            }
            return false
        }

        let collidingChords = sitesByChord.filter {
            $0.value.count > 1 && !Self.allowedSharedChords.contains($0.key) && hasRealCollision($0.value)
        }

        for (chord, sites) in collidingChords {
            let siteList = sites
                .map { "\($0.file):\($0.line)" }
                .sorted()
                .joined(separator: ", ")
            let detail: String = "Shortcut \(chord) is bound by \(sites.count) different mints — \(siteList). "
                + "Two commands sharing one chord means the wrong one can fire (the ⌘⌥1→loupe bug class)."
            Issue.record("\(detail)")
        }
        #expect(collidingChords.isEmpty, "colliding shortcuts: \(collidingChords.keys.sorted())")
    }

    @Test("no command claims a macOS system-reserved chord")
    func noCommandClaimsASystemReservedChord() throws {
        let mints = try allMints()
        for mint in mints {
            let chord = "\(mint.key)-\(mint.modifiers)"
            if let reservedFor = Self.systemReservedChords[chord] {
                let detail: String = "\(mint.file):\(mint.line) claims \(chord), which macOS/the app "
                    + "reserves for \"\(reservedFor)\" — pick a different chord."
                Issue.record("\(detail)")
            }
        }
    }

    /// Chords the macOS HIG gives a fixed meaning in every app's menus. A menu item may take one only for
    /// that meaning, and the meaning is not decidable from source, so every item that takes one today
    /// is in `standardChordBaseline` and the list may only shrink.
    private static let hig: [String: String] = [
        "g-command": "Find Next",
        "g-command+shift": "Find Previous",
        "w-command": "Close Window",
        "w-command+shift": "Close Window (Safari-style Close All Tabs)",
        "w-command+option": "Close All",
        "a-command+shift": "Applications / Select All variants",
        "m-command": "Minimize",
        "m-command+option": "Minimize All",
        "f-command": "Find",
    ]

    /// `file|chord` of every menu item that takes a chord in `hig` today. A new entry fails the test; an
    /// entry that no longer matches a mint also fails it, so the count only falls.
    private static let standardChordBaseline: Set<String> = [
        "App/Menus/FocusedCommands/SegmentMenuCommands.swift|g-command",
        "App/Menus/ViewMenuPaneSections.swift|g-command+shift",
        "App/Menus/FocusedCommands/SegmentMenuCommands.swift|a-command+shift",
        "App/Menus/ImagePreviewMenuCommands.swift|m-command+option",
        "App/Menus/FocusedCommands/SegmentMenuCommands.swift|w-command+shift",
        // Find in Page is ⌥⌘F with no ⌘F beside it (the pairing rule); the check below.
        "App/Menus/ViewMenuPaneSections.swift|f-command+option",
    ]

    @Test("no menu item takes a standard macOS chord beyond the baseline, and the baseline only falls")
    func noMenuItemTakesAStandardChordBeyondTheBaseline() throws {
        let mints = try allMints()
        var offenders: Set<String> = []
        for mint in mints {
            let chord = "\(mint.key)-\(mint.modifiers)"
            if Self.hig[chord] != nil { offenders.insert("\(mint.file)|\(chord)") }
            // ⌥⌘F is the Find family's "Find in Page" only when ⌘F is Find beside it.
            if chord == "f-command+option", !mints.contains(where: { "\($0.key)-\($0.modifiers)" == "f-command" }) {
                offenders.insert("\(mint.file)|\(chord)")
            }
        }
        let added = offenders.subtracting(Self.standardChordBaseline).sorted()
        let stale = Self.standardChordBaseline.subtracting(offenders).sorted()
        #expect(added.isEmpty, "new items take a standard macOS chord: \(added)")
        #expect(stale.isEmpty, "baseline entries that no longer exist — delete them: \(stale)")
    }

    /// The Project menu's chords (ruled 2026-10-10): Start is ⇧⌘↩ and Find the Documents is ⇧⌘D
    /// (⌥⌘K is the Preview's Check markup tool), each minted once, on its shared button, and claimed by nothing else ANYWHERE in the app — not only
    /// under `App/` and `Views/Shell/`, since a context menu or a pane could mint either.
    @Test("Project › Start (⇧⌘↩) and Find the Documents (⇧⌘D) are each minted once, app-wide")
    func projectMenuChordsAreUnique() throws {
        let mints = try allMints(everywhere: true)
        let recipeButtons = "App/Menus/FocusedCommands/FocusedCommandButtons+Recipe.swift"
        for chord in ["return-command+shift", "d-command+shift"] {
            let sites = mints.filter { "\($0.key)-\($0.modifiers)" == chord }
            let siteList = sites.map { "\($0.file):\($0.line)" }.joined(separator: ", ")
            #expect(sites.count == 1, "\(chord) is minted \(sites.count) times: \(siteList)")
            #expect(sites.first?.file == recipeButtons, "\(chord) belongs to the recipe buttons: \(siteList)")
            #expect(Self.systemReservedChords[chord] == nil, "\(chord) is a reserved chord")
        }
    }

    /// #5652 slice 2: Read became Page and the Segment menu folded into it. The items moved and kept their chords:
    /// Join ⌥⌘J (was ⌘J, #6413), Next / Previous Doubtful Word ⌃⌘G / ⇧⌃⌘G, Rotate Left / Right ⌘L / ⌘R, each still minted once, app-wide,
    /// on its own shared component.
    @Test("Page's moved items keep their chords, each minted once, app-wide")
    func pageMenuChordsAreUnique() throws {
        let mints = try allMints(everywhere: true)
        let commands = "App/Menus/FocusedCommands/"
        let homes = [
            "j-command+option": commands + "SegmentMenuCommands.swift",
            "g-command+control": commands + "DoubtfulWordCommands.swift",
            "g-command+control+shift": commands + "DoubtfulWordCommands.swift",
            "l-command": commands + "RotateImageCommands.swift",
            "r-command": commands + "RotateImageCommands.swift",
        ]
        for (chord, home) in homes {
            let sites = mints.filter { "\($0.key)-\($0.modifiers)" == chord }
            let siteList = sites.map { "\($0.file):\($0.line)" }.joined(separator: ", ")
            #expect(sites.count == 1, "\(chord) is minted \(sites.count) times: \(siteList)")
            #expect(sites.first?.file == home, "\(chord) belongs to \(home): \(siteList)")
        }
    }

    // MARK: - Source scan

    /// Every shortcut mint under `App/` and `Views/Shell/`:
    ///   - `.keyboardShortcut("x", modifiers: [...])` (any modifier order/count);
    ///   - `.keyboardShortcut("x", modifiers: .command)` (bare single modifier);
    ///   - `.keyboardShortcut(.delete, modifiers: [...])` (named `KeyEquivalent` constants);
    ///   - `KeyboardShortcut("x", modifiers: [...])` (the positional constructor);
    ///   - the app's two `key:`/`shortcut:` indirections that feed a HARDCODED modifier set into a
    ///     reusable button: `PreviewHeadControls.toolButton(key:)` → always ⌘⌥, and
    ///     `PreviewModeButton`/`SidebarModeButton(shortcut:)` → always ⌃⌘. These are matched by name
    ///     rather than a general parameter-flow analysis — the app has exactly these two indirections
    ///     today; a third should extend this list, not motivate a bigger analyzer.
    /// The workspace digit slots (⌘⌥1–5, minted from `BuiltInWorkspaceLayout` DATA, not a source
    /// literal) are asserted separately in test 1 above, against the loupe only — they are Assistant/
    /// data-driven, not scannable text, and test 1 already proves them internally unique.
    private func allMints(everywhere: Bool = false) throws -> [Mint] {
        let root = try AppSource.root().standardizedFileURL
        guard let enumerator = FileManager.default.enumerator(at: root, includingPropertiesForKeys: nil) else {
            return []
        }
        var mints: [Mint] = []
        for case let url as URL in enumerator where url.pathExtension == "swift" {
            let relative = AppSource.relativePath(of: url, under: root)
            guard everywhere || relative.hasPrefix("App/") || relative.hasPrefix("Views/Shell/") else { continue }
            let source = (try? String(contentsOf: url, encoding: .utf8)) ?? ""
            mints.append(contentsOf: try Self.mints(inSource: source, file: relative))
        }
        return mints
    }

    /// Pure per-file scan (no disk I/O — directly unit-testable on an inline source string): every
    /// shortcut mint, each tagged with its conditional-compilation `branchPath`.
    ///
    /// The `#if`/`#elseif`/`#else`/`#endif` tracking is a LINE scanner, not a preprocessor: each
    /// `#if` opens a new numbered "group" on a stack; `#elseif`/`#else` bump that group's branch
    /// index; `#endif` pops it. A mint's `branchPath` is the stack's `[group, branch, …]` at the
    /// moment its line is read. This is enough to prove exclusivity (`branchPathsMutuallyExclusive`)
    /// without understanding what the conditions actually mean.
    private static func mints(inSource source: String, file: String) throws -> [Mint] {
        let bracketed = try NSRegularExpression(
            pattern: #"\.keyboardShortcut\(\s*"(.)"\s*,\s*modifiers:\s*\[([^\]]+)\]\s*\)"#
        )
        let bareModifier = try NSRegularExpression(
            pattern: #"\.keyboardShortcut\(\s*"(.)"\s*,\s*modifiers:\s*(\.\w+)\s*\)"#
        )
        let namedKeyEquivalent = try NSRegularExpression(
            pattern: #"\.keyboardShortcut\(\s*\.(delete|escape|return|tab|space)\s*,\s*modifiers:\s*\[([^\]]+)\]\s*\)"#
        )
        let constructor = try NSRegularExpression(
            pattern: #"KeyboardShortcut\(\s*"(.)"\s*,\s*modifiers:\s*\[([^\]]+)\]\s*\)"#
        )
        let toolButtonKey = try NSRegularExpression(pattern: #"key:\s*"(.)""#)
        let forwardedShortcut = try NSRegularExpression(pattern: #"shortcut:\s*"(.)""#)
        let forwardingDeclaration = try NSRegularExpression(
            pattern: #"KeyEquivalent\(Character\(shortcut\)\)\s*,\s*modifiers:\s*\[([^\]]+)\]"#
        )
        let forwardedModifiers: String? = forwardingDeclaration
            .firstMatch(in: source, range: NSRange(source.startIndex..<source.endIndex, in: source))
            .flatMap { Range($0.range(at: 1), in: source) }
            .map { canonicalModifiers(String(source[$0])) }

        var mints: [Mint] = []
        var branchStack: [(group: Int, branch: Int)] = []
        var nextGroupID = 0

        let lines = source.components(separatedBy: .newlines)
        for (index, rawLine) in lines.enumerated() {
            let trimmed = rawLine.trimmingCharacters(in: .whitespaces)
            if trimmed.hasPrefix("//") { continue }
            if trimmed.hasPrefix("#if") {
                nextGroupID += 1
                branchStack.append((group: nextGroupID, branch: 0))
                continue
            }
            // "#elseif" also starts with "#else", so this one check catches both.
            if trimmed.hasPrefix("#else") {
                if !branchStack.isEmpty { branchStack[branchStack.count - 1].branch += 1 }
                continue
            }
            if trimmed.hasPrefix("#endif") {
                if !branchStack.isEmpty { branchStack.removeLast() }
                continue
            }

            let range = NSRange(rawLine.startIndex..<rawLine.endIndex, in: rawLine)
            let line = index + 1
            let branchPath = branchStack.flatMap { [$0.group, $0.branch] }

            for match in bracketed.matches(in: rawLine, range: range) {
                record(&mints, rawLine, match, keyGroup: 1, modifiersGroup: 2, file: file, line: line, branchPath: branchPath)
            }
            for match in bareModifier.matches(in: rawLine, range: range) {
                record(&mints, rawLine, match, keyGroup: 1, modifiersGroup: 2, file: file, line: line, branchPath: branchPath)
            }
            for match in namedKeyEquivalent.matches(in: rawLine, range: range) {
                record(&mints, rawLine, match, keyGroup: 1, modifiersGroup: 2, file: file, line: line, branchPath: branchPath)
            }
            for match in constructor.matches(in: rawLine, range: range) {
                record(&mints, rawLine, match, keyGroup: 1, modifiersGroup: 2, file: file, line: line, branchPath: branchPath)
            }

            // The two known key:/shortcut: indirections — matched by declaring file, since both
            // wrap their key parameter in a HARDCODED modifier set the regex above can't see.
            // `toolButton` moved to PreviewMarkupToolsRow.swift for file_length (#5113); scanning only
            // its old home left every markup chord (⌘⌥U/R/G/S/K/N) unchecked (found 2026-09-28).
            if file == "Views/Shell/PaneHead/PreviewHeadControls.swift"
                || file == "Views/Shell/PaneHead/PreviewMarkupToolsRow.swift",
               let match = toolButtonKey.firstMatch(in: rawLine, range: range),
               let keyRange = Range(match.range(at: 1), in: rawLine) {
                mints.append(Mint(
                    file: file, line: line,
                    key: String(rawLine[keyRange]).lowercased(),
                    modifiers: canonicalModifiers(".command, .option"),
                    branchPath: branchPath
                ))
            }
            // Discovered, not listed: any file whose button forwards a `shortcut: String` parameter into
            // `.keyboardShortcut(KeyEquivalent(Character(shortcut)), modifiers: [...])` mints one chord per
            // `shortcut: "x"` literal in that file, with the modifiers its own declaration names. A view
            // moved to another file is picked up with it (the View menu's preview-mode chords were missed
            // while this was a two-file list).
            if let forwardedModifiers,
               let match = forwardedShortcut.firstMatch(in: rawLine, range: range),
               let keyRange = Range(match.range(at: 1), in: rawLine) {
                mints.append(Mint(
                    file: file, line: line,
                    key: String(rawLine[keyRange]).lowercased(),
                    modifiers: forwardedModifiers,
                    branchPath: branchPath
                ))
            }
        }
        return mints
    }

    private static func record(
        _ mints: inout [Mint],
        _ rawLine: String,
        _ match: NSTextCheckingResult,
        keyGroup: Int,
        modifiersGroup: Int,
        file: String,
        line: Int,
        branchPath: [Int]
    ) {
        guard let keyRange = Range(match.range(at: keyGroup), in: rawLine) else { return }
        let modifierText: String
        if match.numberOfRanges > modifiersGroup, let modRange = Range(match.range(at: modifiersGroup), in: rawLine) {
            modifierText = String(rawLine[modRange])
        } else {
            modifierText = ".command"
        }
        mints.append(Mint(
            file: file, line: line,
            key: String(rawLine[keyRange]).lowercased(),
            modifiers: canonicalModifiers(modifierText),
            branchPath: branchPath
        ))
    }

    /// Whether two mints' `branchPath`s prove they can NEVER both compile: they diverge at the SAME
    /// `#if` group with different branch indices (an `#if`/`#else` pair, or any two of an
    /// `#if`/`#elseif`/…/`#else` chain). Two different, UNRELATED `#if` conditions (different group
    /// ids) are NOT assumed exclusive — both could be true — and one path being a prefix of the
    /// other (file scope vs. inside a branch, or an outer branch vs. its own nested branch) is not
    /// exclusive either, since the outer scope always compiles alongside whichever inner branch is
    /// chosen. This is a conservative line-scanner proof, not a full preprocessor: it only ever
    /// says "exclusive" when the branching structure guarantees it, and defaults to "not exclusive"
    /// (i.e. still a candidate collision) whenever it can't tell.
    private static func branchPathsMutuallyExclusive(_ a: [Int], _ b: [Int]) -> Bool {
        var i = 0
        while i + 1 < a.count && i + 1 < b.count {
            let (groupA, branchA) = (a[i], a[i + 1])
            let (groupB, branchB) = (b[i], b[i + 1])
            if groupA == groupB {
                if branchA != branchB { return true }
            } else {
                return false
            }
            i += 2
        }
        return false
    }

    /// Canonical, order-independent modifier token — catches `[.option, .command]` exactly like
    /// `[.command, .option]`, which the prior test's fixed-order regex could not.
    private static func canonicalModifiers(_ raw: String) -> String {
        var tokens: Set<String> = []
        if raw.contains("command") { tokens.insert("command") }
        if raw.contains("option") { tokens.insert("option") }
        if raw.contains("control") { tokens.insert("control") }
        if raw.contains("shift") { tokens.insert("shift") }
        if tokens.isEmpty { tokens.insert("command") }
        return tokens.sorted().joined(separator: "+")
    }

    // MARK: - 3. Branch-path exclusivity (pure — inline source strings, no disk I/O)

    @Test("two mints in the two branches of an #if/#else do not collide")
    func branchPathIfElseIsExclusive() throws {
        let source = """
        struct Fake: View {
            var body: some View {
                #if canImport(AppKit)
                Button("A") {}
                    .keyboardShortcut("f", modifiers: [.command, .option])
                #else
                Button("A") {}
                    .keyboardShortcut("f", modifiers: [.command, .option])
                #endif
            }
        }
        """
        let mints = try Self.mints(inSource: source, file: "Fake.swift")
        #expect(mints.count == 2)
        #expect(Self.branchPathsMutuallyExclusive(mints[0].branchPath, mints[1].branchPath))
    }

    @Test("two mints in the SAME branch of an #if collide")
    func branchPathSameBranchCollides() throws {
        let source = """
        struct Fake: View {
            var body: some View {
                #if canImport(AppKit)
                Button("A") {}
                    .keyboardShortcut("f", modifiers: [.command, .option])
                Button("B") {}
                    .keyboardShortcut("f", modifiers: [.command, .option])
                #endif
            }
        }
        """
        let mints = try Self.mints(inSource: source, file: "Fake.swift")
        #expect(mints.count == 2)
        #expect(!Self.branchPathsMutuallyExclusive(mints[0].branchPath, mints[1].branchPath))
    }

    @Test("a file-scope mint and a branch-scope mint collide (the outer scope always compiles)")
    func branchPathRootVersusBranchCollides() throws {
        let source = """
        struct Fake: View {
            var body: some View {
                Button("A") {}
                    .keyboardShortcut("f", modifiers: [.command, .option])
                #if canImport(AppKit)
                Button("B") {}
                    .keyboardShortcut("f", modifiers: [.command, .option])
                #endif
            }
        }
        """
        let mints = try Self.mints(inSource: source, file: "Fake.swift")
        #expect(mints.count == 2)
        #expect(mints[0].branchPath.isEmpty)
        #expect(!mints[1].branchPath.isEmpty)
        #expect(!Self.branchPathsMutuallyExclusive(mints[0].branchPath, mints[1].branchPath))
    }

    @Test("two mints under different, unrelated #if conditions are not assumed exclusive")
    func branchPathUnrelatedIfsDoNotExclude() throws {
        let source = """
        struct Fake: View {
            var body: some View {
                #if canImport(AppKit)
                Button("A") {}
                    .keyboardShortcut("f", modifiers: [.command, .option])
                #endif
                #if os(macOS)
                Button("B") {}
                    .keyboardShortcut("f", modifiers: [.command, .option])
                #endif
            }
        }
        """
        let mints = try Self.mints(inSource: source, file: "Fake.swift")
        #expect(mints.count == 2)
        #expect(!Self.branchPathsMutuallyExclusive(mints[0].branchPath, mints[1].branchPath))
    }
}
