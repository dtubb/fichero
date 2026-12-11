# Notes — a person's notes and what they link to — Design Spec (#917, #2110, #5091)

> Milestone: kg-store-and-query
> Manual: TBD — the "Sources" section needs a page "Notes": writing a note on a page, a folder or a document, linking
> one note to another, seeing what links to a note, and finding a note again.

> **Status: DRAFT 2026-12-11, awaiting the owner's approval.** Proposed by the Fichero Server surface review of
> 2026-12-10 (its Spec coverage section, new spec 5): nine operations under `/api/notes`, most of them called by the
> app, had no owning spec, and a document's note is a second record beside them. Written from the code at
> `8e7c422e87`.
> Tags: **[OK]** built and tested · **[PARTIAL]** built in part, the rest named · **[GAP]** wanted, not built ·
> **[BROKEN]** the code contradicts the rule.
>
> **Owns / Does not own.** This spec OWNS a person's note: the record and its actions (`note.create`, `note.update`,
> `note.delete`, `note.restore`), the nine operations under `/api/notes`, a note's links to other notes and to the
> things it is about, what links back to a note, the note a document carries (`/api/documents/{doc_id}/notes`,
> `document.note_upsert`, `document.note_delete`) and its merge into the one note, and where notes show in the app.
> Three lines came here from `ui/write-layer.md`, which keeps the draft a person writes from their notes:
> `write.zettel-notes-crud` is now `notes.note.one-record`, `write.zettel-notes-linked-with-backlinks` is
> `notes.links.both-ways`, and `write.zettel-notes-are-library-nodes` is `notes.shown.in-the-library`. It does NOT
> own: the one typed link and its vocabulary (`source/segments-and-geometry.md`, `source.link.typed`,
> `source.link.both-ways`), on which this spec's links stand; a note written at a place on a page, which is an
> annotation (`ui/reading-markup-annotations.md`); the notes section of an entity (`kg/kg-entity-inspector.md`,
> `kg.entity.notes`); the notes of a research project (`ui/research.md`); an edit refused because the note changed
> on another Mac (`source/sharing-two-macs.md`, `sharing.stale-note-edit-is-refused-and-offered-a-choice`); notes
> going out of view with a trashed document (`safety.trash.dependants-go-with-their-source`); the search door that
> finds a note (`ui/search.md`); the note a chat adds to a workspace (`workspace.add_note`).

## Intent (the design)

A person reading an archive thinks in the margin. A note is that thought, kept: a few lines about a page, a folder,
a document, a person in the graph, or about nothing in particular. Notes are the person's own words, never a
recipe's output, and they are worth more linked than alone: this note follows from that one, this one contradicts
it, these four are about the same letter. From any note a person can see what it points at and what points at it.

There is one kind of note and one kind of link. A note on a document is a note that is about that document; a link
from a note is the same typed link that joins a gloss to its word. Today there are two note records and a link
record of the notes' own, and the app shows notes only beside the thing selected.

## What exists today (read at `8e7c422e87`)

- **The note** (`fichero-server/src/fichero_server/models/knowledge.py`, `Note`). A title, a body in Markdown, tags,
  one of six kinds (zettel, reference, hub, inbox, fleeting, permanent; zettel unless said), an optional address and
  parent address in a numbering of the person's own, and who made it. It may sit on one page or one folder
  (`page_id`, `folder_id`), never both.
- **Operations** (`api/routes/document/notes.py`). Create, list, get, change and delete under `/api/notes`. The
  list filters by kind, tag, page, folder, linked document, entity or statement, and by words in the title or body.
  The three writes run the actions `note.create`, `note.update` and `note.delete`; `note.restore` puts a note back
  from its snapshot and is the inverse of the other three. The audit row of a create holds a digest of the body,
  not the body.
- **Links between notes.** A separate record, `NoteLink`: the two notes, one of five words (follows, references,
  contradicts, supports, free) and an optional remark. `POST /api/notes/{note_id}/links` and
  `DELETE /api/notes/{note_id}/links/{link_id}` save and remove it directly: no action, no audit row, no undo.
  `GET /api/notes/{note_id}/backlinks` and `GET /api/notes/{note_id}/forward-links` read every link row and answer
  the notes at the other end. Deleting a note leaves its link rows.
- **Links to other things.** Four lists of ids on the note itself (notes, entities, statements, documents) and the
  id of one structure node. The list of notes is a second place for a note-to-note link, and backlinks do not read it. A
  page or folder the note sits on is also added to its list of documents.
- **The one typed link** (`models/typed_links.py`, owned by `source/segments-and-geometry.md`). Its ends may be a
  note, a document, a statement or an entity, and its vocabulary keeps the note link's word `free`. Only links
  between segments are written to it today.
