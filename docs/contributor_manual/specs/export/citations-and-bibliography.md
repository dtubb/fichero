# Citations and bibliography — Design Spec (#7174, #3254)

> Milestone: citations-and-bibliography
> Manual: TBD — a "Citing a document" section: where the citation of a document or a page is shown, how to copy it in
> the form a field expects, how to type, attach or look up the record of a published work, how to bring records in
> from a reference manager and send them back, and what the Find References step does.
>
> Design-led (Testing Constitution). **Status: DRAFT. The owner approved the four positions of Citations questions 1 to 4
> on 2026-12-30** (the spec cannot read APPROVED until it has a manual section, a test matrix and a pinning test). Written 2026-12-11 from the owner's rulings of 2026-12-10 and the design review of
> that day; extended 2026-12-30 with the citation graph, reference-list import, authors as people, the Find References
> workflow, attaching a file to a record, the citations UX and the knowledge graph for works (sections F to H below).
> The four questions are closed as written; they are listed under "Rulings".
>
> **Owns / Does not own.** This spec OWNS the citation record of a document in a project: how Fichero Server reads,
> renders, sets, imports, looks up and exports it; the recipe step that finds a record and the works a document
> cites; and where the app shows it (a Citation section in the document's Inspector, Copy Citation, two File menu
> items, a column in the Library). It is the spec `../architecture/server-api.md` reserved this path for
> (`server-api.classes.bibliography-import-is-not-for-app-yet`).
> It does NOT own: credit for the work Fichero builds on, the product's own bibliography for its manuals
> (`../docs/docs-citations-bibliography.md`; the shared word is all the two have in common); the link from a statement
> to its line on a page (`../kg/kg-readable-representation.md`); laws cited in a text, which stay with the knowledge
> graph; citation data inside the export bundle and the public site's "cite this" (`open-standards-profile.md`, which
> reads this spec's record and writers); the research register's export (`../ui/research-operations.md`, which uses
> this spec's export); the attributes system (`../source/attributes-and-prototypes.md`); the links between documents
> as an API family (`../architecture/server-api.md`); the live link to a reference manager (an integrations spec, not
> written yet); removing a run's results (#1832); the Recipes window and Set Up.
> Tags: [OK] built · [PARTIAL] exists in part · [GAP] not built. Each line says its half: **app** or **Fichero
> Server**. Ids here are `cite.record.*`, `cite.import.*`, `cite.export.*`, `cite.step.*`, `cite.graph.*`, `cite.kg.*` and, for
> the app's half, `cite.app.*`.

## Rulings (owner, 2026-12-10; paraphrased)

1. **Bibliography and bibliography extraction need a review and a spec.** The review is the design review of
   2026-12-10; this is the spec.
2. **Every write goes through the one action route**, audited.
3. **The words** are recipe, step, tool, instructions and ingredients, and what a person opens is a Project.

4. **Owner rulings of 2026-12-30 close Citations questions 1 to 4 as written below** (the table is now the ruling):
   Copy Citation for an archival page is the first slice; Chicago notes-bibliography with an archival form is the
   default, per project; reference managers are served by file in the first release with no live Bookends link; a
   look-up by DOI, ISBN or arXiv id uses the network only once a person allows it for the project.
5. **The owner's 2026-12-30 remark** that the citation graph, citation extraction and the generation of the knowledge
   graph for works were not specified, and that the citations UX is poor, is answered by sections F to H.

## Positions ruled by the owner (Citations questions 1 to 4, ruled 2026-12-30)

| Question | The ruled position | Where it is written |
|---|---|---|
| 1 | The first cut is Copy Citation for an archival page, ahead of everything about published works. It needs no import, no network and no model. | Stage 1 of the build order; `cite.record.archival-form`, `cite.app.copy-citation` |
| 2 | The default form is Chicago notes-bibliography with an archival form, set per project. APA, MLA and BibTeX stay as they are. | `cite.record.style-is-per-project` |
| 3 | Reference managers are served by file only in the first release. The live Bookends link is not offered in it. | `cite.export.reference-managers-by-file` |
| 4 | A look-up by DOI, ISBN or arXiv id may call the network once a person has allowed it for the project. It is off until then, and the question names the three services. | `cite.record.look-up-is-off-until-allowed`, `cite.app.look-up-asks-first` |

The Fichero Server surface review's question 5 (is bibliography and citation import a feature of the first release)
is also not ruled. Its position in `../architecture/server-api.md` holds the two import routes back "until this spec
exists". This spec gives import both halves and places it in tier 7; whether that is inside the first release is the
build order's to say, not this spec's.

## Intent

A historian needs four things, in this order of use. To cite the page in front of them: for archival work that is
the repository, the collection or series, the box or volume, the folio and the date, in the form their field
expects. To keep the published works in a project straight, each with a correct record found with little typing. To
move records to and from a reference manager without retyping. And, where a project holds secondary literature, to
see what a work cites and where it is cited.

Fichero Server already holds a record for published works, three readers, four renderers, a look-up and three
extraction tools, in 23 operations that no spec owns. The app shows citations between documents and exports BibTeX,
and nothing else. This spec keeps one record per document, read from the document's attributes; renders it with an
archival form first; merges the 23 operations to ten; makes extraction a recipe step that runs on the job queue; and
gives the app one Citation section with Cite As and Copy Citation. It adds no window and no sidebar section: the
works of a project are the Library filtered by kind.

## What exists today (checked 2026-12-11)

"Citation" means three things in the repository. This spec is about the first two.

- **A record for a document**: who made it, its title, its date, where it is held or published.
- **References inside a document**: the works a book or an article cites, and links between documents of a project.
- **Credit for the work Fichero builds on**: `../docs/docs-citations-bibliography.md`. Not this spec's.

**Fichero Server.** Five route modules under `fichero-server/src/fichero_server/api/routes/citation/` (1,771 lines),
23 operations, counted in the tree on 2026-12-11.

| Part | Where | State |
|---|---|---|
| A document's record | `source_metadata` on the document (`SourceMetadata` in `models/knowledge.py`): title, authors, date, publisher, journal, volume, issue, pages, DOI, ISBN, ISSN, an arXiv id, a URL and the date it was read, an archive's name and identifier, a stored BibTeX string; extra keys allowed | Shaped for published works. An archival item has two fields, and one more field names a particular archive's legacy id. |
| Read and set the record | `GET` and `PATCH /api/bibliography/document/{id}`; action `bibliography.patch_metadata`, undoable | Built. The set replaces the whole record. |
| Import a file | `POST /api/bibliography/import` (parses, writes nothing), `POST .../document/{id}/attach` (action `bibliography.attach`), `POST .../import/persist` (action `bibliography.bulk_import`: entries become child documents) | Built. Readers for BibTeX, RIS and CSL JSON in `bibliography/importers.py`. A file of those kinds beside an imported file is read at import as its record (`importers/ingest.py`). |
| Look up | `POST /api/bibliography/resolve`, `bibliography/doi_lookup.py` | Built. It calls the network and asks no one. |
| Read the record from the document | `POST .../document/{id}/extract`: the PDF's own fields and, with a flag, the first pages read by a model | Built, but it runs inside the request, not as a job; Activity shows nothing; the model is fixed in the route to the on-device one. |
| References | `GET /api/references`, `GET`, `PATCH`, `DELETE /api/references/{id}`, `GET /api/documents/{id}/citations`; actions `reference.patch`, `reference.delete`, `reference.restore` | Built. |
| Citations between documents | Six operations under `/api/citations/graph`; actions `citation.create`, `citation.patch`, `citation.delete`, `citation.restore` | Built. The surface review folds them into the links family. |
| Where a work is cited, and how | `GET /api/citation-usages` | Built, a read. |
| Rendering | `GET /api/citations/document/{id}` in BibTeX, Chicago, APA or MLA; `GET .../document/{id}.bib`; `GET /api/citations/export`; `POST /api/bibliography/export.bib` | Built. Three ways to get BibTeX out. The renderers are `knowledge/renderer.py`; none renders an archival citation, and none writes CSL JSON (a reader exists). `citations/renderer.py` is a one-line shim that `../architecture/one-path.md` already lists to go. |
| The extraction tools | `citations_extract` ("Extract Citations", `workflows/tools/citations_extract.py`), `citation_usage_extract` and `legal_references_extract` (`workflows/tools/extractors.py`) | Built as tools. Outside the tools' own modules only the run cache and the table of tool outputs name the first two, so they run only where a person wires one into a recipe. |
| A reference manager, live | `integrations/bookends.py` (364 lines, by AppleScript) and its routes | Built for one manager; not checked against a running copy. |

Every write above already goes through the action route, with undo. Ruling 2 is met for what exists.

**The app.**

| Part | Where | State |
|---|---|---|
| Citations to and from a document | `CitationsInspectorPane`, mounted in the document Inspector (`DocumentInspector+Sections.swift`), on `CitationStore` | Built: a list, a read-only detail with uses, a BibTeX button, a drop that ties a citation to a document. |
| File › Export › BibTeX… | `FileMenuCommands+Export.swift` | Built, on the Mac. |
| Four older panels | `DocumentInspectorInfoTab+Bibliography`, `+BibliographyRow`, `+Citations`, `+ReferenceEditSheet` (645 lines) | Mounted nowhere. They hold the only controls that edit a record, look one up and run the extractor. `one-path.app.one-citations-pane` (Step 1.8 there) deletes all four. This spec builds what is needed anew on the pane's store; it does not hold them back or revive them. |
| Import or attach a record | None. The calls exist in `EntityService+Bibliography.swift`, which still passes untyped data (#3254) | Not built. |

After one-path Step 1.8 a person can read citations between documents and export BibTeX, and nothing else.

## What the person sees

The Citation section of the Inspector's Info tab, for a document:

```
┌ Info ────────────────────────────────────────┐
│ CITATION                          [Chicago ▾]│
│  Notarial register, 1784–1791. Repository,   │
│  Collection, vol. 12, ff. 34r–36v.           │
│                         [Copy]  [Copy as ▾]  │
│                                              │
│  Kind        Manuscript volume               │
│  Title       Notarial register               │
│  Date        1784–1791                       │
│  Held by     Repository      from the folder │
│  Shelfmark   Collection, vol. 12             │
│  Folios      34r–36v           from the page │
│                                              │
│  [Edit…]  [Attach Record…]  [Look Up…]       │
│                                              │
│ REFERENCES                          12  ▸    │
│  Cites 9 works · Cited by 3 in this project  │
│  2 suggested, not checked          Review    │
└──────────────────────────────────────────────┘
```

- **Where it opens.** The section is in the Info tab of the Inspector when a document or a page is selected. Edit ›
  Copy Citation copies the selection's citation from the Library, the Reader or a line of the segment editor. File ›
  Import › Bibliography… and File › Export › Bibliography… are the two menu items; dropping a `.bib`, `.ris` or CSL
  JSON file on the Library opens the same import sheet. The step Find References is in the Recipes window's step
  library and in the run bar. No window and no sidebar section is added.
- **Empty.** A document with no record and no attribute to build one from shows "No citation yet" above Edit…, Attach
  Record… and Look Up…; Copy is dimmed. A document that cites nothing and is cited by nothing shows no References
  row.
- **Loading.** The section draws from one read. Until it answers, the sentence's place shows a progress indicator
  and the buttons are dimmed; the rest of the Inspector does not wait for it.
- **Error.** A read that fails shows the server's sentence in place of the citation, with Try Again. A set, an import
  or a look-up that Fichero Server refuses shows the server's sentence in its sheet, and the sheet stays open. The
  first look-up in a project asks in an alert, with its buttons, before anything is sent.
- **Acceptance.** In a project with a manuscript volume in a folder whose attributes name a repository and a
  shelfmark, and with nothing typed: selecting the volume shows the sentence in the project's form, "Held by" marked
  "from the folder"; Copy puts that sentence on the clipboard; selecting a page of it shows the same sentence with
  the page's folio; Copy Citation on a line in the segment editor adds the folio and the line. Changing the pop-up to
  APA changes the sentence and nothing stored. Edit… changes the title, and Undo restores it. Importing a `.bib` file
  of ten entries shows matched, new and unmatched before anything is written, and one Undo removes all it wrote.
  Exporting the project and importing the result again makes no second record.

## Behaviours

Every test named is owed. Fichero Server tests go in its `tests/unit/citations/`, Swift tests in the app's
`Tests/Unit/general/Views/Inspector/` and, for the menus, `Tests/Unit/general/App/`.

### A. Fichero Server: the record

- `cite.record.one-per-document-read-from-attributes` — **[GAP]** (#7174; Fichero Server) a document has one
  citation record, read through one function. The stored form stays `source_metadata` for now; where a field of it
  is empty the function fills it from the document's attributes and its parents': the repository, the shelfmark, the
  folios, the date. Nothing is migrated and no second store is added. *Test (to write):* test_citation_record, a
  document with nothing stored reads back the repository of its folder.
- `cite.record.says-where-a-value-comes-from` — **[GAP]** (#7174; Fichero Server) each field of the read says where
  its value comes from: typed on the document, a named parent, the page, an imported record, a look-up, or a
  suggestion of the Find References step. *Test (to write):* test_citation_record, a repository taken from the
  folder names that folder as its origin.
- `cite.record.rendered-with-its-form` — **[GAP]** (#7174; Fichero Server) `GET /api/citations/document/{id}?style=`
  answers the record and its rendered form in one read, and takes over from `GET /api/bibliography/document/{id}`.
  The styles are Chicago notes-bibliography (a footnote and a bibliography entry), APA, MLA, BibTeX and CSL JSON.
  With no style it uses the project's. *Test (to write):* test_citation_record, one read returns the fields and the
  sentence in the project's form.
- `cite.record.archival-form` — **[GAP]** (#7174; Fichero Server) a
  document with no publication fields renders in an archival form: its title or description, its date, the
  repository, the collection or series, the box or volume, and the folios. Asked for a page, the read adds that
  page's folio; asked for a line, the folio and the line. A field that is missing is left out of the sentence, never
  written as a blank or a placeholder. *Test (to write):* test_citation_archival_form, a volume with a repository,
  a shelfmark and folios renders the sentence, and a page of it adds its folio.
- `cite.record.style-is-per-project` — **[GAP]** (#7174; Fichero Server) a project has one citation form, Chicago notes-bibliography unless a person chooses another. It is a setting of
  the project, changed through the one action route. A `style` on a read changes that answer only. *Test (to
  write):* test_citation_record, a project set to APA renders APA where no style is asked for.
- `cite.record.set-merges` — **[GAP]** (#7174; Fichero Server) `PATCH /api/bibliography/document/{id}` is the
  action `citation.record.set`. It sets the fields it is given and leaves the others; it takes over from
  `bibliography.patch_metadata`, which replaces the whole record. Undo restores the fields as they were. *Test (to
  write):* test_citation_record_set, setting the title keeps the date, and undo restores the title.
- `cite.record.who-may` — **[GAP]** (#7174; Fichero Server) in a shared project a viewer reads and copies a
  citation and may not set, import or look up a record; the refusal is a sentence. *Test (to write):*
  test_citation_record_set, a viewer's set is refused in words and the read still answers.
- `cite.record.archive-legacy-id-is-an-extra-key` — **[GAP]** (#7174; Fichero Server) the one named field of the
  record that holds a particular archive's legacy id becomes an extra key. A record that carries it reads back the
  same value under that key. *Test (to write):* test_citation_record, the model names no field for one archive.
- `cite.record.look-up-is-off-until-allowed` — **[GAP]** (#7174; Fichero Server) `POST /api/bibliography/resolve` is the action `citation.record.look_up`: a DOI is looked up at
  Crossref and OpenAlex, an ISBN at Open Library. A project allows look-ups or does not, and does not until a person
  says so; until then the action is refused with a sentence and nothing leaves the Mac. *Test (to write):*
  test_citation_look_up, a look-up in a project that has not allowed it makes no network call.
- `cite.record.becomes-attributes` — **[GAP]** (#7174; Fichero Server) when the attributes system of tier 6 lands,
  the publication fields (authors, publisher, journal, volume, issue, pages, DOI, ISBN, ISSN, URL) become
  attributes and the stored copy goes, in one step that carries every stored value across. This spec states the
  need; `../source/attributes-and-prototypes.md` specifies attributes. *Test (to write):*
  test_citation_record_as_attributes, a record stored before the step reads back unchanged after it.

### B. Fichero Server: one import

- `cite.import.one-import` — **[GAP]** (#7174; Fichero Server) `POST /api/bibliography/import` is the action
  `citation.record.import`. It takes a file or text in BibTeX, RIS or CSL JSON. With a target document it sets that
  document's record, which is what attach did. Without one it matches each entry to a document by DOI, then ISBN,
  then title and year, sets the record of a match and makes a document for an entry that matches none. It answers
  three lists: matched, made and unmatched. Undo takes back everything one call wrote. *Test (to write):*
  test_citation_import, ten entries of which three match are three set, seven made, and one undo removes all ten.
- `cite.import.preview-writes-nothing` — **[GAP]** (#7174; Fichero Server) asked for a preview, the import answers
  the same three lists and writes nothing and no audit row. *Test (to write):* test_citation_import, a preview
  leaves every record as it was.
- `cite.import.an-entry-that-matches-two-is-listed` — **[GAP]** (#7174; Fichero Server) an entry that matches two
  documents is written to neither. It is listed with both, for the person to choose; the import never guesses.
  *Test (to write):* test_citation_import, an entry with two matches is in the answer with both and sets no record.
- `cite.import.nothing-found-says-so` — **[GAP]** (#7174; Fichero Server) a file that parses to no entry is
  refused with "No records found in this file". *Test (to write):* test_citation_import, an empty file is refused
  with that sentence.
- `cite.import.cite-keys-are-kept` — **[GAP]** (#7174; Fichero Server) the cite key an entry came with is kept on
  the record and written on export, and an entry whose key a document already carries sets that document's record.
  Exporting a project and importing the result makes no second record. *Test (to write):* test_citation_import, an
  export imported again makes no document.

### C. Fichero Server: one export

- `cite.export.one-export` — **[GAP]** (#7174; Fichero Server) `POST /api/citations/export` writes a selection or
  the whole project as BibTeX or CSL JSON. It counts the documents the caller may not read and leaves them out, as
  the export does today. The research register's export and the bundle's citation data use this writer. *Test (to
  write):* test_citation_export, a selection of three of which one is not readable writes two and counts one.
- `cite.export.csl-json-is-written` — **[GAP]** (#7174, #6439; Fichero Server) a CSL JSON writer exists beside the
  reader: `type` from the document's kind, and for an archival item the repository as `archive` and the shelfmark
  and folios as `archive_location`. *Test (to write):* test_citation_export, a manuscript volume writes its
  repository and shelfmark, and the reader reads them back.
- `cite.export.redundant-exits-go` — **[GAP]** (#7174; Fichero Server) four operations are removed, with the
  contract, the generated client, the command line and MCP regenerated in the same step:
  `POST /api/bibliography/export.bib` and `GET /api/citations/document/{id}.bib` (two of the three BibTeX exits),
  `POST .../document/{id}/attach` and `POST .../import/persist` (the one import does both). The step lands after the
  app calls none of them. *Test (to write):* test_citation_surface_shape, the contract has one import and one
  export under these areas.
- `cite.export.citations-between-documents-are-links` — **[GAP]** (#7174; Fichero Server) the six operations under
  `/api/citations/graph` are answered by the links family once the surface review's move of them lands
  (`../architecture/server-api.md` places it). `GET /api/documents/{id}/citations` goes with them: a document's own
  citation is this spec's read, the works it cites are `GET /api/references` for that document, and its links are
  links. No second store of citations is kept. *Test (to write):* test_citation_surface_shape, no path says
  citations/graph.

### D. Fichero Server: the step Find References

- `cite.step.find-references-is-a-built-in-step` — **[GAP]** (#7174; Fichero Server) the step library has a
  built-in step, Find References, off by default. It holds three tools, each registered with its ingredients and
  what it makes: Read the Record (a reading and the file; makes a suggested record from the file's own fields and
  the first pages), Find the Bibliography (a reading; makes references; the tool `citations_extract`) and Find Where
  It Is Cited (a reading; makes uses; the tool `citation_usage_extract`). Their names on screen follow the tools'
  catalogue (`../source/recipe-tools.md`). *Test (to write):* test_find_references_step, the step lists its three
  tools with what each takes and makes.
- `cite.step.runs-on-the-queue` — **[GAP]** (#7174; Fichero Server) the step runs as a job of the queue and is a
  row in Activity. Its model and its place are the step's, chosen as for any step; no model is fixed in code. What
  it writes carries the run's id, so a run's results are removed as any run's are (#1832). *Test (to write):*
  test_find_references_step, a run is one job whose results carry its id.
- `cite.step.results-are-suggestions` — **[GAP]** (#7174; Fichero Server) what the step finds is a suggestion
  until a person checks it, as a suggested name is. A suggested value never replaces a typed or an imported one.
  *Test (to write):* test_find_references_step, a suggested title leaves a typed title in place.
- `cite.step.needs-a-reading` — **[GAP]** (#7174; Fichero Server) run on a document with no reading, the step is
  refused with "Needs a reading. Read Each Line makes one." *Test (to write):* test_find_references_step, a document
  with no reading is refused with that sentence.
- `cite.step.the-extract-route-goes` — **[GAP]** (#7174; Fichero Server) `POST /api/bibliography/document/{id}/extract`
  is removed once the step exists and the app calls it nowhere: work that takes a model belongs on the queue. *Test
  (to write):* test_citation_surface_shape, no path ends in extract under these areas.

### E. The app

- `cite.app.citation-section` — **[GAP]** (#7174; app) the Info tab of a document's Inspector has a Citation
  section: the sentence in the project's form, a pop-up of forms, and the fields with where each value comes from
  ("from the folder", "from the page"). It is built on `CitationsInspectorPane`'s store. The app composes no
  sentence and fills no field; it draws Fichero Server's read. *Test (to write):* CitationSectionTests,
  theSentenceAndEachOriginAreTheServers.
- `cite.app.copy-citation` — **[GAP]** (#7174; app) Copy puts the
  sentence on the clipboard. Copy as offers a footnote, a bibliography entry, BibTeX and CSL JSON. Edit › Copy
  Citation does the same for the selection in the Library, the Reader and a line of the segment editor, where the
  citation carries the folio and the line. The review proposes ⌥⌘C; the shortcut is taken only where
  `../ui/menus-and-commands.md` has it free. *Test (to write):* CopyCitationTests,
  copyOnALineCarriesTheFolioAndTheLine.
- `cite.app.a-page-shows-its-documents-citation` — **[GAP]** (#7174; app) with a page selected the section shows
  the document's citation with the page's folio added. *Test (to write):* CitationSectionTests,
  aPageShowsTheDocumentsSentenceWithItsFolio.
- `cite.app.edit-sheet` — **[GAP]** (#7174, #3254; app) Edit… opens a sheet of the record's fields and saves
  through `citation.record.set`; Undo restores what it changed. The sheet is built new on the pane's store: the
  older edit sheet is among the four files `one-path.app.one-citations-pane` deletes. A viewer sees Edit… dimmed
  with the reason. *Test (to write):* CitationEditSheetTests, savingSetsOnlyTheChangedFields.
- `cite.app.attach-record` — **[GAP]** (#7174, #3254; app) Attach Record… takes a `.bib`, `.ris` or CSL JSON file,
  or the clipboard, and calls the one import with this document as its target. A file with several entries asks
  which one. *Test (to write):* CitationSectionTests, attachCallsTheImportWithThisDocument.
- `cite.app.look-up-asks-first` — **[GAP]** (#7174, #3254; app) Look
  Up… takes a DOI or an ISBN. Before the first look-up in a project an alert asks, naming Crossref, OpenAlex and
  Open Library; Allow records the project's answer through Fichero Server, and Cancel sends nothing. What comes back
  fills the edit sheet for the person to save. *Test (to write):* CitationSectionTests,
  theFirstLookUpAsksAndCancelSendsNothing.
- `cite.app.references-row` — **[GAP]** (#7174; app) a References row under the section counts the works the
  document cites, the documents of the project that cite it, and the suggestions not yet checked, with Review. It
  opens the list that exists today, where a suggested row is marked until a person checks it. *Test (to write):*
  CitationSectionTests, suggestedRowsAreMarkedUntilChecked.
- `cite.app.import-menu-and-sheet` — **[GAP]** (#7174, #3254; app) File › Import › Bibliography… takes a `.bib`,
  `.ris` or CSL JSON file and shows a sheet of what matched, what would be made and what matched nothing, from the
  import's preview, before anything is written. An entry that matches two documents is listed for the person to
  choose. Dropping such a file on the Library opens the same sheet. *Test (to write):* BibliographyImportSheetTests,
  theSheetShowsTheThreeListsBeforeAnythingIsWritten.
- `cite.app.export-menu` — **[GAP]** (#7174, #3254; app) File › Export › Bibliography… takes the place of BibTeX…,
  for the selection or the project, with the format (BibTeX or CSL JSON) in the save panel. *Test (to write):*
  BibliographyExportTests, theSavePanelOffersBothFormats.
- `cite.export.reference-managers-by-file` — **[GAP]** (#7174; app) in
  the first release a reference manager is served by the import and the export above, and by nothing else: no
  control calls the live Bookends integration. That link is an integrations spec's, marked not for the first
  release. *Test (to write):* BibliographyExportTests, noControlCallsTheBookendsIntegration.
- `cite.app.find-references-in-recipes` — **[GAP]** (#7174; app) Find References is in the Recipes window's step
  library, and in the run bar when the selection has a reading. Set Up offers it on its purposes page where the
  material is published works. *Test (to write):* FindReferencesStepTests,
  theBarOffersItOnlyWhereTheSelectionHasAReading.
- `cite.app.library-citation-column` — **[GAP]** (#7174; app) the Library has a Citation column, the short form
  from Fichero Server, which with the kind filter and a saved search is the list of a project's works. No window
  and no sidebar section is added for bibliography. *Test (to write):* LibraryCitationColumnTests,
  theColumnShowsTheServersShortForm.
- `cite.app.small-screens-read-and-copy` — **[GAP]** (#7174; app) on iPhone and iPad the section is read-only,
  with Copy. *Test (to write):* CitationSmallScreenTests, theSectionCopiesAndOffersNoEdit.

### F. The record, the graph and Find References for a literature project

The driving case is a project of article PDFs in any language; every line is generic for any collection. Sections F
and G extend sections A to D; where one line here refines one above, the line here wins and the line above is
edited in the same step. Tests go in the same directories as above.

- `cite.record.every-field-is-a-field` — **[GAP]** (#9384, #9365; Fichero Server) every bibliographic field is held
  as a field of the record, not folded into the title or a note: container or venue, item type, abstract, editors,
  arXiv id, and the dates (issued, accessed, original). A field a source does not give is empty. *Test (to write):*
  test_citation_record, a record set with a venue, an abstract and an arXiv id reads each back in its own field.
- `cite.record.authors-are-people` — **[GAP]** (#9384, #9359; Fichero Server) each author and editor is linked to a
  person entity by an authorship relation (author, editor, in order); two records with the same person share the one
  entity. *Test (to write):* test_citation_authors, two records by one author link to one person, in the order
  given.
- `cite.record.round-trips-keep-type-and-fields` — **[GAP]** (#9384, #9366, #9367, #9369; Fichero Server) a record
  imported from BibTeX, RIS or CSL JSON and exported to the same format keeps its item type and every field of
  `cite.record.every-field-is-a-field`. *Test (to write):* test_citation_round_trip, one record of each of the three
  formats survives import then export with the type and fields equal.
- `cite.record.rendering-is-correct-per-style` — **[GAP]** (#9384, #9368; Fichero Server) each style renders each
  item type by that style's rules (article, chapter, book, preprint, report, thesis), with no field of another type
  shown. *Test (to write):* test_citation_render, a table of item types by style against fixed sentences.
- `cite.record.attach-a-file-to-a-record` — **[GAP]** (#9384, #9374; Fichero Server and app) a file (a PDF) can be
  attached to an existing bibliography record that has no document: the record then belongs to that document, and
  the record's fields are kept. *Test (to write):* test_citation_attach_file, the attached PDF's document reads the
  record's title and the record names the document.
- `cite.graph.reference-is-a-work` — **[GAP]** (#9384; Fichero Server) each reference of a document becomes a work,
  linked to its document when that document is in the project and otherwise an unresolved work (a record with no
  document). A reference matching a work already held (DOI, arXiv id, ISBN, then title and year) joins it. *Test
  (to write):* test_citation_graph, two documents citing one DOI give one work with two citers.
- `cite.graph.in-text-citation-links-the-passage` — **[GAP]** (#9384; Fichero Server) an in-text citation links the
  citing passage (the page, with its anchor) to the work it names. *Test (to write):* test_citation_graph, a
  citation on page 3 links page 3 of the citing document to the work.
- `cite.graph.in-text-citation-keeps-its-sentence` — **[OK]** (#9390; Fichero Server) each in-text citation link
  keeps the sentence that holds its marker, as the link's `inline_citation.sentence`. Done when: a fixture article with
  three numbered markers, each in its own sentence, gives three links whose sentences are those three sentences, with
  their page and their resolved bibliography record. A decimal before a marker does not cut the sentence short. *Built:*
  `fichero-server/tests/unit/workflows/test_citations_extract_tool.py::test_each_citation_link_keeps_its_citing_sentence_page_and_target`
  (the three-marker fixture with a decimal; purpose and the Citations grouping are not built, see #9390).
- `cite.graph.is-queryable` — **[GAP]** (#9384; Fichero Server) the graph rows answer three queries by the links
  family (`cite.export.citations-between-documents-are-links`): cites (works a work cites), cited-by (works citing
  it) and co-citation (works cited together with it, with the count). Each row carries the page anchors. *Test (to
  write):* test_citation_graph_queries, a fixed graph returns the cites, cited-by and co-citation rows with counts.
- `cite.graph.reference-lists-import-by-doi` — **[GAP]** (#9384, #9370; Fichero Server) the reference list of a
  work with a DOI can be imported from open metadata (Crossref, OpenAlex). It follows `cite.record.look-up-is-off-until-allowed`:
  until a person allows look-ups for the project, nothing leaves the Mac and the refusal is a sentence. *Test (to
  write):* test_citation_reference_import, a project that has not allowed look-ups makes no network call; one that has
  makes the works of the list.
- `cite.graph.unresolved-works-are-what-to-get-next` — **[GAP]** (#9384; Fichero Server) the unresolved works are
  listed, most cited first, with the count of citing documents; that list is "what to get next". Attaching a file
  (`cite.record.attach-a-file-to-a-record`) resolves the work. *Test (to write):* test_citation_graph_queries, the
  list is ordered by citing count and a work leaves it once a file is attached.
- `cite.step.find-references-is-a-shipped-workflow` — **[GAP]** (#9384, #9361; Fichero Server) Find References ships
  as a workflow of the step library, runnable from Recipes, on every selected document and not only the open one.
  *Test (to write):* test_find_references_step, a run over three selected documents makes a result for each.
- `cite.step.one-entry-per-reference` — **[GAP]** (#9384, #9362, #9375; Fichero Server) the step makes one entry per
  reference, whether the list is numbered, author-year or hanging-indent, and never merges two references or splits
  one. *Test (to write):* test_find_references_formats, one fixture per list form gives the known count.
- `cite.step.real-fields-or-empty` — **[GAP]** (#9384, #9376, #9377; Fichero Server) each entry's fields are read
  from the reference; a field that is not in the text is empty, never guessed or filled with a placeholder. *Test
  (to write):* test_find_references_formats, a reference with no year has an empty year.
- `cite.step.a-failure-is-reported` — **[GAP]** (#9384, #9378; Fichero Server) when the model fails, the run says so
  and writes nothing; there is no fallback to a pattern parser that answers in its place. *Test (to write):*
  test_find_references_step, a failing model leaves the run failed with the reason and no reference rows.
- `cite.step.results-record-their-parser` — **[GAP]** (#9384, #9361; Fichero Server) each result records the parser
  that made it (the model and its version, or the tool), so a result can be told from another. *Test (to write):*
  test_find_references_step, a result names its parser.

### G. The app: citations a person can use

- `cite.app.cite-as-and-copy-in-the-inspector` — **[GAP]** (#9384; app) the Inspector's Citation section has Cite As
  and Copy Citation in the project's style, for a document and for a page (refining `cite.app.citation-section`).
  *Test (to write):* CitationSectionTests, theSectionCopiesTheSentenceInTheProjectsStyle.
- `cite.app.cites-and-cited-by-lists` — **[GAP]** (#9384; app) the section lists "Cites" and "Cited by", each with
  its count and, for each row, the page anchors; a row opens its work or its passage. *Test (to write):*
  CitationGraphListTests, theListsShowCountsAndPageAnchors.
- `cite.app.unresolved-works-have-a-get-action` — **[GAP]** (#9384; app) an unresolved work in "Cites" shows a Get
  action that, depending on what the project allows, looks the work up or attaches a file to it. *Test (to
  write):* CitationGraphListTests, anUnresolvedWorkOffersGet.
- `cite.app.bibliography-view` — **[GAP]** (#9384; app) a Bibliography view per folder and per project lists the
  works in the project's style, sortable, with the unresolved ones marked; it is a view of the Library, not a new
  window (as `cite.app.library-citation-column`). *Test (to write):* BibliographyViewTests,
  theViewListsAFoldersWorksInTheProjectsStyle.
- `cite.app.citation-graph-view` — **[GAP]** (#9384; app) a simple citation-graph view shows works as nodes and cites
  as edges, filtered by folder, year and author. It reads the rows of `cite.graph.is-queryable` and writes nothing.
  *Test (to write):* CitationGraphViewTests, theFilterNarrowsNodesAndEdges.
- `cite.app.link-labels-read-correctly` — **[GAP]** (#9384, #9383; app) a link between documents is labelled in words
  that name its ends and direction ("cites", "cited by"), never an identifier or the raw relation key. *Test (to
  write):* CitationGraphListTests, theLabelsNameTheRelationAndBothEnds.

### H. The knowledge graph for works

Entity extraction, statements, provenance and relations are owned by `../kg/kg-entities-and-statements.md`,
`../kg/kg-confidence-and-provenance.md` and `../kg/kg-enrichment.md`; these lines say only what a literature
project needs of them and do not restate them.

- `cite.kg.project-defined-entity-types` — **[GAP]** (#9384, #9357, #9364; Fichero Server) a project defines its own
  entity types (Work, Method, Model, Dataset, Metric and others) and every extraction path (the step, the agent and
  a person) can make and use them. *Test (to write):* test_kg_project_entity_types, a type defined in a project is
  accepted by each extraction path and refused by none.
- `cite.kg.a-work-is-the-subject-of-its-findings` — **[GAP]** (#9384, #9359; Fichero Server) a finding of a work is a
  statement whose subject is the work, and its authors are linked by authorship (`cite.record.authors-are-people`).
  *Test (to write):* test_kg_work_findings, a finding extracted from an article has that article's work as subject.
- `cite.kg.typed-relations-show-both-ends` — **[GAP]** (#9384, #9363; Fichero Server and app) the relations cites,
  uses, evaluates-on and compares are typed, and every place that shows one shows both ends. *Test (to write):*
  test_kg_work_relations, a relation read back names both works; KgRelationRowTests, theRowShowsBothEnds.
- `cite.kg.provenance-tells-agent-from-person` — **[GAP]** (#9384, #9360; Fichero Server and app) each statement of a
  work says whether an agent or a person made it, as `../kg/kg-confidence-and-provenance.md` defines provenance.
  *Test (to write):* test_kg_work_findings, an agent's statement and a person's differ in provenance.

## The 23 operations, mapped

Ten stay, seven go and six move to links.

| Operation today | After |
|---|---|
| `GET /api/citations/document/{id}` | Stays: the record and its rendered form (`cite.record.rendered-with-its-form`). |
| `GET /api/bibliography/document/{id}` | Goes: answered by the read above. |
| `PATCH /api/bibliography/document/{id}` | Stays, as `citation.record.set`. |
| `POST /api/bibliography/import` | Stays, as `citation.record.import`, with a target and a preview. |
| `POST /api/bibliography/document/{id}/attach`, `POST /api/bibliography/import/persist` | Go: the one import does both. |
| `POST /api/bibliography/resolve` | Stays, as `citation.record.look_up`. |
| `POST /api/bibliography/document/{id}/extract` | Goes: the step Find References. |
| `GET /api/citations/export` | Stays, as a `POST` so a selection goes in its body; gains CSL JSON. |
| `POST /api/bibliography/export.bib`, `GET /api/citations/document/{id}.bib` | Go: two of the three BibTeX exits. |
| `GET /api/references`, `GET`, `PATCH`, `DELETE /api/references/{id}` | Stay as they are; their list behaviour is `citations.list-endpoints-filter-in-the-database` in `../kg/kg-enrichment.md`. |
| `GET /api/documents/{id}/citations` | Goes with the move to links (`cite.export.citations-between-documents-are-links`). The review names five of the seven that go; this one and the record's read are this spec's count of the other two. |
| `GET /api/citation-usages` | Stays as it is. |
| The six operations under `/api/citations/graph` | Move to the links family. |

## Build order

Smallest first; each step lands alone. Stage 1 is the first cut (Citations question 1): it needs no import, no
network and no model, and can land ahead of the tier. Stage 6 waits for the surface review's links step and Stage 7
for tier 6's attributes.

### Stage 1 — Cite As and Copy Citation

#### Step 1.1 — Fichero Server: the record read from attributes, with its form
- Behaviours: `cite.record.one-per-document-read-from-attributes`, `cite.record.says-where-a-value-comes-from`, `cite.record.rendered-with-its-form`, `cite.record.archival-form`, `cite.record.style-is-per-project`
- Tests: test_citation_record, test_citation_archival_form (to write)
- Size: M

#### Step 1.2 — The app: the Citation section and Copy Citation
- Behaviours: `cite.app.citation-section`, `cite.app.copy-citation`, `cite.app.a-page-shows-its-documents-citation`, `cite.app.small-screens-read-and-copy`
- Tests: CitationSectionTests, CopyCitationTests, CitationSmallScreenTests (to write)
- Depends on: 1.1
- Size: M

#### Step 1.3 — The app: the Library's Citation column
- Behaviours: `cite.app.library-citation-column`
- Tests: LibraryCitationColumnTests (to write)
- Depends on: 1.1
- Size: S

### Stage 2 — Edit and Look Up

#### Step 2.1 — Fichero Server: a set that merges, who may, look-up behind the project's permission
- Behaviours: `cite.record.set-merges`, `cite.record.who-may`, `cite.record.archive-legacy-id-is-an-extra-key`, `cite.record.look-up-is-off-until-allowed`
- Tests: test_citation_record_set, test_citation_look_up, test_citation_record (to write)
- Depends on: 1.1
- Size: M

#### Step 2.2 — The app: the edit sheet and Look Up
- Behaviours: `cite.app.edit-sheet`, `cite.app.look-up-asks-first`
- Tests: CitationEditSheetTests, CitationSectionTests (to write)
- Depends on: 1.2, 2.1
- Work: the calls it uses move to the generated client (`cite.generated-client-transport`, #3254, a line of `../docs/docs-citations-bibliography.md` today).
- Size: S

### Stage 3 — One import and one export

#### Step 3.1 — Fichero Server: the one import
- Behaviours: `cite.import.one-import`, `cite.import.preview-writes-nothing`, `cite.import.an-entry-that-matches-two-is-listed`, `cite.import.nothing-found-says-so`, `cite.import.cite-keys-are-kept`
- Tests: test_citation_import (to write)
- Depends on: 2.1
- Size: M

#### Step 3.2 — Fichero Server: the one export, with CSL JSON
- Behaviours: `cite.export.one-export`, `cite.export.csl-json-is-written`
- Tests: test_citation_export (to write)
- Depends on: 3.1
- Size: M

#### Step 3.3 — The app: Attach Record, File › Import and Export › Bibliography
- Behaviours: `cite.app.attach-record`, `cite.app.import-menu-and-sheet`, `cite.app.export-menu`, `cite.export.reference-managers-by-file`
- Tests: CitationSectionTests, BibliographyImportSheetTests, BibliographyExportTests (to write)
- Depends on: 2.2, 3.2
- Size: M

#### Step 3.4 — Fichero Server: the four redundant operations go
- Behaviours: `cite.export.redundant-exits-go`
- Tests: test_citation_surface_shape (to write)
- Depends on: 3.3
- Size: S

### Stage 4 — The step Find References

#### Step 4.1 — Fichero Server: the step, on the queue, with suggestions
- Behaviours: `cite.step.find-references-is-a-built-in-step`, `cite.step.runs-on-the-queue`, `cite.step.results-are-suggestions`, `cite.step.needs-a-reading`
- Tests: test_find_references_step (to write)
- Depends on: 2.1
- Size: M

#### Step 4.2 — The app: Find References in Recipes, and the References row
- Behaviours: `cite.app.find-references-in-recipes`, `cite.app.references-row`
- Tests: FindReferencesStepTests, CitationSectionTests (to write)
- Depends on: 1.2, 4.1
- Size: S

### Stage 5 — The extract route goes

#### Step 5.1 — Fichero Server: no extraction inside a request
- Behaviours: `cite.step.the-extract-route-goes`
- Tests: test_citation_surface_shape (to write)
- Depends on: 4.2
- Size: S

### Stage 6 — Citations between documents are links (with the surface review's links step)

#### Step 6.1 — The graph operations are answered by links
- Behaviours: `cite.export.citations-between-documents-are-links`
- Tests: test_citation_surface_shape (to write)
- Depends on: 4.2
- Size: M

### Stage 7 — The record as attributes (with tier 6)

#### Step 7.1 — The publication fields become attributes
- Behaviours: `cite.record.becomes-attributes`
- Tests: test_citation_record_as_attributes (to write)
- Depends on: 3.1
- Size: M

### Stage 8 — The record, authors and round-trips

#### Step 8.1 — Fichero Server: every field is a field, authors are people
- Behaviours: `cite.record.every-field-is-a-field`, `cite.record.authors-are-people`
- Tests: test_citation_record, test_citation_authors (to write)
- Done when: test_citation_record, test_citation_authors pass.
- Files: Fichero Server's `citations` and `kg` modules; its tests under `tests/unit/citations/`.
- Depends on: 2.1
- Size: M
- Work: #9365, #9359.

#### Step 8.2 — Fichero Server: round-trips and rendering per style
- Behaviours: `cite.record.round-trips-keep-type-and-fields`, `cite.record.rendering-is-correct-per-style`
- Tests: test_citation_round_trip, test_citation_render (to write)
- Done when: test_citation_round_trip, test_citation_render pass.
- Files: Fichero Server's `citations` and `kg` modules; its tests under `tests/unit/citations/`.
- Depends on: 3.2, 8.1
- Size: M
- Work: #9366, #9367, #9369, #9368.

#### Step 8.3 — Attach a file to an existing record
- Behaviours: `cite.record.attach-a-file-to-a-record`
- Tests: test_citation_attach_file (to write)
- Done when: test_citation_attach_file pass.
- Files: Fichero Server's `citations` and `kg` modules; its tests under `tests/unit/citations/`.
- Depends on: 3.1
- Size: S
- Work: #9374.

### Stage 9 — Find References as a shipped workflow

#### Step 9.1 — Fichero Server: the workflow, one entry per reference, real fields, failures reported
- Behaviours: `cite.step.find-references-is-a-shipped-workflow`, `cite.step.one-entry-per-reference`, `cite.step.real-fields-or-empty`, `cite.step.a-failure-is-reported`, `cite.step.results-record-their-parser`
- Tests: test_find_references_step, test_find_references_formats (to write)
- Done when: test_find_references_step, test_find_references_formats pass.
- Files: Fichero Server's `citations` and `kg` modules; its tests under `tests/unit/citations/`.
- Depends on: 4.1
- Size: M
- Work: #9361, #9362, #9375, #9376, #9377, #9378.

### Stage 10 — The citation graph

#### Step 10.1 — Fichero Server: references become works, passages link to them, queries
- Behaviours: `cite.graph.reference-is-a-work`, `cite.graph.in-text-citation-links-the-passage`, `cite.graph.is-queryable`, `cite.graph.unresolved-works-are-what-to-get-next`
- Tests: test_citation_graph, test_citation_graph_queries (to write)
- Done when: test_citation_graph, test_citation_graph_queries pass.
- Files: Fichero Server's `citations` and `kg` modules; its tests under `tests/unit/citations/`.
- Depends on: 6.1, 8.1, 9.1
- Size: M

#### Step 10.2 — Fichero Server: reference lists from open metadata, by permission
- Behaviours: `cite.graph.reference-lists-import-by-doi`
- Tests: test_citation_reference_import (to write)
- Done when: test_citation_reference_import pass.
- Files: Fichero Server's `citations` and `kg` modules; its tests under `tests/unit/citations/`.
- Depends on: 2.1, 10.1
- Size: S
- Work: #9370.

### Stage 11 — Citations a person can use

#### Step 11.1 — The app: Cites and Cited by, Get, labels
- Behaviours: `cite.app.cite-as-and-copy-in-the-inspector`, `cite.app.cites-and-cited-by-lists`, `cite.app.unresolved-works-have-a-get-action`, `cite.app.link-labels-read-correctly`
- Tests: CitationSectionTests, CitationGraphListTests (to write)
- Done when: CitationSectionTests, CitationGraphListTests pass.
- Files: the app's Inspector and Library views; its tests under `Tests/Unit/general/Views/Inspector/`.
- Depends on: 1.2, 10.1
- Size: M
- Work: #9383.

#### Step 11.2 — The app: the Bibliography view and the citation-graph view
- Behaviours: `cite.app.bibliography-view`, `cite.app.citation-graph-view`
- Tests: BibliographyViewTests, CitationGraphViewTests (to write)
- Done when: BibliographyViewTests, CitationGraphViewTests pass.
- Files: the app's Inspector and Library views; its tests under `Tests/Unit/general/Views/Inspector/`.
- Depends on: 11.1
- Size: M

### Stage 12 — The knowledge graph for works (with the kg specs)

#### Step 12.1 — Fichero Server: project entity types, works as subjects, typed relations, provenance
- Behaviours: `cite.kg.project-defined-entity-types`, `cite.kg.a-work-is-the-subject-of-its-findings`, `cite.kg.typed-relations-show-both-ends`, `cite.kg.provenance-tells-agent-from-person`
- Tests: test_kg_project_entity_types, test_kg_work_findings, test_kg_work_relations, KgRelationRowTests (to write)
- Done when: test_kg_project_entity_types, test_kg_work_findings, test_kg_work_relations, KgRelationRowTests pass.
- Files: Fichero Server's `citations` and `kg` modules; its tests under `tests/unit/citations/`.
- Depends on: 8.1, 10.1
- Size: M
- Work: #9357, #9359, #9360, #9363, #9364.

## Accessibility identifiers

`cite.section` · `cite.section.sentence` · `cite.section.style` · `cite.section.copy` · `cite.section.copy-as` ·
`cite.section.field.<name>` · `cite.section.edit` · `cite.section.attach` · `cite.section.look-up` ·
`cite.section.references` · `cite.section.review` · `cite.edit-sheet` · `cite.edit-sheet.save` ·
`cite.look-up.allow` · `cite.import-sheet` · `cite.import-sheet.matched` · `cite.import-sheet.new` ·
`cite.import-sheet.unmatched` · `cite.import-sheet.import` · `cite.library.column` · `cite.section.cites` · `cite.section.cited-by` · `cite.section.get` · `cite.bibliography-view` · `cite.graph-view`.

## Decisions

- 2026-12-30 owner: Citations questions 1 to 4 are ruled as written (first slice Copy Citation for an archival page; Chicago notes-bibliography with an archival form per project; reference managers by file, no live Bookends link; network look-up only once allowed per project). The spec adds the citation graph, reference-list import, authors as people, the Find References workflow, attaching a file to a record, the citations UX and the knowledge graph for works (#9384).
- 2026-12-11 manager: citations-and-bibliography is planned in tier 7 after export-roundtrip; spec written 2026-12-11. (moved from the old build order, §Tiers, #8514)
- 2026-12-10 owner: The owner ruled on 2026-12-10 that bibliography and its extraction need a review and a spec; the milestone citations-and-bibliography is planned in tier 7 after export-roundtrip, takes the line after it once on GitHub. (moved from the old build order, §Milestone audit (2026-12-03), #8514)

## Open questions for the owner

Questions 1 to 4 were ruled on 2026-12-30 as written in the table above; none is open.

1. **Is the first cut Copy Citation for an archival page, ahead of everything about published works?** Ruled: yes;
   it is Stage 1.
2. **Which form is the default?** Ruled: Chicago notes-bibliography with an archival form, set per project; APA,
   MLA and BibTeX stay.
3. **Reference managers by file only for the first release, with the live Bookends link not offered?** Ruled: yes.
4. **May a look-up by DOI, ISBN or arXiv id call the network, once allowed per project?** Ruled: yes, off until a
   person allows it.

## Open questions

- None. (The four questions of 2026-12-11 were ruled by the owner on 2026-12-30.)
