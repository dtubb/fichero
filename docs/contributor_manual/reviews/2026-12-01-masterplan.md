# Master plan review: the owner's order put into the three plans (2026-12-01)

Asked for by the owner on 2026-11-30: update the plans that map the process to the building to the order the owner
set that day, combine any plan that is the same plan, and fold the superseded ones. This review says what was changed,
what was found, and what is still open. It changes no code and no setting.

Read at `lane-spec-roadmap` on the base `0e4e9c7ca2`, on 2026-12-01.

## The order

1. The source model (the foundation; segments depend on it).
2. The runner: the recipe runner, the workflow runner and Activity, solid.
3. Segments.
4. Structured data and entity cards on the attributes system.
5. The rest.

Builder speed and the reuse-first rule (`specs/architecture/one-path.md`) run alongside.

## What changed

| File | Change |
|---|---|
| the build order (the GitHub Project's milestones; snapshot `milestones.txt`) | `source-model`, `recipes-run` and `activity` are first, each with its specs; `Builder` follows and runs beside; the rest keep their order. The header says where milestones 3 and 4 are planned. |
| the roadmap data (folded into the specs, #8514) | Phase 1 holds milestones 1 to 3 (segments as `planned:`); a new phase `things` plans milestone 4; a beside phase plans `one-path`; `engine-startup-lifecycle`, `preview-surface` and `reader-view` move from phase 1 to phase 2. |
| the master plan of 2026-11-28 (folded into the specs' Decisions, #8514) | Section 1.0 lists the five milestones with each spec's status, step count, `[OK]` and not-OK counts and next step; section 7 gives the reasons; section 16 is the old `SPEC-PLAN.md`. |
| `specs/SPEC-PLAN.md` | Deleted; its five readers (four specs and `roadmap/research-pipeline.md`) cite section 16, and its nav line is gone. |
| `architecture/fichero/reform_masterplan_2026-06.md` | Marked historical with pointers to the owning specs. Not deleted: eleven `scripts/check_*.py` guards cite it as their rule document. |
| `design/embedded-local-models-plan.md` | Marked historical; `specs/ai/local-runtimes.md` owns it. |
| `design/ios-ipad-embedding-plan.md` | Marked historical; `specs/ui/iphone-ipad.md` owns the iPad, but does not say whether an iPad embeds any of the engine. |

`builder roadmap check`'s rules, run in the process with GitHub not asked, refuse nothing, and
`fichero-builder/tests/test_roadmap.py` passes. `scripts/check_docs_publication.py` and
`scripts/check_file_placement.py` pass.

## What was found

1. **Three of the five audits the step was to read first had not landed.** source-audit-1 and spec-approval-1 are on
   a lane branch only; runner-audit-1 has no commits on any branch. things-1 (`reviews/2026-11-30-things.md`) and
   one-path have landed. The plan is written against the base and says, per milestone, what it waits on; it does not
   describe the files source-audit-1 folds as gone.
2. **Two statements of the owner's order of 2026-11-30 differ.** The master plan's header had seven tiers, with reading
   and recipes (4 and 5) before structured data (6). The step gave five milestones with structured data fourth. The
   plans now follow the five; the header records the difference.
3. **Milestones 3 and 4 are not GitHub milestones.** The segment issues sit on `source-model`, so the loop, which
   briefs the first milestone with open issues, takes segment issues before the runner's. `roadmap check` refuses a
   phase milestone that is not on GitHub, so segments, structured data and one-path are `planned:`.
4. **The milestone counts are approximate**, from tag counts that include legend lines; and no spec marks its built
   steps in a way that can be counted, so "next" is the first step of each build order.
5. **the roadmap data (folded into the specs, #8514)'s `targets:` map** names spec files source-audit-1 folds away (`segment-representations.md` and
   others). It is left as it is until the audit lands.

## Open

- Land source-audit-1 and spec-approval-1, then recount milestones 1 and 3 in section 1.0.
- Write runner-audit-1, then recount milestone 2.
- Create the GitHub milestones for segments, structured data and one-path, move their issues there, and move their
  names in the roadmap data (folded into the specs, #8514) from `planned:` to `milestones:` with a line each in the build order (the GitHub Project's milestones; snapshot `milestones.txt`).
- `rotate:` in the roadmap data (folded into the specs, #8514) still gives a slot to four paused areas; the header of 2026-11-30 says the other areas'
  lanes are held. One of the two is to change.
- Phase 1's `lane_ids` still name `launch`, whose milestone moved to phase 2.
- `ui/iphone-ipad.md` has no line for whether an iPad embeds any of the engine.
- `design/swiftui-app-reorg.md` (a plan of July for a milestone due 2026-08-22) was not among the three the step named
  and was not checked.
