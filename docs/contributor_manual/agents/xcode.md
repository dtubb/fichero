# Working in Xcode

Moved word for word from AGENTS.md (#8491).

When an agent runs **inside Xcode**, prefer the MCP tools over command-line `ls`/`find` — every shell invocation may prompt the user for approval.

- **Build** with `BuildProject` (Xcode MCP) rather than raw `xcodebuild` — it shares Xcode.app's cache and avoids `build.db` lock contention.
- **New Apple APIs**: use `DocumentationSearch` (Xcode MCP) liberally — it's newer than training data. ALWAYS search for **Liquid Glass** (design system), **FoundationModels** (on-device ML), and evolving **SwiftUI** patterns (`NSViewRepresentable`-era) before assuming an implementation doesn't exist.
- **The three-leg Swift check** before declaring SwiftUI work done, in order: (1) `swiftlint lint fichero/fichero/` clean; (2) `BuildProject` succeeds; (3) `RunAllTests` passes. `XcodeRefreshCodeIssuesInFile` gives fast per-file diagnostics but does NOT substitute for a full build; use `RenderPreview` for rendered-UI changes.
- **Limit changes to the requested task** — don't make unrelated edits.

SwiftUI code-style guidelines live in `docs/contributor_manual/swiftui-development-standards.md`; the deeper architecture reference in `docs/contributor_manual/architecture-overview.md`.
