# Builder intake: workers write findings, one deterministic command files them — Design Spec (#9351)

> Milestone: Builder
> Phase: 1
> Manual: docs/contributor_manual/builder-projects-guide.md
> Spec: building-fichero-locally.md (the one harness spec). This file is the plan for the one bug intake; it extends
> `plan.projects.*` and `plan.repos.cross-repo-finding-lands-in-the-right-repo` there and does not repeat them.
> **Status: DRAFT — written 2026-12-31 from the owner's rulings of 12-30 and 12-31 on #9351, read against the code in
> `fichero-builder/fichero_builder/` (`file_tool.py`, `target_milestones.py`, `issue_reconcile.py`, `closure.py`,
> `project_sync.py`) and `scripts/file_issue.sh`.** Tags as in the harness spec: [OK] built and tested by name ·
> [PARTIAL] exists, not wired · [GAP] not built.

## Intent

Workers (the app tester, nightly UI, performance and profiling jobs, the logs sweep, reviews, the Fichero model lane, the
research workers) find bugs as they go. A worker is jailed: it has no `gh` and no GitHub token. Today the manager files
what a worker reports, by hand and with judgement, so the milestone, the spec link and the place in the build order vary
from one issue to the next. The owner, 2026-12-30: "We want to get them properly milestoned and in build order, the proper
way. We want that deterministic too." The owner, 2026-12-31: workers file through Builder, not through the manager by
hand; intake covers the research Projects too.

What the owner observes when this is done: a worker writes a JSON finding and goes on. `builder intake` reads the findings,
and the same finding gives the same issue, milestone, spec, wave and blocked-by every time. A repeat is a comment on the
first issue. Nobody chooses a milestone.

## What exists (read, not guessed)

- `builder file` (`file_tool.run`): files one issue by exact title in a milestone that is on the target list; idempotent.
  `file_tool.file_simplify` and `file_tool.file_milestone_review` already file review findings with the label
  `filed-by-claude` and comment on an open issue of the same title.
