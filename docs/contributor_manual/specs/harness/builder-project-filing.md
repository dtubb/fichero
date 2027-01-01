# Builder project filing: one canonical way to set up and file a research or corpus project — Design Spec (#9479)

> Milestone: Builder
> Phase: 1
> Manual: docs/contributor_manual/builder-projects-guide.md
> Spec: building-fichero-locally.md (the one harness spec). This file extends `plan.projects.*` and `plan.repos.*` there
> and the intake plan in builder-intake.md; it does not repeat them. Part of #9435 (shared guide) and #9352 (multi-repo).
> **Status: DRAFT — written 2026-12-31 from the owner's ruling of 12-31.** Tags as in the harness spec: [OK] built and
> tested by name · [PARTIAL] exists, not wired · [GAP] not built.

## Intent

The owner, 2026-12-31: one canonical place and one approach for all research and corpus projects, simple enough that Builder
runs it with Haiku models. Today the manager sets a project up with a zsh script that lives outside the repository
(`new-research-project <slug> "<Proper Name>" "<desc>" [corpus]`) and files stray folders by hand.

What the owner observes when this is done: `builder project new` makes the repository, Project, checkout, milestones and
starter issues the same way every time, and `builder project file <path>` moves a stray folder to its place, with no copy
left behind. A model only names what the folder is and writes the report; it never chooses a path, a milestone or what to delete.

## The convention (decided, owner 2026-12-31)

- Disk: everything is on the Fichero Lab disk. `Projects/<slug>/` is the git checkout, with `vault/` (notes) and `results/`
  (committed, publishable). `Libraries/<Proper Name>.fichero`. `Sources/<Proper Name>/`. Very large source sets stay on their
  home machine and are reached over SMB.
- One slug = the GitHub repository = the Project title, lowercase. The library and the sources use the proper capitalised
  name, never a person's name.
- No duplicates: copy, verify (file count plus checksum), then move the original to its volume's Trash. Old junk goes to the
  Trash. The owner empties the Trash; Builder never empties it.
- Milestones. Research projects: 01 Setup, 02 Read, 03 Organise, 04 Knowledge graph, 05 Research, 06 Publish. Corpus projects
  (group > language > set): 01 Setup, 02 Literature, 03 Read, 04 Models (fine-tune), 05 Knowledge graph (per-language kinds
  and calendars), 06 Publish.
- Project rank across Projects is the multi-repo order of #9352.

## What exists (read, not guessed)

- The manager's zsh script `new-research-project`, not in the repository: creates the private repository; copies the template
  Project (fields and views) and links it; clones into `Fichero Lab/Projects/<slug>`; writes README, `.gitignore` and `vault/`;
  creates the six milestones; creates one starter issue per milestone and adds each to the Project. It is idempotent.
- `fichero-builder/fichero_builder/file_tool.py` (files one issue by exact title, idempotent) and project_sync.py (writes
  Project item fields). Both reach GitHub through the builder's existing client; the new code reuses that client and adds no
  second one.

## Behaviours

### The GitHub side (`builder project new`)

