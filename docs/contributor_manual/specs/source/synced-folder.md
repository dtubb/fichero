# Source Model — The synced folder — Design Spec (#TBD)

> Milestone: synced-folder
> Manual: TBD — a "Keeping a folder in step" section: tying a project or a folder of it to a
> folder on disk, what Fichero writes there and when, which files it reads back, what happens to
> files that arrive, change or disappear there, how an existing folder of TEI, ALTO or PAGE XML is
> adopted, and how conflicts are shown.
>
> Design-led (Testing Constitution). The creative director owns this intent; tests enforce it;
> code makes them pass. **Status: DRAFT.** A slice of the source model (split out of
> `models-chains-and-projects.md` on 2026-09-19, because it is a programme of its own): read
> `source-model.md` first. Behaviours are tagged with their issue; the write half of a made folder is
> built (2026-10-04), the rest is not. Reorganised on 2026-10-01; no behaviour id was removed or renamed.
>
> **Extended 2026-12-19 (#8125): the project as text.** The vault (a folder of Markdown a person, Obsidian or an
> agent can work in), its sync rules, optional local git and the Tinderbox mapping are section "The project as
> text: the vault" and Stage 5, all DRAFT; the manager gets an independent review of them before any is
> APPROVED. The standard exports derived from the same model (RDF and RDF-star, SPARQL, TEI, PAGE, CSV, the
> Wikibase export) are `export/open-standards-profile.md` Part 9, not here.
>
> **Owners, and do not duplicate.** Writing a project's outputs to disk as the work goes on is the
> exporter's planned continuous export (`export/exporter.md`, its continuous-sync behaviour,
> #4640): the **out** half of this file states what the source model needs from that, and is not
> a second exporter. Taking files **in** is a new *trigger* for the one import path
> (`importer/importer.md`), not a second importer; re-import of an unchanged file is the
> importer's content-hash skip (#739). Running work on what comes in is the activity system's
> (`ui/activity-pane.md`, #5352). Which formats exist is `formats-and-training.md`'s.

## Intent

A project, or a folder inside it, can be tied to a folder on disk. Its outputs (TEI, PAGE, ALTO,
Markdown, a spreadsheet, a static site) are written there and kept current as the work goes on,
so the folder always matches the library without anyone exporting again. Files that arrive or
change there come into the project as new work, never over a person's. A folder someone already
keeps (TEI they edit in Oxygen, ALTO from a digitisation project) can be adopted as it is.

Ruled 2026-09-19: a folder Fichero makes has a **fixed layout that Fichero chooses**; taking files
in is switched on for each project and asks before its first run. Ruled 2026-10-01: the folder
works **both ways**, and an existing folder of TEI, ALTO or PAGE XML can be **adopted**, keeping
its own layout.

## The words

| Word | Means |
|---|---|
| **synced folder** | a folder on the engine's disk tied to a project or a folder of it, written by an export step of its recipe and, where the formats allow, read back |
| **made folder** | a synced folder Fichero created: Fichero's fixed layout |
| **adopted folder** | an existing folder brought in by import and then kept in step in its own layout |
| **read-back format** | a format Fichero can import (PAGE, ALTO, TEI): edits to such files come back. Every other format is **out only** |
| **intake** | new images or files arriving in the folder becoming sources |

**The four ways sources come in** (ruled by the maintainer, 2026-10-03). Setup asks this once per
project, and each import can choose again:

| Way | What happens to the originals |
|---|---|
| **Link** (the default) | read where they are; Fichero never changes them |
| **Copy** | Fichero makes its own copy in the project; the originals are never touched |
| **Move** | moved into the project and kept by the app; the originals are removed from where they were (setup says so plainly) |
| **Index** | Fichero works on the folder in place and writes its changes back into the original files, keeping that folder up to date: an adopted folder, both ways |

Link, Copy, Move and Index are the folder ingest `mode` (`link`, `copy`, `move`, `index`). Index
is this spec's adopted folder: the files are linked, and the folder is kept in step in place.

## What exists today

- The exporter writes PAGE, ALTO, TEI, plain text and more on request (`export/exporter.md`);
  continuous export is planned there (#4640), not built.
- Folder watching exists for automation triggers (`workflows/file_watcher.py`, on `watchdog`,
  with debouncing), starting workflow runs; it is the base intake grows from, not a second
  watcher.
- The importer skips a file whose content hash it has seen (#739).
- Nothing records which files Fichero wrote, or their checksums.

## The design (proposed)

### What a synced folder is

A synced folder is the **destination of an output step** in the recipe (`export` with `to:
synced-folder`, `models-chains-and-projects.md`). The step names the formats; the project binds
the step to a folder on the engine's disk. A project can have **several**: TEI and PAGE for the
edition, Markdown for an Obsidian vault, a spreadsheet for a collaborator, an Eleventy site. All
are the same mechanism. A folder of the project can have its own (a folder of maps writes its own
georeferenced outputs).

The folder is named **on the engine's side**: the engine may be on another machine, and the app
never assumes it can see the same disk.

### Out, as you go

- For each source, Fichero keeps the chosen outputs current. It writes the **working pass and
  the chosen readings**. Where a reading nobody has chosen is written (a relaxed project, or before
  review), the file and its loss report say it is machine-made.
- When a segment or reading changes, the files that hold it are rewritten **after a short quiet
  period**, as an export job in Activity, not at some later export. Only what the change touched is
  rewritten.
- A file is written **whole**: to a temporary file beside it, then renamed into place, so another
  program never reads half a file.
- Each file says which pass, reading order and kind of reading it holds, carries the source's
  **lasting id** (in the format's own place for an identifier), and has its loss report beside it.
- Writing is **background work**: throttled like all of it, stopped by *Pause Background Work*,
  and caught up after.
- **Restricted material stays out** unless deliberately included.

### In, as they arrive

- **Intake** is switched on for each project. The first time, it shows what it is about to bring
  in (how many files, of which kinds) and waits for a yes: a folder of fifty thousand images must
  not start work by surprise.
- New images become sources and go through the recipe of the folder they land in, as the
  project's automatic work.
- A **read-back file** (PAGE, ALTO, TEI) that appears or changes, edited in another tool, comes in
  as **a new pass with its own provenance** (who: "edited outside Fichero"; when: the file's
  time), the same as any import. It never overwrites work in the project. In a strict project it
  waits for a person to make it the working pass; in a relaxed one it counts as a person's work
  only if the person says the edit was theirs (it is never assumed).
- An edit to an **out-only file** (a spreadsheet, Markdown, the site) is not read back: the folder's
  status lists it as "changed outside; not read back", and the next rewrite of that file asks
  before replacing it.
- A **renamed or moved** file is still matched, by the lasting id it carries.
- A file **deleted** in the folder deletes nothing in the project. The status lists it; it is
  written again on the next change to its source or on **Rebuild Folder**.
- **After downtime.** Watchers miss events while the engine is off, so on start the folder is
  compared with the checksums Fichero recorded, and anything changed, added or removed meanwhile is
  handled as though it had been seen live. A file the project already holds as a document's own
  file never comes in again (#5495), and a new one lands in the project folder of the folder it
  was put in.

### Conflicts are shown, not settled silently

If the project and a read-back file both changed since Fichero last wrote it, Fichero keeps both,
as two passes, and says so: the source's Inspector shows "two versions: edited in the folder on 3
May, and in Fichero on 4 May", with the passes side by side. Nothing is merged by itself.

### Fichero never overwrites a file it did not write

Fichero records a checksum of every file it writes. Before writing, it checks the file on disk:
if the checksum matches, it writes; if the file has changed, it is a read-back edit or an
out-only change (above); if the file is not one Fichero wrote at all, it is **left alone and
reported**.

### Adopting an existing folder (2026-10-01)

A folder someone already keeps (TEI files, ALTO, PAGE XML) can be **made the synced folder by
importing it**: its files come in through the one import path, and from then on the folder
**keeps its own layout**. Each file is matched to the source it made (by the image it names, or by
file name where it names none, and the match is shown for correction). Work done in Fichero is
written back into **the same file, in the same format**; edits made in the folder come in as
passes, as above. A made folder uses Fichero's fixed layout; an adopted one keeps the one it had
(this refines the fixed-layout ruling of 2026-09-19 for adopted folders only). Adopting is the
person's explicit permission for Fichero to write those files: it records each file's checksum
when it reads it, and writes back only if the file is unchanged since; a file edited meanwhile is
a conflict, and both are kept. Adopting turns intake on for that folder, because that is what
adopting means; the first run still shows what it will bring in.

### The fixed layout of a made folder

Fichero chooses where each kind of file goes and what it is called (one subfolder per format; one
file per source, or per page where the format is per page; names from the source's title and
lasting id), so two projects' folders look alike and a file can always be matched to its source.

### A projection, with a status

- The folder is a **projection**: it can be deleted and made again from the project with
  **Rebuild Folder**. The project remains the record.
- **Untying** a folder stops writing and intake; the files are left on disk.
- The folder's **status**, in the Inspector when the folder (or the library) is selected: where it
  is, its formats, when it was last written, how many files wait to be written, conflicts, files
  changed outside and not read back, files deleted outside, and files in the way that Fichero did
  not write.

### The project as text: the vault (owner 2026-12-19, #8125)

The owner's words: a native, agent-friendly text form of a project, "like an Obsidian vault format, something an
agent could work with, or Tinderbox, easily usable", beside the database, git-friendly and private on the device
by default.

**One more synced folder, not a second exporter.** The vault is a made folder whose format is `vault`: it is
written by the mechanism above (out as you go, whole-file writes, recorded checksums, never over a stranger,
Rebuild Folder, the status) and is a view of the one record stream, as every format is
(`export/open-standards-profile.md`, ruling 1 and `profile.views.vault-is-a-view`). Its default place is a
`vault/` folder beside the library's database on the engine's disk; the person may tie it anywhere else. Nothing
in it leaves the Mac unless the person copies or pushes it.

**The layout.** One file per record, in one folder per kind, named `<label>--<lasting id>.md` like the fixed
layout's files (the label kept in its own script, with only the characters a file name cannot hold replaced):

| Folder | One file per |
|---|---|
| `entities/` | entity: person, place, organisation, thing, concept |
| `statements/ontological/`, `statements/source/`, `statements/hermeneutic/` | statement, in its layer (`kg/ontological-layer.md`, `kg/hermeneutic-layer.md`) |
| `sources/` | source or document, with its catalogue fields |
| `pages/` | page, with its working pass's text in reading order |
| `briefs/`, `leads/`, `findings/` | research folder brief, lead and finding (`ui/research-agent.md`, `research.vault.project-as-text`) |

Each file is CommonMark with YAML front matter. The front matter holds the record's fields in the order the
kinds table of `export/open-standards-profile.md` gives them, starting with `id`, `kind`, `label` and the https
form of its link (`profile.links.one-link-two-forms`); the body is what a person reads (an entity's paragraph, a
page's text, a statement's sentence and its quote). Every reference to another record, in the front matter
(quoted) and in the body, is a wikilink `[[<file stem>|<label>]]`, so the folder opens as it is in Obsidian and
reads as plain Markdown in any other tool.

A **statement's file** carries its anchor (`source`, `page`, `segment`, and `span` as offsets in logical order,
grapheme-safe as `knowledge/kg-all-languages.md` sets them) and its citations (each the cited record's wikilink
and the quote; an outside statement's address, date read, quote and snapshot hash, as
`research.cite.outside-statement-anchored` requires), with its layer, its maker (a person, or a model or agent by
its card id) and whether it is proposed or confirmed.

**Images are never copied.** A page or source file names its image by checksum, its path on the engine's disk
and its IIIF URL when it has one; a Markdown image link, where one is written, points at the IIIF URL.

**Deterministic.** The same project state writes the same bytes: UTF-8 in NFC, LF line ends, one YAML style,
lists sorted by id, no write time in any file, and a write that changes nothing rewrites nothing. A git diff of
the vault shows only what changed in the project.

**Private by default.** Restricted material stays out (`source.sync.restricted-stays-out`); a link to a record
left out is written as its label in plain text, never as a link to a file that is not there, and the folder's
loss report names it.

**The sync rules.**

- While the app is open the database is the record; the vault is written beside it after each change, as every
  synced folder is.
- A file changed or added in the vault, by a person in any editor or by an agent with access to the folder, is
  read back by the folder's watcher, or on the next start if the engine was off. Each changed field, against
  the file Fichero last wrote, becomes a **proposal** in the review list (`kg/review-names-and-statements.md`),
  made by "edited outside Fichero" (open question 2); nothing goes straight into the record. A new file in
  `statements/` is a proposed statement and is refused, with the reason in the folder's status, when it has
  neither an anchor nor a citation. A changed page text comes in as a pass (`source.sync.outside-edits-are-passes`).
  A deleted file deletes nothing (`source.sync.deleted-outside`). A file whose front matter does not parse is
  listed in the status with its line, and nothing is proposed from it.
- When the record and the file both changed since Fichero last wrote the file, the two values are a
  **contradiction** row in the review list, side by side, decided one by one (`review.no-bulk-accept-for-judgements`);
  the file is not rewritten until it is decided.
- An agent that wants its interpretation marked as its own proposes it through MCP
  (`hermeneutic.layer.agent-proposes-marked`); an edit through the vault carries no author.

**Git, optional and local.**

- The person may keep the vault under git: Fichero makes the repository only when asked, commits each write as
  one commit with a summary of what changed, adds only the files it wrote, and does nothing when the folder is
  not a repository. Fichero never adds a remote and never pushes; a remote, and any push, is the person's own
  act, so a private archive never leaves the Mac without one.
- **Branches are alternative interpretations.** Fichero writes to the branch the vault was tied on; while another
  branch is checked out it pauses writing and the status says so. The changes on a branch the person marks as an
  interpretation in the folder's status are read back as proposals in the hermeneutic layer, grouped as one
  interpretation named by the branch (open question 5).
- **A findings train is a reviewable merge.** Research writes a lead's findings on a branch of their own, one
  commit per finding; landing them is one merge commit into the tied branch with the landing's summary, which is
  the commit `research.vault.optional-local-git` describes.

**Tinderbox maps onto the same model.** The Tinderbox integration (`fichero-server/src/fichero_server/integrations/tinderbox.py`,
by AppleScript: `export_item` makes a note with a name, text, prototype and container; `set_attributes` and
`get_attributes` write and read its attributes) writes the vault's records, not a model of its own: a note per
vault file in a container per vault folder, its attributes the front matter keys, its links the wikilinks
(a Tinderbox link typed by the key that holds it). A note is matched by the record's id held in an attribute,
so a second export updates it. Notes read back from Tinderbox come in as proposals by the vault's path.

## Behaviors (each cites its issue on milestone `source-model`, 322; the write half of a made folder is built)

Out
- `source.sync.out-is-the-exporters` — **[OK]** (#4952) *Built 2026-10-04: each file is the exporter's own output, byte for byte (`fichero-server/tests/unit/jobs/test_synced_folder.py`).* writing outputs as the work goes on is the
  exporter's continuous export (→ #4640), fed by this model; no second export path exists.
- `source.sync.one-mechanism-many-folders` — **[PARTIAL]** (#4952, #4640) *Built: several folders, each naming its formats, one mechanism; a folder of part of a project is not built (`fichero-server/tests/unit/jobs/test_synced_folder.py`).* a project or one of its
  folders can have several synced folders, each the destination of an export step naming its
  formats, all through the same mechanism.
  Test (to write): `fichero-server/tests/unit/jobs/test_synced_folder.py` ties a folder of the project (not the whole project) and checks the folder's outputs hold only that folder's sources.
- `source.sync.writes-the-record-or-says-so` — **[OK]** (#4952) *Built: the working pass is written, each line with its counted reading; the lines whose reading a machine made and nobody chose are counted in the file (`fichero-machine-made-lines`), in its loss report and in the export's choices (`fichero-server/tests/unit/jobs/test_synced_folder.py`).* the folder holds the working pass
  and chosen readings; an unchosen machine reading written there is marked machine-made in the
  file and its loss report.
- `source.sync.outputs-follow-edits` — **[OK]** (#4952) *Built: a change queues its pages' rewrite in the change's own transaction, after a quiet period that each new change pushes later, as a `write-to-folder` job in Activity (`fichero-server/tests/unit/jobs/test_synced_folder.py`).* the files holding a changed segment or
  reading are rewritten after a short quiet period, as an export job in Activity; files the change
  did not touch are not rewritten.
- `source.sync.atomic-writes` — **[OK]** (#4640) *Built: a temporary file beside it, renamed into place (`fichero-server/tests/unit/jobs/test_synced_folder.py`).* every file is written to a temporary file and
  renamed into place, so no other program can read a half-written file.
- `source.sync.files-say-what-they-hold` — **[OK]** (#4952) *Built: `fichero-pass`, `fichero-reading-order`, `fichero-reading-kind` in the file, `<file>.loss.json` beside it (`fichero-server/tests/unit/jobs/test_synced_folder.py`).* each file names its pass, reading
  order and reading kind, with its loss report beside it.
- `source.sync.files-carry-ids` — **[OK]** (#4952) *Built: `fichero-source` in PAGE's MetadataItem, ALTO's fileIdentifier, TEI's idno, and read back by each format's reader; a renamed or moved file is matched to its source by it (`fichero-server/tests/unit/jobs/test_synced_folder.py`, `fichero-server/tests/unit/jobs/test_synced_folder_arrivals.py`).* each written file carries its source's lasting
  id, so a renamed or moved file is still matched to its source.
- `source.sync.restricted-stays-out` — **[GAP]** (#4952) restricted material is left out of the
  folder unless deliberately included.
- `source.sync.engine-side-and-throttled` — **[OK]** (#4952) *Built: a full path on the engine's disk, written by jobs on the background database lane (`fichero-server/tests/unit/jobs/test_synced_folder.py`).* the folder is named where the engine
  runs, and syncing is throttled background work.
- `source.sync.paused-with-background-work` — **[PARTIAL]** (#4952) *Built for writing; intake is not built (`fichero-server/tests/unit/jobs/test_synced_folder.py`).* writing and intake stop under Pause
  Background Work and catch up when it is resumed.
  Built (re-read 2026-11-30): intake exists now and runs as the folder's read job (`fichero-server/src/fichero_server/sync_folder.py`, `_queue_read`), queued like the write jobs; no test pins that nothing is taken in while background work is paused.
  Test (to write): `fichero-server/tests/unit/jobs/test_synced_folder_intake.py` pauses background work, puts an image in an intake-on folder, and checks nothing is taken in until resume.

In
- `source.sync.intake-is-opt-in` — **[OK]** (#4952) *Built in the engine: intake is off for a made folder until `PUT /api/sync-folders/{id}/intake`, after `GET` of the same gives what it would bring in, by kind (images, and files by format); an adopted folder has it on. **Built 2026-10-05 (app), not yet seen** (#5480): the folder's Inspector and setup's Your material show what intake would bring in, by format, with Take In and Leave (`PUT .../intake` on and off; `fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift`) (`fichero-server/tests/unit/jobs/test_synced_folder_intake.py`).* taking files in from the folder is switched on
  for each project and shows what it will bring in (counts by kind) before its first run.
  Built: `fichero-server/src/fichero_server/sync_folder.py` (`would_bring_in`, `set_intake`), `fichero/fichero/Models/SyncFolderStore.swift`. Tests: `fichero-server/tests/unit/jobs/test_synced_folder_intake.py::test_source_sync_intake_is_opt_in__nothing_comes_in_until_switched_on_after_its_preview`, `fichero-server/tests/unit/jobs/test_synced_folder_arrivals.py::test_source_sync_intake_is_opt_in__the_preview_counts_new_images_by_kind`, `fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift::inspectorShowsSyncedAndIntake`, `::takeInAndLeave`.
- `source.sync.one-import-path` — **[OK]** (#4952) *Built: files arriving in a folder with intake on are imported as one set through `import_file_set`, the path a drop of files takes (`POST /api/ingest/files`), so a layout file beside its image becomes its pass (`fichero-server/tests/unit/jobs/test_synced_folder_arrivals.py`).* files arriving through the synced folder go
  through the same import path as any other import.
- `source.sync.new-images-come-in` — **[PARTIAL]** (#4952, #5495) *Built: with intake on, the folder is watched while the engine runs, and an image put in it becomes a source, linked where it was put, with the project's automatic work as any import has it. Built 2026-10-07 (#5495): it lands in the project folder of the folder it was put in (the one importing the folder made, then its subfolders by name, made where missing), not at the project's root; a made folder, which no project folder came from, still lands its arrivals where any import does. The recipe of the subfolder it lands in is not built (`fichero-server/tests/unit/jobs/test_synced_folder_arrivals.py`, `fichero-server/tests/unit/jobs/test_synced_folder_restart.py`).* images added to the folder become sources and
  run the recipe of the folder they land in.
  Test (to write): `fichero-server/tests/unit/jobs/test_synced_folder_arrivals.py` puts an image in a subfolder that has its own recipe and checks that recipe, not the root's, runs on it.
- `source.sync.read-back-formats` — **[PARTIAL]** (#4952) *Built: a file that arrives in another format is listed (`not_read_back`) and not taken in; a synced folder writes no out-only format yet, so "the next rewrite asks first" has nothing to ask about (`fichero-server/tests/unit/jobs/test_synced_folder_arrivals.py`).* only files in a format Fichero can import
  (PAGE, ALTO, TEI) are read back; a change to any other file is listed as "changed outside; not
  read back", and the next rewrite of it asks first. Amended (owner 2026-12-19, #8125): a vault's Markdown is read
  back too, as proposals (`source.sync.vault.edits-come-back-as-proposals`); other Markdown stays out only.
  Test (to write): `fichero-server/tests/unit/jobs/test_synced_folder_arrivals.py` changes an out-only file outside, checks it is listed "changed outside; not read back", and that the next rewrite asks before replacing it.
- `source.sync.outside-edits-are-passes` — **[PARTIAL]** (#4952) *Built for files Fichero wrote or adopted: a changed one comes in through `format.import` as a new pass made by "edited outside Fichero", named with the file's time, which the working-pass ladder passes over until a person chooses it. The folder is watched while the engine runs, and read when the library opens, when intake is switched on, and when a write finds a file changed (`fichero-server/tests/unit/jobs/test_synced_folder_intake.py`).* a changed or new read-back file comes
  in as a new pass with provenance ("edited outside Fichero", the file's time) and overwrites
  nothing.
  Test (to write): `fichero-server/tests/unit/jobs/test_synced_folder_intake.py` puts a brand-new read-back file in the folder and checks it arrives as a pass made by "edited outside Fichero", with the file's time.
- `source.sync.conflicts-kept-both` — **[PARTIAL]** (#4952) *Built: both changed since the last write is found by two checksums (the file's and the exporter's output); the file's version comes in as a pass beside the project's, the file is no longer written, and `GET /api/sync-folders` lists it under `conflicts`. The Inspector and settling a conflict are not built (`fichero-server/tests/unit/jobs/test_synced_folder_intake.py`).* when project and file both changed since
  Fichero last wrote it, both are kept as passes and the conflict is shown in the source's
  Inspector.
  Test (to write): `fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift` checks the source's Inspector lists both passes of a conflict and that choosing one settles it.
- `source.sync.deleted-outside` — **[PARTIAL]** (#4952) *Built: a deleted file deletes nothing, is listed, and is written again on the next change to its source; Rebuild Folder is not built (`fichero-server/tests/unit/jobs/test_synced_folder_intake.py`).* a file deleted in the folder deletes nothing in
  the project; it is listed, and written again on the next change to its source or on Rebuild
  Folder.
  Test (to write): `fichero-server/tests/unit/jobs/test_synced_folder_intake.py` deletes a file, runs Rebuild Folder, and checks the file is written again.
- `source.sync.rescan-after-downtime` — **[OK]** (#4952, #5495) *Built: on library open, files changed or deleted while the engine was off are found and reported; with intake on they are handled as though seen live (an edit comes in as a pass). Fixed 2026-10-07 (#5495): a file that is already a document's own file (live, or in the trash) is never taken in again, however the folder is kept; before, an Index folder records rows only for the layout files it read, so every restart took each of its files in again as a new document at the project's root. A file added while the engine was off comes in once, in its folder (`fichero-server/tests/unit/jobs/test_synced_folder.py`, `fichero-server/tests/unit/jobs/test_synced_folder_intake.py`, `fichero-server/tests/unit/jobs/test_synced_folder_restart.py`).* on engine start the folder is compared
  with the recorded checksums, and changes made while the engine was off are handled as though
  seen live; nothing the project already holds comes in again.
- `source.sync.duplicates-repair` — **[OK]** (#5495) *Built 2026-10-07: `GET /api/sync-folders/duplicates` is the dry run (each file of a synced folder held by more than one live document: the one kept, the first made, in its folder, and the ones that would go, each with its passes); `POST /api/sync-folders/duplicates/remove` is the audited, undoable `sync.remove_duplicates`, which sends to the trash only documents the dry run lists to remove (a kept one, or one no longer a duplicate, is refused with 409 and nothing moves); undo restores them (`fichero-server/tests/unit/jobs/test_synced_folder_restart.py`). Not built: the app's view of it, and the CLI and MCP verbs.* documents a
  defect duplicated (the same file, two documents) can be found and removed by a person, after a
  dry run that says what would go; nothing is removed automatically, and the removal is undoable.

Ownership and layout
- `source.sync.never-overwrites-a-stranger` — **[OK]** (#4952) *Built: a file Fichero did not write, or one changed since, is left and reported (`fichero-server/tests/unit/jobs/test_synced_folder.py`).* Fichero overwrites only files it
  wrote itself, known by a checksum it recorded; any other file in the way is left and reported.
- `source.sync.fixed-layout` — **[OK]** (#4952) *Built: one subfolder per format, `<title>--<lasting id><extension>` (`fichero-server/tests/unit/jobs/test_synced_folder.py`).* a made folder's layout is chosen by Fichero and is
  the same for every project.
- `source.sync.four-ways-in` — **[PARTIAL]** (#4952) *Built: the engine's folder import takes `mode: index`, which leaves the originals in place, changes no file and adopts the folder (`fichero-server/tests/unit/jobs/test_adopted_folder.py`). Built 2026-10-04 (app): setup's Your Material screen asks the way in (Link, Copy, Move, Index, each saying what it does to the originals; Link the default), saves it with the project's answers, and its Add a Folder… imports with it, `index` sent as `index` (`IngestMode.index`, `RecipeSetupStore.addFolder`; `fichero/Tests/Unit/general/Models/RecipeSetupFlowTests.swift`). Default taken 2026-10-04 (design lead), awaiting the maintainer's ruling: Index is a folder way in; loose files chosen with Index are linked. Not built: the import menus and drops still offer Link, Copy and Move only, and do not start from the project's saved choice.* setup and import offer Link, Copy, Move and Index with what each does to the originals; Link, Copy and Move are built (ingest `mode`). A fifth way, **Keep arranged** (ruled 2026-10-05, #5480), and setup's use of `/api/sync-folders` for Index are specified once in `models-chains-and-projects.md` section 7b (`source.onboard.five-ways-in`, `source.onboard.index-ties-the-folder`, `source.onboard.keep-arranged`).
  Test (to write): `fichero/Tests/Unit/general/Models/RecipeSetupFlowTests.swift` checks the import menus and drops offer Index and start from the project's saved way in.
- `source.sync.adopt-existing-folder` — **[PARTIAL]** (#4952) *Built: an Index import of PAGE or ALTO files paired with their images adopts the folder in its own layout and records each file's checksum at read; a change to the page is written back into the same file in the same format, only while it is unchanged since; a file changed meanwhile is left and reported. Adopting turns intake on: edits made in the folder come in as passes, and a conflict keeps both. Not built: the match shown for correction, and a TEI file spanning several images (`fichero-server/tests/unit/jobs/test_adopted_folder.py`, `fichero-server/tests/unit/jobs/test_synced_folder_intake.py`).* importing a folder of TEI, ALTO or PAGE XML
  can make it the synced folder: it keeps its own layout, each file is matched to its source (the
  match shown for correction), work in Fichero is written back into the same file in the same
  format, edits made in the folder come in as passes, and a file changed since it was read is a
  conflict with both kept.
  Test (to write): `fichero-server/tests/unit/jobs/test_adopted_folder.py` adopts a TEI file naming several images and checks each match is listed for correction.
- `source.sync.folder-is-a-projection` — **[GAP]** (#4952) the folder can be deleted and remade from
  the project with Rebuild Folder.
- `source.sync.untie-leaves-files` — **[PARTIAL]** (#4952) *Built: untying stops writing and leaves the files; intake is not built (`fichero-server/tests/unit/jobs/test_synced_folder.py`). **Built 2026-10-05 (app), not yet seen** (#5480): Untie… in the folder's Inspector asks, then `DELETE /api/sync-folders/{id}`, saying the files stay (`fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift`).* untying a folder stops writing and intake and
  leaves its files on disk.
  Built (re-read 2026-11-30): intake exists now, and `untie` stops the folder's watcher as well as its writes (`fichero-server/src/fichero_server/sync_folder.py`, `untie` calls `_unwatch`); no test pins that a file put in an untied folder is not taken in.
  Test (to write): `fichero-server/tests/unit/jobs/test_synced_folder.py` unties a folder, puts an image in it, and checks nothing is taken in.
- `source.sync.status-in-inspector` — **[PARTIAL]** (#4952) *Built: `GET /api/sync-folders` gives place, formats, last write, pending, and files written, in the way, changed and deleted outside, conflicts, and whether intake is on; the Inspector is not built (`fichero-server/tests/unit/jobs/test_synced_folder.py`). **Built 2026-10-05 (app), not yet seen** (#5480): a folder's Inspector (Source › Info) shows that it is synced (its own layout or Fichero's), its place, formats, files waiting to be written, conflicts, files changed or deleted outside, files in the way and files not read back, with Untie…; a folder that is not synced shows nothing (`SyncFolderStore`, `SyncedFolderSection`; `fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift`). **Built 2026-10-05 (app), not yet seen** (#5480): the section shows how the folder is kept, Index or Keep arranged, and switches it; Keep arranged first shows the dry run (how many files would move, three of the new paths, or the engine's refusal) with Arrange and Cancel, and nothing moves until Arrange (`SyncFolderStore.choose`, `confirmKeepArranged`; `fichero/Tests/Unit/general/Models/KeepArrangedTests.swift`). *Not built: last write shown.* the Inspector shows each synced folder's
  place, formats, last write, pending files, conflicts, files changed or deleted outside, and files
  in the way that Fichero did not write.
  Test (to write): `fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift` checks the Inspector shows the folder's last write.

Storage beyond the local disk (#7248)
- `source.sync.storage-backend` — **[GAP]** (#7248) originals can live on a network share or an object store instead of the
  local disk: the engine reads and writes them through one storage interface (the local disk is its first backend), a share
  that is offline is reported as unavailable and never treated as files deleted outside, and a backend never copies an
  original that is meant to stay linked. Test (to write): `test_original_storage.py`.

The project as text (the vault, #8125)
- `source.sync.vault.one-more-synced-folder` — **[GAP]** (#8125) the vault is a synced folder of format `vault`,
  written by this mechanism from the one record stream; its default place is `vault/` beside the library's
  database on the engine's disk. *Tests:* test_vault_written.py (tying a vault writes it through the synced
  folder's job; no second writer).
- `source.sync.vault.file-per-record` — **[GAP]** (#8125) one Markdown file with YAML front matter per entity,
  statement (in `statements/<layer>/`), source, page, brief, lead and finding, named `<label>--<lasting id>.md`;
  every reference to another record is a wikilink `[[<file stem>|<label>]]`. *Tests:* test_vault_written.py (a
  fixture project gives one file per record in its folder; every reference is a wikilink).
- `source.sync.vault.opens-as-markdown` — **[GAP]** (#8125) the vault opens as it is in Obsidian: every file parses
  as CommonMark with YAML front matter, and every wikilink names a file in the vault. *Tests:*
  test_vault_opens_as_markdown.py (every file parses; every wikilink resolves; no file needs a Fichero-only
  syntax).
- `source.sync.vault.deterministic` — **[GAP]** (#8125) the same project state writes byte-identical files (NFC,
  LF, one YAML style, lists sorted by id, no write time), and a write that changes nothing rewrites no file.
  *Tests:* test_vault_deterministic.py (written twice, and from records loaded in another order: the same
  bytes; a no-op write leaves every file's time alone).
- `source.sync.vault.images-referenced` — **[GAP]** (#8125) no image is copied into the vault; a page or source
  names its image by checksum, engine path and IIIF URL. *Tests:* test_vault_written.py (no image file in the
  vault; each page file has the three references).
- `source.sync.vault.statement-anchor-and-citations` — **[GAP]** (#8125) every statement file carries its anchor
  (source, page, segment, span in logical order), its citations, its layer, its maker and its state. *Tests:*
  test_vault_written.py (a statement from a right-to-left page keeps its logical-order span; an outside
  statement's file has its address, date, quote and snapshot hash).
- `source.sync.vault.private-by-default` — **[GAP]** (#8125) restricted records are left out, a link to one is
  written as plain text, the loss report names it, and Fichero sends nothing from the vault off the Mac.
  *Tests:* test_vault_written.py (a restricted page is absent; no wikilink names it; the loss report lists it).
- `source.sync.vault.edits-come-back-as-proposals` — **[GAP]** (#8125) a changed or new vault file comes back as
  proposals in the review list, one per changed field, made by "edited outside Fichero"; a new statement with
  neither anchor nor citation is refused with its reason; a file whose front matter does not parse is listed
  and proposes nothing; nothing is written straight into the record. *Tests:* test_vault_edits_are_proposals.py
  (round trip: an edited label is a proposal; accepted, the next write gives the edited file back byte for byte;
  a broken front matter proposes nothing).
- `source.sync.vault.conflict-is-a-contradiction` — **[GAP]** (#8125) a field changed in both the record and the
  file since the last write is a contradiction row in the review list, both values shown, and the file waits
  until it is decided. *Tests:* test_vault_conflict_contradiction.py (both changed: one contradiction row, the
  file unchanged until the decision).
- `source.sync.vault.git-optional-and-local` — **[GAP]** (#8125) with git turned on, Fichero commits each write as
  one commit of only the files it wrote, makes no repository unasked, adds no remote and never pushes. *Tests:*
  test_vault_git_local.py (one commit per write; a file the person changed and did not commit is left out of
  it; no remote and no push after a run; no repository, no commit).
- `source.sync.vault.branches-are-interpretations` — **[GAP]** (#8125) Fichero writes only to the tied branch and
  pauses while another is checked out; a branch the person marks as an interpretation reads back as one
  hermeneutic interpretation named by the branch. *Tests:* test_vault_git_branches.py (another branch checked out: no write and the status
  says so; a branch's changes are proposals grouped under its name).
- `source.sync.vault.findings-train-is-a-merge` — **[GAP]** (#8125, #6957) a lead's findings are written on a branch
  of their own, one commit per finding, and landing them is one merge commit with the landing's summary.
  *Tests:* test_vault_findings_train.py (three findings: three commits on the lead's branch; landing: one merge
  commit on the tied branch).
- `source.sync.vault.tinderbox-same-model` — **[GAP]** (#8125) the Tinderbox integration writes the vault's records:
  a note per file in a container per folder, attributes from the front matter, links from the wikilinks, a note
  matched by the record id it holds; notes read back come in as proposals. *Tests:*
  test_tinderbox_maps_vault_model.py (the AppleScript built for a fixture record names its front matter keys and
  its links; a second export updates the note with that id; no Tinderbox needed in the test).

## Build order

The engine's code is `fichero-server/src/fichero_server/sync_folder.py` and its routes; the app's is `SyncFolderStore`
and the folder's Inspector section. Step 2.2 also needs the exporter's one filter for restricted material
(`source.rights.exports-leave-out` in `rights-and-access.md`), which is that spec's step, not this one's.
Step N.x is wave N: a wave depends only on earlier waves, and steps of one wave that share a file say `After:`.

### Stage 1 — The built halves are finished and pinned

#### Step 1.1 — Intake stops under Pause Background Work and after untying, and catches up on resume (#4952)
- Status: open
- Behaviours: `source.sync.paused-with-background-work`, `source.sync.untie-leaves-files`
- Tests: fichero-server/tests/unit/jobs/test_synced_folder_intake.py (extended), fichero-server/tests/unit/jobs/test_synced_folder.py (extended)
- Files: fichero-server/src/fichero_server/sync_folder.py, fichero-server/tests/unit/jobs/test_synced_folder_intake.py, fichero-server/tests/unit/jobs/test_synced_folder.py
- Done when: test_synced_folder_intake.py: an image put in an intake-on folder while background work is paused is not taken in until resume; test_synced_folder.py: an image put in an untied folder is never taken in
- Size: S

#### Step 1.2 — Rebuild Folder writes a deleted file, or the whole folder, again from the project (#4952)
- Status: open
- Behaviours: `source.sync.folder-is-a-projection`, `source.sync.deleted-outside`
- Tests: fichero-server/tests/unit/jobs/test_synced_folder.py (extended), fichero-server/tests/unit/jobs/test_synced_folder_intake.py (extended), fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift (extended)
- Files: fichero-server/src/fichero_server/sync_folder.py, fichero/fichero/Models/SyncFolderStore.swift, fichero-server/tests/unit/jobs/test_synced_folder.py, fichero-server/tests/unit/jobs/test_synced_folder_intake.py, fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift
- After: Step 1.1 (shares sync_folder.py and both test files)
- Done when: test_synced_folder.py: a folder deleted from disk is written whole again by Rebuild Folder, and a file in the way that Fichero did not write is left and reported; SyncFolderStoreTests.swift: the Inspector's Rebuild Folder calls the engine
- Size: M

#### Step 1.3 — A new read-back file comes in as a pass with its provenance, and a changed out-only file is asked about before it is rewritten (#4952)
- Status: open
- Behaviours: `source.sync.outside-edits-are-passes`, `source.sync.read-back-formats`
- Tests: fichero-server/tests/unit/jobs/test_synced_folder_intake.py (extended), fichero-server/tests/unit/jobs/test_synced_folder_arrivals.py (extended)
- Files: fichero-server/src/fichero_server/sync_folder.py, fichero-server/tests/unit/jobs/test_synced_folder_intake.py, fichero-server/tests/unit/jobs/test_synced_folder_arrivals.py
- After: Step 1.2 (shares sync_folder.py and test_synced_folder_intake.py)
- Done when: test_synced_folder_intake.py: a new PAGE file in the folder is a pass made by "edited outside Fichero" with the file's time; test_synced_folder_arrivals.py: a changed out-only file is listed "changed outside; not read back" and its next rewrite asks first
- Size: M

### Stage 2 — A folder of part of a project, and what stays out

#### Step 2.1 — A folder of the project has its own synced folder, and an image that lands in a subfolder runs that subfolder's recipe (#4952)
- Status: open
- Behaviours: `source.sync.one-mechanism-many-folders`, `source.sync.new-images-come-in`
- Tests: fichero-server/tests/unit/jobs/test_synced_folder.py (extended), fichero-server/tests/unit/jobs/test_synced_folder_arrivals.py (extended)
- Files: fichero-server/src/fichero_server/sync_folder.py, fichero-server/tests/unit/jobs/test_synced_folder.py, fichero-server/tests/unit/jobs/test_synced_folder_arrivals.py
- Done when: test_synced_folder.py: a folder of the project tied to its own synced folder writes only that folder's sources; test_synced_folder_arrivals.py: an image put in a subfolder runs that subfolder's recipe
- Size: M

#### Step 2.2 — Restricted material is left out of the folder unless deliberately included (#4952)
- Status: open
- Behaviours: `source.sync.restricted-stays-out`
- Tests: fichero-server/tests/unit/jobs/test_synced_folder.py (extended)
- Files: fichero-server/src/fichero_server/sync_folder.py, fichero-server/tests/unit/jobs/test_synced_folder.py
- After: Step 2.1 (shares sync_folder.py and test_synced_folder.py)
- Depends on: 2.1
- Done when: test_synced_folder.py: a restricted page is absent from the written folder unless the folder deliberately includes restricted material, and the loss report names what was left out
- Size: S

### Stage 3 — Adopted folders and conflicts

#### Step 3.1 — Adopting shows each file's match for correction, and adopts a TEI file that spans several images (#4952)
- Status: open
- Behaviours: `source.sync.adopt-existing-folder`
- Tests: fichero-server/tests/unit/jobs/test_adopted_folder.py (extended), fichero/Tests/Unit/general/Models/ (to write: the match shown for correction)
- Files: fichero-server/src/fichero_server/sync_folder.py, fichero-server/tests/unit/jobs/test_adopted_folder.py
- Done when: test_adopted_folder.py: a TEI file naming several images adopts, and each file's match to its source is listed for correction
- Size: M

#### Step 3.2 — A conflict is shown in the source's Inspector with both passes side by side, and a person settles it (#4952)
- Status: open
- Behaviours: `source.sync.conflicts-kept-both`
- Tests: fichero-server/tests/unit/jobs/test_synced_folder_intake.py (extended), fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift (extended)
- Files: fichero-server/src/fichero_server/sync_folder.py, fichero/fichero/Models/SyncFolderStore.swift, fichero/fichero/Views/Inspector/Source/Folder/SyncedFolderSection.swift, fichero-server/tests/unit/jobs/test_synced_folder_intake.py, fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift
- After: Step 3.1 (shares sync_folder.py)
- Done when: SyncFolderStoreTests.swift: a conflict lists both passes and choosing one settles it; test_synced_folder_intake.py: settling writes the chosen pass and keeps the other
- Size: M

### Stage 4 — The app's remaining pieces

#### Step 4.1 — The folder's Inspector shows when the folder was last written (#4952)
- Status: open
- Behaviours: `source.sync.status-in-inspector`
- Tests: fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift (extended)
- Files: fichero/fichero/Models/SyncFolderStore.swift, fichero/fichero/Views/Inspector/Source/Folder/SyncedFolderSection.swift, fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift
- Done when: SyncFolderStoreTests.swift: the folder's Inspector section shows the last write time the engine reports
- Size: S

#### Step 4.2 — The import menus and drops offer Index and start from the project's saved way in (#4952)
- Status: open
- Behaviours: `source.sync.four-ways-in`
- Tests: fichero/Tests/Unit/general/Models/RecipeSetupFlowTests.swift (extended)
- Files: fichero/fichero/Models/RecipeSetupStore.swift, fichero/fichero/Views/Sidebar/ItemRow/SidebarItemRow+DropHandlers.swift, fichero/Tests/Unit/general/Models/RecipeSetupFlowTests.swift
- Done when: RecipeSetupFlowTests.swift: the import menus and drops offer Index and start from the project's saved way in
- Size: S

### Stage 5 — The project as text: the vault (#8125)

Each step is about one day. The vault's writer is one more format behind the synced folder's write job, fed by the
record stream; Step 5.1 also gives `export/open-standards-profile.md` its `profile.views.vault-is-a-view`.

#### Step 5.1 — The vault written: a file per record, wikilinks, images referenced, statements anchored, private left out (#8125)
- Status: open
- Behaviours: `source.sync.vault.one-more-synced-folder`, `source.sync.vault.file-per-record`, `source.sync.vault.images-referenced`, `source.sync.vault.statement-anchor-and-citations`, `source.sync.vault.private-by-default`
- Tests: test_vault_written.py (not yet written)
- Files: vault.py (to write), fichero-server/src/fichero_server/sync_folder.py, test_vault_written.py (to write)
- Depends on: 2.2
- Done when: test_vault_written.py: a fixture project gives one file per record in its folder, every reference is a wikilink, no image is copied, a restricted page is absent and named in the loss report
- Size: M

#### Step 5.2 — The same project writes the same bytes, and the folder opens as Markdown (#8125)
- Status: open
- Behaviours: `source.sync.vault.deterministic`, `source.sync.vault.opens-as-markdown`
- Tests: test_vault_deterministic.py (not yet written), test_vault_opens_as_markdown.py (not yet written)
- Files: vault.py, test_vault_deterministic.py (to write), test_vault_opens_as_markdown.py (to write)
- After: Step 5.1 (shares vault.py)
- Depends on: 5.1
- Done when: test_vault_deterministic.py: two writes, and one from records loaded in another order, give the same bytes and a no-op write leaves every file's time alone; test_vault_opens_as_markdown.py: every file parses and every wikilink resolves
- Size: S

#### Step 5.3 — Vault edits come back as proposals: the round trip vault to database and back (#8125)
- Status: open
- Behaviours: `source.sync.vault.edits-come-back-as-proposals`, `source.sync.read-back-formats`
- Tests: test_vault_edits_are_proposals.py (not yet written)
- Files: vault_readback.py (to write), fichero-server/src/fichero_server/sync_folder.py, test_vault_edits_are_proposals.py (to write)
- After: Step 1.3 (shares sync_folder.py)
- Depends on: 5.2, 1.3
- Done when: test_vault_edits_are_proposals.py: an edited label is one proposal, accepted it writes the edited file back byte for byte, and a broken front matter proposes nothing
- Size: M

### Stage 6 — Storage beyond the local disk (#7248)

#### Step 6.1 — Originals are read and written through one storage interface, the local disk its first backend (#7248)
- Status: open
- Behaviours: `source.sync.storage-backend`
- Tests: test_original_storage.py (not yet written)
- Files: storage.py (to write), fichero-server/src/fichero_server/sync_folder.py, test_original_storage.py (to write)
- After: Step 5.3 (shares sync_folder.py)
- Done when: test_original_storage.py: the synced folder reads and writes through the interface with the local disk behind it, with every existing synced-folder test still passing, and a backend that reports itself offline is listed as unavailable and not as files deleted outside
- Size: M

### Stage 7 — The vault's later halves

#### Step 7.1 — A field changed on both sides is a contradiction in the review list (#8125)
- Status: open
- Behaviours: `source.sync.vault.conflict-is-a-contradiction`
- Tests: test_vault_conflict_contradiction.py (not yet written)
- Files: vault_readback.py, test_vault_conflict_contradiction.py (to write)
- Depends on: 5.3
- Done when: test_vault_conflict_contradiction.py: a field changed in both record and file is one contradiction row with both values shown and the file unchanged until decided
- Size: S

#### Step 7.2 — Optional local git: one commit per write, no remote, no push (#8125)
- Status: open
- Behaviours: `source.sync.vault.git-optional-and-local`
- Tests: test_vault_git_local.py (not yet written)
- Files: vault_git.py (to write), test_vault_git_local.py (to write)
- Depends on: 5.2
- Done when: test_vault_git_local.py: one commit per write containing only the files Fichero wrote, no repository made unasked, no remote and no push
- Size: S

#### Step 7.3 — Tinderbox writes and reads the vault's model (#8125)
- Status: open
- Behaviours: `source.sync.vault.tinderbox-same-model`
- Tests: test_tinderbox_maps_vault_model.py (not yet written)
- Files: vault_tinderbox.py (to write), test_tinderbox_maps_vault_model.py (to write)
- Depends on: 5.3
- Done when: test_tinderbox_maps_vault_model.py: the AppleScript built for a fixture record names its front matter keys and links, and a second export updates the note holding that id
- Size: S

### Stage 8 — Branches as interpretations

#### Step 8.1 — Branches as interpretations, and a findings train as a merge (#8125)
- Status: open
- Behaviours: `source.sync.vault.branches-are-interpretations`, `source.sync.vault.findings-train-is-a-merge`
- Tests: test_vault_git_branches.py (not yet written), test_vault_findings_train.py (not yet written)
- Files: vault_git.py, test_vault_git_branches.py (to write), test_vault_findings_train.py (to write)
- After: Step 7.2 (shares vault_git.py)
- Depends on: 5.3, 7.2
- Done when: test_vault_git_branches.py: another branch checked out means no write and the status says so, and a marked branch's changes are proposals grouped under its name; test_vault_findings_train.py: three findings are three commits on the lead's branch and landing is one merge commit
- Size: M

## Test matrix

To be filled at approval. The legs it will need: backend tests on a temporary folder (write, edit
outside, conflict, delete, rename, stranger file, restart with changes made while stopped,
adoption of a TEI folder written by another tool); a load test on a folder of thousands of files
(bounded writing, no CPU peg).

## Open questions (with recommendations)

1. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: out only for now. **Markdown both ways?** An Obsidian vault is edited by hand, and people will expect edits to
   come back. *Recommend:* out only until `formats-and-training.md` defines how Markdown maps to
   readings; then it joins the read-back formats with no change here. **Changed for the vault** (owner
   2026-12-19, #8125): a vault's Markdown comes back, as proposals through the review list, never straight to the
   record (`source.sync.vault.edits-come-back-as-proposals`); any other Markdown stays out only.
4. **Ruled** (manager 2026-12-27, engineering; the owner may change it): label and id, as recommended. **A vault file's name: label and id, or id alone?** `<label>--<id>.md` reads well in Obsidian
   but renaming a name renames its file and rewrites every file that links it; `<id>.md` with the label in the
   front matter's `aliases` keeps diffs small but shows ids as titles. *Recommend:* label and id, as the fixed
   layout does.
5. **Ruled** (manager 2026-12-27, engineering; the owner may change it): only marked branches, as recommended. **Branches as interpretations: only marked branches, or every branch?** *Recommend:* only a
   branch the person marks in the folder's status as an interpretation (as written); other branches are the
   person's own drafts and are left alone.
2. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: "edited outside Fichero", never assumed to be a person's. **Who made an outside edit, in a relaxed project?** A file's edit carries no author.
   *Recommend:* "edited outside Fichero", counted as a person's only when the person says it was
   theirs (as written); never assumed.
3. **Answered** (design lead 2026-10-04, applying the spec's lean): The same quiet period Activity uses after a correction. **How long is the quiet period before a rewrite?** *Recommend:* the same quiet period the
   activity system uses for re-extraction after a correction, so a run of corrections makes one
   write.

6. **Open** (#7248, owner). **Which storage backends first: a mounted network share (SMB or NFS), or an S3-compatible object store?**
   *Recommend:* the mounted share first (Step 6.1's interface plus a path on a mount, no credentials in Fichero), and an
   S3-compatible store only when a project asks for it, with its keys kept in the Keychain.

Older questions: see `source-model.md`.

## Future (ideas, not scheduled)
- (#4463) Future section: a fifth file mode MANAGED (Fichero owns layout in an iCloud Drive folder, which becomes the sync channel); product vision.
