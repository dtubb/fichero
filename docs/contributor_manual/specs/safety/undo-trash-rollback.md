# Undo, Trash and Rollback: taking things back, as one system. Design Spec (#TBD)

> Milestone: undo-trash-rollback
> Manual: TBD. The user manual needs a "Taking things back" section, written for a researcher:
> what Command-Z takes back and what it never touches; where deleted things go, how to put them
> back, and what emptying the Trash really removes; how to see what a page or a statement used
> to say and return to it; how to take back everything one run did; and how to return a whole
> library to an earlier day.
>
> Design-led (Testing Constitution). The creative director owns this intent; tests enforce it;
> code makes them pass. **Status: DRAFT, first pass, 2026-09-20. This is the FOUNDATION of the
> safety set: the honest answer, the three words, the design on one page, what exists, the map
> of the slices, the build order, what gets deleted, and the questions. Nothing is approved.**
> The milestone name is proposed, not ruled; no GitHub milestone of that name exists yet, by
> instruction.
> Tags (when behaviours are tagged): **[OK]** built and tested · **[PARTIAL]** built, partly
> proven · **[GAP]** intended, never built · **[BROKEN]** code contradicts the rule.
> **Behaviours in this set are written in full but carry NO tag and NO issue yet.** Every one
> is designed and not built unless its line says otherwise. They are tagged and given issues
> after the maintainer rules on the questions. That is deliberate; do not "fix" it by adding
> tags without issues (the guardrail `scripts/check_spec_broken_has_issue.py` would, rightly,
> refuse them).
>
> Every claim about Fichero's own code is marked **VERIFIED** (read in the file, line given),
> **TRACED** (worked through by hand from code that was read, not run) or **INFERRED**. Nothing
> in this set has been run. Engine paths are relative to the engine's source folder
> (`fichero-server/src/fichero_server/`); app paths are given in full.

**Why this set has its own folder.** Taking things back is not a screen and it is not
plumbing. It reaches the engine (what is recorded and what can be reversed), the app (what a key
press does), the command line, the agent tools, and every kind of thing a library holds. A home
under `ui/` would hide the engine rules that make it safe. A home under `harness/` would hide
the promises a person is given. `harness/audited-action-layer.md` stays the spine: it says HOW
a change is made and recorded. This set says what a person may TAKE BACK, and it builds only on
that layer.

## The question, and the honest answer

The maintainer does not think undo, trash and rollback are done properly. **That judgement is right, and
the reason is the same in all three.** The engine has most of the parts. They were built one at
a time, by different hands, for different needs. They were never designed as one system, and
the half a person touches is the weakest half.

**What is wrong today, in plain words:**

1. **Command-Z does not mean "take back my last step".** In the library it goes Back a folder
   instead of undoing. When it does undo, it takes back the newest change in the whole library,
   whoever made it: another person, a workflow, or an AI agent. Several places in the app
   register an undo that the key can never reach.
2. **The app promises a Trash it does not have.** Deleting a document says "you can put it back
   later". The engine keeps the document safely. The app has no Trash to open, so there is no
   way back that works. Meanwhile the deleted document's statements and search entries carry on
   as if nothing happened.
3. **Undo can silently destroy later work.** Undoing an old edit writes the old copy over the
   top of everything done since, without asking and without saying so. Anyone who may edit may
   undo anyone else's work.
4. **There is no real rollback.** Nothing keeps earlier versions of a page or a statement. A
   workflow run cannot be taken back, and most of what a run writes does not even record which
   run wrote it. Library snapshots exist but leave out the original files, are not taken before
   the riskiest steps, and fail without a word. A library update that fails half way is logged
   as a warning and the library opens anyway.

**What it should be:** three plain ideas, one record underneath, and one rule that holds them
together.

## The three words

These are the words the manual, the menus and every slice of this set use. A non-programmer
should be able to hold all three.

| Word | What it means | How far back | Who |
| --- | --- | --- | --- |
| **Undo** | Take back **my last step**. Then the one before. | My own steps made in this window, while it is open (the history list reaches further). | Only me, only mine. |
| **Trash** | **I removed a thing** and may want it back. | Until someone empties the Trash. | Whoever could see the thing can see it in the Trash. |
| **Rollback** | Return **this thing**, **this run's work**, or **this whole library** to how it was at a point in time. | As far as history is kept. | Anyone who may edit the thing; the whole library, only its owner. |

Undo is a reflex. Trash is a place. Rollback is a decision. They differ in how far back they
reach and in how deliberate they are, and that is why they are three things and not one.

**The one rule that holds them together: taking something back is itself a step.** It is
recorded, with who and when. It never rewrites the past. It can itself be taken back. Nothing
in this set deletes history to make the present look clean.

## The design on one page

**One record.** Every change already goes through the audited action layer and leaves one row
in one record (VERIFIED, `actions/registry.py`; described in
`docs/contributor_manual/specs/harness/audited-action-layer.md`). Undo, Trash and Rollback are
three ways of reading and acting on that one record. No second store is added. Two older
records are folded away (see "What gets deleted").

**Undo reads the record through a filter:** my steps, this sitting, newest first. The record
is shared by the whole library; the undo stack is personal. That filter is the entire
difference, and it is the thing that is missing today. In the app the filter is the window:
each window's Command-Z holds the ids of the record rows made in that window, and nothing else
(a provisional decision of 2026-10-10, `../ui/undo-everywhere.md`, "Decision"). The command
line and agents, which have no window, ask the engine for their next step.

**Undo refuses rather than overwrites.** If the thing has changed since my step, undo stops
and says so. It never silently discards someone's later work. This needs each changeable thing
to carry a version number, which the source-model set has already built for segments.

**Redo brings back the same thing, not a copy.** Today redo replays the original request, so
redoing a "create" makes a second, different thing. Research data points at things by their
ids: a statement points at an entity, a note points at a line. So redo must return the same
thing with the same id.

**Trash is one rule for every kind.** Anything a person can name and would go looking for
goes to the Trash when deleted: a document, a folder, a note, a workflow, a run, a saved
search, an entity. Small edits (a moved box, a changed word, a tag) are undo only. A thing in
the Trash takes its dependants out of view with it, and brings them back when it is put back.

**Rollback stands on versions.** The source-model set keeps versions of segments, by four
rules: the earlier state is saved, numbers only go up, a return writes a new version, and a
write names the version it expects. This set does not invent a second way. It applies the same
rules, with a table of the same shape for each kind, to the few other kinds that need it, and
adds the screens: see what it said before, return to it.

