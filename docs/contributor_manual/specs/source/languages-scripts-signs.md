# Source Model — Languages, scripts and signs — Design Spec (#TBD)

> Milestone: languages-scripts-signs
> Manual: TBD — part of the "How Fichero represents a source" section: how to say what
> language and script a passage is in, how writing direction works, and how to work with a
> script or a sign that no computer knows yet.
>
> Design-led (Testing Constitution). The creative director owns this intent; tests enforce it;
> code makes them pass. **Status: DRAFT.** A slice of the source model: read `source-model.md`
> first. Evidence in "Prior art / best practices" below. Every behaviour below is tagged **[GAP]** with its issue; everything
> is design unless the foundation's "What exists today" says otherwise. (Today: language is
> recorded once per document; script only on a reading; no direction anywhere; the detector
> knows English and Spanish.)

## Intent

Fichero should be as useful for a language with ten speakers, a script nobody has encoded,
or a text written in a spiral, as it is for printed English. That means language, script,
direction and the identity of a sign are recorded honestly at every level, and that "the
computer has no character for this" never stops the work.

`historical-text-normalization.md` owns what is *done* with text (normalising, dating,
matching names across scripts, detecting language, translating). This slice owns how
language, script, direction and signs are *recorded*.

## Prior art / best practices

Surveyed 2026-09-19 against primary sources; a fact marked "not verified" was not confirmed.

| Registry or standard | What it holds | What we take | Source |
|---|---|---|---|
| **BCP 47** | tags for language | the language tag ("Three facts, never one field") | the survey recorded no link |
| **ISO 15924** | codes for script, including "unwritten", "undetermined" and private-use scripts | the script code | https://www.unicode.org/iso15924/iso15924-codes.html |
| **Glottolog** | open licence; covers dialects and under-resourced languages; its codes are not part of BCP 47 | a second language code beside the tag. The licences of other Indigenous-language catalogues: not verified | https://glottolog.org/meta/downloads |
| **MUFI** | private-use characters medievalists already share | its code point for a declared sign, where it has one. The current MUFI recommendation version: not verified | the survey recorded no link |
| **TEI** (P5), non-standard characters | a declared glyph with a picture, for a sign with no Unicode | the declared sign, written to TEI | https://tei-c.org/release/doc/tei-p5-doc/en/html/WD.html |
| **Unihan sources; sign lists** | a sign's identity is an authority plus a number in that authority's list, with Unicode as one authority among several | sign-list references on a sign. The cuneiform and Maya sign-list conventions (the sites could not be reached) and Unicode variation sequences for Chinese characters: not verified | https://www.unicode.org/reports/tr38/ |
No registry says whether a script is in Unicode: that is ours to record (Encoding, below).

Worked examples from philology that this slice must hold without a special case (the others are
in `readings-and-apparatus.md` and `segments-and-geometry.md`):

- **Japan and Korea reading Chinese.** A Chinese text with small marks added so it can be read
  aloud in Japanese: marks that reorder the words, marks that add endings, sometimes pressed in
  with a stylus, not inked. Korean has the same practice. Small pronunciation glosses beside
  characters. Vertical columns read right to left. Variant forms of one character. Seals.
  *Needs:* a second reading order; a gloss subordinate to one character; vertical direction; the
  identity of a character form apart from its code point; a seal as a picture segment with text
  inside it.
- **Writing that is not in lines.** Lines that alternate direction; text round a seal or coin;
  names following a coastline on a map; tables read across or down. *Needs:* direction per
  segment, including "follows the baseline".

## The design

### Three facts, never one field

- **Language** — a BCP 47 tag, *and* a Glottolog code where there is one. They are two
  different systems: Glottolog (open licence; covers dialects and under-resourced and
  Indigenous languages) is not part of BCP 47, so the record holds both, and one spelling of
  each is kept for the whole project. Where no registry knows the language, a private tag
  made in the project, with a name and notes. Other sources can be drawn on beside Glottolog, from an
  open list: Native Land Digital (languages and territories; it asks for attribution and says
  it is not authoritative) and FirstVoices (community-owned language archives, where each
  community governs access) are wanted from the start. "Unknown" and "not yet looked at"
  are different values, as they already are for a document's language today.
- **Script** — ISO 15924, including its honest codes: no writing; undetermined; and the
  private-use codes for a script a project declares itself.
