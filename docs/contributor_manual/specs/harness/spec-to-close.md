# From spec to closed issue: the deterministic pipeline — Design Spec (#8622)

> Milestone: Builder
> Phase: 1
> Manual: docs/contributor_manual/how-fichero-is-built.md — the Builder family's manual page; there is no user surface, so no user-manual section
> **Status: APPROVED** (manager, 2026-12-25, technical spec; the owner delegated the open questions, see Decisions (manager)).
> Tags: [OK] built and tested · [PARTIAL] part built or not wired · [GAP] not built · [BROKEN] built and failing.

> A member spec of the Builder family; the index spec is `harness/building-fichero-locally.md`, which carries this spec's
> steps (stages 17 to 23 of its `## Build order`; this file carries none). The file name and the first heading avoid the
> words the one-plan guard reads as a plan document (`scripts/check_spec_milestones.py`). `Phase:` stays until step 17.1
> removes it from the template and its guard (D5). `docs/contributor_manual/how-fichero-is-built.md` does not exist yet;
> step 21.6 writes it. `harness/spec-pipeline.md` and `harness/issues-and-labels.md` are SUPERSEDED files whose ids live
> in the index spec, so this spec amends ids there, listed under "What this spec amends". Written 2026-12-25 from the
> owner's words of that night and a read of `origin/integration` at 5d9ba702eb.

## Intent (the design)

The builder is trusted only if two things are always true: it is working on the right thing, and a thing that is done is
closed, with its notes in the right place. Both are decided by scripts, never by a model and never by memory.

One path, in one direction:

    spec bullet -> milestone (the family) -> step issue -> Project fields -> handout -> landing -> bullet flip -> close

Each arrow has one writer. The spec is the truth for what is owed and for the order inside a milestone. GitHub is the truth
for the order of milestones. Everything else (the Project's fields, blocked-by links, the snapshot file, labels the sync
sets) is derived by one script, `sync.py` (in `fichero_builder`, new), and can be thrown away and rebuilt. The builder reads its next
issue through one reader, `plan.py` (in `fichero_builder`, new). A landing flips the bullets its commits name, inside the train, and
the one closer (`fichero_builder/closure.py`) closes an issue when every bullet that owns it is done.