**A run is one step.** Everything a run writes carries the run's stamp, so its work can be
listed, reviewed, and taken back as one step next week. The same stamp serves work that ran on
another machine (the remote-compute set lands a job's results as the same records a local run
makes).

**The safety net is never skipped silently.** Before a step that cannot be reversed, the
engine takes a snapshot. If it cannot (no room on the disk), it refuses the step and says why.
It does not carry on without one.

**The record does not become a second copy of the research.** Today each edit to a
transcription stores the full text of the page twice in the record, for ever. With versions
kept as ordinary data, the record needs only to say which version came before and which after.

## What exists (summary; the full survey is in the working notes)

The survey behind this set is about 2,800 lines with file and line throughout. The points the
design rests on:

**Built, and good.**
- The audited action layer: 244 actions, 155 of them reversible, every one with a real inverse
  and none claiming a reversal it cannot deliver. One route reverses any of them. VERIFIED
  (`api/routes/system/actions_registry.py:235-332`).
- The record is tamper-evident: each row is chained to the one before with a keyed hash, and an
  outside anchor detects a record cut short. VERIFIED (`actions/audit_chain.py:27-44`,
  `:382-400`).
- Documents and folders are soft-deleted with who and when, for the whole subtree, and the
  engine has routes to list the Trash, restore and purge. VERIFIED
  (`api/routes/document/documents.py:2501-2524`).
- Image editing is the model to copy. Edits are stored as settings, not pixels. The original
  file is never opened for writing. Returning to the original is itself reversible. VERIFIED
  (`api/routes/ingest/image_editing.py:1615-1618`).
- Library snapshots exist, with a screen in Settings, a limit of ten, and pinning. Restoring one
  sets the current files aside rather than deleting them. VERIFIED (`db/storage_snapshots.py`,
  `fichero/fichero/Views/Settings/Snapshots/SnapshotsView.swift`).

**Wrong, and where.**
- Command-Z ranks going Back above undo. VERIFIED (`fichero/fichero/App/Menus/UndoRouting.swift:52-53`).
- Command-Z has no route to the window's own undo manager, so every undo the app registers
  there is unreachable. VERIFIED (same file, `:38-55`; the app replaces the system Undo and Redo
  at `fichero/fichero/FicheroApp.swift:462-465`).
- Command-Z picks the newest reversible change in the library with no filter on who made it.
  VERIFIED (`fichero/fichero/Models/AuditStore.swift:119-121`).
- The undo route checks neither who is asking nor whether the thing has changed since, and it
  marks a step as undone after the transaction has closed. VERIFIED
  (`api/routes/system/actions_registry.py:297`, `:305-325`).
- Redo, and undoing a redo, replay recorded requests instead of reversing what actually
  happened. VERIFIED (`:275-283`). On shipped actions this fails loudly: the second undo is
  refused and the redone thing is stranded. TRACED for entities
  (`api/routes/entity/entities.py:125-132`, `:153-161`, `:716-718`) and documents
  (`api/routes/document/documents.py:2765-2773`, `:418-423`); INFERRED for the other create
  actions. On segment split and carry it corrupts silently (traced by the source-model
  reviewer; not reachable from the app yet). This is #4957.
- The app has no Trash, although its delete dialog promises one. VERIFIED
  (`fichero/fichero/Views/Sidebar/Sections/SidebarDeleteConfirmation.swift:8-55`; the only
  restore call is at `fichero/fichero/Views/Sidebar/Components/SidebarActions.swift:216`).
- A deleted run is marked deleted and nothing reads the mark. VERIFIED by the survey
  (`workflows/activity_store.py:1297`, `:1311-1354`). This is #4960.
- The knowledge-graph reset would delete every curated entity, statement and link with no
  filter, no record and no confirmation. It is safe today only because it is broken. VERIFIED
  (`api/routes/kg/rebuild.py:50-55` against `db/__init__.py:3306`). This is #4982. **Nobody is
  to repair the call as written.**
- A library update that fails is caught and logged as a warning, and the library opens half
  updated. VERIFIED (`db/migrations/schema.py:230-231`). This is #4983.
- There is no version history on the main line. It exists only on the unmerged source-model
  branch, for segments. VERIFIED by the survey.
