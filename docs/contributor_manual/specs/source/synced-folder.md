# Source Model — The synced folder — Design Spec (#9055)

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

## Behaviors (each cites the spec track #9055, milestone `synced-folder`; the write half of a made folder is built)

Out
- `source.sync.out-is-the-exporters` — **[OK]** (#9055) *Built 2026-10-04: each file is the exporter's own output, byte for byte (`fichero-server/tests/unit/jobs/test_synced_folder.py`).* writing outputs as the work goes on is the *Built note (#7197): the utility-QoS throttle test is macOS-only, skipped elsewhere with its reason.*
  exporter's continuous export (→ #4640), fed by this model; no second export path exists.
- `source.sync.one-mechanism-many-folders` — **[PARTIAL]** (#9055, #4640) *Built: several folders, each naming its formats, one mechanism; a folder of part of a project is not built (`fichero-server/tests/unit/jobs/test_synced_folder.py`).* a project or one of its
  folders can have several synced folders, each the destination of an export step naming its
  formats, all through the same mechanism.
  Test (to write): `test_synced_folder.py` ties a folder of the project (not the whole project) and checks the folder's outputs hold only that folder's sources.
- `source.sync.writes-the-record-or-says-so` — **[OK]** (#9055) *Built: the working pass is written, each line with its counted reading; the lines whose reading a machine made and nobody chose are counted in the file (`fichero-machine-made-lines`), in its loss report and in the export's choices (`fichero-server/tests/unit/jobs/test_synced_folder.py`).* the folder holds the working pass
  and chosen readings; an unchosen machine reading written there is marked machine-made in the
  file and its loss report.
- `source.sync.outputs-follow-edits` — **[PARTIAL]** (#9055) *Built: a change queues its pages' rewrite in the change's own transaction, after a quiet period that each new change pushes later, as a `write-to-folder` job in Activity (`fichero-server/tests/unit/jobs/test_synced_folder.py`). Not built: no test asserts that a page the change did not touch is left alone.* the files holding a changed segment or
  reading are rewritten after a short quiet period, as an export job in Activity; files the change
  did not touch are not rewritten.
  Test (to write): `test_synced_folder.py` asserts the page that did not change keeps its file's time and checksum after another page's correction (the existing test makes the other document and never asserts on it). Step 1.1.
- `source.sync.atomic-writes` — **[OK]** (#4640) *Built: a temporary file beside it, renamed into place (`fichero-server/tests/unit/jobs/test_synced_folder.py`).* every file is written to a temporary file and
  renamed into place, so no other program can read a half-written file.
- `source.sync.files-say-what-they-hold` — **[OK]** (#9055) *Built: `fichero-pass`, `fichero-reading-order`, `fichero-reading-kind` in the file, `<file>.loss.json` beside it (`fichero-server/tests/unit/jobs/test_synced_folder.py`).* each file names its pass, reading
  order and reading kind, with its loss report beside it.
- `source.sync.files-carry-ids` — **[OK]** (#9055) *Built: `fichero-source` in PAGE's MetadataItem, ALTO's fileIdentifier, TEI's idno, and read back by each format's reader; a renamed or moved file is matched to its source by it (`fichero-server/tests/unit/jobs/test_synced_folder.py`, `fichero-server/tests/unit/jobs/test_synced_folder_arrivals.py`).* each written file carries its source's lasting
  id, so a renamed or moved file is still matched to its source.
- `source.sync.restricted-stays-out` — **[GAP]** (#9055) restricted material is left out of the
  folder unless deliberately included.
  Not built: a page restricted after it was written has its file removed, or left and listed if changed outside (Step 2.2).
  Test (to write): `test_synced_folder.py` (Step 2.2).
- `source.sync.unavailable-is-not-deleted` — **[GAP]** (#9055) a tied folder whose root is missing (a share or an
  external disk that is offline) is unavailable: nothing is written, no folder is made at the bare path, no file is
  marked deleted outside, and the status says so; when the root is back, the files are as they were. (Today `read()` and
  `rescan()` mark every file deleted and the next change makes the folder again.)
  Test (to write): `test_synced_folder.py` and `test_synced_folder_intake.py` (Step 1.0).
- `source.sync.stale-files-are-removed` — **[GAP]** (#9055) when a source is renamed, trashed or made restricted,
  Fichero removes (to the Trash) or renames only a file it wrote and that is unchanged since, by its recorded checksum;
  a changed one is left and listed; a file it did not write is never touched. The folder matches the library.
  Test (to write): `test_synced_folder.py` (Step 1.4).
- `source.sync.large-folders-stay-light` — **[GAP]** (#9055) a folder of thousands of files is read, rescanned and
  previewed with bounded file reads and no CPU peg: only a file whose size or time changed is hashed again, and one
  watcher event does not read every XML in the tree.
  Test (to write): `test_synced_folder_load.py` (Step 3.5).
- `source.sync.engine-side-and-throttled` — **[OK]** (#9055) *Built: a full path on the engine's disk, written by jobs on the background database lane (`fichero-server/tests/unit/jobs/test_synced_folder.py`).* the folder is named where the engine
  runs, and syncing is throttled background work.
- `source.sync.paused-with-background-work` — **[PARTIAL]** (#9055) *Built for writing; intake is not built (`fichero-server/tests/unit/jobs/test_synced_folder.py`).* writing and intake stop under Pause
  Background Work and catch up when it is resumed.
  Built (re-read 2026-11-30): intake exists now and runs as the folder's read job (`fichero-server/src/fichero_server/sync_folder.py`, `_queue_read`), queued like the write jobs; no test pins that nothing is taken in while background work is paused.
  Test (to write): `test_synced_folder_intake.py` pauses background work, puts an image in an intake-on folder, and checks nothing is taken in until resume.

In
- `source.sync.intake-is-opt-in` — **[OK]** (#9055) *Built in the engine: intake is off for a made folder until `PUT /api/sync-folders/{id}/intake`, after `GET` of the same gives what it would bring in, by kind (images, and files by format); an adopted folder has it on. **Built 2026-10-05 (app), not yet seen** (#5480): the folder's Inspector and setup's Your material show what intake would bring in, by format, with Take In and Leave (`PUT .../intake` on and off; `fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift`) (`fichero-server/tests/unit/jobs/test_synced_folder_intake.py`).* taking files in from the folder is switched on
  for each project and shows what it will bring in (counts by kind) before its first run.
  Built: `fichero-server/src/fichero_server/sync_folder.py` (`would_bring_in`, `set_intake`), `fichero/fichero/Models/SyncFolderStore.swift`. Tests: `fichero-server/tests/unit/jobs/test_synced_folder_intake.py::test_source_sync_intake_is_opt_in__nothing_comes_in_until_switched_on_after_its_preview`, `fichero-server/tests/unit/jobs/test_synced_folder_arrivals.py::test_source_sync_intake_is_opt_in__the_preview_counts_new_images_by_kind`, `fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift::inspectorShowsSyncedAndIntake`, `::takeInAndLeave`.
- `source.sync.one-import-path` — **[OK]** (#9055) *Built: files arriving in a folder with intake on are imported as one set through `import_file_set`, the path a drop of files takes (`POST /api/ingest/files`), so a layout file beside its image becomes its pass (`fichero-server/tests/unit/jobs/test_synced_folder_arrivals.py`).* files arriving through the synced folder go
  through the same import path as any other import.
- `source.sync.new-images-come-in` — **[PARTIAL]** (#9055, #5495) *Built: with intake on, the folder is watched while the engine runs, and an image put in it becomes a source, linked where it was put, with the project's automatic work as any import has it. Built 2026-10-07 (#5495): it lands in the project folder of the folder it was put in (the one importing the folder made, then its subfolders by name, made where missing), not at the project's root; a made folder, which no project folder came from, still lands its arrivals where any import does. The recipe of the subfolder it lands in is not built (`fichero-server/tests/unit/jobs/test_synced_folder_arrivals.py`, `fichero-server/tests/unit/jobs/test_synced_folder_restart.py`).* images added to the folder become sources and
  run the recipe of the folder they land in.
  Test (to write): `test_synced_folder_arrivals.py` puts an image in a subfolder that has its own recipe and checks that recipe, not the root's, runs on it.
- `source.sync.read-back-formats` — **[PARTIAL]** (#9055) *Built: a file that arrives in another format is listed (`not_read_back`) and not taken in; a synced folder writes no out-only format yet, so "the next rewrite asks first" has nothing to ask about (`fichero-server/tests/unit/jobs/test_synced_folder_arrivals.py`).* only files in a format Fichero can import
  (PAGE, ALTO, TEI) are read back; a change to any other file is listed as "changed outside; not
  read back", and the next rewrite of it asks first. Amended (owner 2026-12-19, #8125): a vault's Markdown is read
  back too, as proposals (`source.sync.vault.edits-come-back-as-proposals`); other Markdown stays out only.
  Test (to write): `test_synced_folder_arrivals.py` changes an out-only file outside, checks it is listed "changed outside; not read back", and that the next rewrite asks before replacing it.
- `source.sync.outside-edits-are-passes` — **[PARTIAL]** (#9055) *Built for files Fichero wrote or adopted: a changed one comes in through `format.import` as a new pass made by "edited outside Fichero", named with the file's time, which the working-pass ladder passes over until a person chooses it. The folder is watched while the engine runs, and read when the library opens, when intake is switched on, and when a write finds a file changed (`fichero-server/tests/unit/jobs/test_synced_folder_intake.py`).* a changed or new read-back file comes
  in as a new pass with provenance ("edited outside Fichero", the file's time) and overwrites
  nothing.
  Test (to write): `test_synced_folder_intake.py` puts a brand-new read-back file in the folder and checks it arrives as a pass made by "edited outside Fichero", with the file's time.
- `source.sync.conflicts-kept-both` — **[PARTIAL]** (#9055) *Built: both changed since the last write is found by two checksums (the file's and the exporter's output); the file's version comes in as a pass beside the project's, the file is no longer written, and `GET /api/sync-folders` lists it under `conflicts`. The Inspector and settling a conflict are not built (`fichero-server/tests/unit/jobs/test_synced_folder_intake.py`).* when project and file both changed since
  Fichero last wrote it, both are kept as passes and the conflict is shown in the source's
  Inspector.
  Test (to write): `SyncFolderStoreTests.swift` checks the source's Inspector lists both passes of a conflict and that choosing one settles it.
- `source.sync.deleted-outside` — **[PARTIAL]** (#9055) *Built: a deleted file deletes nothing, is listed, and is written again on the next change to its source; Rebuild Folder is not built (`fichero-server/tests/unit/jobs/test_synced_folder_intake.py`).* a file deleted in the folder deletes nothing in
  the project; it is listed, and written again on the next change to its source or on Rebuild
  Folder.
  Test (to write): `test_synced_folder_intake.py` deletes a file, runs Rebuild Folder, and checks the file is written again.
- `source.sync.rescan-after-downtime` — **[OK]** (#9055, #5495) *Built: on library open, files changed or deleted while the engine was off are found and reported; with intake on they are handled as though seen live (an edit comes in as a pass), except that the open's read is queued paused and held for the launch alert, and runs on Continue (owner 2026-11-13; `fichero-server/tests/unit/jobs/test_rescan_at_open_holds_for_the_alert_6584.py`). Fixed 2026-10-07 (#5495): a file that is already a document's own file (live, or in the trash) is never taken in again, however the folder is kept; before, an Index folder records rows only for the layout files it read, so every restart took each of its files in again as a new document at the project's root. A file added while the engine was off comes in once, in its folder (`fichero-server/tests/unit/jobs/test_synced_folder.py`, `fichero-server/tests/unit/jobs/test_synced_folder_intake.py`, `fichero-server/tests/unit/jobs/test_synced_folder_restart.py`).* on engine start the folder is compared
  with the recorded checksums, and changes made while the engine was off are handled as though
  seen live (the open's read waits for the launch alert's Continue); nothing the project already holds comes in again.
- `source.sync.duplicates-repair` — **[PARTIAL]** (#5495) *Built 2026-10-07: `GET /api/sync-folders/duplicates` is the dry run (each file of a synced folder held by more than one live document: the one kept, the first made, in its folder, and the ones that would go, each with its passes); `POST /api/sync-folders/duplicates/remove` is the audited, undoable `sync.remove_duplicates`, which sends to the trash only documents the dry run lists to remove (a kept one, or one no longer a duplicate, is refused with 409 and nothing moves); undo restores them (`fichero-server/tests/unit/jobs/test_synced_folder_restart.py`). Not built: the app's view of it, and the CLI and MCP verbs.* documents a
  defect duplicated (the same file, two documents) can be found and removed by a person, after a
  dry run that says what would go; nothing is removed automatically, and the removal is undoable.
  Test (to write): `SyncFolderStoreTests.swift` checks the app's duplicates view lists what is kept and what would go, and that Remove removes only the listed ones (Step 4.6); the CLI and MCP verbs are Step 3.4.

Ownership and layout
- `source.sync.never-overwrites-a-stranger` — **[PARTIAL]** (#9055) *Built: a file Fichero did not write, or one changed since, is left and reported (`fichero-server/tests/unit/jobs/test_synced_folder.py`). Not built: two holes found by reading (Fable review 2026-12-27): the `.loss.json` beside a file is written with no checksum check, and a row in state `taken-in` or `not-read-back` at a layout path passes the "ours" test (only `in-the-way` and `conflict` are refused).* Fichero overwrites only files it
  wrote itself, known by a checksum it recorded; any other file in the way is left and reported.
  Test (to write): `test_synced_folder.py` leaves a foreign `.loss.json`, and a file at a layout path recorded as taken in or not read back, and reports both. Step 1.0.
- `source.sync.fixed-layout` — **[OK]** (#9055) *Built: one subfolder per format, `<title>--<lasting id><extension>` (`fichero-server/tests/unit/jobs/test_synced_folder.py`).* a made folder's layout is chosen by Fichero and is
  the same for every project.
- `source.sync.adopt-tei-several-images` — **[GAP]** (#9055) a TEI file naming several images adopts as one source per
  image, each a pass, and is written back in the same TEI. Test (to write): `test_adopted_folder.py` (Step 3.1).
- `source.sync.adopt-match-for-correction` — **[GAP]** (#9055) an adopted folder lists each file with the source it was
  matched to, and a person can correct a match without any file being written over. Test (to write):
  `test_adopted_folder.py` (Step 3.3).
- `source.sync.conflict-is-settled-by-a-choice` — **[GAP]** (#9055) a conflict is settled by choosing the file's pass or
  the project's: the chosen one is written, the other stays as a pass, the conflict leaves the list. Test (to write):
  `test_synced_folder_intake.py` (Step 3.2).
- `source.sync.verbs-in-cli-and-mcp` — **[GAP]** (#9055) Rebuild Folder, settling a conflict and the duplicates repair
  are CLI verbs and MCP tools, each described by what it does to the files. Test (to write):
  `test_synced_folder_verbs.py` (Step 3.4).
- `source.sync.four-ways-in` — **[PARTIAL]** (#9055) *Built: the engine's folder import takes `mode: index`, which leaves the originals in place, changes no file and adopts the folder (`fichero-server/tests/unit/jobs/test_adopted_folder.py`). Built 2026-10-04 (app): setup's Your Material screen asks the way in (Link, Copy, Move, Index, each saying what it does to the originals; Link the default), saves it with the project's answers, and its Add a Folder… imports with it, `index` sent as `index` (`IngestMode.index`, `RecipeSetupStore.addFolder`; `fichero/Tests/Unit/general/Models/RecipeSetupFlowTests.swift`). Default taken 2026-10-04 (design lead), awaiting the maintainer's ruling: Index is a folder way in; loose files chosen with Index are linked. Not built: the import menus and drops still offer Link, Copy and Move only, and do not start from the project's saved choice.* setup and import offer Link, Copy, Move and Index with what each does to the originals; Link, Copy and Move are built (ingest `mode`). A fifth way, **Keep arranged** (ruled 2026-10-05, #5480), and setup's use of `/api/sync-folders` for Index are specified once in `models-chains-and-projects.md` section 7b (`source.onboard.five-ways-in`, `source.onboard.index-ties-the-folder`, `source.onboard.keep-arranged`).
  Test (to write): `RecipeSetupFlowTests.swift` checks the import menus and drops offer Index and start from the project's saved way in.
- `source.sync.adopt-existing-folder` — **[PARTIAL]** (#9055) *Built: an Index import of PAGE or ALTO files paired with their images adopts the folder in its own layout and records each file's checksum at read; a change to the page is written back into the same file in the same format, only while it is unchanged since; a file changed meanwhile is left and reported. Adopting turns intake on: edits made in the folder come in as passes, and a conflict keeps both. Not built: the match shown for correction, and a TEI file spanning several images (`fichero-server/tests/unit/jobs/test_adopted_folder.py`, `fichero-server/tests/unit/jobs/test_synced_folder_intake.py`).* importing a folder of TEI, ALTO or PAGE XML
  can make it the synced folder: it keeps its own layout, each file is matched to its source (the
  match shown for correction), work in Fichero is written back into the same file in the same
  format, edits made in the folder come in as passes, and a file changed since it was read is a
  conflict with both kept.
  Split (Fable review 2026-12-27): the TEI file spanning images is `source.sync.adopt-tei-several-images` (Step 3.1) and the engine's match list is `source.sync.adopt-match-for-correction` (Step 3.3); what is left here is the app's view of the match.
  Test (to write): `SyncFolderStoreTests.swift` checks an adopted folder's Inspector lists each file's matched source and that choosing another source calls the correction (Step 4.4).
- `source.sync.folder-is-a-projection` — **[GAP]** (#9055) the folder can be deleted and remade from
  the project with Rebuild Folder.
  Not built: a file changed outside, or in conflict, must be left as it is by a rebuild (Step 1.2).
  Test (to write): `test_synced_folder.py` (Step 1.2); the Inspector's button is `source.sync.rebuild-folder-in-inspector`.
- `source.sync.rebuild-folder-in-inspector` — **[GAP]** (#9055) the folder's Inspector has Rebuild Folder: it asks first, calls the engine's rebuild, and shows the files the rebuild left because they changed outside. Test (to write): `SyncFolderStoreTests.swift` (Step 4.3).
- `source.sync.untie-leaves-files` — **[PARTIAL]** (#9055) *Built: untying stops writing and leaves the files; intake is not built (`fichero-server/tests/unit/jobs/test_synced_folder.py`). **Built 2026-10-05 (app), not yet seen** (#5480): Untie… in the folder's Inspector asks, then `DELETE /api/sync-folders/{id}`, saying the files stay (`fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift`).* untying a folder stops writing and intake and
  leaves its files on disk.
  Built (re-read 2026-11-30): intake exists now, and `untie` stops the folder's watcher as well as its writes (`fichero-server/src/fichero_server/sync_folder.py`, `untie` calls `_unwatch`); no test pins that a file put in an untied folder is not taken in.
  Test (to write): `test_synced_folder.py` unties a folder, puts an image in it, and checks nothing is taken in.
- `source.sync.status-in-inspector` — **[PARTIAL]** (#9055) *Built: `GET /api/sync-folders` gives place, formats, last write, pending, and files written, in the way, changed and deleted outside, conflicts, and whether intake is on; the Inspector is not built (`fichero-server/tests/unit/jobs/test_synced_folder.py`). **Built 2026-10-05 (app), not yet seen** (#5480): a folder's Inspector (Source › Info) shows that it is synced (its own layout or Fichero's), its place, formats, files waiting to be written, conflicts, files changed or deleted outside, files in the way and files not read back, with Untie…; a folder that is not synced shows nothing (`SyncFolderStore`, `SyncedFolderSection`; `fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift`). **Built 2026-10-05 (app), not yet seen** (#5480): the section shows how the folder is kept, Index or Keep arranged, and switches it; Keep arranged first shows the dry run (how many files would move, three of the new paths, or the engine's refusal) with Arrange and Cancel, and nothing moves until Arrange (`SyncFolderStore.choose`, `confirmKeepArranged`; `fichero/Tests/Unit/general/Models/KeepArrangedTests.swift`). *Not built: last write shown.* the Inspector shows each synced folder's
  place, formats, last write, pending files, conflicts, files changed or deleted outside, and files
  in the way that Fichero did not write.
  Test (to write): `SyncFolderStoreTests.swift` checks the Inspector shows the folder's last write.

Storage beyond the local disk (#7248)
- `source.sync.storage-backend` — **[GAP]** (#7248) originals can live on a mounted network share instead of the
  local disk: the engine reads and writes them through one storage interface (the local disk is its first backend, a
  mounted network share the next; an S3-compatible object store only when a project asks), and a backend never copies an
  original that is meant to stay linked. That an offline share is reported as unavailable and never treated as files
  deleted outside is `source.sync.unavailable-is-not-deleted` (Step 1.0). Test (to write): `test_original_storage.py`.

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

The engine's code is `fichero-server/src/fichero_server/sync_folder.py` and its routes (`fichero-server/src/fichero_server/api/routes/sync_folders.py`); the app's is `SyncFolderStore`
and the folder's Inspector section. Step N.x is wave N: a wave depends only on earlier waves, and steps of one wave that share a file say `After:` (most engine steps share `sync_folder.py`, so Stages 1 to 3 are a chain by design; see Decisions). Step 2.2 also needs the exporter's one filter for restricted material (`source.rights.exports-leave-out` in `rights-and-access.md`, #4953), which is that spec's step, not this one's.

### Stage 1 — Safety first, and the built halves finished and pinned

#### Step 1.0 — A folder whose root is missing is unavailable, and a stranger's file is never overwritten in two more cases (#9078)
- Status: open
- Behaviours: `source.sync.unavailable-is-not-deleted`, `source.sync.never-overwrites-a-stranger`
- Tests: fichero-server/tests/unit/jobs/test_synced_folder.py (extended), fichero-server/tests/unit/jobs/test_synced_folder_intake.py (extended)
- Files: fichero-server/src/fichero_server/sync_folder.py, fichero-server/src/fichero_server/api/routes/sync_folders.py, fichero-server/tests/unit/jobs/test_synced_folder.py, fichero-server/tests/unit/jobs/test_synced_folder_intake.py
- Done when: test_synced_folder.py: a tied folder whose root is missing writes nothing, makes no folder at the bare path and its status says it is unavailable; test_synced_folder_intake.py: reading and rescanning an unavailable folder marks nothing deleted outside, and when the root is back the files are again as they were; test_synced_folder.py: a `.loss.json` that is not Fichero's is left and reported, and a file at a layout path recorded as taken in or not read back is left and reported, never overwritten
- Size: S

#### Step 1.1 — Intake stops under Pause Background Work and after untying, and catches up on resume; an untouched page is not rewritten (#9056)
- Status: open
- Behaviours: `source.sync.paused-with-background-work`, `source.sync.untie-leaves-files`, `source.sync.outputs-follow-edits`
- Tests: fichero-server/tests/unit/jobs/test_synced_folder_intake.py (extended), fichero-server/tests/unit/jobs/test_synced_folder.py (extended)
- Files: fichero-server/src/fichero_server/sync_folder.py, fichero-server/tests/unit/jobs/test_synced_folder_intake.py, fichero-server/tests/unit/jobs/test_synced_folder.py
- After: Step 1.0 (shares sync_folder.py and both test files)
- Depends on: 1.0
- Done when: test_synced_folder_intake.py: an image put in an intake-on folder while background work is paused is not taken in until resume; test_synced_folder.py: an image put in an untied folder is never taken in, and after a correction the page that did not change is not rewritten (its file's time and checksum are the same)
- Size: S

#### Step 1.2 — Rebuild Folder (engine and route) writes a deleted file, or the whole folder, again from the project, and never over a person's edit (#9057)
- Status: open
- Behaviours: `source.sync.folder-is-a-projection`, `source.sync.deleted-outside`
- Tests: fichero-server/tests/unit/jobs/test_synced_folder.py (extended), fichero-server/tests/unit/jobs/test_synced_folder_intake.py (extended)
- Files: fichero-server/src/fichero_server/api/routes/sync_folders.py, fichero-server/src/fichero_server/sync_folder.py, fichero-server/tests/unit/jobs/test_synced_folder.py, fichero-server/tests/unit/jobs/test_synced_folder_intake.py
- After: Step 1.1 (shares sync_folder.py and both test files)
- Depends on: 1.1
- Done when: test_synced_folder.py: a folder deleted from disk is written whole again by Rebuild Folder, and a file in the way that Fichero did not write is left and reported; test_synced_folder_intake.py: a file changed outside, or in conflict, is left as it is and still listed after Rebuild Folder, and an adopted folder's rebuild rewrites only its deleted files
- Size: M

#### Step 1.3 — A new read-back file comes in as a pass with its provenance, matched to a source or listed, never a new document (#9058)
- Status: open
- Behaviours: `source.sync.outside-edits-are-passes`
- Tests: fichero-server/tests/unit/jobs/test_synced_folder_intake.py (extended), fichero-server/tests/unit/jobs/test_synced_folder_arrivals.py (extended)
- Files: fichero-server/src/fichero_server/sync_folder.py, fichero-server/tests/unit/jobs/test_synced_folder_intake.py, fichero-server/tests/unit/jobs/test_synced_folder_arrivals.py
- After: Step 1.2 (shares sync_folder.py and test_synced_folder_intake.py)
- Depends on: 1.2
- Done when: test_synced_folder_intake.py: a new PAGE file that carries a `fichero-source` id, or names an image a source holds, is a pass on that source made by "edited outside Fichero" with the file's time; test_synced_folder_arrivals.py: a new read-back file that matches no source is listed as unmatched and makes no document
- Size: M

#### Step 1.4 — A source renamed, trashed or made restricted has its old file removed if Fichero wrote it and nobody changed it (#9079)
- Status: open
- Behaviours: `source.sync.stale-files-are-removed`
- Tests: fichero-server/tests/unit/jobs/test_synced_folder.py (extended)
- Files: fichero-server/src/fichero_server/sync_folder.py, fichero-server/tests/unit/jobs/test_synced_folder.py
- After: Step 1.3 (shares sync_folder.py and test_synced_folder.py)
- Depends on: 1.0
- Done when: test_synced_folder.py: a renamed source's old file goes to the Trash and the new one is written; a trashed source's files go to the Trash; a file whose checksum no longer matches what Fichero wrote is left and listed; a file Fichero did not write is never touched
- Size: M

#### Step 1.5 — The import menus and drops offer Index and start from the project's saved way in (#9064)
- Status: open
- Behaviours: `source.sync.four-ways-in`
- Tests: fichero/Tests/Unit/general/Models/RecipeSetupFlowTests.swift (extended)
- Files: fichero/fichero/Models/RecipeSetupStore.swift, fichero/fichero/Views/Sidebar/ItemRow/SidebarItemRow+DropHandlers.swift, fichero/Tests/Unit/general/Models/RecipeSetupFlowTests.swift
- Done when: RecipeSetupFlowTests.swift: the import menus and drops offer Index and start from the project's saved way in
- Size: S

### Stage 2 — A folder of part of a project, and what stays out

#### Step 2.1 — A folder of the project can be tied to its own synced folder, and writes only that folder's sources (#9059)
- Status: open
- Behaviours: `source.sync.one-mechanism-many-folders`
- Tests: fichero-server/tests/unit/jobs/test_synced_folder.py (extended)
- Files: fichero-server/src/fichero_server/sync_folder.py, fichero-server/src/fichero_server/api/routes/sync_folders.py, fichero-server/src/fichero_server/recipes/runner.py, fichero-server/tests/unit/jobs/test_synced_folder.py
- Done when: test_synced_folder.py: a tie names a folder of the project (a scope), it is kept across a restart, `queue_rewrites` and the export step's tie in the runner write only that folder's sources, and a second tie of the whole project still writes everything
- Size: M

#### Step 2.2 — Restricted material is left out of the folder unless deliberately included, and a page restricted later has its file removed (#9060)
- Status: open
- Behaviours: `source.sync.restricted-stays-out`
- Tests: fichero-server/tests/unit/jobs/test_synced_folder.py (extended)
- Files: fichero-server/src/fichero_server/sync_folder.py, fichero-server/tests/unit/jobs/test_synced_folder.py
- After: Step 2.1 (shares sync_folder.py and test_synced_folder.py)
- Depends on: 1.4, 2.1
- Done when: test_synced_folder.py: a restricted page is absent from the written folder unless the folder deliberately includes restricted material, and the loss report names what was left out; a page restricted after it was written has its file removed, or left and listed if changed outside
- Size: S
- Note: Blocked by #4953 (the exporter's one filter for restricted material, `source.rights.exports-leave-out` in `rights-and-access.md`, which has no step of its own yet). Use that filter; do not write a second one.

#### Step 2.3 — An image that lands in a subfolder runs that subfolder's own recipe (#9080)
- Status: open
- Behaviours: `source.sync.new-images-come-in`
- Tests: fichero-server/tests/unit/jobs/test_synced_folder_arrivals.py (extended)
- Files: fichero-server/src/fichero_server/sync_folder.py, fichero-server/tests/unit/jobs/test_synced_folder_arrivals.py
- After: Step 2.2 (shares sync_folder.py)
- Depends on: 2.1
- Done when: test_synced_folder_arrivals.py: an image put in a subfolder that has its own recipe runs that recipe, not the root's
- Size: S
- Note: Blocked by #8351 (a folder's own recipe, `folders-attributes-prototypes-recipes.md` Step 1.1): that step makes the folder's recipe resolvable; this one only asks for it when the arrival is taken in.

### Stage 3 — Adopted folders, conflicts, the verbs and large folders

#### Step 3.1 — Adopting takes in a TEI file that spans several images (#9061)
- Status: open
- Behaviours: `source.sync.adopt-tei-several-images`
- Tests: fichero-server/tests/unit/jobs/test_adopted_folder.py (extended)
- Files: fichero-server/src/fichero_server/api/routes/ingest/core.py, fichero-server/src/fichero_server/importers/interchange_pairing.py, fichero-server/tests/unit/jobs/test_adopted_folder.py
- Done when: test_adopted_folder.py: a TEI file naming several images adopts as one source per named image, each a pass, with the file written back in the same TEI
- Size: M

#### Step 3.2 — A conflict is settled by choosing one pass: the engine writes the chosen one and keeps the other (#9062)
- Status: open
- Behaviours: `source.sync.conflict-is-settled-by-a-choice`
- Tests: fichero-server/tests/unit/jobs/test_synced_folder_intake.py (extended)
- Files: fichero-server/src/fichero_server/sync_folder.py, fichero-server/src/fichero_server/api/routes/sync_folders.py, fichero-server/tests/unit/jobs/test_synced_folder_intake.py
- Done when: test_synced_folder_intake.py: a conflict can be settled with the file's pass or the project's, the chosen pass is written, the other stays as a pass, and the conflict is no longer listed
- Size: M

#### Step 3.3 — Adopting lists each file's match to its source for correction, and a person corrects one (#9081)
- Status: open
- Behaviours: `source.sync.adopt-match-for-correction`
- Tests: fichero-server/tests/unit/jobs/test_adopted_folder.py (extended)
- Files: fichero-server/src/fichero_server/sync_folder.py, fichero-server/src/fichero_server/api/routes/sync_folders.py, fichero-server/tests/unit/jobs/test_adopted_folder.py
- After: Step 3.2 (shares sync_folder.py and the routes file)
- Depends on: 3.1
- Done when: test_adopted_folder.py: an adopted folder lists each file with the source it was matched to, and correcting a match rewires that file to the other source without writing over it
- Size: M

#### Step 3.4 — Rebuild Folder, settling a conflict and the duplicates repair are CLI and MCP verbs (#9082)
- Status: open
- Behaviours: `source.sync.verbs-in-cli-and-mcp`
- Tests: test_synced_folder_verbs.py (to write, in fichero-server/tests/unit/jobs/)
- Files: fichero-server/src/fichero_server/api/routes/sync_folders.py, test_synced_folder_verbs.py (to write, in fichero-server/tests/unit/jobs/)
- After: Step 3.3 (shares the routes file)
- Depends on: 1.2, 3.2
- Done when: test_synced_folder_verbs.py: the rebuild, settle-conflict and duplicates (dry run and remove) routes each appear as a generated MCP tool and a CLI verb with a description that says what it does to the files
- Size: S

#### Step 3.5 — A folder of thousands of files is read and written in bounded time (#9083)
- Status: open
- Behaviours: `source.sync.large-folders-stay-light`
- Tests: test_synced_folder_load.py (to write, in fichero-server/tests/unit/jobs/)
- Files: fichero-server/src/fichero_server/sync_folder.py, test_synced_folder_load.py (to write, in fichero-server/tests/unit/jobs/)
- After: Step 3.3 (shares sync_folder.py)
- Depends on: 1.3
- Done when: test_synced_folder_load.py: a folder of 5,000 recorded files is read, rescanned and previewed (`would_bring_in`) with a bounded number of file reads (it hashes only files whose size or time changed) and one watcher event does not walk and read every XML in the tree
- Size: M

### Stage 4 — The app's pieces

#### Step 4.1 — The folder's Inspector shows when the folder was last written (#9063)
- Status: open
- Behaviours: `source.sync.status-in-inspector`
- Tests: fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift (extended)
- Files: fichero/fichero/Models/SyncFolderStore.swift, fichero/fichero/Views/Inspector/Source/Folder/SyncedFolderSection.swift, fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift
- Done when: SyncFolderStoreTests.swift: the folder's Inspector section shows the last write time the engine reports
- Size: S

#### Step 4.3 — The folder's Inspector has Rebuild Folder (#9084)
- Status: open
- Behaviours: `source.sync.rebuild-folder-in-inspector`
- Tests: fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift (extended)
- Files: fichero/fichero/Models/SyncFolderStore.swift, fichero/fichero/Views/Inspector/Source/Folder/SyncedFolderSection.swift, fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift
- After: Step 4.1 (shares SyncFolderStore.swift, SyncedFolderSection.swift and its test)
- Depends on: 1.2
- Done when: SyncFolderStoreTests.swift: the Inspector's Rebuild Folder asks first, then calls the engine's rebuild, and shows the files it left because they changed outside
- Size: S

#### Step 4.4 — The Inspector shows an adopted folder's file matches for correction (#9085)
- Status: open
- Behaviours: `source.sync.adopt-existing-folder`
- Tests: fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift (extended)
- Files: fichero/fichero/Models/SyncFolderStore.swift, fichero/fichero/Views/Inspector/Source/Folder/SyncedFolderSection.swift, fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift
- After: Step 4.3 (shares the same three files)
- Depends on: 3.3
- Done when: SyncFolderStoreTests.swift: an adopted folder's Inspector lists each file with its matched source, and choosing another source calls the engine's correction
- Size: S

#### Step 4.5 — A conflict is shown in the source's Inspector with both passes side by side, and a person settles it (#9086)
- Status: open
- Behaviours: `source.sync.conflicts-kept-both`
- Tests: fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift (extended)
- Files: fichero/fichero/Models/SyncFolderStore.swift, fichero/fichero/Views/Inspector/Source/Folder/SyncedFolderSection.swift, fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift
- After: Step 4.4 (shares the same three files)
- Depends on: 3.2
- Done when: SyncFolderStoreTests.swift: a conflict lists both passes of the source, and choosing one calls the engine's settle and the conflict leaves the list
- Size: M

#### Step 4.6 — The app shows the duplicates repair: a dry run, then Remove (#9087)
- Status: open
- Behaviours: `source.sync.duplicates-repair`
- Tests: fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift (extended)
- Files: fichero/fichero/Models/SyncFolderStore.swift, fichero/fichero/Views/Inspector/Source/Folder/SyncedFolderSection.swift, fichero/Tests/Unit/general/Models/SyncFolderStoreTests.swift
- After: Step 4.5 (shares the same three files)
- Done when: SyncFolderStoreTests.swift: the duplicates view lists each duplicated file with the document kept and those that would go, and Remove calls the engine's audited removal only for the listed ones
- Size: S

### Stage 5 — The project as text: the vault (#8125)

NOT QUEUED: the vault's sections are DRAFT until an independent review approves them; the issues carry `status:blocked`. The vault's writer is one more format behind the synced folder's write job, fed by the record stream; Step 5.1 also gives `export/open-standards-profile.md` its `profile.views.vault-is-a-view`. Each step is about one day once approved.

#### Step 5.1 — The vault written for sources and pages: through the synced folder, images referenced, private left out (#9065)
- Status: open
- Behaviours: `source.sync.vault.one-more-synced-folder`, `source.sync.vault.images-referenced`, `source.sync.vault.private-by-default`
- Tests: test_vault_written.py (to write, in fichero-server/tests/unit/jobs/)
- Files: vault.py (to write, in fichero-server/src/fichero_server/), fichero-server/src/fichero_server/sync_folder.py, test_vault_written.py (to write, in fichero-server/tests/unit/jobs/)
- Depends on: 1.4, 2.2
- Done when: test_vault_written.py: a fixture project gives one Markdown file per source and page in its folder through the synced folder's write job (no second writer), no image is copied, a restricted page is absent, no wikilink names it and the loss report lists it
- Size: M
- Note: Not queued: the vault is DRAFT (independent review first). Blocked by #4953 (the rights filter) and by `profile.formats.one-place-for-every-format` (`export/open-standards-profile.md`, the record stream). The job shape changes here: write jobs are `folder:document` per page today, and entities and statements are not pages. Entity and statement files are Step 5.5.

#### Step 5.2 — The same project writes the same bytes, and the folder opens as Markdown (#9066)
- Status: open
- Behaviours: `source.sync.vault.deterministic`, `source.sync.vault.opens-as-markdown`
- Tests: test_vault_deterministic.py (to write, in fichero-server/tests/unit/jobs/), test_vault_opens_as_markdown.py (to write, in fichero-server/tests/unit/jobs/)
- Files: vault.py (to write, in fichero-server/src/fichero_server/), test_vault_deterministic.py (to write, in fichero-server/tests/unit/jobs/), test_vault_opens_as_markdown.py (to write, in fichero-server/tests/unit/jobs/)
- After: Step 5.1 (shares vault.py)
- Depends on: 5.1
- Done when: test_vault_deterministic.py: two writes, and one from records loaded in another order, give the same bytes and a no-op write leaves every file's time alone; test_vault_opens_as_markdown.py: every file parses and every wikilink resolves
- Size: S
- Note: Not queued: the vault is DRAFT (this step waits on the vault's review).

#### Step 5.3 — Vault edits come back as proposals: the round trip vault to database and back (#9067)
- Status: open
- Behaviours: `source.sync.vault.edits-come-back-as-proposals`
- Tests: test_vault_edits_are_proposals.py (to write, in fichero-server/tests/unit/jobs/)
- Files: vault_readback.py (to write, in fichero-server/src/fichero_server/), fichero-server/src/fichero_server/sync_folder.py, test_vault_edits_are_proposals.py (to write, in fichero-server/tests/unit/jobs/)
- After: Step 5.2 (shares sync_folder.py through the write job)
- Depends on: 5.2, 1.3
- Done when: test_vault_edits_are_proposals.py: an edited label is one proposal, accepted it writes the edited file back byte for byte, and a broken front matter proposes nothing
- Size: M
- Note: Not queued: the vault is DRAFT. Needs the review list for proposals (a step of the review spec; link its issue when known).

#### Step 5.4 — A changed out-only file is listed and its next rewrite asks first (#9089)
- Status: open
- Behaviours: `source.sync.read-back-formats`
- Tests: fichero-server/tests/unit/jobs/test_synced_folder_arrivals.py (extended)
- Files: fichero-server/src/fichero_server/sync_folder.py, fichero-server/src/fichero_server/api/routes/sync_folders.py, fichero-server/tests/unit/jobs/test_synced_folder_arrivals.py
- After: Step 5.3 (shares sync_folder.py)
- Depends on: 1.3, 5.1
- Done when: test_synced_folder_arrivals.py: an out-only file (the vault's) changed outside is listed "changed outside; not read back", its rewrite is held as a waiting job in Activity, and a route answers keep or replace; the app's prompt is groomed when this lands
- Size: M
- Note: Not queued: needs the vault, the first out-only format (a synced folder writes only PAGE, ALTO and TEI today, all read back, so there is nothing to ask about).

#### Step 5.5 — Every record kind is a file with wikilinks, and a statement's file carries its anchor and citations (#9090)
- Status: open
- Behaviours: `source.sync.vault.file-per-record`, `source.sync.vault.statement-anchor-and-citations`
- Tests: test_vault_written.py (to write, in fichero-server/tests/unit/jobs/) (extended)
- Files: vault.py (to write, in fichero-server/src/fichero_server/), test_vault_written.py (to write, in fichero-server/tests/unit/jobs/)
- After: Step 5.2 (shares vault.py and test_vault_written.py)
- Depends on: 5.2
- Done when: test_vault_written.py: a fixture project gives one file per entity, statement (in `statements/<layer>/`), brief, lead and finding, every reference is a wikilink, a statement from a right-to-left page keeps its logical-order span, and an outside statement's file has its address, date, quote and snapshot hash
- Size: M
- Note: Not queued: the vault is DRAFT. Briefs, leads and findings need models the engine does not have yet (research findings, #6957); write the kinds that exist, and add the rest as each model lands.

### Stage 6 — Storage beyond the local disk (#7248)

#### Step 6.1 — Originals are read and written through one storage interface, the local disk its first backend (#7248)
- Status: open
- Behaviours: `source.sync.storage-backend`
- Tests: test_original_storage.py (to write, in fichero-server/tests/unit/jobs/)
- Files: original_storage.py (to write, in fichero-server/src/fichero_server/), fichero-server/src/fichero_server/importers/relink.py, fichero-server/src/fichero_server/importers/keep_a_copy.py, fichero-server/src/fichero_server/importers/ingest.py, test_original_storage.py (to write, in fichero-server/tests/unit/jobs/)
- Done when: test_original_storage.py: relinking, keeping a copy and ingest read and write originals through the interface with the local disk behind it, with every existing relink, keep-a-copy and ingest test still passing, and a backend that is not linked is never copied
- Size: M
- Note: The offline-share rule is Step 1.0's, for the synced folder. A mounted network share is the first non-local backend (a path on a mount, no credentials in Fichero); an S3-compatible store only when a project asks.

### Stage 7 — The vault's later halves

NOT QUEUED: as Stage 5.

#### Step 7.1 — A field changed on both sides is a contradiction in the review list (#9068)
- Status: open
- Behaviours: `source.sync.vault.conflict-is-a-contradiction`
- Tests: test_vault_conflict_contradiction.py (to write, in fichero-server/tests/unit/jobs/)
- Files: vault_readback.py (to write, in fichero-server/src/fichero_server/), fichero-server/src/fichero_server/sync_folder.py, test_vault_conflict_contradiction.py (to write, in fichero-server/tests/unit/jobs/)
- After: Step 5.4 (shares sync_folder.py)
- Depends on: 5.3
- Done when: test_vault_conflict_contradiction.py: a field changed in both record and file is one contradiction row with both values shown and the file unchanged until decided
- Size: S
- Note: Not queued: the vault is DRAFT (this step waits on the vault's review).

#### Step 7.2 — Optional local git: one commit per write, no remote, no push (#9069)
- Status: open
- Behaviours: `source.sync.vault.git-optional-and-local`
- Tests: test_vault_git_local.py (to write, in fichero-server/tests/unit/jobs/)
- Files: vault_git.py (to write, in fichero-server/src/fichero_server/), fichero-server/src/fichero_server/sync_folder.py, test_vault_git_local.py (to write, in fichero-server/tests/unit/jobs/)
- After: Step 7.1 (shares sync_folder.py)
- Depends on: 5.2
- Done when: test_vault_git_local.py: one commit per write containing only the files Fichero wrote, a file the person changed and did not commit is left out of it, no repository made unasked, no remote and no push
- Size: S
- Note: Not queued: the vault is DRAFT (this step waits on the vault's review).

#### Step 7.3 — Tinderbox writes and reads the vault's model (#9070)
- Status: open
- Behaviours: `source.sync.vault.tinderbox-same-model`
- Tests: test_tinderbox_maps_vault_model.py (to write, in fichero-server/tests/unit/jobs/)
- Files: vault_tinderbox.py (to write, in fichero-server/src/fichero_server/), fichero-server/src/fichero_server/integrations/tinderbox.py, test_tinderbox_maps_vault_model.py (to write, in fichero-server/tests/unit/jobs/)
- Depends on: 5.3
- Done when: test_tinderbox_maps_vault_model.py: the AppleScript built for a fixture record names its front matter keys and links, and a second export updates the note holding that id
- Size: S
- Note: Not queued: the vault is DRAFT (this step waits on the vault's review).

### Stage 8 — Branches as interpretations

NOT QUEUED: as Stage 5.

#### Step 8.1 — Branches as interpretations: Fichero writes only to the tied branch (#9071)
- Status: open
- Behaviours: `source.sync.vault.branches-are-interpretations`
- Tests: test_vault_git_branches.py (to write, in fichero-server/tests/unit/jobs/)
- Files: vault_git.py (to write, in fichero-server/src/fichero_server/), fichero-server/src/fichero_server/sync_folder.py, test_vault_git_branches.py (to write, in fichero-server/tests/unit/jobs/)
- After: Step 7.2 (shares vault_git.py and sync_folder.py)
- Depends on: 5.3, 7.2
- Done when: test_vault_git_branches.py: another branch checked out means no write and the status says so, and a marked branch's changes are proposals grouped under its name
- Size: M
- Note: Not queued: the vault is DRAFT (this step waits on the vault's review).

#### Step 8.2 — A lead's findings are written on a branch of their own and landed as one merge (#9091)
- Status: open
- Behaviours: `source.sync.vault.findings-train-is-a-merge`
- Tests: test_vault_findings_train.py (to write, in fichero-server/tests/unit/jobs/)
- Files: vault_git.py (to write, in fichero-server/src/fichero_server/), test_vault_findings_train.py (to write, in fichero-server/tests/unit/jobs/)
- After: Step 8.1 (shares vault_git.py)
- Depends on: 8.1
- Done when: test_vault_findings_train.py: three findings are three commits on the lead's branch, and landing is one merge commit on the tied branch with the landing's summary
- Size: S
- Note: Not queued: the vault is DRAFT, and the engine has no leads or findings model yet (find or file its spec, then link its issue here).

## Decisions

Manager rulings (2026-12-27), applying the owner's rulings of 2026-12-26 and the Fable review of the groomed milestone.

Owner rulings applied:
- A file Fichero removes from the folder goes to the Trash, not into the void (Step 1.4, Step 2.2); a person who changes the project's copy chooses which copy is kept on a merge (Step 3.2, Step 4.5); "Remove from Recents" is the app's wording for leaving a project in the list, not a deletion, and nothing here deletes a project.
- The word is "project" everywhere; no Dossier or Investigation renames.
- A mounted network share is the first non-local storage backend; an S3-compatible store only when a project asks (Open question 6, Step 6.1).
- No step adds a Swift file through the project-file script; each step names the files it edits, and a new Swift file is made in Xcode with the project's own tooling, never the add-swift-file script.

Fable review findings, each checked against the code:
1. Nothing removes or renames a written file: CONFIRMED (`write()` has no delete path; the layout path follows the source's current title). Fixed: behaviour `source.sync.stale-files-are-removed`, new Step 1.4, and Step 2.2's Done when covers a page restricted after it was written; 2.2 and 5.1 depend on 1.4.
2. Rebuild Folder could overwrite an edit: CONFIRMED. Fixed: Step 1.2's Done when keeps changed-outside and conflict files; the routes file is in its Files; the Inspector button is its own Step 4.3.
3. An unmounted folder reads as everything deleted: CONFIRMED (`read()` marks each file `deleted-outside`; `_atomic_write` makes parents). Also CONFIRMED: the `.loss.json` sibling is written with no checksum check, and `taken-in` and `not-read-back` rows pass the "ours" test. Fixed: new Step 1.0 and behaviour `source.sync.unavailable-is-not-deleted`; `never-overwrites-a-stranger` retagged PARTIAL; Step 6.1 is only the originals' interface (files named: `importers/relink.py`, `importers/keep_a_copy.py`, `importers/ingest.py`) and no longer waits for 5.3.
4. Step 1.3 half unbuildable: CONFIRMED (`FORMATS` is PAGE, ALTO and TEI, all read back). Fixed: 1.3 states the matching rule (by `fichero-source` id, else by the image it names, else listed as unmatched, never a new document); the out-only ask is Step 5.4, after the vault gives a first out-only format.
5. Stages 5, 7 and 8 queued while DRAFT: CONFIRMED. Fixed: issues #9065 to #9071, #9089, #9090 and #9091 carry `status:blocked` and each step says "Not queued"; full paths given; 7.1, 7.2 and 8.1 list `sync_folder.py` and chain with After; 7.3 lists `integrations/tinderbox.py`; 8.1 split into 8.1 and 8.2; 5.1 narrowed to sources and pages (entities and statements are Step 5.5). Splitting 5.1 further and linking the review list's issue wait for the vault's approval.
6. Step 2.2 hangs on another spec's GAP: CONFIRMED. `rights-and-access.md` has no step for `source.rights.exports-leave-out`, so 2.2 and 5.1 are blocked by its behaviour issue #4953 and say so. Not done: filing a step in that spec (it is that spec's grooming).
7. Steps 2.1 and 3.1 join unrelated pieces: CONFIRMED. Fixed: 2.1 is the scoped tie (routes and runner in Files); the subfolder recipe is Step 2.3, blocked by #8351 (a folder's own recipe, `folders-attributes-prototypes-recipes.md` Step 1.1); 3.1 is the TEI importer work (`api/routes/ingest/core.py`, `importers/interchange_pairing.py`); 3.2 is the engine's settle, 3.3 the match list, 4.4 and 4.5 the Inspector.
8. Missing work: CONFIRMED. `duplicates-repair` retagged PARTIAL (Step 4.6, verbs in Step 3.4); CLI and MCP verbs are Step 3.4; the load test is Step 3.5; `outputs-follow-edits` also retagged PARTIAL (the test makes the untouched document and never asserts on it; pinned in Step 1.1). REJECTED: a first step that splits the 1,109-line `sync_folder.py` into write, intake, arrange and status. A split mid-plan collides with every step that edits the file and risks a regression in a module with 39 passing tests and no owner ask for it; the chain is serial on purpose (After lines), and the split is worth a step of its own once Stage 3 lands and the file is quiet.
9. Smaller points: FIXED all: `rescan-after-downtime` now says the open's read is held for the launch alert; behaviours cite #9055 and steps their own issues (#4952 stays closed); header and the Behaviors heading name the milestone `synced-folder`; Step 4.2 moved to wave 1 as Step 1.5 (it shares no file with the rest). Not changed: the manual path stays "TBD" until the manual section exists.

Engineering decisions: Stages 1 to 3 are a chain through `sync_folder.py`, so only Steps 1.5, 3.1 and the Swift steps run beside it; a removed stale file goes to the Trash, a changed one is never removed; an unavailable folder is a status, not an error and not a deletion.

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

6. **Ruled** (manager 2026-12-27, engineering; the owner may change it): the mounted share first, as recommended. **Which storage backends first: a mounted network share (SMB or NFS), or an S3-compatible object store?**
   *Recommend:* the mounted share first (Step 6.1's interface plus a path on a mount; Step 1.0 covers it going offline, no credentials in Fichero), and an
   S3-compatible store only when a project asks for it, with its keys kept in the Keychain.

Older questions: see `source-model.md`.

## Future (ideas, not scheduled)
- (#4463) Future section: a fifth file mode MANAGED (Fichero owns layout in an iCloud Drive folder, which becomes the sync channel); product vision.