- `scripts/file_issue.sh`: a keyword router from title and body to a milestone, for the manager.
- `target_milestones`: the one reader of `milestones.txt`, the build order of milestones.
- `issue_reconcile` and `closure.owning`: a spec bullet owns an issue through the `(#N)` after its status tag.
- `project_sync` (#9319): writes Build order, Order, Wave, Step and Status of Project items from the spec and the queue.
- `app_tester` builds the owner-bugs issue (steps, expected against seen, screenshot, spec bullet) and skips an open
  issue of the same title.

Four ways to file, four rules for the milestone. The plan below keeps the working parts and removes the rest.

## Behaviours

### The finding

- `intake.finding.schema` [OK] (#9351) — a finding is one JSON file in the step's findings directory. Required: `title`,
  `what_happened`, `steps_to_reproduce` (a list), `expected`, `actual`, `severity` (`P0` to `P3`), `source` (lane and the
  commit tested). Optional: `evidence` (paths inside the findings directory), `files` (repository paths), `behaviour` (a spec
  behaviour id), `test` (a failing test id), `stack` (the top frames), `repo` (default the Fichero repository). A missing
  required field, an unknown field, an unknown severity or an evidence path outside the directory refuses that finding
  by name; the others in the directory are still read. Built: `fichero-builder/fichero_builder/intake.py`, `fichero-builder/tests/test_intake.py::test_a_finding_missing_a_field_is_refused_by_name`.
- `intake.finding.research-bugs-md` [OK] (#9351) — a research worker's `fichero-bugs.md` is read as findings too: one
  finding per `##` heading (the generic title), with `Tool:`, `What happened:` and `Expected:` lines. It maps to the
  schema above with `repo` = the Fichero repository and no `files`; a section missing a line is refused by name. Built: `fichero-builder/tests/test_intake.py::test_research_bugs_md_sections_become_findings`.
- `intake.finding.workers-write-only-findings` [PARTIAL] (#9351) — the worker brief and the jail say a worker writes a finding and
  never an issue. `builder brief` carries the findings path and the schema for every lane that may find bugs. Built: (#9351, Step 4.2 part)
  `brief_tool.findings_note` renders the path and the schema, test `fichero-builder/tests/test_intake.py::test_the_brief_names_the_findings_path_and_schema`.
  Owed: the brief calls it for each bug-finding lane, and the jail text (Step 4.2 and the brief wiring).

### Dedup

- `intake.dedup.same-title-or-signature` [OK] (#9351) — two findings are one when their normalised titles are equal
  (lower case, runs of spaces and punctuation collapsed, a leading `fix:` or `bug:` dropped) or their signatures are equal
  (the `test` id, else a hash of the first five `stack` frames with line numbers dropped and paths cut to their last two components). The
  match is made against the open and the closed issues of the repository, and against findings of the same run. Built: `fichero-builder/tests/test_intake.py::test_the_same_stack_signature_is_one_issue`.
- `intake.dedup.comment-never-second-issue` [OK] (#9351) — a match on an open issue adds one comment: the count of
  sightings so far, the source and commit, and the latest evidence paths. A match on a closed issue reopens it only when
  the commit tested is newer than the commit that closed it; else it is a comment. A second issue is never filed for a
  match. The same finding read twice adds no second comment (the comment carries the finding's id, a hash of its fields). Built: `fichero-builder/tests/test_intake.py::test_a_duplicate_title_becomes_a_comment_with_a_count`.

### Spec, milestone, order

- `intake.spec.from-behaviour-or-files` [OK] (#9351) — the owning spec is found, in this order: the `behaviour` id (the spec
  file that defines it); else the spec whose `Files:` or area paths contain the most of the finding's `files` (ties: the
  spec with the lower build order, then the path); else **spec absent**. The same input gives the same spec. Built: `intake.place`, test `fichero-builder/tests/test_intake.py::test_a_behaviour_id_gives_its_spec_and_milestone`, `::test_a_finding_with_only_a_file_path_maps_to_the_owning_spec`.
- `intake.spec.absent-files-a-spec-writer-step` [PARTIAL] (#9351) — spec absent files the bug and one spec-writer step beside it
  (test to spec; write the spec when none exists), as the owner-bugs route already does; the bug is blocked by it. Built: `intake.place` returns `spec_writer_step` (test `fichero-builder/tests/test_intake.py::test_no_spec_files_a_spec_writer_step`). Owed: the filer files the step and the blocked-by.
- `intake.milestone.from-spec-never-free` [OK] (#9351) — the milestone is the owning spec's `> Milestone:`; with no spec, the
  milestone that owns the area of the finding's files (the family of that area in `milestones.txt`); with neither, the
  finding is refused and listed as unplaced (an alert), never filed in a guessed milestone. A milestone not on the target
  list is refused, as `builder file` refuses it. Built: `intake.place`, test `fichero-builder/tests/test_intake.py::test_an_unplaceable_finding_is_refused_not_guessed`. The no-spec area fallback covers the builder area only.
- `intake.order.bug-step-in-the-spec-build-order` [PARTIAL] (#9351) — the issue joins the spec's plan as a bug step (a sub-issue
  of the spec's parent issue) in the milestone's current wave, or its next wave when the current one is running. A bug that
  blocks a step in flight (the failing test or file is in that step's `Files:` or `Done when:`) takes that step's wave and
  is set as that step's blocked-by. Order, Wave and Step are written by project sync (#9319), never by intake.
  Built: (#9351, Step 2.2) `intake.place_bug`, tests `fichero-builder/tests/test_intake.py::test_a_bug_joins_the_current_or_next_wave`
  and `::test_a_bug_blocking_a_step_in_flight_takes_its_wave_and_blocks_it`. Owed: the feed from the resolved plan (Step 2.1).
- `intake.order.severity-orders-inside-the-wave` [PARTIAL] (#9351) — inside a wave, bugs sort by severity, then by the number of
  sightings, then by issue number. Built: (#9351, Step 2.2) `intake.sort_in_wave`, test
  `fichero-builder/tests/test_intake.py::test_bugs_sort_by_severity_inside_a_wave`. Owed: the feed from the resolved plan (Step 2.1).

### Labels and the public repository

- `intake.labels.type-area-severity-source` [PARTIAL] (#9351) — each issue carries `type:bug`, the area label of the spec,
  `severity:P0..P3`, and `filed-by-claude`; the body records the source lane, the commit tested and the finding id.
  The labels exist before use (`steps.ensure_labels`). Built: (#9351, Step 3.1) `intake.issue_labels` and `intake.issue_body`,
  test `fichero-builder/tests/test_intake.py::test_the_issue_carries_type_area_severity_and_source`. Owed: the filer calls them
  and ensures the labels (Step 4.1).
- `intake.scrub.public-repo-refuses-private` [PARTIAL] (#9351) — before any write to the public repository the title, body,
  steps and evidence names are scanned; a private repository name, an absolute home path, a token-shaped string or a path
  into a private library is refused naming the field. A finding with `repo` = a private repository is never copied to
  the public one in its own words: the generic form (title, tool, what happened, expected) is filed, as the Projects guide
  requires. Built: (#9351, Step 3.1) `intake.public_refusals` (the `land_tool` boundary patterns; a private path into a library
  is caught by its home path), `intake.public_form`; tests `fichero-builder/tests/test_intake.py::test_a_private_path_is_refused_naming_the_field`,
  `::test_a_private_repo_finding_is_filed_publicly_only_in_generic_words`. Owed: the write path calls them before any `gh` write (Step 4.1).

### One code path

- `intake.cli.builder-intake` [PARTIAL] (#9351) — `builder intake [--dry-run] [--dir DIR]` reads the findings directories, applies
  the rules above in a fixed order (sorted by finding id) and prints one line per finding: filed #N, commented #N,
  refused (why). Each action is an `intake` journal row. `--dry-run` writes nothing and prints the same lines. Running it
  twice files nothing the second time. Built: (#9351, Step 4.1) `intake.run_intake` (one run, the same lines for a dry run, a
  second run files nothing), tests `fichero-builder/tests/test_intake.py::test_a_second_run_files_nothing` and
  `::test_dry_run_prints_the_same_lines_and_writes_nothing`. Owed: the `builder intake` command and `--dir`, and the milestone,
  spec and wave (`test_builder_intake_files_fixture_findings_to_the_expected_issue_milestone_spec_and_wave`, blocked on Step 2.1).
- `intake.cli.one-path-for-every-filer` [GAP] (#9351) — the manager, the nightly jobs, `file_milestone_review`'s bugs and the
  owner-bug route all call the same intake function. `file_issue.sh --type bug` forwards to it; the keyword router for bugs is
  deleted. Owner bugs keep their owner-bugs lane and their spec-writer step; they differ only in `source`.
- `intake.cli.runs-in-the-loop` [GAP] (#9351) — the loop runs intake once a tick on the findings of finished steps, from the
  builder's side of the jail (it has `gh`), and moves read findings to `findings/filed/` with the issue number.

### Research Projects

- `intake.repos.research-findings-placed-in-their-project` [GAP] (#9351) — a finding whose `repo` is a research repository
  (recipes, the Jesuit research) is placed there by that repository's own milestones and Project: Build order, milestone,
  Order and Wave, by the same rules, read from that repository's `milestones.txt` and spec set. A Fichero bug found by a
  research worker (`fichero-bugs.md`) is filed in the Fichero repository in generic words, and the research Project item
  links back through Public issue (`plan.repos.cross-repo-finding-lands-in-the-right-repo`).

## Decisions

- 2026-12-30 owner: intake is deterministic: the same finding gives the same issue, milestone and wave (`intake.milestone.from-spec-never-free`).
- 2026-12-31 owner: workers file through Builder, not through the manager by hand; the inputs are per-step findings files and a
  research worker's `fichero-bugs.md` (`intake.finding.research-bugs-md`).
- 2026-12-31 owner: intake covers the research Projects too, placed by Build order, milestone, Order and Wave
  (`intake.repos.research-findings-placed-in-their-project`).

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Python) | y | schema, normalised title, signature, spec and milestone resolution, wave choice, scrub | `test_intake.py` (in fichero-builder/tests) |
| CLI | y | `builder intake` lines, `--dry-run`, a second run files nothing | same |
| Backend, MCP, Swift, UI | n | the builder has none of these | — |

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| Contributor | developer docs | y | `docs/contributor_manual/builder-projects-guide.md` (section 5 already names the one intake) and this spec |
| Scripter | CLI `--help` | y | `builder intake --help` |

## Open questions

- Reopening a closed issue on a newer commit (`intake.dedup.comment-never-second-issue`): reopen, or file a regression issue
  that links the closed one? Recommended: reopen, one issue per defect.

## Plan steps

Each step is a test first, then the code. Nothing here is built.

#### Step 1.1 — The finding schema and the reader
- Files: `intake.py` (in fichero_builder) (new), `test_intake.py` (new, in fichero-builder/tests), `fichero-builder/tests/fixtures/findings/`
- Done when: `test_intake.py::test_a_finding_missing_a_field_is_refused_by_name`, `::test_an_evidence_path_outside_the_directory_is_refused`, `::test_research_bugs_md_sections_become_findings`
- Behaviours: `intake.finding.schema`, `intake.finding.research-bugs-md`

#### Step 1.2 — Dedup
- Files: `intake.py` (in fichero_builder), `test_intake.py` (in fichero-builder/tests)
- After: Step 1.1
- Done when: `test_intake.py::test_a_duplicate_title_becomes_a_comment_with_a_count`, `::test_the_same_stack_signature_is_one_issue`, `::test_the_same_finding_read_twice_comments_once`
- Behaviours: `intake.dedup.same-title-or-signature`, `intake.dedup.comment-never-second-issue`

#### Step 2.1 — Spec and milestone resolution
- Files: `intake.py` (in fichero_builder), `test_intake.py` (in fichero-builder/tests)
- After: Step 1.1
- Done when: `test_intake.py::test_a_behaviour_id_gives_its_spec_and_milestone`, `::test_a_finding_with_only_a_file_path_maps_to_the_owning_spec`, `::test_no_spec_files_a_spec_writer_step`, `::test_an_unplaceable_finding_is_refused_not_guessed`
- Behaviours: `intake.spec.from-behaviour-or-files`, `intake.spec.absent-files-a-spec-writer-step`, `intake.milestone.from-spec-never-free`

#### Step 2.2 — Wave and blocked-by
- Files: `intake.py` (in fichero_builder), `test_intake.py` (in fichero-builder/tests)
- After: Step 2.1
- Done when: `test_intake.py::test_a_bug_joins_the_current_or_next_wave`, `::test_a_bug_blocking_a_step_in_flight_takes_its_wave_and_blocks_it`, `::test_bugs_sort_by_severity_inside_a_wave`
- Behaviours: `intake.order.bug-step-in-the-spec-build-order`, `intake.order.severity-orders-inside-the-wave`

#### Step 3.1 — Labels and the public-repository scrub
- Files: `intake.py` (in fichero_builder), `test_intake.py` (in fichero-builder/tests)
- After: Step 1.1
- Done when: `test_intake.py::test_the_issue_carries_type_area_severity_and_source`, `::test_a_private_path_is_refused_naming_the_field`, `::test_a_private_repo_finding_is_filed_publicly_only_in_generic_words`
- Behaviours: `intake.labels.type-area-severity-source`, `intake.scrub.public-repo-refuses-private`

#### Step 4.1 — `builder intake` and the one path
- Files: `fichero-builder/fichero_builder/__main__.py`, `intake.py` (in fichero_builder), `fichero-builder/fichero_builder/file_tool.py`, `fichero-builder/fichero_builder/app_tester.py`, `scripts/file_issue.sh`, `test_intake.py` (in fichero-builder/tests)
- After: Step 1.2, Step 2.2, Step 3.1
- Done when: `test_intake.py::test_builder_intake_files_fixture_findings_to_the_expected_issue_milestone_spec_and_wave`, `::test_a_second_run_files_nothing`, `::test_dry_run_prints_the_same_lines_and_writes_nothing`, `::test_the_owner_bug_route_and_the_review_bugs_call_intake`, `::test_file_issue_sh_bug_forwards_to_intake`
- Behaviours: `intake.cli.builder-intake`, `intake.cli.one-path-for-every-filer`, `intake.finding.workers-write-only-findings`

#### Step 4.2 — The loop runs intake
- Files: `fichero-builder/fichero_builder/queue.py`, `fichero-builder/fichero_builder/brief_tool.py`, `test_intake.py` (in fichero-builder/tests)
- After: Step 4.1
- Done when: `test_intake.py::test_the_tick_files_findings_of_finished_steps_and_moves_them`, `::test_the_brief_names_the_findings_path_and_schema`
- Behaviours: `intake.cli.runs-in-the-loop`, `intake.finding.workers-write-only-findings`

#### Step 5.1 — Research repositories
- Files: `intake.py` (in fichero_builder), `test_intake.py` (in fichero-builder/tests)
- After: Step 4.1, #9352
- Done when: `test_intake.py::test_a_research_finding_is_placed_by_its_own_repos_milestones`, `::test_a_fichero_bug_from_a_research_worker_is_filed_here_in_generic_words`
- Behaviours: `intake.repos.research-findings-placed-in-their-project`