- **A document's note** (`api/routes/document/documents.py`, `DocumentNote`). A second record: one per document,
  text only. `GET`, `PUT` and `DELETE /api/documents/{doc_id}/notes` and the actions `document.note_upsert` and
  `document.note_delete`. The app calls none of them.
- **An older note.** Rows an earlier build left in the notes table (a note with a target and a box on the page) are
  turned into annotations by a migration (`fichero-server/tests/unit/db/test_legacy_note_fold.py`).
- **Elsewhere in Fichero Server.** A document's and an entity's inspector answers carry the notes that link them; the
  knowledge search answers notes whose title, body or tags hold the words, leaving out a note on a document the
  asker may not read; the library outline counts the notes under each node; emptying the Trash removes the notes
  that rest only on what is removed.
- **In the app.** The Inspector's Notes tab and the Reader's Notes tab show the notes of the selected page, folder
  or document (`fichero/fichero/Views/Inspector/Notes/DocumentNotesTab.swift`): a field to add one, the list, and
  under it the note with its title, kind, where it sits, its text to edit, its tags and dates, a Links section
  (Backlinks, Forward links) and Delete and Save. A note opens in its own window, which follows the selection or is
  pinned. An entity's detail has a notes section. A note changed elsewhere reloads the list
  (`fichero/fichero/Models/NoteStore.swift`). The app changes a note's text only: it sets no title, tag or kind,
  and it has no control that links two notes. No view lists the notes of the whole library; the store's two
  functions for that have no caller.
- **The command line.** `fichero notes create`, `list` and `get`, with every field and filter.

## What the person sees

Drafted from the surface review; the two Notes tabs and the note window are built, the rest is not. The main window
has no Activity pane and no Models pane; nothing here needs either.

- **Opener.** Three ways in. The Notes tab of the Inspector, and of the Reader, for what is selected. A Notes item
  in the sidebar, under the library, which opens every note of the library in the main window. File > New Note
  makes a note about the selection, or about nothing when nothing is selected.
- **The list.** One row a note: its title, or its first line when it has none, its kind, where it sits and when it
  last changed; newest first. In the library-wide list a search field filters by words, kind and tag.
- **The note.** Title, text, tags and kind are all edited in place and saved as the person leaves the field. Under
  them, Links: what this note points at and what points at it, each row with its relation in words (Follows,
  Supports, Contradicts, Related) and the name of the other end, which may be a note, a page, a document, a person
  or a statement. Clicking a row opens that thing.
- **Linking.** Link… in the note's context menu and at the foot of Links picks the other end by search and a
  relation, Related unless chosen. A note dragged onto another note, or onto a page in the library, links them.
  Remove Link is on a link row's context menu.
- **Context menu of a note.** Open in Window, Link…, Copy Link, Delete. Delete asks once and can be undone with
  Edit > Undo.
- **Empty.** The system's empty-content view: "No notes" and, in a Notes tab, the sentence "Add a note about this
  page" (or folder, or document) over the field; in the library-wide list, a button New Note.
- **Loading.** The list shows the rows it had while it reloads; a first load shows the system's progress view in
  the list's place.
- **Error.** A list that could not be read says so in one sentence with Retry. A save that failed keeps the text in
  the field and says why. A save refused because the note changed elsewhere offers Keep Mine, Take Theirs and
  Compare.
- **Acceptance.** A person writes a note on a page, opens the library's Notes, finds it by a word, links it to an
  older note as Follows, opens the older note and sees the new one under what points at it, deletes the new note
  and brings it back with Undo, link and all.

## Behaviours

### A. The note

