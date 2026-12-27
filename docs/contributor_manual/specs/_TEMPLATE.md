# <Surface> — Design Spec (#<issue>)

> Milestone: <surface>
> Phase: <1-7>
> Manual: docs/user_manual/guide/Part <N>. <Part name>/<section>/<file>.md
> **Status: DRAFT — awaiting approval before tests/code.**

> The one spec template (#8514, owner 2026-12-23: one canonical spec per area and milestone; the plan is one GitHub
> Project). Copy this file to `docs/contributor_manual/specs/<area>/<surface>.md`, delete this quote block and fill every
> section. `_`-prefixed files are scaffolds: the guardrails ignore them.
>
> Header lines, all required: the Milestone line names the one milestone this spec owns, and the milestone has the same name;
> it must be on the target list, `docs/contributor_manual/specs/milestones.txt` (`check_spec_milestones.py`: no spec
> outside the plan, no ad-hoc milestone). `Phase:` is the plan's phase, 1 to 7. `Manual:` points at the user-manual
> section that tells a USER about this surface (`check_spec_manual_refs.py`; `Manual: TBD — <what it must say>` is
> allowed on a DRAFT and blocks APPROVED). `Status:` is DRAFT, PROPOSED or APPROVED; only the owner writes APPROVED.
> An APPROVED spec carries a filled Test matrix and is cited by at least one test (`check_specs_have_tests.py`).
>
> THREE ANCHORS, no orphans (creative-director, 2026-09-17): a GitHub **milestone** (where its issues live), a
> user-**manual** section (the promise), and at least one **test** citing its behaviour ids (the proof). Tag the tests
> to match: Swift `@Tag` in `fichero/Tests/Unit/general/TestTags.swift`, pytest markers in `fichero-server/pyproject.toml`.
>
> The plan (#8649, 2026-12-27): the plan is kept on GitHub (Project 16, "Fichero 1.0": milestone, Build order, Order,
> Spec, Step, Wave, Status) and built in waves. A spec lists its work as plan steps in the final `## Plan steps` section
> (below); the builder turns each step into one issue (a sub-issue of the spec's `spec-parent` issue) when the spec lands.
> A wave is the open steps of one spec with the same first number (Step 3.x); wave N+1 starts when wave N has landed.
> Never a Build order or Stage table in a spec (`check_spec_milestones.py` refuses one). Rulings live in the Decisions
> section, beside the behaviours they rule on.
>
> The milestone (folded in from the old milestone template). GitHub matches milestone names case-insensitively, so
> never create one differing only in case; move issues by milestone NUMBER
> (`gh api -X PATCH repos/dtubb/fichero/issues/<n> -F milestone=<number>`). Its description, first line what GitHub shows:
>
>     Spec: docs/contributor_manual/specs/<area>/<name>.md
>     Goal: <one sentence: what a person can do when this milestone is done>
>     Done when: every behaviour in the spec is [OK], or deferred with an issue; UX and server both done;
>     no open issue without a spec behaviour.
>
> Hygiene: each open issue cites a behaviour here, or is the task of writing one; issues close through
> `fichero_builder.closure.decide` as their behaviours turn [OK]; a visible landed change gets `manager-check` (the manager tests and closes it), `owner-test` is only for tests only the owner can
> do (a second Mac, signing, visual judgement), and `needs-your-decision` carries an owner question; the last two surface
> through `scripts/maintainer_queue.py`. Labels: `specs/harness/issues-and-labels.md`.

## Intent (the design)

One paragraph: what the user should be able to OBSERVE on this surface, and why. Name the
concrete files/types the surface lives in.

## Prior art / best practices (don't invent from scratch)

Before proposing a novel design, survey how the field already solves this and cite what we build
on. Fichero is a scholarly/archival + AI tool, so look to: **digital humanities** (DH methods,
standards — IIIF, W3C Web Annotation, CIDOC-CRM, TEI, the factoid model), **NLP/NLG** (established
pipelines — e.g. Reiter & Dale; realisers), **Hugging Face** (models, datasets, tokenizers,
`transformers`/`datasets` APIs) and their conventions, and the relevant **standards/libraries**.
State: what established approach we adopt, what we deliberately do differently and why, and what we
reuse rather than rebuild. A spec that invents where the field has a solution is sent back.

## Behaviours

One line per behaviour, with a stable id, a tag and the issue it names. The id is what a test cites.
Tags: [OK] built and tested · [PARTIAL] part built or not wired ·
[GAP] not built · [BROKEN] built and failing.
- `<surface>.<behaviour>` [GAP] (#<issue>) — what the user observes.
- `<surface>.<behaviour-2>` [PARTIAL] (#<issue>) — …

## Decisions

The owner's rulings on this spec, dated, each beside the behaviours it rules on (the id it names), never in a separate plan:
- 2026-12-21 owner (q.41): <the ruling, in one or two sentences> (`<surface>.<behaviour>`).

## Test matrix (paste from `../TEST-TEMPLATE.md`, tick the legs this surface touches)

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y/n | the rule off-main | `fichero/Tests/Unit/…/<Surface>Tests.swift` |
| Availability (Swift) | y/n | capability reachable in the surface | same, `AppSource.root()` |
| Backend (pytest) | y/n | endpoint contract + delivery | `fichero-server/tests/…` |
| MCP | y/n | tool maps + routes | `fichero-mcp/tests/test_mcp_generated.py` |
| CLI | y/n | command wires endpoint | `fichero-cli/tests/test_*.py` |
| Click-around (XCUITest, Mac) | y/n | click → effect, end-to-end | `fichero/Tests/UI/…` (subclass `FicheroUISessionTests`) |
| iPhone (iOS) | y/n | the touch path on iPhone | `fichero/Tests/UI/ios` + `fichero-ui-ios` plan |
| iPad | y/n | the touch path on iPad | `fichero/Tests/UI/ipad` + `fichero-ui-ipad` plan |
| Load (#4634) | y/n | bounded, no peg, timed | `fichero-server/tests/perf/…` |

The surfaces a spec can touch: **server** (pytest) · **MCP** · **CLI** · **Swift** (unit/
availability/snapshot) · **UI-Mac** (XCUITest) · **iPhone** · **iPad**. Tick every one the feature
reaches — a capability that ships on a surface but has no test there is unproven on it.

Hard-gate: the cross-surface **invariant** (same result backend/MCP/CLI/UX) + capability
**availability**. Rest is tracked debt — but listed here so it isn't forgotten.

## Documentation matrix (paste from `../DOC-TEMPLATE.md`, tick the audiences this reaches)

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual + screenshot | y/n | `docs/user_manual/guide/<area>.md` |
| Contributor | developer docs | y/n | `docs/contributor_manual/<area>.md` + this spec |
| AI / agent | MCP tool description | y/n | `fichero-mcp/**` (`description=`) |
| Scripter | CLI `--help` | y/n | `fichero-cli/**` (`help=`) |
| Reference | capability/endpoint reference | y/n | generated (`check_capability_reference_current`) |

A feature is met by readers who never read each other's docs — cover the ones it reaches.

**Authorship (who owns which folder).**
- `docs/contributor_manual/` + `docs/reference_manual/` + MCP/CLI help — **AI-authored, as part of the spec.**
  The agent writes and maintains these from the code + this spec; keeping them current is part of
  finishing the surface, not a separate task.
- `docs/user_manual/` — **the maintainer's own.** The final user-facing manual is authored in Tinderbox
  and exported to the `docs/user_manual` GitHub folder; the agent does NOT write or draft it. The spec's
  job for this audience is only to keep the *facts* the maintainer documents accurate to what
  shipped (behaviors, a11y ids, screenshots) — not to author the prose.

## Preview harness (fast visual verification + doc screenshots)

Every UI surface ships a lightweight SwiftUI `#Preview` that renders the design from the spec's own
DATA (not the live app), `#if DEBUG`-gated, so the composition can be verified and SCREENSHOTTED in
the Xcode canvas in seconds without booting the app. It:
- **pins the design visually** — the picture mirrors the shipping renderer's layout rule, so a
  glance (or a snapshot test) catches divergence the unit tests can't see;
- **renders instantly** — no `AppState`/`LibraryManager` boot — so design iteration is a canvas
  refresh, not a full app run (and it works even when the real surface needs a running backend);
- **is the SOURCE of the manuals' screenshots** — capture the preview and drop it into
  `docs/assets/<surface>/`; the reference + contributor manuals then illustrate the surface from the
  same harness the design is verified against, so the docs stay in sync by construction.

Name it `<Surface>LayoutPreview` / `<Surface>Preview` beside the surface's pure model. Example
(this pattern's origin): `WorkspaceLayoutPreview` renders every `BuiltInWorkspaceLayout` as a
labelled mini window — the workspace spec's verification surface and its manual screenshots.

## Accessibility identifiers (required for the click-around leg)

List the stable a11y ids the UI test will drive — add them to the views AS YOU BUILD:
- `<surface>.entry` — the control that opens the surface
- `<surface>.row.<id>` — a row/item
- `<surface>.menu.<verb>` — each context-menu verb / button

## UX completeness (required on EVERY surface)

Every user-facing control on this surface ships ALL of the following. Two levels of verification —
be honest about which a given item has:

- **Tooltip / help.** Every control has a `.help("…")` (menu items a help tag). *Today:*
  `scripts/check_tooltips.py` scans for **presence** on icon-only toolbar controls (conservative,
  has a `KNOWN_VIOLATIONS` backlog). *Target:* the spec table below names the intended text so a
  test can pin it.
- **Label.** Every control has a visible or accessibility label — no icon-only control unreachable
  by name.
- **Accessibility.** An `.accessibilityLabel` + the stable `.accessibilityIdentifier` (above) on
  every interactive element. *Today:* `scripts/check_accessibility.py` scans for **presence** of a
  label on icon-only controls (conservative, backlog). *Target (Apple-first-party, NOT YET ADOPTED
  — [MISSING]):* the click-around leg runs `try app.performAccessibilityAudit()`, which catches
  missing labels/identifiers and contrast at runtime. Adopting it is part of the `ui-testing-strategy`
  spec — prefer it over growing the static scanner.
- **Localization-ready.** No hardcoded user-facing strings — every string comes through
  `LocalizedStringKey` / the String Catalog (`.xcstrings`), so the surface is translatable without
  code changes. *Today:* `scripts/check_localization.py` fails on `Text(verbatim:)` and other escapes
  (real, Apple-aligned). (Shipping a locale is a later decision; being *ready* is required now.)

- **A notice that asks the person to act is an alert, not a strip.** On the Mac, a notice that asks for a
  decision or an action (locate missing originals, give access, resume a run) is an alert or a sheet on the window,
  with its buttons, shown once for its cause. It is never a strip or banner with a button across the top of a
  window or pane. A count or a state that asks for nothing may stay in the pane as a status line (#7077).

Honesty rule (design-led testing): a **presence scan is not a behavioral test.** Fill the table so
the intended text is on record; where a spec-pinned test or `performAccessibilityAudit()` isn't
wired yet, tag the row `[MISSING]` rather than implying it's proven.

| Control (a11y id) | Label | Tooltip/help text | Localized key | Verified by |
|---|---|---|---|---|
| `<surface>.entry` | … | … | `<key>` | scan / test / audit / [MISSING] |

## Open questions
- …

## Plan steps

One entry per step, in order. A wave is the steps with the same first number. `Files:` lists every path the step will touch
(two steps naming the same file run one after the other). `After:` is optional: the steps or `#issues` that must land first
(it becomes GitHub's Blocked-by). `Done when:` names the tests that show the step is done. Each step cites the behaviour ids
it builds. Example:

```
#### Step 1.2 — Rename a library from the sidebar
- Files: the sidebar row view and the library rename route (real paths here)
- After: Step 1.1, #1234
- Done when: test_rename_library_route, LibraryRenameUITests.test_rename_from_sidebar
```
