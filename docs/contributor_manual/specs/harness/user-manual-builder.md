# User manual builder: Tinderbox document to MkDocs pages and a Typst book — Design Spec (#6859)

> Milestone: Builder
> Manual: TBD — the contributor manual's "Building the user manual" page must say how to run `manual.py`, what the owner edits in Tinderbox and what the build writes; there is no user-manual page about the builder itself
> **Status: DRAFT — awaiting approval before tests/code.**
> Tags: [OK] built and tested · [PARTIAL] part built or not wired · [GAP] not built · [BROKEN] built and failing.

> A member of the Builder family; the index spec is `harness/building-fichero-locally.md`. Written from the manual builder
> review and proposal of 2026-11-20 (issue #6859). The six questions under "Open questions" are the owner's; steps that
> depend on one say so in `After:`.

## Intent (the design)

The user manual's master is a Tinderbox document, written by the owner. Nothing else is the master. This builder reads
that document and writes two things from it: the MkDocs pages of the public site (`docs/user_manual/`) and a Typst book
(a PDF). It writes no `.docx`. The build is a script, `manual.py`, with no model in it: the same document gives the same
pages and the same book.

Three jobs sit around that core. Text that comes from the app (keyboard shortcuts, settings, models, formats, the
capability reference) is filled in at build time from the code, so it cannot drift. Screenshots are taken by script from a
fixture library, so they cannot go stale unseen. And a stale check tells the owner which notes describe a part of the app
that has changed since the note was last read.

The agents do not write the manual's prose (the owner's rule, `_TEMPLATE.md` Authorship). They may leave drafts for the
owner to bring in (`manual.draft.*`). What the owner brings in is what ships.

Files: a new `manual.py` and package `manual_builder/` under `scripts/`; a committed map `docs/user_manual/_map.json`
(note id to page name, with redirects); the generated pages under `docs/user_manual/`; the book under a gitignored build
folder. Today the manual is built in part by `scripts/build_manual_appendix.py` (pandoc to `.docx`, to be retired) and the
generators `scripts/generate_capability_reference.py`, `scripts/gen_feature_tiers.py` and `scripts/gen_site_releases.py`.
The site is MkDocs (`mkdocs.yml`, `docs_dir: docs`); `scripts/check_docs_publication.py` decides what is public.

## Prior art / best practices (don't invent from scratch)

- **Docs as code.** MkDocs with the Material theme is already the site; we write into it, we do not replace it.
- **Typst** for the book: a small typesetter with a command-line compiler, no LaTeX. We emit Typst source and compile it.
- **Tinderbox's own export.** A `.tbx` file is XML, so the reader parses the saved file directly (note names, text,
  `$Published`, outline order, links by destination id). Tinderbox's own HTML export is not used: it cannot be tested
  against a fixture without the app.
- **Stable ids, not names, for identity.** Wikis and docs tools that rename pages keep a redirect map; we pin each note's
  id to its page name in a committed map, so a renamed note does not break a link.
- **Reuse, not rebuild.** The three existing generators keep their code; the placeholder resolver only calls them.

## Behaviours