What is wrong today (measured 2026-12-25):
- no code in `fichero-builder` reads the Project (no projectV2 or GraphQL call; only `scripts/choose_next.py:184`);
- `docs/contributor_manual/specs/milestones.txt` has 86 names, last committed 12-23, Builder on line 86, while GitHub has
  89 milestones and Builder at 1; nothing parses "Build order: N of M" (`target_milestones.py:1-6` names a walk that is
  not built, #8554);
- the closer is wired (the train calls it at `queue.py:1550`; `land_cleared` is defined at `queue.py:6167`; it reaches `landed.py:637-650`) but starved: a landing only proposes a flip
  (`landed.py:640-648`, a `spec-ok-proposed` row; 30 rows ever, none folded in), so bullets stay open and
  `closure.py:49` holds; since 12-20, 1,364 commits carry 1,212 `Part of`, 56 `Fixes` and 262 `Behaviour:` lines;
- `builder steps` files issues from a spec with no model call (`steps.py:121-160`) but needs a `## Build order`
  (`steps.py:34`), which the guard has refused in a new spec since 12-23 (`check_spec_milestones.py:90`);
- of 235 spec files, 16 have no `> Milestone:` line, the lines name 125 milestones of which 54 are not open milestones,
  18 open milestones are named by no spec, and where several specs name one milestone `triage.py:83-91` picks one
  silently (recipe-designer 27 specs, Builder 19).

## Prior art / best practices (don't invent from scratch)

- **Requirements traceability** (a matrix of requirement, work item, test, change): adopted as bullet, issue, test,
  commit, with the bullet id as the key a commit cites.
- **Commit trailers** (`git interpret-trailers`, Conventional Commits footers): adopted; `Behaviour:` and `Part of` are
  trailer lines parsed by one regex each (`landed.py:213-215`).
- **GitHub's own model**: milestones, native blocked-by relationships, sub-issues and Projects fields are used as they
  are. We do not use GitHub's "Fixes #N" auto-close, because trains land on `integration` and the default branch is `main`.
- **Derived state with one writer** (Kubernetes-style reconcile: read the declared state, write the difference, be
  idempotent): adopted for `sync.py`.
- **Ratchets** (the repo's own baseline pattern, `pipeline.check.baseline-ratchet`): adopted for the sync guard.
- Reused, not rebuilt: `issue_reconcile.parse_bullets` (the one bullet parser), `closure.decide`, `steps.run`,
  `landed.mark_specs_ok`, `order.save`, `work_store.GithubStore`.

## Behaviours

### Spec and milestone

- `plan.family.milestone-owns-a-family` [GAP] (#8513) — a milestone owns a family of spec files: every spec has exactly one `> Milestone: <name>` line whose value is a bare name of an open milestone or of a `# parked:` line; a second line, prose after the name, or an unknown name fails `check_spec_milestones.py` naming the file.
- `plan.family.one-index-spec` [GAP] (#8513) — each family has exactly one index spec: its file stem is the milestone's slug, or the milestone description's `Spec:` line names it (ruling f: stem or `Spec:` line, never stem only; the Builder index is `building-fichero-locally.md`). The offline guard reads no GitHub description, so it takes the spec with a `## Family` section (`plan.family.index-lists-members`) for the one a `Spec:` line names: until the Builder index carries that section, the guard reports Builder as having no index. A family with none, or with two, fails `scripts/check_spec_families.py` for a milestone at or before the build cursor (`plan.guard.one-spec-per-topic`). `triage.spec_of_milestone` returns the index and never picks "the first by path".
- `plan.family.index-lists-members` [GAP] (#8513) — the index spec has a `## Family` section listing every member spec by path; a member not listed, or a listed path that does not exist, fails `scripts/check_spec_families.py` for a milestone at or before the build cursor. One guard holds the family rules (ruling i); `check_spec_milestones.py` keeps the milestone-line and plan-file rules.
- `plan.family.milestone-names-index` [GAP] (#8513) — every open, unparked milestone's description has a `Spec: <path>` line naming its index spec, and the file exists; `sync` writes the line from the spec tree and reports a milestone it cannot resolve.
- `plan.family.combine-only-duplicates` [GAP] (#8514) — two specs are merged only when the same behaviour is written in both; the merge keeps every id, and `docs/contributor_manual/specs/_moved.yaml` maps the old path. A test refuses an id that disappears from the tree without a `_moved.yaml` row.
- `plan.spec.index-holds-steps` [GAP] (#8514) — only an index spec may carry `## Build order`, in the shape `steps.parse` reads (`#### Step N.M — title`, `Behaviours`, `Tests`, `Depends on`, `Size`); a step may cite a behaviour id of any member. The guard refuses the section in a member spec and accepts it in an index spec without a known-list entry. `_TEMPLATE.md`'s "No plan in a spec" quote and `spec_tool.py`'s brief are reworded to say so.
- `plan.spec.every-open-bullet-in-a-step` [GAP] (#8514) — in an APPROVED family, every bullet tagged [GAP], [PARTIAL] or [BROKEN] is cited by exactly one step's `Behaviours` line; the guard lists a bullet in none or in two. It runs with a baseline that only shrinks: a violation already in the baseline is counted, never refused.
- `plan.spec.template-entry` [GAP] (#8514) — a spec written by any agent enters through `_TEMPLATE.md`: `builder spec` writes the brief, the offline guards run on the file, and nothing reaches GitHub until its `Status:` reads APPROVED on `integration`.

### Issues from specs

- `plan.file.milestone-name-with-spaces` [PARTIAL] (#8554) — `steps.parse` reads the whole `> Milestone:` value, so a milestone named with several words is filed under its full name; it was `Milestone:\s*(\S+)`, which kept the first word. It still refuses a spec whose first 20 lines lack `**Status: APPROVED`. Built 2026-12-26: `steps.parse` takes the value to its end. Test: `fichero-builder/tests/test_steps_verb.py::test_a_milestone_named_with_several_words_is_filed_under_its_full_name`.
- `plan.file.steps-on-spec-landing` [PARTIAL] (#8554) — when a landing changes an APPROVED index spec or one of its members other than by tag or `(#N)` changes (the comparison `check_tool._acceptance_lines` already makes; a train's flip commit alone never triggers it, review 2026-12-26 finding 10), the loop runs `steps.run` for that family (wired at `issue_actions.py:228`): one issue per step, found again by its exact title, edited and never filed twice. No model call; one `steps` journal row per write.
- `plan.file.from-stage` [PARTIAL] (#8622; review 2026-12-26 finding 2) — an index spec whose `## Build order` carries the line `<!-- steps: file from Stage N -->` has only the steps of Stage N and later filed by `steps.run`, and a DRAFT index with that line is read for those stages only; the 29 steps of this spec (stages 17 to 24 of the Builder index) are filed that way, never by approving the whole index. Built 2026-12-26: `steps.parse` reads the line (the Builder index has it under Stage 17 and parses to 39 steps, 17.1 to 25.6); filing them on a spec landing is `plan.file.steps-on-spec-landing`. Any other heading ends the step before it, so the index's demoted history section is never read into Step 25.6. Tests: `fichero-builder/tests/test_steps_verb.py::test_a_draft_index_with_a_stage_marker_files_only_the_steps_from_that_stage`, `fichero-builder/tests/test_steps_verb.py::test_a_heading_after_the_last_step_ends_its_fields`.
- `plan.file.step-ids-permanent` [GAP] (#8622; review 2026-12-26 section B) — a step id `N.M` is permanent once its issue is filed (issues are found by exact title, `steps.py:82`): a commit that renumbers or retitles the heading of a step whose heading carries an issue number fails the lane check, naming the step. Test (owed, in `fichero-builder/tests`): `test_steps_verb.py::test_a_filed_step_renumbered_is_refused`.
- `plan.file.step-issue-is-the-owner` [GAP] (#8622) — filing a step writes its issue number into the step heading and makes it the primary `(#N)` of each bullet the step cites; the numbers a bullet carried before stay after it as secondary. The edit lands as one commit on the `build-order` lane.
- `plan.file.old-numbers-become-sub-issues` [GAP] (#8622) — the older issue numbers a step heading or its bullets name become native sub-issues of the step issue; a second run changes nothing.
- `plan.file.spec-step-label` [GAP] (#6336) — `steps.run` sets `spec-step` and `type:feature`, and no `step:N.M` label; the step id is in the title and in the body's `Step:` line.
- `plan.labels.step-read-without-label` [PARTIAL] (#6336) — `milestone.step_of` finds an issue's step from its title or its body's `Step:` line when it has no `step:N.M` label (`milestone.py:55-63` reads the label first and the others as the fallback); a test pins the fallback, and the `step:*` labels are retired only after it is green.
- `plan.file.outside-a-step` [PARTIAL] (#8513) — an issue filed any other way (`builder file`, `scripts/file_issue.sh`, a person) names a milestone on the target list or gets none; a `type:feature` issue with a milestone and no owning bullet gets `needs-spec` and sorts after the steps. A `type:bug` or `owner-bug` issue needs no bullet: it runs in a standing bug lane (`plan.read.standing-lanes`) by priority and closes on its commit's `Fixes` line plus a test that names the issue (review 2026-12-26 finding 9, row n). Test (owed, in `fichero-builder/tests`): `test_plan_reader.py::test_a_bug_with_no_bullet_is_handed_to_a_bug_lane_and_a_feature_with_none_is_held`.

### Order

- `plan.order.milestone-rank-is-github` [PARTIAL] (#8554) — the order of milestones is the `Build order: N of M` first line of each milestone's description, and nothing else; two milestones with one N, or an N missing from 1..M, is reported and the sync stops before writing.
- `plan.order.cursor-is-committed` [PARTIAL] (#8622) — the current milestone is the one `# cursor: NAME` line of `milestones.txt`, a name in the build order, moved only by a commit; `target_milestones.cursor()` is the one reader and raises on a missing, repeated, empty or unlisted name; `order.rewrite` keeps the line. Built: `target_milestones.py`; test: `fichero-builder/tests/test_order_verb.py::test_cursor_is_the_committed_line_and_one_reader_returns_it`.
- `plan.order.snapshot-generated` [BROKEN] (#8554) — `milestones.txt` is generated from those ranks by `sync` and landed through `order.save` only when it differs; its comment and `# parked:` lines are kept. Today it is stale (86 names against 89; Builder last against first).
- `plan.order.snapshot-rollback` [GAP] (#8554) — a wrong snapshot is undone by a later `builder order` restoring the previous list (the same lane and `order.save`, no new verb), and `sync` does not write the snapshot again until the ranks on GitHub change.
- `plan.order.snapshot-age-guard` [GAP] (#8554) — when the snapshot's ranks differ from GitHub's as read in the last hour, the handout writes one `plan-stale` journal row and works from the snapshot; with GitHub unreachable it does the same. It never returns an empty handout for this reason.
- `plan.order.inside-is-the-spec` [GAP] (#8613) — inside a milestone the order is: steps in the index spec's file order, made topological over `Depends on`; then issues owned by a bullet but in no step, by the bullet's file and line; then the rest by issue number.
- `plan.order.blocked-by-derived` [GAP] (#8613) — `sync` writes each step's `Depends on` as native blocked-by links between the step issues, and removes a link it wrote that the spec no longer has; a link a person added is left alone. A second run changes nothing.
- `plan.order.field-written-by-sync` [PARTIAL] (#8613) — the Project's number field Order is rank × 100000 + position inside the milestone (never the issue number); only `sync` writes it.
- `plan.order.display-field` [PARTIAL] (#8613) — the single-select "Build order" (`NN name`) is display only: `sync` writes it, no code reads it, and a re-rank edits option names in place, keeping option ids, so no item loses its value.
- `plan.order.unranked` [PARTIAL] (#8513) — an open issue with no milestone shows as "00 Unranked: needs a milestone" and is never handed out; `sync` lists them in one journal row a night.

### Handout

- `plan.read.one-reader` [GAP] (#8554) — `plan.py` (in `fichero_builder`, new) is the only code that answers "what next": `plan.next(lane)` returns one issue, or a reason there is none. `choose_next.py`, `milestone.py`, the console and the queue call it; a test fails on a second projectV2 or milestone-order read in `fichero_builder` or `scripts`.
- `plan.read.active-milestone-only` [GAP] (#8554) — a handout reads only the open issues of the active milestone (one paged call, cached 10 minutes), never the whole Project.
- `plan.read.unblocked-only` [GAP] (#8613) — an issue blocked by an open issue is never handed out.
- `plan.read.one-milestone-at-a-time` [GAP] (#8613) — the active set is the first K milestones by rank that have a ready issue, K from `[loop].milestones_at_once` (unset = 3); a lane stays in its milestone while that milestone has a ready issue (review 2026-12-26 finding 3). Test (owed, in `fichero-builder/tests`): `test_plan_reader.py::test_the_active_set_is_the_first_k_ranked_milestones_with_a_ready_issue`.
- `plan.read.standing-lanes` [GAP] (#8613; review 2026-12-26 finding 3) — the Builder milestone, owner bugs and the parked bug buckets are standing lanes with a slot quota (`[loop].standing_slots`, unset = 3 of the writer slots), not positions in the rank: they never hold a place in the active set and never block it. Test (owed, in `fichero-builder/tests`): `test_plan_reader.py::test_standing_lanes_take_their_quota_and_never_take_an_active_set_place`.
- `plan.read.never-idle-silently` [GAP] (#8554) — a milestone of the active set with open issues and none ready gives its place to the next ranked milestone with one, with one `plan-blocked` journal row naming each blocked issue and its blocker (row m: the fall-through stays inside the active set rule). Test (owed, in `fichero-builder/tests`): `test_plan_reader.py::test_a_milestone_with_none_ready_gives_its_place_and_writes_one_plan_blocked_row`.
- `plan.read.skips-held` [PARTIAL] (#8554) — an issue labelled `needs-your-test` (only the cases D3 leaves to the owner), `needs-your-decision`, or `needs-spec` (which only a `type:feature` issue carries, row n), or held by another lane's unfinished step, is not handed out.
- `plan.read.brief-stamps-the-link` [PARTIAL] (#8622) — the brief `milestone.write_briefs` writes names the step (`Step N.M` and its title), the step issue, the behaviour ids the step owes, the blockers and the place ("3 of 12 in Build order 4"), and the queue step records the issue number in `issues`. Built 2026-12-26: `milestone.context_lines` adds the line `Step N.M — title: it owes <ids>; after step X` from the spec's Build order, beside the existing place line. Not yet: the step issue's number (filed by step 19.1). Test: `fichero-builder/tests/test_milestone_verb.py::test_the_context_names_the_step_its_title_its_behaviour_ids_and_its_blockers`.
- `plan.read.queue-fed-by-plan` [GAP] (#8622; review 2026-12-26 finding 1) — when a writer slot is free, the loop asks `plan.next` and queues that step; `queue.feed` and `procs.next_milestone` go. `[loop].only` goes. `[loop].priority` becomes `[loop].override`: at most 5 entries, each with a reason and an expiry time, each a journal row; a manager `queue move` writes an override row too. Test (owed, in `fichero-builder/tests`): `test_plan_reader.py::test_a_step_that_is_neither_plan_next_nor_a_live_override_never_starts`.

### Landing

- `plan.land.commit-cites-step` [PARTIAL] (#8622) — every commit of a step carries `Part of #<step issue>`; the commit that completes a bullet carries `Behaviour: <id>`. The lane check names a step head with no `Part of` for one of the step's issues: as a warning while `plan.file.step-issue-is-the-owner` is not [OK], as a refusal after. Built 2026-12-26: the warning: before the review, `work.uncited_issues` lists the step's issues that no commit of its range names on a `Part of`, `Fixes` or `Closes` line, as one `cites-step` journal row, and the review goes on. Not yet: the refusal, once `plan.file.step-issue-is-the-owner` is [OK]. Test: `fichero-builder/tests/test_train_flip.py::test_a_step_head_with_no_part_of_line_for_one_of_its_issues_is_one_warning_and_still_reviewed`.
- `plan.land.trailers-documented` [PARTIAL] (#8622) — `AGENTS.md`, `_TEMPLATE.md`'s hygiene note and the worker brief (`brief_tool.py:186`) state the two lines in the same words; a test reads all three. Built 2026-12-26: one sentence, `brief_tool.TRAILER_LINES`, in all three (the brief's preamble stays under its 850-byte cap). Test: `fichero-builder/tests/test_brief_trailers.py::test_agents_md_the_template_and_the_brief_say_the_two_lines_in_one_wording`.
- `plan.land.behaviour-needs-a-test` [GAP] (#8622) — a commit with a `Behaviour:` trailer touches a test that names the bullet id (a `# behaviour: <id>` comment or a pytest marker, read by script), or names one on an `Already built: #N <test>` line, and the train's run includes that test green before the flip commit is written; else the lane check refuses it, or the train leaves the tag as it was (review 2026-12-26 finding 5). Test (owed, in `fichero-builder/tests`): `test_landed_verb.py::test_a_behaviour_commit_whose_test_does_not_name_the_id_is_refused`.
- `plan.land.flip-in-the-train` [PARTIAL] (#8622) — the train writes the flips itself: after its merges and before its checks, it runs `landed.mark_specs_ok(write=True)` in the candidate worktree and commits `train: flip <ids>`, so code and tags land in one push. No write touches the loop's root. `spec-ok-proposed` rows and `unfolded_proposals` go. Built 2026-12-26: the flips are amended into each step's own merge in the train's worktree (`train_flip.merge`, called by `train.git_merge`), not one `train: flip` commit, because a train lands each step by pushing that step's merge (`landed.py` `train_merge`); the merge names the ids on `Behaviour:` lines, so `untrailed_spec_flips` accepts it. Not yet: the `spec-ok-proposed` rows of a landing outside a train, and `unfolded_proposals`, still exist; a train landing finds nothing left to propose. Tests: `fichero-builder/tests/test_train_flip.py::test_each_steps_merge_carries_its_own_flips_and_the_landing_check_accepts_it`, `::test_a_step_with_no_behaviour_trailer_merges_with_no_flip`.
- `plan.land.flip-commit-last` [GAP] (#8622; review 2026-12-26 finding 10) — the train makes the flip commit last, on the candidate it pushes; a second train that finds only flip-commit changes on the new tip re-applies its own flips instead of restarting. Test (owed, in a new file in `fichero-builder/tests`): `test_train_flip.py::test_two_trains_flipping_adjacent_bullets_both_land_without_a_restart`.
- `plan.land.flip-is-the-only-flip` [PARTIAL] (#8622) — a commit that changes a bullet's tag to [OK] or [BUILT] and is not a train flip commit, and names no `Behaviour:` or `Already built:` line for that id, fails the lane check. Built 2026-12-26: `work.flip_refusals` refuses it before the review rung calls a reviewer (`work.do_review`), as the landing already did (`landed.untrailed_spec_flips`). Not yet: an `Already built:` line does not count as naming the id. Test: `fichero-builder/tests/test_train_flip.py::test_a_hand_flip_is_refused_before_the_review`.
- `plan.land.unknown-id-refused` [PARTIAL] (#8622) — a `Behaviour:` trailer naming an id no spec has fails the lane check, naming the id. Built 2026-12-26: `work.flip_refusals` names it before the review rung calls a reviewer (an id is defined by a bullet line that opens with it, in a spec at the step's head). Test: `fichero-builder/tests/test_train_flip.py::test_a_behaviour_trailer_naming_no_spec_id_is_refused_before_the_review`.

### Closing

- `plan.close.on-bullets` [PARTIAL] (#8622) — after a landing, each issue the landing cites or the step owes goes through `closure.decide`: it closes when every bullet owning it is [OK] or [BUILT], whatever numbers the commits cited; else one comment says what remains, never repeated (`closure.py:49-52`).
- `plan.close.not-done-needs-no-open-bullet` [PARTIAL] (#8622; review 2026-12-26 finding 5) — `closure.decide` with a `why` other than done or owner (duplicate, not planned, measured, release, work store) holds when an open bullet owns the issue, unless the same commit re-points that bullet's `(#N)` to the surviving issue. Built 2026-12-26: `closure.decide` holds such a close when a bullet in its `behaviours` is open ; every closer with such a `why` passes the bullets `closure.owning` reads (burn, bulk triage, `builder triage --close`, which names the open bullets in its row and reply, the work store, the perf-warning pass, `scripts/apply_triage.py` and `scripts/issue_triage.py`). `release_issues.py` is not a close: its `release` decision only lists an issue for the owner's check. The hold carries its reason (`Decision.reason`, never posted on the issue), and burn, bulk triage, `builder triage --close` and `scripts/apply_triage.py` report that reason, not "labelled needs-your-test". Tests: `fichero-builder/tests/test_closure.py::test_every_hold_says_why_and_an_open_bullet_hold_names_the_bullet_not_the_label`, `fichero-builder/tests/test_closure.py::test_a_duplicate_close_holds_while_an_open_bullet_owns_the_issue`, `fichero-builder/tests/test_triage_close.py::test_a_close_of_an_issue_an_open_bullet_owns_is_held_and_names_the_bullet`.
- `plan.close.journal-row` [PARTIAL] (#8622) — every close, hold, comment and label is one `issue-close` journal row: issue, action, bullets, sha, train. Built 2026-12-26: a landing's `landed.update_issues` writes the row for each issue it acts on, after the act. Not yet: the other closers (nightly reconcile, burn, triage, the work store). Test: `fichero-builder/tests/test_issue_close_rows.py::test_each_issue_a_landing_acts_on_is_one_issue_close_row`.
- `plan.close.parents` [GAP] (#8622) — closing a step issue closes its open sub-issues with one comment naming the step; a sub-issue owned by a bullet that is not done stays open and is listed on the step.
- `plan.close.nightly` [PARTIAL] (#8622) — a nightly pass (wired at `queue.py:2942`) runs the same decision over every open issue of the active set (`plan.read.one-milestone-at-a-time`; rows k and l) and of the standing lanes, so work that landed in pieces closes; one `issue-reconcile` row with counts, and a row per action. It is the audit's script tier: the gate's `plan.audit.closes-done` merges into it (review 2026-12-26 E2).
- `plan.close.model-proposes` [GAP] (#8622; review 2026-12-26 finding 5) — a model audit never closes an issue: it proposes `Already built: #N <test>` commits on a lane, which the normal check runs, the train flips and the closer closes; a duplicate it proposes gets one comment, and the script closes it only when `plan.close.not-done-needs-no-open-bullet` passes. Test (owed, in `fichero-builder/tests`): `test_closure.py::test_a_model_audit_finding_is_a_proposal_and_closes_nothing`.
- `plan.close.sample-check` [PARTIAL] (#8622; review 2026-12-26 finding 5) — nightly, 5 random closes from the last day are re-verified by script: the closing sha is on `origin/integration`, the named test exists and was in the last green train's run (`scripts/check_closed_issues_landed.py` does the first half); a failure reopens the issue with one comment and one journal row. Built 2026-12-26: `issue_reconcile.sample_closes`, at the end of the nightly pass, reads the last day's `issue-close` rows of a landing (which now name the tests) and checks the sha and each test file on the land branch. Not yet: whether the test was in the last green train's run. Test: `fichero-builder/tests/test_issue_close_rows.py::test_the_nightly_sample_reopens_a_close_whose_commit_or_test_is_not_on_the_land_branch`.
- `plan.close.milestone` [PARTIAL] (#8414) — a milestone closes when `closure.milestone_done` is true: no open issue, no unfinished bullet in the family, no unfiled step; `sync` closes it and re-ranks nothing.
- `plan.close.manager-test` [GAP] (#8622) — when a landing completes an issue with a user-visible surface, `closure` does not hold it for the owner: it files one `manager-test` alert naming the issue, the behaviour ids and the surface. The manager tests it on the test engine (CLI, MCP or the test app, scripted where possible through the usage harness): PASS closes the issue with the evidence (command, result); FAIL reopens it as an owner-bug step with the failure. Only an issue the manager cannot test (hardware, the owner's own data, a judgement call) gets `needs-your-test`, and those are listed once per release.
- `plan.close.batched-reads` [GAP] (#8622) — the landing reads labels and comments for all its issues in one call, not two per issue (`landed.py:369-380`).

### Status, labels, notes

- `plan.status.derived` [GAP] (#8554) — only `sync` writes the Project's Status, from facts: Spec (a bullet with no step issue), Queued (open, unstarted), Building (a lane holds it, or a landing cited it and bullets remain), Landed (closed on `integration`), Needs your test (complete, open with the label, only where the manager cannot test it: D3), Done (in a published release, or closed by the owner's tick).
- `plan.status.behaviours-count` [GAP] (#8554) — a text field "Behaviours" shows `k/n`: owning bullets done over owning bullets; an issue no bullet owns shows `-`.
- `plan.status.fields-removed` [GAP] (#8554) — the Phase field is deleted from the Project and from `_TEMPLATE.md`'s header, and the guard that requires `Phase:` goes with it (D5); the milestone rank replaces it; no code or view uses Sub-issues progress as a done signal.
- `plan.labels.closed-set` [PARTIAL] (#6336) — the labels are: `type:bug|feature|task`, `priority:P0-P3`, `spec-step`, `owner-bug`, `needs-spec`, `needs-your-test`, `needs-your-decision`, `blocked-external`, `from-user`, `filed-by-claude`, `security-waiver-approved`, and Dependabot's own. `builder triage --labels` refuses any other and reports it.
- `plan.labels.one-setter-each` [GAP] (#6336) — each label has one setter, in a table in code that a test reads: `spec-step` by `steps.run`; `needs-your-test` by `closure`, only for what the manager cannot test (D3); `needs-spec` by the sync guard; `needs-your-decision` by the queue (`queue.py:625`); `from-user`, `filed-by-claude`, `owner-bug` and `type:*` at filing; `priority:*` by the manager.
- `plan.notes.one-place-each` [GAP] (#8622) — a landing's note is one comment on each issue it cites; a ruling is a dated line in the spec's Decisions; a finding outside the step is a new issue through `builder file`; a run's detail is journal rows. A worker's loose notes file under `docs/` or `agents/` fails the one-plan guard (`issues.one-plan` (1)).

### The sync and its guard

- `plan.sync.one-writer` [GAP] (#8554) — `builder sync` is the only writer of the Project's fields, blocked-by links it derives, the snapshot, milestone `Spec:` lines and the Project's Area field (derived from the paths the issue's step touches, the rule of the train's `area_of`; no `area:*` labels, D4). It is idempotent, makes no model call, and `--dry` prints every write it would make.
- `plan.sync.when` [GAP] (#8554) — it runs hourly, nightly and on `builder sync`, never on the landing path (review 2026-12-26 finding 10); each run is one `sync` journal row with counts of reads, writes and API points spent.
- `plan.sync.off-the-landing-path` [GAP] (#8554; review 2026-12-26 finding 10) — the Project is display: no handout and no landing reads it, so a failed or slow sync never blocks a handout or a landing; the failure is its `sync` row. Test (owed, in a new file in `fichero-builder/tests`): `test_sync.py::test_a_sync_failure_blocks_no_handout_and_no_landing`.
- `plan.sync.adds-items` [GAP] (#8554) — every open issue with a milestone is an item of Project 16; `sync` adds a missing one.
- `plan.sync.rate-budget` [GAP] (#8554) — a run stops before writing when fewer than 500 API points remain, and says so in its row.
- `plan.guard.four-rules` [PARTIAL] (#8513) — one script-only check, `issue_reconcile.link_audit` extended: (1) every open unparked milestone names an existing index spec; (2) every spec names one open or parked milestone; (3) every open issue in a milestone is owned by a bullet of that family, else it is labelled `needs-spec`; (4) a done bullet has no open owned issue, and an open bullet has at least one open owned issue.
- `plan.guard.ratchet` [GAP] (#8513) — the four-rule guard keeps a baseline file that only shrinks: a new violation fails the nightly row and is filed as one issue per rule and milestone; an old one is only counted. The family rules have no baseline: they are scoped to the build cursor instead (`plan.guard.one-spec-per-topic`, ruling i).
- `plan.guard.offline-half` [GAP] (#8513) — rules (1) and (2), read against the snapshot, run in `check_spec_milestones.py` on every commit; rules (3) and (4) need GitHub and run nightly, never in the offline gate (`pipeline.not-in-gate`).

### Micro and macro review

- `plan.review.micro-per-step` [GAP] (#8622) — every step writes its tests to spec first (red), then the code, and its diff gets an independent review before it lands (the ladder's review rung); a step landing without its red-first test fails the lane check.
- `plan.review.macro-per-milestone` [GAP] (#8622) — each milestone family gets one macro review, at its done-check when its last step lands (no halfway review): one strong model reviews the diff of the family since its gate opened and its open bullets, not the whole tree, for bugs, efficiency (speed, memory, cost), gaps between spec and code, and dead code. Findings rated P0 or P1 are filed in the milestone with a test-to-spec step and block its close; the rest go to a `<milestone> follow-up` list that does not reopen it. The done-check runs once per milestone (review 2026-12-26 findings 3 and 11). Test (owed, in `fichero-builder/tests`): `test_steps_verb.py::test_the_done_check_is_generated_once_and_only_p0_p1_findings_block_the_close`.
- `plan.review.bounded` [GAP] (#8622; review 2026-12-26 finding 11) — a spec review is one strong model; a second reviewer reads only the first one's findings and the bullets it disputes. A review's input is capped at 60,000 words: a family over the cap fails its review step with "split by the consolidate step first". Test (owed, in `fichero-builder/tests`): `test_steps_verb.py::test_a_review_over_the_word_cap_is_refused_naming_the_consolidate_step`.
- `plan.review.reviewer-fallback` [GAP] (#8622; review 2026-12-26 finding 11) — when the second reviewer is out of allowance, the review proceeds with one and its row says so; it never waits. Test (owed, in `fichero-builder/tests`): `test_steps_verb.py::test_a_second_reviewer_out_of_allowance_is_recorded_and_never_waited_for`.
- `plan.tests.family-tests-step` [GAP] (#8622) — an index spec's Build order has an early "tests-to-spec" step that writes the end-to-end and contract tests for the whole family's behaviours; `builder steps` generates it, and the one done-check step, for every index spec, so no family can skip them (row h: generating them is new `steps.run` machinery, built by this bullet's step).

### The gate per milestone

Owner, 2026-12-26: "before starting on an area we make sure the spec is done, and then when it's done we make sure it was
done, test it and review for bugs." The gate covers the milestones at or before the build cursor (`plan.cursor.committed-line`)
and prepares the next one ahead (its combine, spec and review steps), so the cursor never waits.

- `plan.gate.order` [GAP] (#8622; owner 2026-12-26, the gate per milestone; review 2026-12-26 finding 4) — for each milestone as the cursor reaches it, `builder steps` generates its gate steps in this order: (1) combine (`plan.spec.consolidate`), (2) spec (`plan.spec.from-code`), (3) review (`plan.spec.reviewed`), (4) start audit (`plan.close.nightly` on that milestone, then `plan.close.model-proposes` for what the script could not decide), (5) tests to spec (`plan.tests.family-tests-step`), (6) build (the remaining steps, held by `plan.spec.ready-before-start`), (7) the done-check (`plan.review.done-check`); when it is clean the milestone closes and the cursor moves on. The next milestone gets (1) to (3) only. A phase with nothing to do generates no step. Test (owed, in `fichero-builder/tests`): `test_steps_verb.py::test_the_generated_gate_steps_follow_the_order`.
- `plan.spec.consolidate` [GAP] (#8622; owner 2026-12-26, the gate per milestone; review 2026-12-26 finding 4) — a milestone at or before the cursor (or the next one) whose family has a `scripts/check_spec_families.py` problem gets one consolidate step: it merges specs that write the same behaviour (`plan.family.combine-only-duplicates`: every id and tag kept, no aliases, ruling j), fixes `> Milestone:` lines and writes the index's `## Family` list. It runs before the family's review, so no milestone is built on split specs. Test (owed, in `fichero-builder/tests`): `test_steps_verb.py::test_a_family_with_guard_problems_gets_one_consolidate_step_before_its_review`.
- `plan.spec.from-code` [GAP] (#8622; owner 2026-12-26, the gate per milestone; review 2026-12-26 finding 4) — a milestone whose family has no index spec, or whose index is DRAFT, gets one spec-writer step: it writes the spec from the current code and the milestone's issues to `docs/contributor_manual/specs/_TEMPLATE.md`, each bullet tagged against code evidence (a file and line or a test). The step is generated by script; the writing is model work, judged by the review that follows and the offline guards. Test (owed, in `fichero-builder/tests`): `test_steps_verb.py::test_a_milestone_with_no_index_spec_gets_a_spec_writer_step`.
- `plan.spec.reviewed` [GAP] (#8622; owner 2026-12-26, the gate per milestone; review 2026-12-26 finding 4) — a written or revised index spec gets one review step after it, bounded as `plan.review.bounded` (one strong model; a second reads only the first's findings and disputed bullets; `plan.review.reviewer-fallback` when it is out). Findings are folded in and the manager sets `Status: APPROVED`. Test (owed, in `fichero-builder/tests`): `test_steps_verb.py::test_a_written_spec_gets_one_review_step_after_it`.
- `plan.spec.ready-before-start` [GAP] (#8622; owner 2026-12-26, the gate per milestone; review 2026-12-26 finding 4) — `plan.next` hands out no build step of a milestone until its index spec is APPROVED and its review step has landed; such a milestone shows "waiting for its spec" in `builder status` and writes one `plan-blocked` row, and the active set (`plan.read.one-milestone-at-a-time`) passes over it. Test (owed, in `fichero-builder/tests`): `test_plan_reader.py::test_a_build_step_of_a_milestone_not_ready_is_not_handed_out`.
- `plan.gate.grandfathered` [GAP] (#8622; review 2026-12-26 finding 2) — a milestone that already has landed build steps when the gate lands is not held by `plan.spec.ready-before-start`: it gets the done-check only. Builder is the first such milestone, so the gate's own steps (and this spec's) are never held by the gate. Test (owed, in `fichero-builder/tests`): `test_plan_reader.py::test_a_grandfathered_milestone_is_not_held_by_ready_before_start`.
- `plan.review.done-check` [GAP] (#8622; owner 2026-12-26, the gate per milestone; review 2026-12-26 finding 4) — when a milestone's last build step lands, `builder steps` generates, once (`plan.review.macro-per-milestone`), in order: (a) the audit, script first (every bullet against its named test and the last green train's run; tags flip only through `plan.land.flip-in-the-train`), a model only for what the script could not decide (`plan.close.model-proposes`); (b) the family tests-to-spec run; (c) the macro review; (d) a `manager-test` alert per visible behaviour (`plan.close.manager-test`). Findings become issues with test-to-spec steps in the milestone. Test (owed, in `fichero-builder/tests`): `test_steps_verb.py::test_the_last_build_step_landing_yields_the_four_done_check_steps_once`.

### One-off cleanup

- `plan.cleanup.milestone-lines` [GAP] (#8513) — no spec has a missing, prose or unknown `> Milestone:` value (2026-12-25: 16 missing, 54 values that are not open milestones). No one-off mass cleanup (review 2026-12-26 E1): each family is fixed by its consolidate step when the build cursor reaches it, and the guard's report lines for later milestones are the list of what is left.
- `plan.cleanup.index-specs` [GAP] (#8513) — every open unparked milestone has one index spec with a `## Family` section and a `Spec:` line naming it (2026-12-25: 22 name none, 9 name a missing file). As `plan.cleanup.milestone-lines`: done per family by its consolidate step when the build cursor reaches it, never by a mass script (review 2026-12-26 E1).
- `plan.cleanup.labels-retired` [GAP] (#6336) — `spec:*` (30), `phase:*` (9), `step:*` (124), `landed`, `owner-verify` and `no-milestone` are deleted, `awaiting-owner` is folded into `needs-your-decision`, and `status:blocked` is renamed `blocked-external`; the script has a dry run, writes a journal row per label, and keeps a file from which `--undo` restores each issue's labels.
- `plan.cleanup.builder-milestone` [GAP] (#8554) — after the triage of the Builder milestone (147 open on 2026-12-25), each of its open issues is owned by a bullet of the Builder family or labelled `needs-spec`, and each one whose owning bullets are all done is closed through `closure.decide`. The reconcile dry run comes first, then a `burn-Builder` lane on the triage role for what it leaves, then `builder milestone` for placement.

## What this spec amends

Ids in `harness/building-fichero-locally.md`; none is renamed or deleted.
- Amends `issues.one-template`: its "no Build order or Stage section" clause is replaced by `plan.spec.index-holds-steps`.
- Amends `issues.one-plan` (3): the known-list count of step sections gives way to "index spec only".
- Amends `issues.pick-order-step-bug-priority`: replaced by `plan.order.inside-is-the-spec`.
- Amends `issues.build-order-file-orders-milestones`: kept; `plan.order.snapshot-generated` says who writes the file.
- Amends `issues.milestone-is-the-spec`: widened from one spec to a family (`plan.family.*`).
- Amends `issues.label-set-is-closed`: its table is replaced by `plan.labels.closed-set`.
- Amends `issues.harness-closes-after-integration`: the `landed` label gives way to Status (`plan.status.derived`).
- Amends `local.close.one-decision`: unchanged; `plan.land.flip-in-the-train` supplies the tags it reads.
- Amends `dev-workflows.tool.steps`: gains `plan.file.step-issue-is-the-owner` and `plan.file.spec-step-label`.
- Amends `pipeline.check.rule-c`, `-e`, `-f`, `-g`: folded into `plan.guard.four-rules`; `scripts/spec_pipeline.py check` then calls it.
- Amends `pipeline.queue.deterministic-order`: its `MILESTONE_PRIORITY` seed is superseded by `plan.order.milestone-rank-is-github`.

## Decisions

- 2026-12-23 owner: one plan, the GitHub Project "Fichero 1.0"; about one milestone per spec; decisions inside specs; the builder reads it by API; one code path (`plan.read.one-reader`, `plan.sync.one-writer`).
- 2026-12-25 owner: "it's good for things to be built in order, but also properly closed" (`plan.order.inside-is-the-spec`, `plan.close.on-bullets`).
- 2026-12-25 owner: "when I looked at source model, it looked like a lot more were done than are done" (`plan.status.behaviours-count`, `plan.land.flip-is-the-only-flip`).
- 2026-12-25 owner: "labels were being used and are worth using again" (`plan.labels.closed-set`).
- 2026-12-25 owner: specs "automatically added to the Project properly, not wasting tokens, then the project to follow the spec/GitHub, and then things to close when they are done" (`plan.file.steps-on-spec-landing`, `plan.sync.one-writer`).
- 2026-12-25 owner: "make sure specs are getting connected and combined and are tied to the issues and milestones" (`plan.family.*`, `plan.guard.four-rules`).
- 2026-12-25 owner: blocked-by order inside milestones; "it's best to be focused" (#8613; `plan.order.blocked-by-derived`, `plan.read.one-milestone-at-a-time`).
- 2026-12-25 owner: the Builder milestone is build order 1 (`plan.order.milestone-rank-is-github`, `plan.cleanup.builder-milestone`).
- 2026-12-25 owner: "the whole point of builder is that it's deterministic ... when something's done, it's filed, notes kept in the right place" (`plan.notes.one-place-each`).
- 2026-12-21 owner, master plan answer 14: only the owner's tick closes `needs-your-test` (`plan.read.skips-held`; the close is the `why == "owner"` branch, `closure.py:53-54`; every other `why` holds at `closure.py:42-43`). Narrowed by D3 below to what the manager cannot test.
- 2026-12-25 manager: the steps live in the Builder index spec; a member spec carries none (`plan.spec.index-holds-steps`).
- 2026-12-25 manager: the `Phase:` header stayed until the owner ruled; D5 below removes it.
- 2026-12-25 manager (owner-delegated): step sections return to index specs, reversing the 12-23 template clause (`plan.spec.index-holds-steps`); see D1.

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | n | | |
| Availability (Swift) | n | | |
| Backend (pytest) | y | the family guard, offline half | `fichero-server/tests/unit/scripts/test_check_spec_milestones.py` |
| Backend (pytest) | y | sync, order, handout, against a fake store | `test_sync.py` (new, in fichero-builder/tests), `test_plan_reader.py` (new) |
| Backend (pytest) | y | flip in the train, citation checks, closing | `test_train_flip.py` (new, in fichero-builder/tests), `test_brief_trailers.py` (new), `test_landed_verb.py`, `test_closure.py` |
| Backend (pytest) | y | the four-rule guard and its ratchet | `test_link_audit.py` (new, in fichero-builder/tests) |
| MCP | n | | |
| CLI | y | `builder sync --dry`, `builder steps` | `test_sync.py` (new, in fichero-builder/tests), `test_steps_verb.py`, `test_milestone_verb.py`, `test_order_verb.py` |
| Click-around (XCUITest, Mac) | n | | |
| iPhone (iOS) | n | | |
| iPad | n | | |
| Load (#4634) | y | one sync over 3,000 fake items stays under its API budget | `test_sync.py` (new, in fichero-builder/tests) |

New files: `test_sync.py`, `test_plan_reader.py`, `test_train_flip.py`, `test_link_audit.py`, `test_triage_tool.py` and `test_brief_trailers.py`; the others exist. Every test runs against a fake `gh` (the `WorkStore` seam, `work_store.py:18-26`); none needs the network.

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual + screenshot | n | |
| Contributor | developer docs | y | `docs/contributor_manual/how-fichero-is-built.md` + this spec |
| AI / agent | the worker brief and `AGENTS.md` (the two trailer lines) | y | `fichero_builder/brief_tool.py`, `AGENTS.md` |
| Scripter | CLI `--help` | y | `fichero_builder/__main__.py` (`sync`, `steps`) |
| Reference | capability/endpoint reference | n | |

## Preview harness (fast visual verification + doc screenshots)

None: no screen. The console's Milestones view is `builder-console`'s; it reads `plan.py` once that exists.

## Accessibility identifiers (required for the click-around leg)

None: no control.

## What the person sees

- **Where it opens:** nothing in the app. The maintainer reads the GitHub Project (views grouped by build order, with Status and Behaviours) and the issue comments; the builder's status pane shows the same rows.
- **Empty:** a milestone with no open issue shows no rows; an issue with nothing left is closed, not commented.
- **Loading:** an issue whose step is dispatched shows its step as running; a step that has not started is a wait, never a red.
- **Error:** a failed close or comment is counted as an error in the nightly summary and named in the journal, never silently dropped.
- **Acceptance:** a spec line goes from issue to Project to landing to a line marked built to a closed issue, with each action named in the nightly summary; pinned by `test_spec_to_close.py`.

## UX completeness (required on EVERY surface)

Not a user-facing surface. What the owner sees is the GitHub Project: the views group by "Build order", sort by Order, and
show Status and Behaviours.

| Control (a11y id) | Label | Tooltip/help text | Localized key | Verified by |
|---|---|---|---|---|
| none | | | | |

## Decisions (manager, 2026-12-25, owner-delegated)

The owner delegated the open questions that night ("make the right decisions"). They replace the Open questions this spec was drafted with.

- D1 Step order: only a milestone's INDEX spec holds a `## Build order`; member specs never do. The one-plan guard allows exactly one Build order per milestone family, in its index spec.
- D2 Families: a milestone owns one spec family with one index spec whose stem is the milestone slug, or which the milestone's `Spec:` line names (amended 2026-12-26, ruling f). Specs are merged only where two describe the same behaviours. No mass merge.
- D3 Testing a visible change (owner ruling 12-25 night, replaces the old needs-your-test hold: "I test by using the app, so I won't go close it; you test it yourself where you can; builder should tell you to test"): when a landing completes an issue with a user-visible surface, the closer does NOT hold it for the owner. It files a `manager-test` alert naming the issue, the behaviour ids and the surface. The manager tests it on the test engine through the CLI, MCP or the test app (scripted where possible, reusing the usage harness). PASS closes the issue with the evidence (command, result). FAIL reopens it as an owner-bug step with the failure. Only issues the manager cannot test (hardware, the owner's own data, judgement calls) get needs-your-test, and they are listed once per release. The needs-your-test label stops being the default hold for visible changes (`plan.close.manager-test`).
- D4 Area: a Project field only, derived by the sync from the paths the issue's step touches (the same rule as the train's `area_of`). No `area:*` labels.
- D5 Phase: removed from `_TEMPLATE.md`'s header and from the Project. The milestone rank replaces it. The template and the guard that requires it change in the same step as the template rewording (step 17.1).
- D6 Steps: this spec's steps live in the Builder index spec (`harness/building-fichero-locally.md`), stages 17 to 23 of its Build order.
- D7 Micro and macro (owner ruling 12-25 night): every milestone family runs two levels of testing and review.
  - MICRO, per step: the step writes its tests to spec first (red), then code; an independent review of the step's diff before landing (already the ladder's review rung).
  - MACRO, per milestone: (a) a "tests-to-spec" step early in the index spec's Build order that writes the end-to-end and contract tests for the whole family's behaviours; and (b) a "macro review" step when the last step lands, and also once at the halfway point. Two different strong models (one Fable-class, one Antigravity or Codex) each review the whole spec family against the code for bugs, efficiency (speed, memory, cost), gaps between spec and code, and dead code. Each finding is filed as an issue in the same milestone with a test-to-spec step. The milestone isn't complete until both macro reviews' findings are closed or ruled.
  - Bullets: `plan.review.micro-per-step`, `plan.review.macro-per-milestone`, `plan.tests.family-tests-step`. The macro steps are generated by `builder steps` for every index spec, so no family can skip them.
  - Amended 2026-12-26 (review finding 11): no halfway macro review; one macro review at the done-check, one strong model on the family's diff, a second reader only on disputes, findings P0/P1 block the close and the rest go to a follow-up list (`plan.review.macro-per-milestone`, `plan.review.bounded`, `plan.review.reviewer-fallback`).

## Decisions (manager, 2026-12-26, adopting the pipeline review)

The manager adopted the review of this spec and the builder process (2026-12-26): its contradiction table, its changes
before landing and its section F. Finding 16 (`milestones.txt` as the truth) waits for the owner; until then GitHub's
rank is the order and `milestones.txt` is the generated snapshot, with the cursor as one committed line in it
(`plan.cursor.committed-line`). The rulings, by row of the review's table:

- a, b: slips in the landing brief, not in this spec (5 open questions, now replaced by D1-D7; the guard step is 17.1).
- c: D3 stands; `needs-your-test` is only what the manager cannot test (`plan.read.skips-held`, `plan.close.manager-test`).
- d: no `area:*` labels; Area is a Project field the sync derives (`plan.sync.one-writer`, D4).
- e: `Phase:` goes in step 17.1, with its guard, in the same commit (D5).
- f: an index spec is found by its stem or by the milestone's `Spec:` line (`plan.family.one-index-spec`, D2).
- g, h: the review bullets sit in steps 17.4 and 24.2; generating the done-check step is new `steps.run` machinery, built there.
- i: one guard per rule: the family rules live in `scripts/check_spec_families.py`, scoped to the build cursor, with no
  baseline; `check_spec_milestones.py` keeps the milestone-line and plan-file rules. The one-off mass cleanup goes
  (`plan.cleanup.milestone-lines`, `plan.cleanup.index-specs`).
- j: two specs merge only when the same behaviour is written in both; every id is kept, with no aliases
  (`plan.family.combine-only-duplicates`).
- k, l: the audit and the nightly pass cover the active set and the standing lanes (`plan.close.nightly`).
- m: a milestone of the active set with none ready gives its place to the next (`plan.read.never-idle-silently`).
- n: `needs-spec` holds only `type:feature` issues; bugs run in standing bug lanes (`plan.file.outside-a-step`,
  `plan.read.standing-lanes`).
- The gate (owner 2026-12-26) is built as steps G1 to G6, stage 25 of the Builder index, never as one step (finding 4);
  its family guard is report-only for 48 hours, then strict (`plan.guard.one-spec-per-topic`). `plan.audit.closes-done`
  of the gate brief is not a bullet of its own: its script tier is `plan.close.nightly` and its model tier
  `plan.close.model-proposes` (review E2), so a model never closes. The daily audit covers the active set (rows k, l).