- **Encoding** — whether, and how far, the signs have Unicode characters: fully, partly, or
  not at all. Never assumed. Fichero already measures something close for *models* (how well a
  model's vocabulary covers a script's characters, in four tiers, with an honest "cannot
  tell": `llm/script_coverage.py`, served as language fit). The page-level fact builds on that
  measure and its words; it is not a second one.

One language can use several scripts. One page can hold several of each. A Japanese page
holds Chinese characters and two syllabaries at once.

### It cascades

Language, script and direction are set at any level and **inherited downward** until
overridden: app, project, folder, document (a group of pages), page, region, line, word,
character. The engine already resolves a document's language in one place
(`llm/language_policy.py`); the cascade **extends that resolver**, and the same one resolver
answers for models and guidelines too (`source.resolve.one-cascade` in the models slice).
The merging rule (a child overrides its parent; a loop raises) is the prototype system's. A gloss in Basque inside a Latin page overrides for that gloss only. Every value
shown says where it came from ("from the page"; "set here"). This is the ratified cascade
already recorded in the normalization spec; this is where it lives.

A reading can also state its own language and script, which wins for that reading (a
translation is in another language than the ink).

### Direction

Direction is a property of a segment: left to right; right to left; top to bottom; bottom to
top; **alternating** (each line reverses); **follows the baseline** (a spiral, a seal, a
coastline). For columns and lines there is also the direction in which *they* succeed each
other (vertical columns running right to left). Mixed direction inside one line (Arabic with
numerals) follows the Unicode bidirectional rules, and the stored text is always in reading
order, never in display order.

The Reader lays text out in its direction. Where it cannot lay a direction out as running
text (a spiral), it shows the reading in reading order and shows the shape on the image.

### Signs without characters

**How a declared sign sits inside a reading's text** (default taken; morning file): the text
stays an ordinary string, with a project-minted private-use character standing for the sign,
and the reading carries a small map from position to sign. Search, comparison and every
existing reader of a reading's text keep working; the Reader and the exporters use the map.

A **sign** is the unit of a script. Most signs are Unicode characters. When one is not, it is
a **declared sign**, which needs only:

- a name or label;
- a picture, cut from a real segment on a real page.

and may have: notes; a sound or meaning; **references to sign lists** (the authority and the
number in its list: a catalogue of Maya glyphs, a cuneiform sign list, a project's own); a
private-use code point (MUFI's, where MUFI has one); a description of how it is built from
parts; a font that draws it.

A sign's identity can therefore be "number 561 in this catalogue" with no code point at all.
Unicode is one authority among several.

Declared signs live in a **sign list** owned by a project. A reading's text can mix ordinary
characters and declared signs. A whole unencoded script can be built up this way, sign by
sign, from its own sources: each new sign is declared from the page it was first met on, and
every later instance points to it. The list can be exported and shared, and is the evidence
needed for an encoding proposal.

**Variant forms** of an encoded character (the many forms of one Chinese character; a
long s) are recorded the same way: the character, plus which variant.

### What can be done with declared signs

Everything that can be done with characters: transcribe (pick from the list, or draw a box on
the page and say "this one again"); search (by sign, by catalogue number); compare (all
instances of one sign, side by side, across hands and sources); show (the sign's picture in
line in the Reader where no font has it); export (as TEI's declared glyph elements; elsewhere a
placeholder plus a report of what was substituted); train (a recogniser can learn declared
signs as classes).

### Fonts

Font *files* and which reading needs which are this model's; how text is drawn with them
belongs to the typography work (`histnorm.render.no-bundled-fonts`, #3324, #3315): routed.

The font a reading needs is recorded with it. Fichero ships a few open fonts for scripts the
system lacks, a project can carry its own, and a profile can name the fonts it needs. There
is **an easy way to find a font for a script and add it** to the project (searching the open
font collections by script, showing the licence, one step to add), the same in spirit as
finding a model. If a needed font is missing, Fichero says so and shows sign pictures or a fallback;
it never shows empty boxes without explanation.

**Where the font is chosen (owner 2026-12-13, paraphrased: the font belongs to the project's set-up, the recipe or
the source, not to the selector in the view pane).** This section is the one home of that rule; `ui/reader-view.md`,
`ui/layers-on-the-source.md`, `ui/panes-workspaces.md`, `ui/settings-window.md` and `editable-reader.md` point here.

A font is a fact about the material, like its script and its direction: the same page is drawn in the same font in
every pane, window and export, for everyone who opens the project. A pane is a view, so it chooses no font. The font
is keyed by script (an ISO 15924 code), so a page in two scripts is drawn in two fonts, and it is set at three
levels, the nearest one that says anything winning:

| Level | Where the person sets it | Where it is kept | What it covers |
|---|---|---|---|
| The source | The Inspector's Language & Script section, on a folder, a document, a page or a segment | the attribute cascade (`source_setting.set`, `segment.update`) | that source and what is inside it |
| The recipe | The recipe's settings in the Recipes window, one row per script the recipe reads | the recipe file, `defaults.fonts` (a map of script to family) | every source the recipe is the recipe of |
| The project | Set Up, on the row of each script chosen | the project's set-up, `answers.fonts` | everything in the project |

Below the three levels is what Fichero works out, never asked: the bundled font for a script macOS cannot draw, the
medievalist's font for Latin script in a period that ends by 1500 (the table and the rule are `recipes/derived.py`'s,
keyed by script code and period only), and then the system font with the bundled fonts as its fallback. Every place a
font is shown says which level answered ("from the project", "from the recipe", "set on this folder", "worked out from
the script and period"), as `source.lang.says-where-from` does for language.

The words Recipe, Step, Tool, Instructions, Ingredients and Makes are those of `source/processing-model.md`. A font
is a setting of the recipe as a whole, not of one step: no step's tool reads it, and it changes no reading, only how
readings are drawn.

**What the view pane keeps.** Size only: zoom (⌘+ and ⌘−, pinch) and the reader's text scale are the view's, kept
per pane as today. Pane Options has no Font item. Where a person looks for the font in a pane, the Inspector's
Language & Script section shows it, with the level it came from and the pop-up that sets it for this source.

**Today (read from the code 2026-12-13).** The choice is made in the view pane: Pane Options ▸ Font ▸ in the Reader
and the Source pane (the `TranscriptionFontMenu` file, removed with the pane Font menu in #7041; it was mounted at
`fichero/fichero/Views/Shell/PaneHead/PaneChromeMenu.swift:358-362`, offered by
`fichero/fichero/Views/Reader/Page/ReadingPaneView.swift:514` and
`fichero/fichero/Views/Shell/ContentView/Layout/ContentView+PreviewPaneHead.swift:174`). It is saved for the project,
per script, through `PUT /api/recipes/font` (`fichero-server/src/fichero_server/api/routes/system/recipes.py:1039-1070`,
`answers.fonts`), so the project level exists in the engine and only its control is in the wrong place. The app asks
only about the first script of the set-up (`fichero/fichero/Models/TranscriptionFontStore.swift:59-62`). Set Up shows
"Shown in <font>" under a script as words with no control (`fichero/fichero/Views/Onboarding/RecipeSetupFields.swift:268-286`).
A recipe's `defaults: fonts:` is stored and read by nothing
(`fichero-server/src/fichero_server/recipes/seed/spanish-hands/recipe.yaml:23`). No source carries a font. Only the
Reader's lines and the words drawn on the image use the chosen family
(`fichero/fichero/Views/Reader/Page/Lines/ReaderLinesView.swift:137`,
`fichero/fichero/Views/Preview/ImageViewer/Regions/InlineWords.swift:65-73`); the Reader's page text, the web Reader,
the Inspector's reading editor, Correct This Line, the disagreement view and the Segments rows draw with the system
font and the bundled fallback whatever was chosen. Settings › General has a second Font pop-up that nothing reads
(`settings.general.typography` in `ui/settings-window.md`).

### Input

Transcribing an unfamiliar script should not depend on the Mac having a keyboard for it: a
palette of the project's signs and of a script's characters, searchable by name and by
catalogue number, inserts into a reading.

### Side by side

Because language, script, signs and letterforms sit on segments, two sources can be compared
by character: a Japanese page beside a Chinese one; the same sign in two hands; every
instance of one abbreviation in a codex.

## Behaviors (each cites its issue on milestone `source-model`, 322)

How a recipe's names, prompts and helpers take the language and script from these facts and assume none of their own
(Normalise per language and script; helpers that say which languages they know) is `processing-model.md`, section G.

This section said "every one is **[GAP]**: designed, not built" until 2026-09-26, when an audit
against the code found that most of the language, script and direction half had been BUILT by
slice 9 and the tags had never been moved. A stale `[GAP]` is not harmless: it hides finished work,
it makes the remaining count look worse than it is, and it invites someone to build a second
implementation of what already exists. Every tag below that changed now names the test that pins
it, because a tag with no citation is the thing that went stale in the first place.

Language and script
- `source.lang.three-facts` — **[OK]** (→ #4938) language, script and encoding are recorded
  separately, each with its own provenance, and they resolve independently of one another. Tested by
  `tests/unit/models/test_segment_language_and_script.py::TestASegmentCanHoldItsOwnLanguageAndScript::test_language_and_script_round_trip_with_their_provenance`
  and `tests/unit/llm/test_language_cascade_levels.py::TestScriptIsItsOwnFact::test_language_and_script_resolve_independently`.
  The separateness is the point and is asserted as such: one page can hold the same language in two
  scripts, differing in exactly one fact
  (`test_segment_language_and_script.py::TestOnePageHoldsSeveralLanguagesAtOnce::test_the_same_language_in_a_different_script_differs_in_one_fact_only`).
- `source.lang.registries` — **[PARTIAL]** (#4938; the BCP 47 clause is **[GAP]** → #5078) script is
  ISO 15924 including unwritten (`Zxxx`), undetermined (`Zyyy`) and private-use (`Qaaa`–`Qabx`),
  and a Glottolog code sits beside the tag on the engine's existing language record
  (`LanguageSpec.glottocode`), not in a new registry. Encoding (full, part, none) is recorded by
  Fichero, on the script row (`LibraryScript.encoding`) and read for a page through the cascade.
  **The BCP 47 half is not met and cannot be with the fields that exist**: `Document.language`
  holds a canonical NAME by deliberate choice (→ #2092), so no document, segment or reading can
  state a tag — the tag lives only on `LanguageSpec`, which is a model-coverage lookup and is
  attached to no source. Migrating that field from names to tags is the maintainer's call
  (#5078); a second `language_code` field beside it was rejected, because two fields that can
  disagree about one language, with nothing reconciling `"Spanish"` and `es`, manufactures exactly
  the drift this programme removes.
- `source.lang.imported-language-is-a-name` — **[OK]** (#5517, 2026-10-11) an imported file's language lands
  as the engine's canonical language NAME whatever the file spelled (`source.lang.registries`: names, not tags,
  until #5078): ALTO's `LANG="de"` and PAGE XML's `primaryLanguage="German"` both land as `German`; a value no
  language answers to is kept as written. The file's own script and direction are kept. Each writer gives its
  format's form back: PAGE XML its enumerated name, ALTO the tag (`de`), so both still round-trip. A segment
  the file says nothing about stays empty and resolves through the cascade. *Test:*
  `fichero-server/tests/unit/api/test_imported_language_5517.py`.
- `source.lang.project-language-first` — **[PARTIAL]** (#5708) a page a step reads (Find Names, Find
  statements, the import's NLP draft) is read in the project's language (Set Up's answer, the project rung)
  unless its text is clearly another (`lang_detect.confident_language`: at least 8 function words, the winner
  three times the other); a page of HTR noise holding a stray "a" or "it" is never read as English. What the
  document or a person states, and a language policy, still come first. *Test:*
  `fichero-server/tests/unit/workflows/test_names_read_in_the_projects_language_5708.py`. *Not built: languages
  beyond the detector's two (English and Spanish).*
- `source.lang.project-facts-from-setup` — **[OK]** (#5517, 2026-10-11) the project rung of the cascade
  reads Set Up's answers when the project states no fact of its own: its one script, its one language (as
  its name) and that script's direction (Set Up's own answer for it, else the script's), each at the project's
  level. A project that answered Syriac resolves an imported line that says nothing as Syriac,
  right to left (`GET /api/source-settings/resolve`), where it resolved nothing. Several scripts or
  languages answered: no project fact (a line's own then decides). A fact set in Source Settings wins.
  *Test:* `fichero-server/tests/unit/api/test_imported_language_5517.py`.
- `source.lang.project-declared` — **[OK]** (→ #4938) a project can declare a script no registry
  has: `LibraryScript` records the code, a name and an encoding, and `assert_known_script` —
  called by `representation.create` and by `segment.update` — refuses a private-use code the
  library has not declared. Tested by
  `tests/unit/models/test_project_declared_scripts.py::TestTheRefusalIsLive` (through the real
  action) and `::TestADeclaredScriptResolves`. **The language half needs nothing built**: the
  field holds a name, so the declaration and the value are the same string, and a project
  working in an unregistered language already writes its name — a `LibraryLanguage` table would
  be a second place holding one fact, and a test pins its absence.
  Built: the engine ships no copy of ISO 15924, so `models/source_declarations.py::assert_known_script`
  refuses two things, a malformed code and an undeclared private-use code, and passes a well-formed
  code it cannot confirm
  (`tests/unit/models/test_project_declared_scripts.py::TestRefusingAScriptValue::test_a_code_the_engine_cannot_confirm_passes_and_that_is_deliberate`).
  It is checked on writes only, so a reading stored under a declaration that was later removed
  still reads (`::test_a_reading_stored_under_a_since_removed_declaration_still_reads`).
  `language_is_project_declared` says whether a language value is in BCP 47's private-use range, so
  it can be shown as the project's own (`::TestTheLanguageHalf`).
  Declaring one from a screen is `source.lang.project-script-is-declared-on-a-screen` in
  `segment-editor.md` (#5158), not built.
- `source.lang.unknown-is-not-unexamined` — **[OK]** (→ #4938) "unknown" and "not yet looked at" are
  different. **This is a rule about CONTROL FLOW and not only about storage**, which is the thing
  a reader of the three states is most likely to miss: examined-and-undetermined must STOP the
  cascade's walk, while never-examined must fall through to the next level. A design that stored
  all three states and dispatched on two would pass every storage test and still lose the
  distinction the moment a value was resolved — the difference shows up as which level answers,
  not as which value is stored. **Both halves are pinned, separately, which is what makes this
  [OK] rather than a storage claim**: the storage by
  `tests/unit/models/test_segment_language_and_script.py::TestASegmentCanHoldItsOwnLanguageAndScript::test_examined_and_undetermined_is_a_third_state_here_too`,
  and the control flow by
  `tests/unit/llm/test_language_cascade_levels.py::TestUnknownAtASegmentDoesNotFallThrough`, whose
  two tests assert that an examined-and-undetermined segment is an ANSWER that stops the walk while
  a never-examined one falls through. A clearing route returns a fact to never-determined and it
  falls through the cascade again
  (`tests/unit/api/test_many_languages_per_page.py::TestAFactCanBeClearedNotOnlyCorrected::test_a_cleared_fact_falls_through_the_cascade_again`),
  which is the third state proved live rather than in a resolver.
  Built: clearing a segment's fact is its own audited action, `segment.facts_clear`
  (`api/routes/document/segments.py`): it names the facts to clear and clears each one's provenance with
  it. No optional field of `segment.update` means "set this to nothing".
- `source.lang.resolver-reads-the-text` — **[OK]** (#5176, closed) when nothing is stated, the resolver reads the
  line's own text: an imported Syriac page does not resolve to "English, left to right" by fallback. The letters give
  the script, said as detected; the script gives the direction; the language is "not determined", naming the script,
  never guessed from it. A stated script still wins over the letters. Built: `GET /api/source-settings/resolve`.
  Tests: `fichero-server/tests/unit/api/test_the_resolver_reads_the_text.py::test_a_syriac_line_resolves_syrc_rtl_and_no_guessed_language`,
  `::test_the_latin_folio_number_resolves_latn_ltr`, `::test_a_stated_script_still_wins_over_the_letters`,
  `::test_a_line_with_no_text_and_nothing_stated_is_not_determined_never_english`. The direction rungs the Reader and
  this route share are in `source.dir.per-segment`.
- `source.lang.cascade` — **[OK]** (→ #4938) language and script inherit downward and can be
  overridden at any level (direction inherits the same way: see `source.dir.per-segment`). The rungs
  are reading → segment → document → project, with a pinned request above all of them; a character
  is a segment (`source.segment.open-kinds`), so the character level needs no rung of its own.
  Tested by `tests/unit/llm/test_language_cascade_levels.py::TestTheLevelIsTheRungTheAnswerCameFrom`
  (six tests, one per rung and one for the pinned request) and
  `::TestScriptIsItsOwnFact::test_it_falls_back_and_says_which_rung_answered`. The project rung is
  pinned separately at
  `tests/unit/models/test_project_declared_scripts.py` because it is the only rung that can REFUSE
  a value rather than supply one.
  Built (the write side, ruled 2026-09-26 in the build note for slices 8 to 10): a segment's three
  facts are set by `segment.update` and cleared by `segment.facts_clear`; the project's and a
  source's (a `Document`'s own columns, no settings bag) by `source_setting.set` and
  `source_setting.clear` (`api/routes/document/source_settings.py`), which refuse `level="segment"` and
  name `segment.update` in the refusal
  (`tests/unit/api/test_source_settings.py::TestTheSegmentLevelIsElsewhereAndSaysSo`). Every level refuses
  the same values and never takes the maker from the caller
  (`::TestTheSameInvariantsAtEveryLevel`,
  `::TestTheProjectLevel::test_an_agent_acting_through_mcp_is_not_recorded_as_a_person`). One read,
  `GET /api/source-settings/resolve`, answers language, script, direction and encoding with the
  rung that answered, for one selection (`::TestTheResolveRead`); a segment list carries what is
  SET on each segment, not what resolves.
  Route: `PUT /api/source-settings`.
- `source.lang.says-where-from` — **[OK]** (→ #4938) a shown value says which level it came from
  (`LanguageResolution.level`, the same `LEVEL_*` constants `language_meta` stores). Tested by
  `tests/unit/llm/test_language_cascade_levels.py::TestTheLevelIsTheRungTheAnswerCameFrom::test_a_fallback_reports_the_rung_it_came_from_not_the_one_that_asked`.
  Built, app half (#5158): the Inspector shows a segment's language, script, direction and encoding,
  each saying where it came from, a fallback saying it is one, and unknown-after-looking apart from
  never-looked (`fichero/fichero/Models/InspectorLanguage.swift`, read by
  `SegmentService.resolvedSettings` in `fichero/fichero/Services/SegmentService.swift`). Tests:
  `fichero/Tests/Unit/general/Models/InspectorLanguageTests.swift` (`originsInWords`,
  `unknownIsNotUnexamined`); `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`
  (`testTheLanguageSectionShowsTheEnginesAnswerAndWhereEachFactCameFrom`).
- `source.lang.cascade-walks-the-parent-segments` — **[PARTIAL]** (engine built 2026-11-11: `resolve_language`, `resolve_script` and `resolve_direction` take `ancestors` (the segment's parents, nearest first) and walk the segment, then each parent, before the document; the answer names the segment that gave it (`LanguageResolution.segment_id`) and says it in its basis ("recorded on its region"); a parent examined and undetermined stops the walk; `GET /api/source-settings/resolve` passes the parents (`segment_ancestors`). *Test:* `tests/unit/llm/test_language_cascade_levels.py::TestTheSegmentRungWalksUpItsParents`. Not built: `segment_id` in the route's answer (the app reads the basis), the page text's spans (`_direction_of`, which `settle_neutral_directions` already covers for direction), one answer per page for every segment; → #4938; owner 2026-11-11: a value set on the page or a region is "inherited by the word", and the user should see where it comes from. Code: `_stated_fact` reads the one holder, so the segment rung asks only the segment itself; only direction for neutral lines takes its block's or page's (`settle_neutral_directions`)) the segment rung walks UP the segment's parents (word → line → region → page segment) before the document rung, and `LanguageResolution` names the segment that answered as well as its level, so the app can say "from region 2". One answer per page carries every segment's resolved script, language and direction with their source (`source.editor.segment-row-shows-its-facts-as-icons`). *Test:* `tests/unit/llm/test_language_cascade_levels.py` (a case per parent level).
- `source.lang.reading-overrides` — **[OK]** (→ #4938) a reading's own language and script win for
  that reading — a transliterated reading of a Latin-script line is in Arabic script and the line is
  not. Tested by
  `tests/unit/llm/test_language_cascade_levels.py::TestScriptIsItsOwnFact::test_a_readings_own_script_wins_for_that_reading`
  and, for direction, `tests/unit/llm/test_direction_cascade.py::TestItWalksTheSameRungs::test_a_reading_overrides_its_segment`.
  Showing a reading's own language and script is `source.reading.shows-its-own-language-and-script`
  in `segment-editor.md` (#5158), not built.
- `source.lang.many-per-page` — **[OK]** (→ #4938) one page can hold several languages and scripts
  at once. Pinned END TO END rather than in storage alone: three regions of one page are SET to
  three scripts through the real route and READ BACK as three
  (`tests/unit/api/test_many_languages_per_page.py::TestManyPerPageEndToEnd::test_three_regions_are_SET_to_three_scripts_and_READ_BACK_as_three`),
  with the storage half at
  `tests/unit/models/test_segment_language_and_script.py::TestOnePageHoldsSeveralLanguagesAtOnce`.
  This is the behaviour that makes a segment's own answer outrank the document's: a Latin marginal
  note beside a Spanish entry is a fact about the REGION, and the document's answer is the wrong
  one for it.

Direction
- `source.dir.per-segment` — **[PARTIAL]** (→ #4938; the line/column succession clause is
  **[PARTIAL]** → #5087) direction is set per segment: four straight directions, alternating
  (`boustrophedon`), or follows the baseline. **The six values, the cascade and the refusals are
  built**: `tests/unit/llm/test_direction_cascade.py::TestTheVocabulary::test_the_six_directions_a_manuscript_needs`
  names them, `::TestItWalksTheSameRungs` walks the same four rungs language does,
  `::TestTheDerivation` works a direction out from the script and reports `level=derived-from-script`
  so a derived answer is never mistaken for a chosen one, and
  `tests/unit/api/test_many_languages_per_page.py::TestTheWritePathRefusesWhatTheReadPathWouldNotUnderstand::test_a_direction_outside_the_six_is_refused`
  proves the refusal is live. **The direction in which lines or columns succeed is stored nowhere**
  (#5087) — no field, on any rung. It is a second fact and not a consequence of the first: a
  right-to-left page runs its lines top-to-bottom, a vertical page runs its columns right-to-left,
  and PAGE XML carries `readingDirection` and `textLineOrder` as separate attributes for exactly
  that reason.
  Was `level=derived-from-script` in the note above; today's code reports the derivation as
  `source=derived-from-script` with `level` none (`llm/language_policy.py::SOURCE_DERIVED_FROM_SCRIPT`;
  `tests/unit/llm/test_direction_cascade.py::TestTheDerivation` asserts `level is None`), by the ruling of
  2026-09-26 in the build note for slices 8 to 10: `level` names only a rung, and a direction worked
  out is told from one a person set by `source`.
  Was "stored nowhere ... no field, on any rung" for the succession of lines; today a REGION has
  the field `line_progression` (`models/segments.py`; one of `ltr`, `rtl`, `ttb`, `btt`), set through
  `segment.update_many` and refused with 422 on any other kind
  (`api/routes/document/segments.py::_set_line_progression`), kept in the segment's versions, and
  offered as an Inspector row on a region only
  (`tests/unit/api/test_segment_inspect.py::test_a_region_has_the_region_rows_and_a_line_does_not_get_line_progression`).
  Not built: the field on any rung above the region, reading PAGE's `textLineOrder` into it on
  import, and the Reader or the page text using it (#5087).
  Built: a script that MAY be written vertically (`llm/language_policy.py::_MAYBE_VERTICAL_SCRIPTS`: Han,
  kana, Hangul, Mongolian, Phags-pa and their combined codes) derives `ltr` like any other when
  nothing is stated, and `script_may_be_vertical` names the set so a surface can ask
  (`tests/unit/llm/test_direction_cascade.py::TestTheDerivation`). A page whose line shapes are columns derives `ttb` (#5147;
  `fichero-server/tests/unit/api/test_vertical_pages_read_top_to_bottom.py`).
  **Added 2026-09-28 (#5172):** a segment with no strongly directional character and nothing
  stated (a folio number, a year) takes its block's direction, else its page's, rather than an
  assumed `ltr` (`fichero-server/tests/unit/api/test_a_line_without_letters_takes_its_pages_direction.py::test_a_digit_only_line_takes_its_pages_direction`,
  `::test_the_block_first_then_the_page`). The nearest STATED direction still comes first, and that
  includes the source: a direction set on the file or folder above the page reaches its lines,
  after the page's own and before the project's (`::test_a_direction_stated_on_the_source_reaches_a_line_without_letters`,
  through the Reader, the derivation and the resolve route), and the project's is the last stated
  rung for all of them, taken from one function (`direction_rungs`) so the Reader and the resolve
  route cannot disagree (`::test_a_direction_stated_on_the_project_reaches_a_line_without_letters_everywhere`,
  the clm 13027 f. 38r folio `38`). A Latin-digit folio on an Arabic-script
  page reads right to left (`::test_a_latin_digit_folio_on_an_arabic_script_page_reads_right_to_left`,
  the Ajami Fulfulde ALTO page).
  **Added 2026-09-28 (#5171, the app):** a direction is stated on a SOURCE -- a folder, a document or a
  page -- from the Library's right-click (**Direction ▸** the six, or **Not Stated**) and from the
  Inspector's Language section, whose **Direction** row shows what the engine resolves and where it came
  from. One audited `source_setting.set` at level node (Not Stated: `source_setting.clear`), ⌘Z by its
  audit id; the set, its ⌘Z and its ⇧⌘Z each re-read the pages the Reader shows, once
  (`SourceDirection`, `SourceDirectionMenu`;
  `ImportedPageDrawsItsBoxesTests.testADirectionStatedOnASourceIsOneUndoableSettingThatReReadsTheReader`).
  A segment's own direction is the Segment menu's (`segment.update_many`).
- `source.dir.logical-order-stored` — **[OK]** (→ #4938) stored text is in reading order; mixed
  direction in a line follows the Unicode bidirectional rules on display. Nothing in the engine
  reorders a string: a mixed-direction reading round trips byte for byte and resolving a direction
  does not touch the text
  (`tests/unit/llm/test_direction_cascade.py::TestStoredTextIsNeverReordered`, both tests), and a
  right-to-left line read from PAGE XML is not reordered on the way in
  (`tests/unit/formats/test_pagexml_read.py`). Bidi is a DISPLAY rule, and the test that matters is
  the one asserting the engine does nothing.
- `source.dir.ttb-lr` — **[PARTIAL]** (#5173) the direction vocabulary has `ttb-lr` beside `ttb`: `ttb`
  is vertical with columns advancing right to left (Chinese, Japanese, Korean; `vertical-rl`), and
  `ttb-lr` is vertical with columns advancing left to right (Mongolian, Manchu, Phags-pa;
  `vertical-lr`). A PAGE file's `textLineOrder` maps into it on import; the direction cascade
  derives it from the script (Mongolian script gives `ttb-lr`) when nothing is stated; the write
  path accepts it and the Reader lays it out. (Ruled 2026-10-04.)
  Was `[GAP]` until 2026-11-30. Built: three places know `ttb-lr`. Set Up offers it and answers it
  for Mongolian and Phags-pa (`fichero-server/src/fichero_server/recipes/answers.py`,
  `SETUP_DIRECTIONS`, `VERTICAL_BY_DEFAULT`); the layout order reads its columns left to right
  (`fichero-server/src/fichero_server/media/layout_order.py`); and Kraken's segmenter is told
  `vertical-lr` (`fichero-server/src/fichero_server/llm/kraken_runtime.py`, `KRAKEN_TEXT_DIRECTIONS`).
  Tests: `fichero-server/tests/unit/recipes/test_language_script_data_5595.py::test_vertical_scripts_default_to_their_columns`,
  `fichero-server/tests/unit/media/test_layout_order.py::test_right_to_left_pages_take_their_columns_from_the_right`,
  `fichero-server/tests/unit/recipes/test_lines_found_in_the_projects_direction_5728.py::test_each_direction_is_said_in_kraken_words`.
  Not built: the value in the write path's vocabulary (`llm/language_policy.py::DIRECTIONS` holds
  six values, and `ttb-lr` is not one, so a segment or a source cannot be set to it); reading
  PAGE's `textLineOrder` (no reader in `formats/` reads it); deriving it from the script in the
  direction cascade; and the Reader, whose page lays out `ttb` as `vertical-rl` and has no
  `vertical-lr`.
- `source.dir.reader-lays-out` — **[PARTIAL]** (#4938, #5147) the Reader lays text out in its direction, and
  falls back to reading order plus the shape on the image where it cannot. **App work, and honestly
  untested** — `test_direction_cascade.py` says so in its own header rather than implying coverage.
  It is also blocked on #5087: the Reader can lay out a line's direction and cannot lay out the
  order the lines run in, which is the other half of the page.
  **Built 2026-09-28 (bugs lane):** the served Reader page lays out `rtl`, `ttb` and mixed pages as
  `source.textedit.every-direction` records, on real files (the direction matrix of the acceptance
  run of 2026-09-27: 11 of 13 cases passed, the two failures fixed as #5171 and #5172).
  **Still PARTIAL:** the order lines/columns run in (#5087, #5173) and a look on the screen.
  Not yet run in that matrix: a Latin page with Hebrew on it and a Mongolian page (the test corpus
  has neither), and the step that puts the caret back in the browser after a line move.

Signs
- `source.sign.declared` — **[PARTIAL]** (#4939) a sign with no character can be declared with a name and a picture
  cut from a real page. **Built, engine side:** `DeclaredSign` (`models/signs.py`) and the audited, undoable
  `sign.declare` action. The picture is the segment the sign was met on, and it must be a real one. The maker
  is set by the engine. Pinned on the real MUFI page (Clm 13027 fol. 38r):
  `fichero-server/tests/unit/api/test_declared_signs.py::TestDeclaringASign::test_a_sign_is_declared_from_the_segment_it_was_met_on`. **Not built:** any
  surface to declare one from; that waits for its wireframes.
  Built, app half (read-only, #5166): the Inspector's Signs section names each declared sign the
  segment uses or was declared from, with its code point, its list number and how often it occurs
  (`fichero/fichero/Models/InspectorSigns.swift`, `fichero/fichero/Services/SignService.swift`,
  `fichero/fichero/Views/Inspector/Source/Sections/InspectorSignsSection.swift`). Tests:
  `fichero/Tests/Unit/general/Models/InspectorSignsTests.swift`;
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`
  (`testTheSignsSectionNamesTheMUFISignTheLineUsesAndHowOften`, on the real MUFI page). Not built
  still: declaring a sign from the app (the section has no such control; `sign.declare` is reached
  from MCP and the command line), and a view of the project's sign list.
- `source.sign.list-authority` — **[PARTIAL]** (#4939) a sign can be identified by an authority and a number in its
  list, with no code point (`fichero-server/tests/unit/api/test_declared_signs.py::TestDeclaringASign::test_a_sign_known_only_by_its_list_number_needs_no_code_point`).
  **Not built:** search by catalogue number.
- `source.sign.project-list` — **[PARTIAL]** (#4939) declared signs live in a project's sign list, which can be
  exported and shared. `GET /api/signs` returns the list as the record itself
  (`fichero-server/tests/unit/api/test_declared_signs.py::TestTheSignListAndItsInstances::test_the_project_sign_list_is_the_exportable_record`). One live sign per
  code point (`::TestDeclaringASign::test_a_code_point_names_one_sign`); withdrawal is soft and undoable.
  **Not built:** importing someone else's list.
- `source.sign.in-readings` — **[PARTIAL]** (#4939) a reading's text can mix characters and declared signs.
  **Built as ruled:** the text keeps the private-use character, and the declared sign says what it means.
  Real MUFI text reads and exports unchanged. **Not built:** the position-to-sign map the design names, for
  a sign that has no code point.
- `source.sign.variants` — **[PARTIAL]** (#4939) a variant form of an encoded character is recorded as the character
  plus the variant. A half-stated variant is refused
  (`fichero-server/tests/unit/api/test_declared_signs.py::TestDeclaringASign::test_a_variant_says_both_what_it_varies_and_which_variant`). **Not built:** marking a
  segment's reading as that variant.
- `source.sign.gather-instances` — **[PARTIAL]** (#4939) every instance of one sign in a project can be listed, with
  its picture, from one search. **Built:** `GET /api/signs/{id}/instances` finds every live reading that
  uses the sign's code point in ONE query. On the real MUFI page that is all of its occurrences
  (`fichero-server/tests/unit/api/test_declared_signs.py::TestTheSignListAndItsInstances::test_every_instance_on_the_real_page_is_gathered_by_one_query`). **Not
  built:** each instance's picture, and instances of a sign with no code point.
  Built, app half: Every Instance in the Inspector's Signs section gathers the sign's instances
  across pages in the Segments pane, and pages the reader may not read are counted, not left out
  silently (`fichero/fichero/Models/SegmentsGather.swift`,
  `fichero/fichero/Views/Segments/SegmentsGatheredList.swift`;
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`,
  `testEveryInstanceOfTheMUFISignIsGathered`).
- `source.sign.shown-as-picture` — **[GAP]** (#4939) where no font has a sign, its picture is shown in line.
- `source.sign.export-honest` — **[PARTIAL]** (#4939) exports carry declared signs where the format can (TEI) and
  report substitutions where it cannot. **TEI:** each use of a sign's character is wrapped
  `<g ref="#sign-…">`, and `<encodingDesc><charDecl>` gives each sign a `<glyph>` with its name as
  `<localProp name="name">` (TEI P5 4.x removed `<glyphName>`, and the vendored schema refused it), its
  sign-list references, and a PUA `<mapping>`. The TEI reader reads it back
  (`fichero-server/tests/unit/api/test_declared_signs.py::TestExportIsHonestAboutSigns::test_tei_wraps_every_use_and_declares_the_sign`,
  `::TestExportIsHonestAboutSigns::test_a_tei_round_trip_keeps_the_declaration`). **Every other format**
  keeps the character and reports "declared signs" as lost, in `write_page` itself so no writer can
  forget (`::TestExportIsHonestAboutSigns::test_alto_keeps_the_character_and_reports_the_meaning_lost`).
  **Not built:** a sign with no code point, which needs the position map.
- `source.font.recorded` — **[GAP]** (#4939) a reading records the font it needs; a project can carry fonts.
- `source.font.find-and-add` — **[GAP]** (#4939) fonts for a script can be searched for in open collections and
  added to a project in one step, with their licence shown.
- `source.font.missing-is-said` — **[GAP]** (#4939) a missing font is reported; no unexplained empty boxes.
- `source.fonts.bundled` — **[PARTIAL]** (#5210, #5206) Fichero ships open fonts for scripts macOS lacks, and
  EVERY surface draws with the same files.
  - The fonts are Junicode (MUFI's private-use letters) and Noto Sans Syriac, Mongolian, Coptic and
    Cherokee. Each is SIL OFL 1.1, never a non-commercial licence, and has its licence and provenance
    beside it.
  - A system font keeps first place for what it can draw; a bundled font is only a fallback.

  **Built 2026-09-28:**
  - the engine vendors and serves the files (`GET /view/fonts/{name}`, an allowlist; d9e26da4c);
  - the Reader names them in `@font-face` after the system fonts;
  - the app fetches the SAME files from that route and adds them as a CASCADE after the system font
    (`BundledFonts`, d810f1ef6). Registering with the process alone does not reach the system's fallback,
    so this is how U+F1AC finds Junicode in the Inspector, the Segments rows and captions, the on-image
    labels and the Inspector's editor.

  Pinned by `BundledFontsTests` (from the engine's own files) and the engine's route tests. **Still
  PARTIAL:** the PDF page's annotations, and a look in the app on the clm13027 page.
  Was `GET /view/fonts/{name}` in the note above; today's routes are `GET /api/fonts` (the list, in
  fallback order) and `GET /api/fonts/{name}` (`font/otf`, behind the engine's auth like thumbnails),
  in `fichero-server/src/fichero_server/api/routes/system/fonts.py`.
  Built (taken on 2026-11-30 from `source.text.bundled-fonts` in `segment-editor.md`, which defined
  this behaviour a second time and is now a pointer here): each font is the upstream file
  unmodified, with its own OFL text, sha256 and source in `resources/fonts/PROVENANCE.md`, 1.3 MB in
  all; Noto Sans Syriac covers Estrangela, Western and Eastern. A letter the system fonts lack is
  drawn by a bundled font before it becomes ⍰ or ▦.
  Tests: `fichero-server/tests/unit/api/test_bundled_fonts.py` (every MUFI letter of Clm 13027
  f. 38r, U+F1AC among them, is in Junicode's own cmap; each font draws a letter of its script; the
  Reader's page declares every face); `fichero/Tests/Unit/general/Models/BundledFontsTests.swift`.
- `source.fonts.per-script` — **[GAP]** (#5210) a person can choose the font a script is shown in, and the
  choice CASCADES like language and direction.
  - It is a `font` fact, a family name from the bundled fonts or the project's own, keyed by script (e.g.
    `Syrc` → "Noto Sans Syriac" or a project's Estrangela). The levels, their order and where each is set are
    the lines below (`source.fonts.chosen-at-three-levels` to `source.fonts.pane-keeps-size-only`); the design is
    "Fonts", above.
  - The engine half (the fact, its rungs, and serving the project's own font files) goes to the bugs lane.
- `source.fonts.chosen-at-three-levels` — **[PARTIAL]** (#5210; owner 2026-12-13; engine) the font for a script is
  resolved by one function in the engine, in this order, the first that answers winning: the source (segment, page,
  document, folder: the attribute cascade), the recipe (`defaults.fonts` of the recipe the source's folder is read
  by, the project's recipe when the folder names none), the project (`answers.fonts`), then what Fichero works out
  from the script and the period, then the system font. The answer says which level gave it. Acceptance: with
  Junicode set for `Latn` on the project, a Syriac family set for `Syrc` in the recipe and another family set for
  `Latn` on one folder, a page in that folder resolves the folder's family for `Latn` and the recipe's for `Syrc`,
  a page outside it resolves Junicode, and each answer names its level; clearing the folder's gives Junicode back.
  Built: the project level and the worked-out default (`derived.script_facts`, `PUT /api/recipes/font`,
  `fichero-server/tests/unit/recipes/test_transcription_font_from_script_and_period.py`). Not built: the recipe
  level is stored and never read; no source level; one route answers for one script at a time and takes no source.
  *Tests (to write):* `test_font_resolves_source_recipe_project.py`.
- `source.fonts.every-script-of-the-project` — **[BROKEN]** (#5210; engine + app) every script the project chose
  has its own font, and a page is drawn with the font of each script on it. Acceptance: a project set up with `Latn`
  and `Syrc` shows two rows in Set Up, each with its font, and a line of Syriac inside a Latin page is drawn in the
  Syriac family. *Today:* the app reads and writes the font of the first script only
  (`fichero/fichero/Models/TranscriptionFontStore.swift:59-62`), so a second script's choice cannot be made or
  seen. *Tests (to write):* a two-script case in `test_font_resolves_source_recipe_project.py`;
  `TranscriptionFontStoreTests` (one family per script, keyed by code).
- `source.fonts.set-in-set-up-recipe-and-inspector` — **[GAP]** (#5210; owner 2026-12-13; app) the three controls:
  Set Up's row for each chosen script has a Font pop-up (Automatic, then the bundled and the project's families that
  can draw that script) in place of the words "Shown in …"; the recipe's settings in the Recipes window list the
  same pop-up per script the recipe reads; the Inspector's Language & Script section shows the resolved font of the
  selected source with its level, and its pop-up sets it for that source, with Use the Project's Font to clear it.
  Each change is audited and undone by ⌘Z. Automatic is checked when no level has a choice. Acceptance: choosing a
  font in Set Up changes every open pane of the project at once; choosing one in the Inspector on a folder changes
  only that folder's pages; ⌘Z gives the earlier font back. *Tests (to write):* `FontChoiceSurfacesTests` in
  fichero/Tests/Unit/general/Models/ (each surface writes its own level; Automatic clears it).
- `source.fonts.pane-keeps-size-only` — **[GAP]** (#5210; owner 2026-12-13; app) no pane chooses a font: Pane
  Options has no Font item in the Reader or the Source pane, and Settings › General has no Font pop-up
  (`settings.general.typography`). A pane keeps its size (zoom, the reader's text scale). Acceptance: the pane menu
  of the Reader and of the Source pane lists no Font; the size keys still work; the font drawn is unchanged by
  opening a second pane on the same page. *Today:* `TranscriptionFontMenu` under Pane Options
  (`fichero/fichero/Views/Shell/PaneHead/PaneChromeMenu.swift:358-362`). *Tests (to change):*
  `fichero/Tests/Unit/general/Views/Shell/PaneMenuOrderTests.swift` (no `.font` option),
  `fichero/Tests/Unit/general/Models/TranscriptionFontWiringShapeTests.swift` (no pane offers Font).
- `source.fonts.drawn-the-same-everywhere` — **[PARTIAL]** (#5210, #5206; app) every surface that draws a reading
  draws it in the resolved font: the Reader's lines and its page text, the web Reader (its `@font-face` stack, the
  chosen family first), the words on the image, the Inspector's reading editor, Correct This Line, the disagreement
  view, the Segments rows and captions, the reading-order list and every home of the line editor (`editable-reader.md`).
  Acceptance: with a family chosen for the project, the same line reads in that family on each of those surfaces.
  Built: the Reader's lines and the words on the image. *Not built:* the others draw the system font with the
  bundled fallback (`fichero/fichero/Views/Reader/Page/AnnotatableTextView.swift:21-31`,
  `fichero/fichero/Views/Inspector/Source/InspectorReadingEditor.swift:99`,
  `fichero/fichero/Views/Segments/CorrectThisLine.swift:115`,
  `fichero/fichero/Views/Reader/Disagreement/ReaderDisagreementView.swift:262`,
  `fichero/fichero/Views/Reader/Knowledge/DocumentKGWebPane+Theme.swift:50-53`). *Tests (to write):*
  `ReadingFontEverywhereTests` (each surface asks the one resolver; none builds a font of its own).
- `source.fonts.no-table-by-language` — **[OK]** (#5210) nothing chooses a font from a language's name: the
  worked-out default is keyed by ISO 15924 script code and the period (`fichero-server/src/fichero_server/recipes/derived.py`
  `FONT_SCRIPTS`), and a script with no bundled font and no choice is drawn by the system. Pinned by
  `fichero-server/tests/unit/recipes/test_setup_derives_not_asks.py` and
  `fichero-server/tests/unit/api/test_bundled_fonts.py`.
- `source.input.palette` — **[GAP]** (#4939) a searchable palette of a script's characters and the project's
  signs inserts into a reading.

Comparison
- `source.compare.side-by-side` — **[GAP]** (#4939) two sources can be shown side by side with matching
  characters or signs aligned.

## Build order

The steps cover every behaviour above that is not `[OK]`, and `source.dir.above-the-line` from
"Triaged from the backlog" below.

### Stage 1 — Language and the cascade

#### Step 1.1 — The resolve answer names the segment that gave each fact, and one answer carries a whole page (#4938)
- Behaviours: `source.lang.cascade-walks-the-parent-segments`
- Tests: fichero-server/tests/unit/llm/test_language_cascade_levels.py (extended), fichero-server/tests/unit/api/test_source_settings.py (extended)
- Size: S

#### Step 1.2 — A page is read in the project's language for languages beyond English and Spanish (#5708)
- Behaviours: `source.lang.project-language-first`
- Tests: fichero-server/tests/unit/workflows/test_names_read_in_the_projects_language_5708.py (extended), fichero-server/tests/unit/llm/test_lang_detect.py (extended)
- Size: S

#### Step 1.3 — A language is stated as a BCP 47 tag; waits on the owner's answer about moving the field from names to tags (#5078)
- Behaviours: `source.lang.registries`
- Tests: fichero-server/tests/unit/models/test_segment_language_and_script.py (extended), fichero-server/tests/unit/api/test_imported_language_5517.py (extended)
- Size: M

### Stage 2 — Direction

#### Step 2.1 — `ttb-lr` is a direction a segment and a source can be set to, derived from the script and read from a PAGE file (#5173)
- Behaviours: `source.dir.ttb-lr`
- Tests: fichero-server/tests/unit/llm/test_direction_cascade.py (extended), fichero-server/tests/unit/api/test_many_languages_per_page.py (extended), fichero-server/tests/unit/formats/test_pagexml_read.py (extended)
- Size: M

#### Step 2.2 — The order lines and columns run in is stored above the region, read from PAGE's `textLineOrder` and used by the page text (#5087)
- Behaviours: `source.dir.per-segment`
- Tests: fichero-server/tests/unit/api/test_segment_inspect.py (extended), fichero-server/tests/unit/formats/test_pagexml_read.py (extended)
- Depends on: 2.1
- Size: M

#### Step 2.3 — The Reader lays out the order lines and columns run in, left-to-right columns included (#5147)
- Behaviours: `source.dir.reader-lays-out`
- Tests: fichero-server/tests/unit/api/test_reader_directions.py (extended), fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift (extended)
- Depends on: 2.1, 2.2
- Size: M

#### Step 2.4 — Page progression and the Reader's scroll axis take their direction from the cascade (#5006)
- Behaviours: `source.dir.above-the-line`
- Tests: fichero-server/tests/unit/api/test_reader_directions.py (extended), fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift (extended)
- Depends on: 2.3
- Size: M

### Stage 3 — Signs

#### Step 3.1 — A sign with no code point is placed in a reading by position, gathered with its picture and exported (#4939)
- Behaviours: `source.sign.in-readings`, `source.sign.gather-instances`, `source.sign.export-honest`
- Tests: fichero-server/tests/unit/api/test_declared_signs.py (extended)
- Size: M

#### Step 3.2 — A sign is found by its catalogue number, a sign list is imported, and a reading is marked as a variant (#4939)
- Behaviours: `source.sign.list-authority`, `source.sign.project-list`, `source.sign.variants`
- Tests: fichero-server/tests/unit/api/test_declared_signs.py (extended)
- Size: M

#### Step 3.3 — A sign is declared from the app, the project's sign list has a view, and a sign no font has is shown as its picture (#4939)
- Behaviours: `source.sign.declared`, `source.sign.shown-as-picture`
- Tests: fichero/Tests/Unit/general/Models/InspectorSignsTests.swift (extended), fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift (extended)
- Depends on: 3.1
- Size: M

### Stage 4 — Fonts

#### Step 4.1 — The PDF page's annotations draw with the bundled fonts (#5210)
- Behaviours: `source.fonts.bundled`
- Tests: fichero/Tests/Unit/general/Models/BundledFontsTests.swift (extended)
- Size: S

#### Step 4.2 — A font chosen for a script is a fact that cascades and is applied wherever a reading is drawn (#5210)
- Behaviours: `source.fonts.per-script`
- Tests: fichero-server/tests/unit/api/test_source_settings.py (extended), fichero-server/tests/unit/api/test_bundled_fonts.py (extended), fichero/Tests/Unit/general/Models/BundledFontsTests.swift (extended)
- Depends on: 4.1
- Size: M

#### Step 4.3 — A reading records the font it needs, a project carries fonts, and a missing font is said (#4939)
- Behaviours: `source.font.recorded`, `source.font.missing-is-said`
- Tests: fichero-server/tests/unit/api/test_bundled_fonts.py (extended), fichero/Tests/Unit/general/Models/BundledFontsTests.swift (extended)
- Depends on: 4.2
- Size: M

#### Step 4.4 — A font for a script is found in the open collections and added in one step, its licence shown (#4939)
- Behaviours: `source.font.find-and-add`
- Tests: fichero-server/tests/unit/api/test_bundled_fonts.py (extended), fichero/Tests/Unit/general/Models/BundledFontsTests.swift (extended)
- Depends on: 4.3
- Size: M

### Stage 5 — Input and comparison

#### Step 5.1 — A searchable palette of a script's characters and the project's signs inserts into a reading (#4939)
- Behaviours: `source.input.palette`
- Tests: fichero/Tests/Unit/general/Models/ (to write: SignPaletteTests)
- Depends on: 3.2
- Size: M

#### Step 5.2 — Two sources side by side with matching characters or signs aligned (#4939)
- Behaviours: `source.compare.side-by-side`
- Tests: fichero-server/tests/unit/api/test_declared_signs.py (extended), fichero/Tests/Unit/general/Models/ (to write: SideBySideCompareTests)
- Depends on: 3.1
- Size: M

## Test matrix

To be filled at approval.

## Open questions

Most were ruled on 2026-09-19: see "Rulings of 2026-09-19" and "Still open" in
`source-model.md`.

## Rulings

- **2026-10-04 (#5173): the direction vocabulary gains `ttb-lr`.** `ttb` means vertical lines whose
  columns advance right to left (Chinese, Japanese, Korean; CSS `vertical-rl`); `ttb-lr` means
  vertical lines whose columns advance left to right (Mongolian, Manchu, Phags-pa; CSS
  `vertical-lr`). PAGE's `textLineOrder` maps into it on import, and the direction cascade picks
  it from the script when nothing is stated (`source.dir.ttb-lr`).
- **2026-11-30 (history):** `source-survey.md` (survey of the field, 2026-09-19) was folded into the
  owner specs and removed. Held here, in "Prior art / best practices": the language and script
  registries, sign lists, and the worked examples for direction and character forms.
- **2026-11-30 (history):** the build note for slices 8 to 10 (readings, the cascade, orders and
  links) and the acceptance run of 2026-09-27 were folded into the owner specs and removed. Slice 9
  (the cascade and direction) is held here as `Built` and `Was` notes on `source.lang.cascade`,
  `source.lang.project-declared`, `source.lang.unknown-is-not-unexamined` and
  `source.dir.per-segment`; the acceptance run's direction matrix is on
  `source.dir.reader-lays-out`.
- **2026-11-30 (history):** the UX-wiring audit and the Inspector build note (both 2026-09-27) were
  folded into the owner specs and removed. Held here as `Built, app half` notes: the Inspector's
  Language & script and Signs sections (`source.lang.says-where-from`, `source.sign.declared`,
  `source.sign.gather-instances`). The two rows still with no screen are in
  `segment-editor.md`, "Engine facts not yet shown".

## Triaged from the backlog (2026-10-04)
- `source.dir.above-the-line` **[GAP]** (#5006): a source's page progression (the next page to the left for a right-to-left bound book), the Reader's scroll axis (sideways for vertical scripts) and a long scroll read along its own axis all take their direction from the cascade, and a person can override them for a source or for a pane.