- Two older undo records sit beside the action record and disagree with it (#4864).

## The slices, in build order

Each slice stands alone: it can be built, tested and shipped without the ones after it.

| # | File | What a person gains | Depends on |
| --- | --- | --- | --- |
| 1 | `undo.md` (the design, the engine) and `../ui/undo-everywhere.md` (the app path) | Command-Z takes back the last step made in this window, never someone else's, never over the top of later work. Typing undo is untouched. | nothing |
| 2 | `trash.md` | A Trash you can open, put things back from, and empty. One rule for every kind. | nothing (better after 1) |
| 3 | `versions-and-restore.md` | See what a thing said before and return to it. | the source-model versions |
| 4 | `run-take-back.md` | Take back everything one run did, today or next week. | 1 (safe reversal), 2 (runs go to the Trash) |
| 5 | `safety-net.md` | A snapshot before every step that cannot be reversed; a library update that stops rather than half-applies; return the library to yesterday. | nothing |
| 6 | `the-record.md` | The record is checked, stays small, shows who did what, and maps to a standard. | 3 (versions let the record shrink) |

**Slice 1 comes first because it is where a person loses work today.** Its engine half and its
app half are separate pieces of work in separate files: `undo.md` owns the design and the
engine (what is undoable, whose step it is, the locks, redo, the command line and agents);
`../ui/undo-everywhere.md` owns the app path (the helper, the window's stack, the Edit menu,
naming, refusal in words, the coverage guard) and the concrete first build. Each behaviour lives
in one of the two; `undo.md` ends with a table of what moved on 2026-10-10. Slice 5 has two
items that do not wait for their slice: #4982 and #4983 are filed and should be fixed as soon
as their design here is agreed.

## Build order

Audit 2026-12-03: the owner ruled on 2026-12-01 (questions.yaml, 31) that this milestone's specs fold into one current
spec. This section is the first part of that fold: it is the milestone's one Build order, for every behaviour of the
seven files (`undo.md`, `../ui/undo-everywhere.md`, `trash.md`, `versions-and-restore.md`, `run-take-back.md`,
`safety-net.md`, `the-record.md`). The behaviour lines stay in their files until their text is folded in here (filed
from `../audit/issue-verdicts-2.jsonl`); no behaviour's text changed. `trash.md`'s Build order moved here whole as
Stages 4 and 5, with its steps renumbered; `../ui/undo-everywhere.md` keeps its first build's file list as detail for
Stage 1, and its "Then" list is the domain order of Step 3.2. Slice 5 (Stage 8) depends on no other slice and may
start at any time; #4983 is its first step.

### Stage 1 — Undo in the window: the helper, the window's own stack, the Edit menu, refusals in words (#5658)

#### Step 1.1 — Command-Z in a window takes back that window's last step, on its own stack, tied to its project, ended with the window (#5658)
- Behaviours: `undo.window`, `undo.window.own-stack`, `undo.edit-menu`, `undo.steps-end`, `undo.cross-project`
- Tests: fichero/Tests/Unit/general/Models/UndoableChangeTests.swift, fichero/Tests/Unit/general/App/UndoRoutingPolicyTests.swift, fichero/Tests/Unit/general/App/WindowStepsTypingTests.swift
- Size: M

The file list is `../ui/undo-everywhere.md`, "The first build in detail".

#### Step 1.2 — a step is named in the action's words and counted; a refusal is a sentence in the window that asked; steps survive an engine restart (#5658)
- Behaviours: `undo.naming`, `undo.naming.counts`, `undo.refusal`, `undo.refusal.in-words`, `undo.engine-restart`
- Tests: fichero/Tests/Unit/general/Models/UndoableChangeTests.swift, fichero-server/tests/unit/api/test_action_undo.py, fichero-cli/tests/test_undo_command_names_5663.py
- Size: M

#### Step 1.3 — one path: every person-initiated change goes through the helper, a batch is one set, a field's commit is one step, no view registers a closure (#5658)
- Behaviours: `undo.one-path`, `undo.one-path.no-local-closures`, `undo.batches`, `undo.batches.whole`, `undo.typing.commit-is-one-step`
- Tests: fichero/Tests/Unit/general/Models/ActionUndoTests.swift, fichero/Tests/Unit/general/Views/Sidebar/SidebarDeleteTests.swift, fichero-server/tests/unit/api/test_action_undo.py, to write: test_check_undo_one_path
- Size: M

#### Step 1.4 — the image editor's own steps, other windows seeing the result, a drag between windows (#5658)
- Behaviours: `undo.image-editor`, `undo.cross-window.others-see-the-result`, `undo.window.drag-between-windows`
- Tests: fichero/Tests/Unit/general/App/UndoRoutingPolicyTests.swift, to write: UndoAcrossWindowsTests
- Size: S

### Stage 2 — Undo in the engine: whose step it is, the two locks, one rule for redo (#5242)

#### Step 2.1 — the two locks: a step is reversed only if it is still the newest live state and its version still matches; a refusal loses nothing; the mark is inside the transaction (#5242)
- Behaviours: `safety.undo.refuses-when-changed`, `safety.undo.version-is-the-second-lock`, `safety.undo.refusal-loses-nothing`, `safety.undo.marked-inside-the-transaction`
- Tests: fichero-server/tests/unit/api/test_action_undo.py, fichero-server/tests/unit/api/test_segment_undo_refuses_after_others_edit.py, fichero-server/tests/unit/finddocs/test_undo_keeps_later_answers_5698.py
- Depends on: 1.3
- Size: M

`../ui/undo-everywhere.md` asks for this step straight after Stage 1: until it lands, an undo after another
window's later change overwrites it.

#### Step 2.2 — whose step: mine only, the owner may reverse anyone's, an agent's or a run's steps are not in my stack, a viewer has none (#5242)
- Behaviours: `safety.undo.mine-only`, `safety.undo.owner-may-reverse-anyone`, `safety.undo.agents-and-runs-are-not-in-my-stack`, `safety.undo.viewers-have-no-stack`
- Tests: fichero-server/tests/unit/api/test_action_undo.py, to write: test_undo_whose_step
- Size: M

#### Step 2.3 — one rule for redo: a step is reversed through its own inverse, redo keeps the id, a restore checks where it lands, every action on the rule has a four-lap test (#5242, #4957)
- Behaviours: `safety.undo.reversed-through-its-own-inverse`, `safety.undo.redo-keeps-the-id`, `safety.undo.a-restore-checks-where-it-lands`, `safety.undo.every-action-on-the-rule-has-a-four-lap-test`
- Tests: fichero-server/tests/unit/api/test_segment_redo_of_delete_translate_simplify.py, fichero-server/tests/unit/api/test_segment_undo_twice.py, to write: test_undo_four_laps
- Size: M

#4957 (source-model) is the segments' half of this rule.

#### Step 2.4 — inverses and redo obey the same two locks (#5242)
- Behaviours: `safety.undo.inverses-are-locked-too`, `safety.undo.redo-is-refused-when-changed`
- Tests: fichero-server/tests/unit/api/test_action_undo.py, to write: test_redo_refused_when_changed
- Size: S

#### Step 2.5 — what is next, for the command line and agents: one read call, this sitting only, paged in the database (#5242)
- Behaviours: `safety.undo.the-engine-says-what-is-next`, `safety.undo.this-sitting-only`, `safety.undo.history-is-paged-in-the-database`, `safety.undo.command-line-and-agents`
- Tests: fichero-cli/tests/test_undo_command_names_5663.py, fichero-mcp/tests/test_mcp_generated.py, to write: test_undo_what_is_next
- Depends on: 2.2
- Size: M

#### Step 2.6 — every action says how it comes back; autosave is not one step per keystroke; canvas moves are recorded steps (#5242)
- Behaviours: `safety.undo.every-action-says-how-it-comes-back`, `safety.undo.commits-are-not-per-keystroke`, `safety.undo.canvas-moves-are-recorded-steps`
- Tests: fichero-server/tests/unit/api/test_action_undo.py, to write: test_every_action_says_how_it_comes_back
- Size: M

### Stage 3 — Undo everywhere in the app: every answer names its row, then each kind of thing (#5658, #5109, #5129)

#### Step 3.1 — every mutating answer names its row; the coverage guard measures the action registry, with three lists and no bypass (#5658, #5109)
- Behaviours: `undo.one-path.every-answer-names-its-row`, `undo.guard.measure`, `undo.guard.three-lists`, `undo.guard.no-bypass`
- Tests: fichero-server/tests/unit/scripts/test_check_undo_coverage.py, fichero-server/tests/unit/api/test_action_undo.py
- Depends on: 1.3, 2.6
- Size: M

#### Step 3.2 — every undoable change is reachable from Command-Z, domain by domain; a removal offers Undo; an undo shows what it took back (#5658, #5129)
- Behaviours: `undo.one-path.reachable`, `undo.offered-after-a-removal`, `undo.shows-what-it-took-back`
- Tests: fichero/Tests/Unit/general/Models/UndoableChangeTests.swift, fichero-server/tests/unit/scripts/test_check_undo_coverage.py, to write: UndoEveryDomainUITests
- Depends on: 2.3, 3.1
- Size: M

One commit per domain, in the order of `../ui/undo-everywhere.md`, "Then", items 2 to 10; each domain's actions
pass the four-lap test first. #5129 (an entity merge from the menu, and its silent failure) is the claims and
entities domain.

#### Step 3.3 — another project, a move between projects, iPhone and iPad (#5658, #5657)
- Behaviours: `undo.naming.other-project`, `undo.move-between-projects`, `undo.ios`
- Tests: fichero/Tests/Unit/general/Models/UndoableChangeTests.swift, to write: UndoOnIOSTests
- Size: M

### Stage 4 — Trash, the engine: the floor first (#6175), then every kind, out of view everywhere, Put Back and Empty whole, who may, from everywhere (#5243)

What landed (read from origin/integration on 2026-11-07, `git log -- '*trash*'`): the engine's soft delete, `GET /api/documents/trash` per project with what, when, who, where from and why, Put Back into the old folder or Sources with the offer, Empty Trash as one recorded step after a snapshot naming moved items, the stored files and notes it removes, the owner-only empty and the editor's put back; the one `document.delete` path for the app's document deletes; the Trash seam over claims, entities, notes, annotations, segments, artifacts, the full graphs and the curation queues, with a guard refusing a new GET handler without it (30 known gaps seeded); the app's Trash row per project with its chevron and child rows, Put Back and Empty Trash… in the context and Edit menus, the Trash pane, the drop on the row (Swift written, not all run), the Trash folder's preview; #6175's floor on integration (fff858ac0, 580a09a43): a sidebar delete never takes the parent, one undoable batch, the selection never a delete target, the engine's snapshot in the audit row (`ui/sidebar-crud.md` `delete.never-deletes-the-parent`, `delete.snapshot-so-undo-restores`). What is left is each bullet's *Not built*, in the order below: the owner's ruling of 2026-11-04 stands over all of it (the Trash is a plain folder in the sidebar tree, Finder-like, never a mode or a window: things are moved in, put back, or deleted for good), and #6175 comes first.

#### Step 4.1 — #6175 closed on the owner's Mac; every document delete and the drop on the Trash row are the one recorded path (#6175, #5243)
- Behaviours: `safety.trash.one-delete-path`, `safety.trash.drop-to-trash`
- Tests: fichero-server/tests/unit/api/test_sidebar_delete_and_undo_end_to_end_6175.py, fichero/Tests/Unit/general/Views/Sidebar/SidebarDeleteTests.swift, fichero-server/tests/unit/test_one_delete_path_to_the_trash_5243.py
- Size: S

Landed: the engine never deletes upward, the app's selection is never a delete target, the batch is one undoable set (`ui/sidebar-crud.md`, #6175). Left: the owner's device check of #6175 (the issue stays open for it); the Swift tests run, not only compiled; a mixed selection (documents with workflows or searches) deleted as one batch, not one by one; batch-undo end to end; the audit row kept until purge and undo after a restart (`delete.snapshot-so-undo-restores`'s unverified half). Nothing of the Trash's own goes before this.

Then the engine and the routes:

#### Step 4.2 — the rule and one shape: every delete action declares Trash or undo-only; every Trash kind is soft-deleted the same way; deleted runs and folders of other kinds join (#5243, #4960)
- Behaviours: `safety.trash.the-rule`, `safety.trash.one-shape-for-every-kind`, `safety.trash.deleted-runs-join-it`, `safety.trash.no-hard-delete-by-folder`
- Tests: fichero-server/tests/unit/api/test_trash.py, fichero-server/tests/unit/api/test_folder_delete_is_a_recorded_step_5243.py, test_trash_every_kind.py (not yet written)
- Depends on: 4.1
- Size: M

Engine only. Order: the registration field (trash or undo-only) and its guardrail; the three columns (when, by whom, step id) on notes, references, workflows, runs, batches, saved searches, conversations, canvas boards and entities, existing rows read as live; the deleted run listed in the Trash and its Put Back; a folder of workflows, searches or chats trashed as one step. Ruled 2026-11-07 (manager default, owner may veto): a deleted pass goes to the Trash (it costs tokens to redo) and Put Back restores it, as the table says.

- test (to write): `test_trash_every_kind.py` in fichero-server/tests/unit/api/ (one of each kind deleted lists in the Trash with who, when and step; a group deleted together is put back together; a run returns with every event; the guardrail names an action that declares neither)

#### Step 4.3 — out of view everywhere: the 30 known gaps closed, exports and datasets, the rest of the dependants, the curated-work count (#5406, #5243)
- Behaviours: `safety.trash.every-read-leaves-it-out`, `safety.trash.dependants-go-with-their-source`, `safety.trash.curated-work-is-never-hidden-silently`
- Tests: fichero-server/tests/unit/scripts/test_check_trash_seam_reads_5406.py, fichero-server/tests/unit/api/test_trash_hides_segments_annotations_notes_5406.py, test_trash_reads_leave_it_out_everywhere.py (not yet written)
- Depends on: 4.2
- Size: M

Engine only. Order: each handler in `scripts/check_trash_seam_reads_known_gaps.json` closed and removed from the file until it is empty; exports and datasets through the seam; the per-document artifact reads of a trashed document; the graph reads beyond the full-library graphs; the cascade keeping a two-source statement with its stated absence; the delete's result carrying the count of person-curated statements and notes taken out of view, for the app's notice (Step 5.1).

- test (to write): `test_trash_reads_leave_it_out_everywhere.py` in fichero-server/tests/unit/api/ (the known-gaps file is empty; an export and a dataset of a folder leave a trashed page out; a two-source statement survives a purge with its absence stated; the delete result counts curated work)

#### Step 4.4 — Put Back and Empty, whole: a moved item's two answers, the transfer made permanent, pages and annotations counted, a note per removed file (#5243, #5657, #2077)
- Behaviours: `safety.trash.put-back`, `safety.trash.put-back-a-moved-item`, `safety.trash.empty-names-moved-items`, `safety.trash.empty-says-what-will-go`, `safety.trash.empty-removes-everything-and-only-that`
- Tests: fichero-server/tests/unit/api/test_trash.py, fichero-server/tests/unit/api/test_empty_trash_removes_only_its_own_files_5243.py, test_trash_put_back_moved_and_empty.py (not yet written)
- Depends on: 4.3
- Size: M

Engine only; the app's notice, offer and sheet are Step 5.1. Order: `POST /api/documents/{id}/restore` takes `moved: "undo" | "keep-copy"` for an item a move sent here (the transfer's `undo-move`, or the move recorded as a copy in both projects), refused in words without it; Empty marks the transfer permanent in both projects and its undo is refused in words; the preview counts pages and annotations apart from documents; the audit row keeps one note per removed file.