- `notes.note.one-record` — **[OK]** (#917) a note is created, read, changed and deleted through one typed API; it
  sits on a page, on a folder or on neither, never on a page and a folder at once. *Tests:*
  `fichero-server/tests/unit/api/test_routes_notes.py`, `fichero/Tests/Unit/general/Models/NoteStoreTests.swift`.
- `notes.note.undone-as-it-was` — **[OK]** (#5057) creating, changing and deleting a note are audited actions, each
  undone and redone to the same note with the same id and text; the audit row of a create holds a digest of the
  body and not the body. *Test:* `fichero-server/tests/unit/api/test_routes_notes_actions.py`.
- `notes.note.all-of-it-is-edited` — **[PARTIAL]** (#1355) in the app a person writes a note and changes its title,
  text, tags and kind. *Built:* adding a note with its text and changing the text, the list changing in place.
  *Not built:* the title, the tags and the kind are shown and cannot be set or changed; a save that fails on adding
  a note is logged and not said. Acceptance: a note given a title and a tag in the app shows both after the library
  is opened again. *Tests:* `fichero/Tests/Unit/general/Models/NoteStoreTests.swift`; to write, NoteDetailEditTests
  (fichero/Tests/Unit/general/Views/Inspector/).
- `notes.note.delete-says-the-truth` — **[BROKEN]** (#1355) deleting a note in the app can be undone, and the
  question it asks first does not say otherwise. Today the question ends "This action cannot be undone" while
  `note.delete` is an undoable action. Acceptance: the question names the note and says nothing of undo; after
  Delete, Edit > Undo brings the same note back. *Test:* to write, NoteDeleteUndoTests
  (fichero/Tests/Unit/general/Views/Inspector/).

### B. Links

- `notes.links.both-ways` — **[PARTIAL]** (#1433) two notes are linked with a relation, a note cannot be linked to
  itself, and from either note the other is reached: what points here, and what this points at. *Built:* the link
  record, the two reads, and the Links section of a note in the app, where a row opens the linked note.
  *Not built:* the app has no control that makes or removes a link, so the section stays empty unless the command
  line or another client made one; the relation is not shown; a link to a note that is out of view with a trashed
  document is still listed; deleting a note leaves its link rows. Acceptance: a link made in the app shows under
  both notes with its relation, and is gone from both when removed. *Tests:*
  `fichero-server/tests/unit/api/test_routes_notes.py`,
  `fichero/Tests/Unit/general/Services/NoteServiceTests.swift`.
- `notes.links.are-audited` — **[BROKEN]** (#5091) linking and unlinking two notes are audited actions that can be
  undone, as every other write is. Today the two routes save and delete the link row directly: no action, no audit
  row, no undo. Acceptance: a link made and then undone is gone and the audit holds both; redo brings back the same
  link. *Test:* to write, test_a_note_link_is_audited_and_undone (`fichero-server/tests/unit/api/`).
- `notes.links.one-typed-link` — **[GAP]** (#5091) a link between two notes is a row of the one typed link, with a
  note at each end and a relation from the one vocabulary; the note link's five words are kept. The two link
  operations under `/api/notes` go, and `/api/links` does their work. Today `NoteLink` is a record of its own.
  Stands on `source.link.typed`. Acceptance: every stored note link is read through `/api/links/of/{end_id}` with
  its word unchanged, and the contract has no `/api/notes/{note_id}/links`. *Test:* to write,
  test_note_links_are_typed_links (`fichero-server/tests/unit/api/`).
- `notes.links.to-anything` — **[GAP]** (#5091) a note's link to a document, a page, an entity or a statement is a
  typed link too, so the thing linked shows the note without searching every note. Today each is an id in a list on
  the note, read from the note's side only; a list of notes on the note is a second place for a note-to-note link
  that backlinks do not read. Acceptance: a note linked to an entity is answered by `/api/links/of/{end_id}` asked
  from the entity, and no note carries a list of linked ids. *Test:* to write,
  test_a_notes_links_are_read_from_either_end (`fichero-server/tests/unit/api/`).

### C. Notes on a document

- `notes.document.shown-with-it` — **[OK]** (#1355) the Notes tab of the Inspector and of the Reader shows the
  notes of the selected page, folder or document, takes a new one, and shows a note changed elsewhere without being
  asked; a note opens in a window of its own. *Tests:* `fichero/Tests/Unit/general/Services/NoteServiceTests.swift`,
  `fichero/Tests/Unit/general/Models/NoteStoreTests.swift`.
- `notes.document.one-kind` — **[GAP]** (#917) a note on a document is a note about that document, not a second
  record. Today `DocumentNote` holds one text per document behind three operations and two actions that the app
  never calls. Each stored document note becomes one note linked to its document, once; the three operations under
  `/api/documents/{doc_id}/notes`, the two actions and the record go. Acceptance: a library holding a document note
  shows it in that document's Notes tab after the change, with its text and dates, and the contract has no
  `/api/documents/{doc_id}/notes`. *Test:* to write, test_a_document_note_becomes_a_note
  (`fichero-server/tests/unit/db/`).

### D. Across the library

- `notes.shown.in-the-library` — **[GAP]** (#2110) a note is a thing of the library as a document is: every note
  is listed in one place, found by words, kind and tag, and opened from there. Today a note is reached only from
  the Inspector of whatever is selected, and a note that sits on nothing is reached from nowhere in the app.
  Acceptance: a note made with nothing selected is in the library's Notes list and opens from it. *Test:* to write,
  LibraryNotesListTests (fichero/Tests/Unit/general/Views/Library/).

## Build order

Not here: the typed link's own convergence (`source/segments-and-geometry.md`, `source.link.typed`), the entity's
notes section (`kg/kg-entity-inspector.md`), the stale edit (`source/sharing-two-macs.md`).

### Stage 1 — A note tells the truth

#### Step 1.1 — Linking two notes is audited; Delete does not say it cannot be undone
- Behaviours: `notes.links.are-audited`, `notes.note.delete-says-the-truth`
- Tests: test_a_note_link_is_audited_and_undone (fichero-server/tests/unit/api/, to write); NoteDeleteUndoTests (fichero/Tests/Unit/general/Views/Inspector/, to write)
- Size: S

#### Step 1.2 — A note's title, tags and kind are edited; a link is made and removed in the app
- Behaviours: `notes.note.all-of-it-is-edited`, `notes.links.both-ways`
- Tests: NoteDetailEditTests (fichero/Tests/Unit/general/Views/Inspector/, to write); fichero/Tests/Unit/general/Services/NoteServiceTests.swift (extended)
- Depends on: 1.1
- Size: M

### Stage 2 — One kind of note, one kind of link

#### Step 2.1 — A document's note becomes a note
- Behaviours: `notes.document.one-kind`
- Tests: test_a_document_note_becomes_a_note (fichero-server/tests/unit/db/, to write)
- Size: M

#### Step 2.2 — A link between notes is a typed link
- Behaviours: `notes.links.one-typed-link`
- Tests: test_note_links_are_typed_links (fichero-server/tests/unit/api/, to write)
- Depends on: 1.1
- Size: M

#### Step 2.3 — A note's other links are typed links
- Behaviours: `notes.links.to-anything`
- Tests: test_a_notes_links_are_read_from_either_end (fichero-server/tests/unit/api/, to write)
- Depends on: 2.2
- Size: M

### Stage 3 — Notes across the library

#### Step 3.1 — The library's Notes list
- Behaviours: `notes.shown.in-the-library`
- Tests: LibraryNotesListTests (fichero/Tests/Unit/general/Views/Library/, to write)
- Depends on: 1.2
- Size: M

## Test matrix

| Layer | Needed | What | Where |
|---|---|---|---|
| Pure rule (Python) | y | a document note becomes a note; note links read as typed links | `fichero-server/tests/unit/db/`, `fichero-server/tests/unit/api/` |
| API (Python) | y | a link audited and undone; links read from either end | `fichero-server/tests/unit/api/` |
| App (Swift) | y | editing all of a note, making a link, Delete and Undo, the library's list | `fichero/Tests/Unit/general/Views/Inspector/`, `fichero/Tests/Unit/general/Views/Library/` |
| CLI and MCP | n | generated from the contract; `fichero notes` follows the operations | — |

## Open questions for the owner

1. **Where the library's notes live.** A Notes item in the sidebar (drafted here), a view mode of the library
   beside the list and the board, or a window of its own. Recommended: the sidebar item; it needs no new window.
2. **The six kinds.** The record has zettel, reference, hub, inbox, fleeting and permanent; the app makes zettel
   and, on an entity, reference, and offers no choice. Recommended: keep two a person can tell apart, Note and
   Reference, and turn the other four into tags.
3. **A file and its pages.** A file's Notes tab shows the notes on the file, not the notes on its pages.
   Recommended: show both, the pages' notes under the page's number.
4. **Sits on, or links to.** A note sits on a page or a folder and also lists that same page or folder among its
   linked documents. Once links are typed links (Step 2.3), is "sits on" one more relation, or a field of the
   note? Recommended: a relation, About, so a note can be about two pages.
5. **The address.** A note has an address and a parent address that only the command line sets. Recommended: keep
   the fields, show the address when it is set, and build nothing that numbers notes.
6. **A note at a place on the page.** It is an annotation today and does not show in the Notes tab. Recommended:
   the Notes tab lists both, the annotation with its place, and each stays its own record.

## Sources

- The Fichero Server surface review of 2026-12-10 (Spec coverage, Merge list, Target organization) and its
  coverage table.
- The code at `8e7c422e87`: `api/routes/document/notes.py`, `api/routes/document/documents.py`,
  `models/knowledge.py`, `models/typed_links.py`, `knowledge/trash_visibility.py`, `api/routes/kg/search.py`,
  `NoteService.swift`, `NoteStore.swift`, `DocumentNotesTab.swift`, `NotesInspectorPane.swift`,
  `NoteDetailView.swift`, `NoteListView.swift`.
- `ui/write-layer.md`, whose three note lines moved here.