- `manual.read.saved-file` [GAP] (#6859) — `manual.py read <file.tbx>` parses the saved Tinderbox file into `notes.json`
  (id, name, parent, order, text, published flag, links), with no Tinderbox running.
- `manual.read.schema` [GAP] (#6859) — `notes.json` has a written schema; a file that does not match it is refused with
  the field named.
- `manual.read.fixture` [GAP] (#6859) — a small fixture document made for the tests (no real manual text) is committed and
  is the input of every reader and writer test.
- `manual.read.skip-rules` [GAP] (#6859) — notes that are not published, and notes under an unpublished ancestor, are
  skipped and listed in the report with the reason.
- `manual.export.page-per-chapter` [GAP] (#6859) — each chapter becomes one page; a section is a heading inside it.
- `manual.export.heading-depth` [GAP] (#6859) — heading levels follow outline depth.
- `manual.export.order-from-outline` [GAP] (#6859) — page and section order come from the outline, never from numbers in
  file names.
- `manual.export.names-pinned` [GAP] (#6859) — a page's file name comes from the note name once, is pinned to the note's
  id in `_map.json`, and never changes when the note is renamed; the old name stays as a redirect.
- `manual.export.nav` [GAP] (#6859) — the MkDocs nav for the manual is generated, not hand-edited.
- `manual.export.report` [GAP] (#6859) — every build writes a report: duplicate names, unresolved links, skipped notes,
  unfilled placeholders. A build with an error line exits non-zero.
- `manual.export.publication-guard` [GAP] (#6859) — `check_docs_publication.py` knows the generated pages: a page written
  by the build is public on purpose; a page not in the map is still an error.
- `manual.export.ai-marker` [GAP] (#6859) — the "Drafted by AI." marker found in 29 notes is handled as the owner decides
  (question 3), and the choice is one setting.
- `manual.export.private-names` [GAP] (#6859) — a note flagged book-only or neither never reaches the public site; an
  archive name never reaches the public site (ruling 2026-11-13).
- `manual.link.by-destination-id` [GAP] (#6859) — a Tinderbox link resolves by the id of its destination to that page and
  heading.
- `manual.link.pasted-text` [GAP] (#6859) — `[[name]]` in pasted text resolves by name, and by the map if the name is a
  redirect.
- `manual.link.unresolved` [GAP] (#6859) — an unresolved link prints as plain text and adds a line to the report; it never
  stops the build.
- `manual.fill.placeholders` [GAP] (#6859) — `{{...}}` in a note is replaced at build time; an unknown placeholder is a
  report error.
- `manual.fill.existing-generators` [GAP] (#6859) — `{{capability-reference}}`, `{{feature-tiers}}` and `{{releases}}` call
  the three existing generators and insert what they write.
- `manual.fill.new-generators` [GAP] (#6859) — `{{shortcuts}}`, `{{settings:<area>}}`, `{{models}}` and `{{formats}}` are
  generated from the code (the shortcut table, the settings list, the model catalogue, the format list).
- `manual.shot.registry` [GAP] (#6859) — screenshots are listed in a shot registry (id, how to take it, which note uses
  it); a note cites a shot by id.
- `manual.shot.headless` [GAP] (#6859) — the first ten shots are taken headless (the preview harness, no running app).
- `manual.shot.real-app` [GAP] (#6859) — later shots are taken from the real app, in the separate GUI user on the build
  machine, from an open-corpus fixture library; no private library content.
- `manual.shot.size` [GAP] (#6859) — a shot is under 400 KB and lands in `assets/screens/` (the publication rule).
- `manual.stale.lock` [GAP] (#6859) — a lock file records, per note, the code paths it describes and their state when the
  owner last read it.
- `manual.stale.check` [GAP] (#6859) — `manual.py check` lists notes whose code paths changed since the lock; `--ack <note>`
  records that the owner has read it; `stale.md` holds the list. `check_spec_manual_refs.py` reads the map, not file names.
- `manual.draft.lane` [GAP] (#6859) — a worker that finishes a user-facing line writes a draft next to it (a plain file); a
  command copies the drafts out for the owner to drag into Tinderbox. Nothing is written into the master.
- `manual.book.typst` [GAP] (#6859) — `manual.py book` writes Typst source from the same notes and compiles it to a PDF;
  `build_manual_appendix.py` is then retired.
- `manual.book.reference-appendix` [GAP] (#6859) — the generated capability reference is an appendix of the book.
- `manual.run.nightly` [GAP] (#6859) — the build runs nightly and by hand from the last saved snapshot of the document, not
  on every commit; CI runs only `manual.py check`.
- `manual.run.mcp-preview` [GAP] (#6859) — optional: unsaved notes read through Tinderbox's own MCP, for a preview.

## Decisions

- 2026-11-20 owner: the user manual's master is the Tinderbox document; it builds the MkDocs site pages and a Typst book;
  no `.docx` (`manual.read.saved-file`, `manual.book.typst`).
- 2026-11-13 owner: an archive name must not reach the public site (`manual.export.private-names`).
- 2026-11-20 manager (the proposal's answers to its three questions, recommended, not yet ruled): order comes from the
  outline, never from file names (`manual.export.order-from-outline`); links go by destination id
  (`manual.link.by-destination-id`); the build runs nightly and by hand, not on commit (`manual.run.nightly`).

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | n | — | — |
| Availability (Swift) | n | — | — |
| Backend (pytest) | y | reader, writer, links, fill, stale, book | the test folder `fichero-builder/tests/manual/` |
| MCP | n | — | — |
| CLI | y | `manual.py read/build/check/book` run end to end on the fixture | `fichero-builder/tests/manual/test_cli` |
| Click-around (XCUITest, Mac) | n | — | — |
| iPhone (iOS) | n | — | — |
| iPad | n | — | — |
| Load (#4634) | n | — | — |

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual + screenshot | y (it is the output) | `docs/user_manual/`, written by the owner in Tinderbox |
| Contributor | developer docs | y | `docs/contributor_manual/building-the-user-manual.md` + this spec |
| AI / agent | MCP tool description | n | — |
| Scripter | CLI `--help` | y | the `manual` command's `--help` |
| Reference | capability/endpoint reference | n | — |

## What the person sees

The owner opens the build from a terminal: `manual.py build`, `manual.py check` or `manual.py book` (no window; a menu item
in the Builder app is later work). While it runs it prints one line per stage (loading the saved file, filling, writing,
compiling). With no published note it says the manual is empty and writes nothing. With a problem it prints the report
and exits non-zero: unresolved links and skipped notes are warnings, a duplicate page name or an unknown placeholder is an
error. Acceptance: on the fixture document the build writes the pages, the nav, the report and a PDF, and a second run
with nothing changed writes identical files.

## Open questions

The owner decides these before step 2.2 (page layout) and step 2.3 (what is published). Recommendation first.
1. Publication gate: `$Published = published` on a note and its ancestors, everything off today? (`manual.read.skip-rules`)
2. One page per chapter (recommended) or per section? (`manual.export.page-per-chapter`)
3. The "Drafted by AI." marker in 29 notes: strip at export (recommended), or print? (`manual.export.ai-marker`)
4. The personal introduction and the case-study note that names an archive: public site, book only, or neither? (`manual.export.private-names`)
5. The glossary: notes are the master and the generated appendix page is retired? (`manual.fill.placeholders`)
6. Drafts: files dragged in (recommended), MCP single notes only on request? (`manual.draft.lane`)

## Plan steps

Step 0 of the proposal (owner decisions) is the Open questions above; no code.

#### Step 1.1 — Reader, schema and fixture
- Files: `scripts/manual` (the command), `scripts/manual_builder/reader`, `scripts/manual_builder/notes_schema.json`, `fichero-builder/tests/manual/fixture/manual-fixture.tbx`, `fichero-builder/tests/manual/test_reader`
- Done when: test_read_saved_file_fixture, test_read_schema_refuses_bad_file, test_skip_unpublished_ancestor (`manual.read.*`)

#### Step 2.1 — Writer: pages, headings, order
- Files: `scripts/manual_builder/writer`, `fichero-builder/tests/manual/test_writer`
- After: Step 1.1
- Done when: test_one_page_per_chapter, test_heading_depth_from_outline, test_order_from_outline (`manual.export.page-per-chapter`, `heading-depth`, `order-from-outline`)

#### Step 2.2 — Pinned names, nav and build report
- Files: `scripts/manual_builder/names`, `scripts/manual_builder/nav`, `scripts/manual_builder/report`, `docs/user_manual/_map.json`, `fichero-builder/tests/manual/test_names_nav_report`
- After: Step 1.1
- Done when: test_rename_keeps_file_name_and_adds_redirect, test_nav_generated, test_report_lists_duplicates_and_dead_links (`manual.export.names-pinned`, `nav`, `report`)

#### Step 2.3 — Publication guard knows the manual
- Files: `scripts/check_docs_publication.py`, `scripts/check_docs_publication_allowlist.json`, `mkdocs.yml`, `fichero-builder/tests/manual/test_publication_guard`
- After: Step 1.1
- Done when: test_generated_page_in_map_is_public, test_page_not_in_map_fails, test_private_note_never_reaches_site (`manual.export.publication-guard`, `private-names`)

#### Step 3.1 — Links
- Files: `scripts/manual_builder/links`, `fichero-builder/tests/manual/test_links`
- After: Step 2.1, Step 2.2
- Done when: test_link_by_destination_id, test_double_bracket_name, test_unresolved_is_plain_text_and_reported (`manual.link.*`)

#### Step 3.2 — Placeholder resolver with the three existing generators
- Files: `scripts/manual_builder/fill`, `fichero-builder/tests/manual/test_fill`
- After: Step 2.1
- Done when: test_placeholder_replaced, test_unknown_placeholder_is_error, test_existing_generators_called (`manual.fill.placeholders`, `existing-generators`)

#### Step 4.1 — Generated shortcuts and settings
- Files: `scripts/manual_builder/gen_shortcuts`, `scripts/manual_builder/gen_settings`, `fichero-builder/tests/manual/test_gen_shortcuts_settings`
- After: Step 3.2
- Done when: test_shortcuts_match_code, test_settings_area_listed (`manual.fill.new-generators`)

#### Step 4.2 — Generated models and formats
- Files: `scripts/manual_builder/gen_models`, `scripts/manual_builder/gen_formats`, `fichero-builder/tests/manual/test_gen_models_formats`
- After: Step 3.2
- Done when: test_models_match_catalogue, test_formats_match_list (`manual.fill.new-generators`)

#### Step 4.3 — Headless screenshots: registry and first ten shots
- Files: `scripts/manual_builder/shots`, `docs/user_manual/_shots.json`, `fichero-builder/tests/manual/test_shots`
- After: Step 2.2
- Done when: test_registry_cites_note, test_headless_shot_under_400kb (`manual.shot.registry`, `headless`, `size`)

#### Step 5.1 — Real-app screenshots from an open-corpus fixture library
- Files: `scripts/manual_builder/shots_app`, `fichero-builder/tests/manual/test_shots_app`
- After: Step 4.3
- Done when: test_app_shot_uses_fixture_library_only (`manual.shot.real-app`)

#### Step 5.2 — Stale check: lock, `check`, `--ack`, `stale.md`
- Files: `scripts/manual_builder/stale`, `scripts/check_spec_manual_refs.py`, `fichero-builder/tests/manual/test_stale`
- After: Step 2.2
- Done when: test_changed_path_marks_note_stale, test_ack_clears, test_manual_refs_read_the_map (`manual.stale.lock`, `manual.stale.check`)

#### Step 5.3 — Draft lane
- Files: `scripts/manual_builder/drafts`, `fichero-builder/tests/manual/test_drafts`
- After: Step 1.1
- Done when: test_draft_written_beside_line, test_drafts_copied_out_master_untouched (`manual.draft.lane`)

#### Step 6.1 — Typst book; retire the `.docx` appendix script
- Files: `scripts/manual_builder/book`, `scripts/build_manual_appendix.py`, `fichero-builder/tests/manual/test_book`
- After: Step 3.1, Step 3.2
- Done when: test_typst_source_from_fixture, test_book_compiles, test_reference_appendix_included (`manual.book.typst`, `book.reference-appendix`)

#### Step 7.1 — Nightly wiring and CI stale check
- Files: `harness.toml`, `.github/workflows/manual-check.yml`, `fichero-builder/tests/manual/test_nightly`
- After: Step 5.2, Step 6.1
- Done when: test_nightly_builds_from_saved_snapshot, test_ci_runs_check_only (`manual.run.nightly`)

#### Step 7.2 — Optional MCP back end for unsaved previews
- Files: `scripts/manual_builder/mcp_reader`, `fichero-builder/tests/manual/test_mcp_reader`
- After: Step 1.1
- Done when: test_mcp_reader_matches_saved_file_reader (`manual.run.mcp-preview`)