- `project.new.github-behind-an-interface` [GAP] (#9479) — the code that creates a repository, copies the template Project,
  creates a milestone or an issue, and adds an item to a Project goes through one interface (`ProjectHost`) whose real
  implementation calls the GitHub API and whose test implementation is an in-memory fake. No test reaches the network.
  The interface is a thin wrapper over the builder's existing GitHub client, not a second client.
- `project.new.creates-everything` [GAP] (#9479) — `builder project new <slug> "<Proper Name>" "<desc>" [--corpus]` creates the
  private repository `<slug>`, copies the template Project and links it, clones into `Projects/<slug>`, writes README,
  `.gitignore`, `vault/` and `results/`, creates the six milestones of its kind, and creates one starter issue per milestone
  added to the Project. It prints one line per action: created, found, or refused (why).
- `project.new.idempotent` [GAP] (#9479) — a second run with the same arguments creates nothing and prints `found` for every
  action; a run after a partial failure completes only the missing parts. Matching is by exact slug, milestone title and
  issue title.
- `project.new.refuses-bad-names` [GAP] (#9479) — a slug that is not lower case letters, digits and hyphens, or a proper name
  that is empty or appears in the list of person names, is refused before anything is created. ponytail: the list is a plain
  file; a model-free check of "is a person" does not exist.
- `project.new.milestones-by-kind` [GAP] (#9479) — the milestone titles of the two kinds are data in one table in Builder,
  numbered `01` to `06` as in the convention above, and a test pins both lists.
- `project.new.rank` [GAP] (#9479) — the new project gets its rank among the Projects from the order of #9352; no model
  chooses it.

### Filing a stray folder (`builder project file`)

- `project.file.haiku-only-classifies` [GAP] (#9479) — `builder project file <path>` asks a model one question with a fixed
  answer set: `real work`, `test junk` or `duplicate of <existing path>`, plus a proper name, and then writes a report. The
  destination, the copy, the verify and the trash are computed by code from the answer. A model answer outside the set is
  refused, not guessed. The classifier sits behind an interface so tests use a fake.
- `project.file.destination-is-computed` [GAP] (#9479) — the destination follows the convention: a checkout to
  `Projects/<slug>/`, a library to `Libraries/<Proper Name>.fichero`, sources to `Sources/<Proper Name>/`. A source set marked
  very large is left on its home machine and recorded in the report.
- `project.file.copy-verify-trash` [GAP] (#9479) — a move is copy, then verify (file count and a checksum of every file),
  then the original goes to its volume's Trash. Nothing else removes anything. Builder never deletes and never empties the Trash.
- `project.file.verify-refuses-on-any-mismatch` [GAP] (#9479) — the verify step compares the copy with the original and
  refuses on any difference: a missing file, an extra file, a different count, a different checksum, an unreadable file. On
  refusal the original stays and the copy is reported, not removed.
- `project.file.junk-goes-to-trash` [GAP] (#9479) — a folder classified `test junk` goes to the Trash whole and is listed in
  the report; a `duplicate` goes to the Trash only after the same verify against the kept copy passes.
- `project.file.dry-run` [GAP] (#9479) — `--dry-run` prints the same lines and changes nothing; a second real run on a filed
  folder finds nothing to do.

### Every project step (owner addition, 2026-12-31)

- `project.step.literature-ideas-cited` [GAP] (#9479) — a project worker queries the HTR literature library (Fichero
  knowledge-graph and vector search, plus Bookends) for ideas and cites what it used in the vault note, with the source
  key. The step brief carries the library and the search route; a vault note that claims an idea without a citation fails
  the step's check.
- `project.step.bugs-through-intake` [GAP] (#9479) — a worker files each bug it meets as a finding for `builder intake`
  (#9351) at the moment it meets it. It keeps no local list of bugs. The step brief carries the findings path.

## Decisions

- 2026-12-31 owner: one canonical place and approach for research and corpus projects, run by Haiku-class models
  (`project.file.haiku-only-classifies`).
- 2026-12-31 owner: the convention above (disk, naming, no duplicates, milestones) is decided.
- 2026-12-31 owner: project workers use the HTR literature library and file bugs through intake.

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Python) | y | names, milestone tables, destination, verify | test_project_file.py, test_project_new.py (in fichero-builder/tests) |
| CLI | y | `builder project new` and `file` lines, `--dry-run`, a second run | same |
| Backend, MCP, Swift, UI | n | the builder has none of these | — |

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| Contributor | developer docs | y | `docs/contributor_manual/builder-projects-guide.md` and this spec |
| Scripter | CLI `--help` | y | `builder project --help` |

## Open questions

- Where does the list of person names for `project.new.refuses-bad-names` live, and who keeps it? Recommended: a file in
  the owner's projects folder, read by the command.

## Plan steps

Each step is a test first, then the code. Nothing here is built.

#### Step 1.1 — The host interface and the fake
- Files: project_host.py (in fichero_builder) (new), test_project_new.py (in fichero-builder/tests) (new)
- Done when: test_project_new.py::test_the_fake_host_records_every_call, ::test_no_test_reaches_the_network
- Behaviours: `project.new.github-behind-an-interface`

#### Step 1.2 — `builder project new`
- Files: project_new.py (in fichero_builder) (new), __main__.py (in fichero_builder), test_project_new.py (in fichero-builder/tests)
- After: Step 1.1
- Done when: test_project_new.py::test_new_creates_repo_project_milestones_and_starter_issues, ::test_a_second_run_creates_nothing, ::test_a_partial_failure_is_completed, ::test_a_bad_slug_is_refused_before_anything_is_created, ::test_both_milestone_lists_are_pinned
- Behaviours: `project.new.creates-everything`, `project.new.idempotent`, `project.new.refuses-bad-names`, `project.new.milestones-by-kind`, `project.new.rank`

#### Step 2.1 — The verify step
- Files: project_file.py (in fichero_builder) (new), test_project_file.py (in fichero-builder/tests) (new)
- Done when: test_project_file.py::test_verify_refuses_a_missing_extra_or_changed_file, ::test_a_refused_verify_leaves_the_original, ::test_nothing_is_removed_except_to_the_trash
- Behaviours: `project.file.copy-verify-trash`, `project.file.verify-refuses-on-any-mismatch`

#### Step 2.2 — `builder project file`
- Files: project_file.py (in fichero_builder), __main__.py (in fichero_builder), test_project_file.py (in fichero-builder/tests)
- After: Step 2.1
- Done when: test_project_file.py::test_the_destination_follows_the_convention, ::test_a_model_answer_outside_the_set_is_refused, ::test_junk_and_duplicates_go_to_the_trash_after_verify, ::test_dry_run_changes_nothing, ::test_a_very_large_source_set_stays_home
- Behaviours: `project.file.haiku-only-classifies`, `project.file.destination-is-computed`, `project.file.junk-goes-to-trash`, `project.file.dry-run`

#### Step 3.1 — Worker briefs for project steps
- Files: brief_tool.py (in fichero_builder), test_project_new.py (in fichero-builder/tests)
- After: Step 1.2, builder-intake.md Step 4.2
- Done when: test_project_new.py::test_a_project_brief_names_the_literature_route_and_the_findings_path, ::test_a_vault_idea_without_a_citation_fails
- Behaviours: `project.step.literature-ideas-cited`, `project.step.bugs-through-intake`