- test (to write): `test_trash_put_back_moved_and_empty.py` in fichero-server/tests/unit/api/ (both answers for a moved item, read back in both projects; the transfer's record after Empty and the refused undo; the preview's page and annotation counts equal what goes; the audit row's note per file)

#### Step 4.5 — what Empty cannot do, and who may: the record's notes, no sweeper, see what you could see, an editor's own permanent delete, an agent refused (#5243, #4917)
- Behaviours: `safety.trash.empty-cannot-be-undone-and-says-so`, `safety.trash.never-empties-itself`, `safety.trash.you-see-what-you-could-see`, `safety.trash.who-may-put-back`, `safety.trash.who-may-empty`
- Tests: fichero-server/tests/unit/security/test_only_the_owner_empties_the_trash_5243.py, fichero-server/tests/unit/api/test_trash.py, test_trash_access.py (not yet written)
- Depends on: 4.4
- Size: M

Engine only. Order: the record's per-thing note and the one action family with the segment purge; a guardrail that refuses any retention or sweeper over the Trash; the #4917 access rules over the Trash list, a trashed thing and Put Back; `document.purge` of one item allowed to the person who trashed it, and an agent's account refused for purge and empty; the record naming both the deleter and the restorer.

- test (to write): `test_trash_access.py` in fichero-server/tests/unit/security/ (a viewer denied on a folder sees no trashed document of it and cannot put back; editor B cannot purge A's item, A can, the owner can; an agent is refused; the put-back record names both people; the sweeper guardrail)

#### Step 4.6 — from everywhere: the command line, the agent tools, Shortcuts and a run delete softly; it is the library's Trash on every device (#5243, #2077, #3304)
- Behaviours: `safety.trash.command-line-and-agents`, `safety.trash.shortcuts-ask-first`, `safety.trash.an-agent-deletes-softly`, `safety.trash.it-is-the-librarys-trash`
- Tests: fichero-mcp/tests/test_mcp_generated.py, test_trash_cli_mcp.py (not yet written), TrashOnEveryDeviceIOSTests.swift (not yet written)
- Depends on: 4.5
- Size: M

Engine and the generated clients first (Empty Trash, the reason and from-where in the listing, the person-only rule for permanent deletes, every delete soft for an agent's account and a run); then the Shortcuts intent sending to the Trash with no confirmation and no empty intent; then the iPhone and iPad showing the same Trash (a row in the sidebar, Put Back) from the same routes.

- test (to write): `test_trash_cli_mcp.py` in fichero-cli/tests/ (list with reason and from-where, put back, empty, the person-only purge, an agent's soft delete of an undo-only kind)
- test (to write): `TrashOnEveryDeviceIOSTests.swift` in fichero/Tests/UI/ios/ (delete on the Mac fixture engine, the iPhone lists it, Put Back)

### Stage 5 — Trash, the app: a plain folder in the tree, Finder-like (owner 2026-11-04) (#2077, #5243)

#### Step 5.1 — the Trash is a folder: opens like one in every view mode, lists what and why, Put Back's notice and offer, Delete Permanently…, drag out to put back, no dialog on a delete (#2077, #5243)
- Behaviours: `safety.trash.is-a-folder-in-the-sidebar`, `safety.trash.a-place-in-the-sidebar`, `safety.trash.one-per-project`, `safety.trash.lists-what-and-why`, `safety.trash.delete-is-not-confirmed`
- Tests: fichero/Tests/Unit/general/Views/Sidebar/SidebarTrashNodeTests.swift, fichero/Tests/Unit/general/Models/TrashStoreTests.swift, TrashFolderUITests.swift (not yet written)
- Depends on: 4.4
- Size: M

App only, on the routes above. Order: the Trash row as a folder of the tree (its chevron where a folder's is, the owner's eyes on it; child rows that open their contents) listing in every Library view mode with the columns where from, when, by whom and why, search and sorting within it, Quick Look and the Source view on a trashed thing read-only; Put Back's notice with the offer to put the folder back too; Delete Permanently… with the engine's numbers; dragging an item out onto a folder of its project puts it back there; the reversible delete shows no dialog, a notice offers Undo and names curated work taken out of view (Step 4.3's count); the mark on a two-source statement; the Empty Trash sheet's moved-items lines. Nothing here is a window or a mode.

- test (to write): `TrashFolderUITests.swift` in fichero/Tests/UI/mac/ (XCUITest: delete shows no dialog and a notice with Undo; the Trash row opens as a folder in list and icon mode with the four columns; Put Back returns the item and offers the folder; drag out puts back; Delete Permanently… shows the numbers; two projects and the always-there project each list only their own)

#### Step 5.2 — the Trash in the Preview: its contents like any folder, read-only, with Put Back and Empty Trash… in the head and the context menu (#6175)
- Behaviours: `safety.trash.shows-in-the-preview-like-a-folder`, `safety.trash.put-back-and-empty-in-the-preview`
- Tests: fichero/Tests/Unit/general/Models/TrashStoreTests.swift, fichero/Tests/Unit/general/Views/Sidebar/SidebarTrashNodeTests.swift, TrashPreviewTests.swift (not yet written)
- Depends on: 5.1
- Size: S

App only, no new route: the Preview's folder branch takes the Trash where it takes a folder (the same classifier Step 5.1 teaches the tree and the Library pane), scoped to the trash listing the Library pane already reads; the head renders the two existing buttons; the row's context menu renders the same two items over the Preview's selection. Order: the route classifier and the read-only predicates with their test red then green; the head and the context menu; a click-around by hand with Step 5.1's.

- test (to write): `TrashPreviewTests.swift` in fichero/Tests/Unit/general/Views/Preview/ (the Trash routes to the folder view in every per-pane mode; items read-only; the head's two buttons; the context menu's two items and their target from the selection)

### Stage 6 — History and restore: see what a thing said before, and return to it (#5244)

#### Step 6.1 — one shape: versions are rules with a table per kind, kept as ordinary data, one per committed change (#5244)
- Behaviours: `safety.history.one-shape`, `safety.history.versions-are-ordinary-data`, `safety.history.the-kinds`, `safety.history.a-version-per-committed-change`
- Tests: fichero-server/tests/unit/api/test_segments_versions.py, fichero-server/tests/unit/api/test_segment_read_carries_its_version.py, to write: test_versions_every_kind
- Depends on: 2.1
- Size: M

#### Step 6.2 — a machine never writes over a person; history starts at the first change; older record copies stay readable (#5244)
- Behaviours: `safety.history.a-machine-never-writes-over-a-person`, `safety.history.history-starts-at-the-first-change`, `safety.history.older-record-copies-stay-readable`
- Tests: to write: test_versions_machine_and_old_rows
- Size: M

#### Step 6.3 — a restore is a new version, obeys the locks, and shows first what rests on the old text (#5244)
- Behaviours: `safety.history.restore-is-a-new-version`, `safety.history.restore-obeys-the-locks`, `safety.history.what-rests-on-it-is-shown`
- Tests: fichero-server/tests/unit/api/test_segments_versions.py, to write: test_restore_a_version
- Size: M

#### Step 6.4 — the Trash keeps history, a purge reaches versions, the command line and agents read and restore them (#5244)
- Behaviours: `safety.history.the-trash-keeps-history`, `safety.history.a-purge-reaches-versions`, `safety.history.command-line-and-agents`
- Tests: fichero-server/tests/unit/api/test_trash.py, to write: test_versions_trash_purge_cli
- Depends on: 4.4, 6.3
- Size: M

#### Step 6.5 — the Inspector's History section, and any two versions compared (#5244)
- Behaviours: `safety.history.in-the-inspector`, `safety.history.compare`
- Tests: to write: InspectorHistoryTests
- Depends on: 6.3
- Size: M

### Stage 7 — Take back a run: everything one run did, as one step (#5245)

#### Step 7.1 — one stamp: every write of a run is recorded with its run id, and the engine says who made a thing (#5245)
- Behaviours: `safety.run.one-stamp`, `safety.run.every-write-of-a-run-is-recorded`, `safety.run.the-engine-says-who-made-it`
- Tests: fichero-server/tests/unit/api/test_run_delete_is_undoable_6599.py, to write: test_run_stamp
- Size: M

#### Step 7.2 — Take Back: what the run did is listed, reversed as one step, a person's later work kept, all or nothing, and put back (#5245)
- Behaviours: `safety.run.what-it-did-is-listed`, `safety.run.take-back-is-one-step`, `safety.run.a-persons-later-work-is-kept`, `safety.run.all-or-nothing`, `safety.run.put-it-back`
- Tests: to write: test_run_take_back
- Depends on: 2.1, 7.1
- Size: M

#### Step 7.3 — any time, by whom, after a failure, and honest about old runs (#5245)
- Behaviours: `safety.run.any-time`, `safety.run.who-may`, `safety.run.a-failed-run-offers-it`, `safety.run.old-runs-are-honest`
- Tests: to write: test_run_take_back_who_and_when
- Size: M

#### Step 7.4 — running again adds and never writes over; delete and take back are two verbs (#5245)
- Behaviours: `safety.run.again-never-writes-over`, `safety.run.delete-and-take-back-are-two-verbs`
- Tests: fichero-server/tests/unit/api/test_run_delete_is_undoable_6599.py, to write: test_run_again_and_delete
- Depends on: 4.2, 7.3
- Size: S

#### Step 7.5 — an import, an assistant session, a data repair and a remote job are runs (#5245)
- Behaviours: `safety.run.an-import-is-a-run`, `safety.run.an-assistant-session-is-a-run`, `safety.run.a-repair-is-a-run`, `safety.run.a-remote-job-is-a-run`
- Tests: to write: test_every_kind_of_run
- Size: M

### Stage 8 — The safety net: an update that completes or changes nothing, a snapshot before every step that cannot be reversed, returning a library to yesterday (#5246, #4983)

#### Step 8.1 — a library update completes or changes nothing, in two phases, after a snapshot (#4983, #5246)
- Behaviours: `safety.net.an-update-completes-or-changes-nothing`, `safety.net.an-update-in-two-phases`, `safety.net.an-update-is-snapshotted-first`
- Tests: fichero-server/tests/unit/db/test_schema_migrations_atomic_on_populated_tables.py, fichero-server/tests/unit/db/test_db_migrations_schema.py, fichero-server/tests/unit/api/test_routes_migrations.py
- Size: M

#4983 sits on the engine bugs milestone; this step is where it is built.

#### Step 8.2 — what a snapshot holds, what it costs, and that it never pegs the machine (#5246)
- Behaviours: `safety.net.what-a-snapshot-holds`, `safety.net.cheap-where-the-disk-allows`, `safety.net.says-what-it-costs`, `safety.net.never-pegs-the-machine`
- Tests: fichero-server/tests/unit/db/test_storage_snapshots.py, fichero-server/tests/unit/db/test_snapshot_include_files_hardening.py
- Size: M

#### Step 8.3 — a snapshot before each listed step; no snapshot, no step; room checked first; the step's record names its snapshot (#5246)
- Behaviours: `safety.net.the-steps`, `safety.net.no-snapshot-no-step`, `safety.net.room-is-checked-first`, `safety.net.a-step-and-its-snapshot-are-linked`
- Tests: fichero-server/tests/unit/db/test_storage_snapshots.py, fichero-server/tests/unit/db/test_a_snapshot_waits_for_a_write.py, fichero-server/tests/unit/db/test_snapshot_while_library_is_open.py
- Size: M

#### Step 8.4 — a restore says what is lost, loses nothing for good, is written down, and stops the workers first (#5246)
- Behaviours: `safety.net.restore-says-what-is-lost`, `safety.net.restore-loses-nothing-for-good`, `safety.net.restore-is-written-down`, `safety.net.restore-stops-the-workers-first`
- Tests: fichero-server/tests/unit/execution/test_stop_everything_before_a_restore_5246.py, fichero-server/tests/unit/db/test_storage_snapshots.py
- Size: M

#### Step 8.5 — only the owner restores, never while others work; a data repair is a run (#5246)
- Behaviours: `safety.net.owner-only`, `safety.net.not-while-others-are-working`, `safety.net.data-repairs-are-runs`
- Tests: fichero-server/tests/unit/db/test_storage_snapshots.py, to write: test_restore_who_and_when
- Depends on: 7.5, 8.4
- Size: M

#### Step 8.6 — the graph reset never touches curated work, a rebuild is a run, the database is the truth, orphans are listed and never swept (#5246)
- Behaviours: `safety.net.reset-never-touches-curated-work`, `safety.net.rebuild-is-a-run`, `safety.net.the-database-is-the-truth`, `safety.net.orphans-are-listed-never-swept`
- Tests: fichero-server/tests/unit/api/test_routes_kg_reset_removed.py, fichero-server/tests/unit/api/test_routes_kg_rebuild.py, to write: test_orphans_are_listed
- Depends on: 7.1
- Size: M

### Stage 9 — The record: checked, small, one record, read by people and tools (#5247)

#### Step 9.1 — the chain is verified on a schedule, a break is loud, and the hash covers everything that matters (#5247)
- Behaviours: `safety.record.verified-on-a-schedule`, `safety.record.a-break-is-loud`, `safety.record.everything-that-matters-is-in-the-hash`
- Tests: fichero-server/tests/unit/actions/test_action_audit_chain.py, fichero-server/tests/unit/actions/test_audit_chain_primitives.py, fichero-server/tests/unit/actions/test_audit_chain_covers_client_and_device.py
- Size: M

#### Step 9.2 — rows hold what happened, not the research: undone is worked out, kinds without versions keep a copy beside, never trimmed (#5247)
- Behaviours: `safety.record.undone-is-worked-out`, `safety.record.rows-hold-what-happened-not-the-research`, `safety.record.kinds-without-versions-keep-a-copy-beside`, `safety.record.never-trimmed`
- Tests: fichero-server/tests/unit/actions/test_action_audit_chain.py, to write: test_record_rows_are_small
- Depends on: 6.1, 9.1
- Size: M

#### Step 9.3 — content sits beside the chain under a keyed fingerprint; a typed reason is content (#5247)
- Behaviours: `safety.record.content-sits-beside-the-chain`, `safety.record.the-fingerprint-cannot-be-guessed`, `safety.record.a-typed-reason-is-content`
- Tests: fichero-server/tests/unit/actions/test_audit_chain_primitives.py, to write: test_record_content_beside_the_chain
- Size: M

#### Step 9.4 — one record: nothing new in the older mutation log, one reader of the past, every change in it (#5247)
- Behaviours: `safety.record.one-record`, `safety.record.one-reader-of-the-past`, `safety.record.every-change-is-in-it`
- Tests: fichero-server/tests/unit/api/test_mutation_log_names_its_actor.py, fichero-server/tests/unit/api/test_mutation_audit_lock.py, to write: test_one_record
- Depends on: 9.2
- Size: M

#### Step 9.5 — reading it: a history of the library, only what you may see, reverse from here, the command line, W3C PROV (#5247)
- Behaviours: `safety.record.a-history-of-the-library`, `safety.record.you-see-what-you-may-see`, `safety.record.reverse-from-here`, `safety.record.the-command-line-reads-it`, `safety.record.reads-as-prov`
- Tests: to write: test_library_history_view, to write: LibraryHistoryTests
- Depends on: 2.2, 9.4
- Size: M

### Acceptance (end to end, on a scratch library, from the app, the command line and an agent)

1. In two windows of one library, a step made in one is taken back by Command-Z there and never offered in the
   other; Command-Z never goes Back a folder; an undo after another person's later change to the same thing is
   refused in a sentence and changes nothing; redo brings back the same thing with the same id.
2. A document, a note, a workflow, a run and an entity deleted from the sidebar each show in the Trash folder with
   where from, when, by whom and why, and are out of every list, search and export; Put Back returns each where it
   was; Empty Trash says what will go, takes a snapshot first, and cannot be undone.
3. A transcription edited three times shows its versions in the Inspector; returning to the first writes a new
   version and Command-Z takes it back; a statement quoting a sentence the old version lacks is named before and
   marked for review after; a restore after someone else's edit since the history was opened is refused in words.
4. A workflow run's work is listed from its row and taken back as one step a week later, keeping a person's later
   edit to one of its statements; the take-back is itself taken back.
5. A library update forced to fail part way leaves the library's tables as they were, is never only a warning in a
   log, and the person is told which update failed; a disk too
   full for a snapshot refuses Empty Trash; restoring yesterday's snapshot sets today's files aside.
6. The record's chain verifies in the background; a row edited by hand in the database is reported as a break; the
   library's history lists who changed what, newest first, and an older step is taken back from there.
7. The same step taken from the app, the command line and an agent leaves the same record row and is reversed the
   same way.

## What gets deleted as the paths are folded

One code path per thing. These go:

- **Closures that change the library from an undo manager.** The app's registrations for
  sidebar delete, workflow canvas edits and canvas move and resize are closures that write
  data outside the record. They are deleted, and those steps become ordinary recorded actions
  reversed through the one record. A window's step stack stays, but it holds only record row
  ids and asks the engine every time (`undo.one-path.no-local-closures`). The system's own
  undo keeps typing inside a text field and the image editor's uncommitted steps. Also deleted:
  the global `LastAction` holder and `AuditStore.undoLast()` as the Command-Z path. (Slice 1;
  the canvas closures in that spec's build step 7.)
- **The older mutation record and its undo route**, and the 30-second guess that tries to match
  its rows to the action record. Its rows are kept and readable; nothing new is written to it;
  its undo route first refuses what the action layer owns (#4864), then retires. (Slice 6.)
- **The data-repair rollback that walks the older record**, once data repairs run as recorded
  actions with a run stamp and are taken back the same way a run is. (Slice 4.)
- **The folder delete that hard-deletes every workflow, search or conversation inside it** with
  no record. It becomes the same Trash action as any other folder. (Slice 2.)
- **The undo coverage scan as it stands** (`scripts/check_undo_coverage.py`). It counts a route
  as covered when its path appears in a Swift file that mentions the undo manager. It is
  replaced by a check against the action registry: every action is reversible, or goes to the
  Trash, or states why neither. (Slice 1.)

Nothing here discards user data. Old records stay readable. Trashed documents already in a
library appear in the new Trash on first open.

## Requests to other specs

These are requests, not edits. The files belong to their authors.

- **To the source-model set** (`fabel-spec-writer`). **All five answered on 2026-09-20, no
  disagreements** (their record: "Agreed with the safety set" in their foundation file, commit
  b5b8fa925 on `spec/page-model`). What was agreed, and where it is folded in here:
  (a) one rule for redo in the shared undo route (a step is reversed through its own inverse
  when it has one): agreed; the rule is this set's to own and segments are one user of it;
  their condition, a four-lap test on rows for every action moved onto it, is now
  `safety.undo.every-action-on-the-rule-has-a-four-lap-test`, and what the rule promises about
  ids is stated precisely in `safety.undo.redo-keeps-the-id`;
  (b) versions: agreed on the RULES, not on sharing a table; `versions-and-restore.md` now
  says one shape and one set of rules with a table per kind, and why; this set's earlier
  claim that text artifacts already have a version table on their branch was checked and
  withdrawn;
  (c) a deleted segment is undo only: agreed; whether a deleted PASS is a Trash item goes to
  the maintainer (`trash.md`);
  (d) words in the record: the chained part and content part is agreed as the joint proposal,
  for the maintainer to rule, with their condition that the fingerprint be keyed and the key
  blanked with the content (`safety.record.the-fingerprint-cannot-be-guessed`);
  (e) expected versions on merge, split and carry, and on their inverses: agreed
  (`safety.undo.inverses-are-locked-too`); their finding that a restore does not check what
  it restores into is now a general rule (`safety.undo.a-restore-checks-where-it-lands`).
- **To the remote-compute set:** `compute.land.undoable-as-one` and
  `compute.land.server-sets-the-maker` should cite the run stamp defined in `run-take-back.md`
  instead of defining a second one. A landed job is a run.
- **To `harness/audited-action-layer.md`:** `audit.undo-redo-is-generic` is tagged OK and
  describes replay as correct. After #4957 and the trace above, it is not. `audit.run-scoped-undo`
  and `audit.blame-and-rollback-view` are superseded by slices 4 and 6 here and should point to
  them. `audit.one-operation-has-one-undo` (#4864) is answered by "What gets deleted" above.
- **To `ui/menus-and-commands.md`:** it called Command-Z through the record shipped. It is
  wired, and wrong in the four ways listed above. Done 2026-10-10:
  `menus.undo-reaches-every-mutating-action` now points to `../ui/undo-everywhere.md`, which is
  the source for what Command-Z does in the app.
- **To `ui/activity-pane.md`** (which absorbed `ui/activity.md`): deleted runs join
  the Trash (slice 2); a run's own "take back" control is slice 4 (`activity.window.what-it-made`).

## How this is tested from the maintainer's side

Each slice ends with a short list of things to try by hand, in words, in the running app: press
this, expect that. A source scan is not a test of any behaviour in this set. Where a behaviour
is about what a key press does, its test mounts the view or drives the app.

## Test matrix

| Leg | This set? | Pins | File |
| --- | --- | --- | --- |
| Pure rule (Swift) | y | the Command-Z routing order; the Trash rule by kind | slice 1, slice 2 |
| Availability (Swift) | y | Trash reachable from the sidebar; history reachable from the Inspector | slices 2, 3 |
| Backend (pytest) | y | every engine behaviour below, through the real routes and a real database | all slices |
| MCP | y | an agent can list its own steps, take one back, list the Trash, put back | slices 1, 2, 4 |
| CLI | y | the same four, from the command line | slices 1, 2, 4 |
| Click-around (XCUITest, Mac) | y | delete, open Trash, Put Back; Command-Z after a delete | slices 1, 2 |
| iPhone / iPad | y | shake or the on-screen undo; Trash in the sidebar | slices 1, 2 |
| Load | y | the history list and the Trash list stay fast with a million record rows | slices 1, 6 |

Hard-gate: the same step, taken from the app, the command line and an agent, leaves the same
record and is reversed the same way.

## Open questions for the creative director

One list, most consequential first, each with a proposal so that "agreed" is a complete answer,
is kept with the working notes as "questions for the maintainer". The three to read first:
what Command-Z takes back; where deleted things go and how they come back; how to take back a
whole run or return a library to yesterday.

## Sources folded in

- The Step 1 survey of 2026-09-20 (working notes, not in the repository).
- The source-model reviewer's read of the redo fix (#4957).
- The activity system review of 2026-09-20 (#4960).
- Standing rulings: one audited action layer; one code path per thing; prefer raise over silent
  fallback; accounts are people; the model is a user; dead-simple UX; the server may be remote;
  the user's machine is always useful.

## For the owner

Audit of 2026-12-01 over the issues of the milestone (Part of #5242, #5243, #5244, #5245,
#5246, #5247, #2077, #5657, #2397, #4311, #5658, #5659, #5129, #5109). Counts: **a** (a line
already names it) 13: #5242-#5247 (their slice files), #2077 (`safety.trash.one-shape-for-every-kind`),
#5657, #2397, #4311 (`transfer.*` in `source/moving-between-projects.md`), #5658 and #5109
(`undo.*` in `ui/undo-everywhere.md`, `undo.guard.measure`, `undo.guard.three-lists`).
**b** 1: #5129, whose silent failed merge had no line (`review.merge-failure-is-said` added; its
audited-action and undo halves are `review.decision-is-one-audited-action`). **c** 0: no new
spec file; `source/moving-between-projects.md` (902 lines) and `ui/undo-everywhere.md` (705) are
over 600 lines but already carry build orders. **d** 1: #5659 (item 1 below), plus the list.

1. #5659 is a build plan, not a behaviour: close it as tracking, or keep it open as the umbrella? Pick: keep open until the slices it lists are all [OK].
2. Every spec of this set is DRAFT, so builders refuse to start: approve them one slice at a time? Pick: approve `undo.md` and `trash.md` first (they unblock #2077, #5129, #5109).
3. Who may undo whose step (`safety.undo.mine-only`, `owner-may-reverse-anyone`): own steps only, or owner may reverse anyone's? Pick: own steps, owner may reverse anyone's, with a refusal that names the later work.
4. Do workflows and notes join the Trash as rows (`safety.trash.one-shape-for-every-kind`)? Pick: yes, same soft-delete shape, so #2077 is one change.

