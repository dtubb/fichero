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
`knowledge/kg-all-languages.md` (#8183) owns how the knowledge steps (tokens, entities, merge, statements,
paragraph) read these records for every language: the language profile, the hard cases, the coverage matrix and the
order in which script families are brought in.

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
`ui/layers-on-the-source.md`, `ui/panes-workspaces.md`, `ui/settings-window.md` and `line-editor.md` point here.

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

### Paleography guides

Since 2027-01-01 `reading/reading-guides.md` (#9562) owns the guide itself: its schema with a citation on every rule,
its layers (tradition, period, region, document type, hand, project), its versions, what a reading records of it, its
test with and without, how it is researched, published and shared, and how the fifteen guides below, the review
profiles and the reading presets become one store (#9565). The four `source.paleography.*` lines stay here with
their ids; that spec cites them and says what it adds.

A model reads an unfamiliar hand well only when it is told what that hand looks like. The directions a read or review
prompt gives are reviewed data, one guide per writing tradition, in
`fichero-server/src/fichero_server/resources/paleography/`: a YAML file the prompt reads and a short .md beside it for a
person. Fifteen ship (#8276): Latin, Old English, Old French and Occitan, Spanish, Greek, Hebrew, Syriac, Arabic script
(with Persian, Ottoman, Urdu, Jawi, Ajami and Aljamiado as languages on it), Japanese, classical Chinese, Devanagari with
Newa, Malayalam and Tibetan, Cherokee and Cree syllabics, Nahuatl, ancient or damaged inscriptions and undeciphered signs,
and a generic guide for a tradition with none. Every guide has the same sixteen keys: id, title, scripts (ISO 15924),
languages, periods and styles, direction and layout, what to look for, what to keep exactly, what may be expanded and how
it is marked, the abbreviation, ligature and diacritic system, common misreadings, how to mark damage, gaps and
uncertainty, a review checklist, the placeholders it uses, two to four published sources, and whether it is measured.
Marks follow the review profiles (`[UNCERTAIN: ...]`, `[ILLEGIBLE: about n ...]`); Leiden brackets are the default only
in the inscriptions guide, which also numbers signs against the person's sign list and never names a language the
person has not given. The generic guide asks the model to describe the script, direction, sign inventory and damage
before it transcribes anything.

How a guide reaches a prompt reuses what chooses a review profile (`recipes/review_profiles.py`), not a second
chooser:

1. **Chosen.** The project's setup answers pick the guide by the reader-card rules (`review_profiles._fits`): the
   script first (each guide lists its ISO 15924 codes), then the language when several guides share a script (Latin
   letters carry Latin, Old English, Old French and Occitan, Spanish and Nahuatl). No guide fits: the generic one,
   said in words, never a guide made for another tradition. A page whose lines state different scripts gets each
   line's guide (`review_profiles.line_scripts`).
2. **Filled.** The guide's placeholders (`{language}`, `{period}`, `{region}`, `{hand}`, `{editorial_policy}`, and
   `{sign_list}` and `{object_description}` where a guide uses them) are filled from the resolved context: the cascade's
   language, script and direction, and setup's period, place, hand and editorial answers. A placeholder with nothing
   behind it is filled with the words "not stated", never left in braces and never guessed.
3. **Shown and edited.** The filled guide is shown in the step's settings in the recipe, beside the review lenses,
   with the sentence saying which guide was chosen and why. A person's edit is kept for that project and sent instead
   of the shipped text, as an edited lens is (`review_profiles.with_instructions`); a reset returns the shipped guide.
4. **Measured.** A guide with a public ground-truth set under the gate's kraken-exp/gt/sets folder gets a token-free
   test: recorded answers replay through `llm/provider_batch.py` `answering(book)`, and
   `workflows/transcription_accuracy.py` `character_error_rate` scores them against the set, giving a CER baseline that
   the guide's `measured` key records with the set's name. A guide with no set says `measured: unmeasured`.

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
  action) and `::TestADeclaredScriptResolves`. **The language half is a library settings record** (owner ruling, 2026-12-19, #8125): the
  library's languages are an ordered list of language tags, kept in the library's settings and
  chosen from the registry (`source.lang.library-languages`); they feed Set Up's questions, the
  language group of the Recipes window's Inspector and the chain of translation hops
  (`processing-model.md`, rulings 13 and 14). A language not in the registry is declared there, as
  a script is. The earlier statement that no `LibraryLanguage` table exists, and the test that pins
  its absence (`fichero-server/tests/unit/models/test_project_declared_scripts.py`, lines 223 to 227),
  are superseded: that test must change with the table.
- `source.lang.library-languages` — **[GAP]** (#8125, #7162; engine) a library holds an ordered list of language
  tags in its settings record; adding one that the registry lacks declares it; Set Up, the Inspector and a translate
  step read the list, and no step carries a language of its own that the list does not hold. *Test (to write):*
  `test_library_languages.py` (in the server's models unit tests), aLibraryHoldsOrderedLanguageTags and
  anUnregisteredLanguageIsDeclaredOnce; and the absence test above is replaced by it.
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
- `source.lang.cascade` — **[PARTIAL]** (→ #4938) language and script inherit downward and can be
  overridden at any level (direction inherits the same way: see `source.dir.per-segment`). The rungs
  are reading → segment → document → project, with a pinned request above all of them; a character
  is a segment (`source.segment.open-kinds`), so the character level needs no rung of its own.
  Tested by `tests/unit/llm/test_language_cascade_levels.py::TestTheLevelIsTheRungTheAnswerCameFrom`
  (six tests, one per rung and one for the pinned request) and
  `::TestScriptIsItsOwnFact::test_it_falls_back_and_says_which_rung_answered`. The project rung is
  pinned separately at
  `tests/unit/models/test_project_declared_scripts.py` because it is the only rung that can REFUSE
  a value rather than supply one. Not yet: (#8185, source model review 2026-12-19) the resolver's rungs are tested; inheritance "at any level" is not adopted by every consumer (`source.lang.cascade-walks-the-parent-segments` lists the ones missing), so the resolver is right and the behaviour is partial. Built (#8321): the project rung is the weakest value for script and direction: a project script that differs from the script of the text's letters yields to the text (`source=detected`, `ltr` for Latin), and a stated reading, segment, document or source value is unchanged. Not built: the project's language still beats a Latin text in `resolve_language`, and import does not yet write the file's stated language, script and direction onto the document. *Test:* `tests/unit/llm/test_project_default_yields_to_the_text_8321.py`.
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
- `source.lang.unknown-stops-its-own-fact` — **[GAP]** (#8185, #4938; source model review 2026-12-19: language, script and direction are three
  facts) a parent that states one fact as examined and unknown stops the walk for that fact alone: a region whose
  language is unknown stops language inheritance for its lines, and their script and direction still resolve from the
  region's script and direction, else further up. Acceptance: a region with language unknown, script `Arab` and nothing
  stated for direction gives its line language unknown, script `Arab` and the direction derived from the script.
  *Test (to write):* `test_unknown_stops_its_own_fact_8185.py`.
- `source.lang.one-chooser-everywhere` — **[GAP]** (#8401, with #8352 and #8392; owner 2026-12-21: "all points where we choose language and script should use the same code path, and the Indigenous Glottolog thing, the script chooser etc., like in the recipe designer") every place that asks for a language or a script uses ONE chooser component: the recipe designer's (ISO 639-3 joined with Glottolog, so Indigenous languages and dialects are found, BCP 47 tags accepted; scripts by ISO 15924 with a sample of each; direction taken from the script, with an override). The places: the page and folder Inspector, the import sheet, the Read… sheet (#8392), the recipe designer, evaluation, an entity's or a claim's language, and export. The older pickers (`DocumentLanguagePicker`, the Read… sheet's own list and any other) are deleted, not kept beside it. *Acceptance:* a lint test lists every SwiftUI view that offers a language or script choice and fails for any that does not use the shared chooser; the chooser shows a Glottolog dialect, an ISO 639-3 code, a BCP 47 tag and a script sample from one fixture. *Test (to write):* `LanguageScriptChooserUsageTests` (Swift, a source lint) and `LanguageScriptChooserTests` (Swift, the pure rule for its rows). *Built so far (#8401):* `LanguageScriptChooserView` over `CodeSearch` (FicheroCore; the Set Up search, now shared with `RecipeSetupStore`; test `CodeSearchTests.swift`) replaces `DocumentLanguagePicker`'s hardcoded list in the Info tab; `LanguageScriptChooserUsageTests` lints that file; the other surfaces (folder/region/line Inspector, library menu, segment menus, Transcribe, Translate, Coverage, Settings) are still to move and join the lint's list.
- `source.lang.one-route-resolves-and-puts` — **[GAP]** (#8401, #8352; owner 2026-12-21) the chooser calls one engine route pair (`/api/source-settings` resolve and put, which exist for the command line's `source-settings put`) at page, folder and library level; a value put on a folder is inherited by every page below it that states none (`source.lang.cascade`), and the Inspector of a page shows it as inherited with its level (`regions.reading.inherited-is-shown-as-inherited`). The chooser has no other write path and no per-door copy of the rules. *Acceptance:* put `kaw`, `Bali`, `ltr` on a folder through the route the chooser uses: a page below resolves all three from the folder and says "folder"; put on the page, the page's own value wins and its sibling still inherits. *Test (to write):* `test_source_settings_put_inherits_8401.py` (engine, unit, api).
- `source.lang.a-persons-value-beats-detection` — **[GAP]** (#8401, #8352; owner 2026-12-21) a language or script a person set, at the page or any folder above it, wins over a value detected from a machine reading, and a detection never overwrites it nor is stored as the page's own fact: a Balinese page in a folder set to `kaw` and `Bali` never resolves to Latin "from the letters of its text". A detected value shows as a suggestion with its source, to accept or ignore, and is used only where nothing above states the fact. *Acceptance:* a page whose reading is Latin letters, in a folder set to `Bali`, resolves `Bali` with level "folder"; with nothing set it resolves the detected script marked "detected" and the Inspector offers it as a suggestion. *Test (to write):* `test_a_persons_value_beats_detection_8401.py` (engine, unit, llm).
- `source.lang.per-folder-reaches-the-recipe` — **[GAP]** (#8571; moved from `iiif.run.language-script-per-folder` in `iiif.md`, groom 2026-12-27) a recipe takes language and script per folder or document through the one resolver (`llm/language_policy.py::resolve_language` and `resolve_script`; the start in `recipes/start.py`, `folder_answers.py` and `folder_overrides.py`), falling back to the project's. Today a project with Russian and Arabic folders reads both with one setting, and an open reader wrote Russian over an Arabic page. Test (to write): test_iiif_language_script_per_folder.py (a two-folder project hands each folder's pages its own language and script).
- `source.lang.every-source-field-is-exposed` — **[OK]** (#8401; owner 2026-12-21) every source-model field (language, script, direction, line progression, encoding (read only), hands, declared scripts and signs, regions, reading order, passes, provenance) is readable, and settable where the model allows, through HTTP, the command line, MCP and AppleScript. The command-line and MCP commands are generated from the same OpenAPI routes and AppleScript has one verb per action, so one table (`docs/contributor_manual/source-model-exposure.md`, generated) names each field's read route and set route and action. *Acceptance:* every row's routes are in the OpenAPI file, the generated CLI and the generated MCP tools, and every named action has its AppleScript verb; a field that is not settable says why. Built: `scripts/check_source_model_exposure.py`. Tested by `fichero-server/tests/unit/scripts/test_source_model_exposure_8401.py`.
- `source.lang.reading-overrides` — **[OK]** (→ #4938) a reading's own language and script win for
  that reading — a transliterated reading of a Latin-script line is in Arabic script and the line is
  not. Tested by
  `tests/unit/llm/test_language_cascade_levels.py::TestScriptIsItsOwnFact::test_a_readings_own_script_wins_for_that_reading`
  and, for direction, `tests/unit/llm/test_direction_cascade.py::TestItWalksTheSameRungs::test_a_reading_overrides_its_segment`.
  Showing a reading's own language and script is `source.reading.shows-its-own-language-and-script`
  in `segment-editor-crud.md` (#5158), not built.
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
  built**: `tests/unit/llm/test_direction_cascade.py::TestTheVocabulary::test_the_seven_directions_a_manuscript_needs`
  names them (seven since `ttb-lr`, `source.dir.ttb-lr`), `::TestItWalksTheSameRungs` walks the same four rungs language does,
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
- `source.dir.logical-order-stored` — **[PARTIAL]** (→ #4938) stored text is in reading order; mixed
  direction in a line follows the Unicode bidirectional rules on display. Nothing in the engine
  reorders a string: a mixed-direction reading round trips byte for byte and resolving a direction
  does not touch the text
  (`tests/unit/llm/test_direction_cascade.py::TestStoredTextIsNeverReordered`, both tests), and a
  right-to-left line read from PAGE XML is not reordered on the way in
  (`tests/unit/formats/test_pagexml_read.py`). Bidi is a DISPLAY rule, and the test that matters is
  the one asserting the engine does nothing. Left to the display half (#8185, source model review 2026-12-19): the storage half is pinned (the engine reorders nothing); the display half, a mixed-direction line drawn by the bidirectional rules on every surface, is tested nowhere and is `source.dir.reader-lays-out` [PARTIAL].
- `source.dir.order-follows-the-resolved-direction` — **[GAP]** (#8185, #4938, #5087; source model review 2026-12-19) where text is composed
  from geometry (a line from its words, a region from its lines, a page with no stated reading order), the order
  comes from the segment's resolved direction and its lines' succession through the cascade: words right to left in
  an `rtl` line, top to bottom in a `ttb` or `ttb-lr` column, columns right to left for `ttb` and left to right for
  `ttb-lr`. No composer orders by a direction of its own (today the line composer in `segment_readings.py` reorders the words of an `rtl` line only). Acceptance:
  an Arabic line, a Japanese page of right-to-left columns and a Mongolian page of left-to-right columns, each with
  its words stored out of order, compose in reading order. *Test (to write):*
  `test_order_follows_the_resolved_direction_8185.py`. **Not built 2026-12-24 (#8185):** `segment_readings.py`'s retired-word batch is one helper, `_retired_memo`, which the new resolver `segment_resolver.page_segments` shares (`source.store.one-resolver`); this behaviour is unchanged.
- `source.dir.ttb-lr` — **[PARTIAL]** (#5173) the direction vocabulary has `ttb-lr` beside `ttb`: `ttb`
  is vertical with columns advancing right to left (Chinese, Japanese, Korean; `vertical-rl`), and
  `ttb-lr` is vertical with columns advancing left to right (Mongolian, Manchu, Phags-pa;
  `vertical-lr`). A PAGE file's `textLineOrder` maps into it on import; the direction cascade
  derives it from the script (Mongolian script gives `ttb-lr`) when nothing is stated; the write
  path accepts it and the Reader lays it out. (Ruled 2026-10-04.)
  **Built 2026-12-15, engine:** `ttb-lr` is in `language_policy.DIRECTIONS`, so `segment.update` and
  `source_setting.set` accept it and the Inspector's direction row lists it; the cascade derives it
  from `Mong` and `Phag`, and Set Up's default for them is that derivation; inside one line it is
  top to bottom (`layout_order.line_axis`: the proposed baseline, the estimated cut, the line join)
  (`fichero-server/tests/unit/llm/test_direction_ttb_lr_5173.py`). PAGE's `readingDirection="top-to-bottom"`
  with a `textLineOrder` of `left-to-right`, on the element or nearest above it, reads as `ttb-lr`
  and is written back as the two attributes; a line alone in `ttb-lr` under a region that states
  nothing is reported in the loss report
  (`fichero-server/tests/unit/formats/test_pagexml_text_line_order_5173.py`). TEI writes it as
  `writing-mode: vertical-lr` and reads that back
  (`fichero-server/tests/unit/formats/test_tei_ttb_lr_5173.py`). The served Reader page draws a
  page whose lines resolve `ttb-lr` as `vertical-lr`
  (`fichero-server/tests/unit/api/test_reader_lays_out_ttb_lr_5173.py`, the page's own script run
  in node).
  **Built 2026-12-16, app:** the app draws a `ttb-lr` line as a column wherever it draws `ttb` as one:
  the label on the image, the Inspector's Edit… field, the Reader's row, the magnifier strip, the
  Segments row and its arrow (`SegmentLabel.isVertical`; `SegmentLabelTests`,
  `InspectorEditReadingTests`, `PreviewVerticalPageTests`, `SegmentsPaneTests`, `SegmentsFilterTests`,
  written and not run on the machine that wrote them).
  **Not built:** every test file is written for its test: the corpus has no Mongolian page with a
  stated licence, so no real file has been read; the app's own direction list
  (`SegmentEdit.directions`, the Edit › Segments menu) does not offer `ttb-lr`; the description of
  `Document.direction` in the contract still lists six values; and the layout has not been seen in the
  running app.
- `source.dir.reader-lays-out` — **[PARTIAL]** (#4938) the Reader lays text out in its direction, and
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
  **Built 2026-12-21, engine side:** `GET /api/signs` takes `authority` and `number` and answers the signs one of whose
  list references matches both, the authority's name whatever its case and the number whole
  (`::TestTheSignListAndItsInstances::test_the_sign_list_is_searched_by_authority_and_catalogue_number`).
  **Not built:** a surface in the app to look a sign up by its catalogue number.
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
  view, the Segments rows and captions, the reading-order list and every home of the line editor (`line-editor.md`).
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

Paleography guides
- `source.paleography.guides-are-data` — **[OK]** (#8276) fifteen guides ship as YAML with a .md beside each, every one
  with the same sixteen keys in order, its id equal to its file name, two to four sources with author and title, and
  every placeholder it uses listed. *Test:* `fichero-server/tests/unit/recipes/test_paleography_guides_8276.py`.
- `source.paleography.chosen-from-script-and-language` — **[GAP]** (#8276; engine) the guide is chosen from setup's
  script, then language, by the review profiles' card rules; no fit gives the generic guide and says so; a page of
  mixed scripts gets each line's guide. The guides state languages as names; the step that builds the choice adds
  language tags beside them, as the review profiles' `suits` carry. *Test (to write):*
  test_a_guide_is_chosen_from_the_projects_script_8276 (a Syriac project gets syriac, an Old English one old-english,
  a Linear A one inscriptions-and-undeciphered, a Georgian one generic and is told so).
- `source.paleography.filled-from-the-resolved-context` — **[GAP]** (#8276; engine) every placeholder is filled from
  the cascade and setup's answers; one with nothing behind it reads "not stated"; no prompt sent carries a brace.
  *Test (to write):* test_a_guide_prompt_has_no_unfilled_placeholder_8276.
- `source.paleography.shown-and-edited-in-the-recipe` — **[GAP]** (#8276; engine and app) the read and review steps
  show the filled guide and why it was chosen; a person's edit is kept for the project and sent instead of the shipped
  text; a reset returns it. *Test (to write):* test_an_edited_guide_is_sent_instead_of_the_shipped_one_8276.
- `source.paleography.measured` — **[PARTIAL]** (#8276) built: each guide says whether it is measured; generic and
  inscriptions-and-undeciphered have no ground-truth set and say `unmeasured` (the guides test pins it). *Not built:*
  the other thirteen have sets but no recorded answers, so their `measured` is null and they have no CER baseline yet:
  latin (medieval-latin-clm-13027, latin-canon-law-burchard-s-decretum-11), old-english
  (latin-and-old-english-bilingual-rule-o), old-french-occitan (old-french-bnf-fr-412, old-occitan-roman-de-flamenca),
  spanish (medieval-spanish-bnf-espagnol-33, spanish-early-modern-notarial-register), greek
  (greek-papyri-zenon-archive-3rd-century, greek-polytonic-vienna-phil-gr-130), hebrew (hebrew-biblia-medieval-bibles),
  syriac (syriac-vienna-cod-syr-1), arabic-script (arabic-maghrebi-manuscripts, persian-nastaliq-manuscripts,
  ottoman-turkish, urdu, malay-in-jawi-script, aljamiado-spanish-in-arabic-script,
  fulfulde-in-arabic-script-west-african), japanese (japanese-tale-of-genji-1942-variorum-v), classical-chinese
  (chinese-classical-vertical-columns), indic-and-tibetan (hindi-devanagari-print,
  newa-pracalit-script-sanskrit-and-newa), syllabics (cherokee-and-english-cherokee-phoenix, cree-handwritten-syllabics),
  nahuatl (nahuatl-florentine-codex-book-12). Recording needs one paid run per set with the guide in the prompt, which
  needs the chooser above first. *Test (to write):* test_each_measured_guide_replays_its_recorded_answers_8276 (the
  recorded book and the set's ground truth as fixtures; the CER is no worse than the guide's recorded baseline).

Comparison
- `source.compare.side-by-side` — **[GAP]** (#4939) two sources can be shown side by side with matching
  characters or signs aligned.

### Language, script and direction are set once and guessed (owner 2026-12-21, #8321, #8350; DRAFT)

- `source.settings.set-once-inherit` **[GAP]** (#8321) — language, script and direction are never set per item by hand: the person sets them once on a folder or the project and every item below inherits; the Info pane says where each value came from (the file, a folder by name, the project, or a guess). Test (to write): test_settings_inherit_and_say_where_8321.
- `source.settings.guess-and-say-so` **[GAP]** (#8321) — Fichero guesses what is missing: script and direction from the image (a cheap script-ID pass at import or on first view), language from the text once a reading exists. A guess is a suggestion the person accepts once for the whole folder, never applied silently. Test (to write): test_guess_is_a_suggestion_accepted_per_folder_8321.
- `source.settings.guess-never-overrides` **[GAP]** (#8321) — a guess never replaces a value the file, the folder or the person stated. The script-derived direction can be wrong for a script whose pages run another way (#8339); the person's value wins. Test (to write): test_guess_never_overrides_stated_value_8321.
- `source.settings.original-location-shown` **[GAP]** (#8321) — Source Folder and Source Path show the original location the person chose, or nothing; never the temporary copy path of a drag-in. Test (to write): test_info_pane_never_shows_a_temporary_import_path_8321.
- `source.settings.picker-one-search-field` **[GAP]** (#8350) — the Language control is one single-line, full-width search field: as the person types it lists the languages already used in this project and this folder first, then the full list (ISO 639-3 and Glottolog, found by English name, own name from CLDR, or code). Choosing sets the value at once: no Set button, no colour well or other stray control. Test (to write): test_language_picker_lists_used_languages_first_and_finds_glottolog_8350, and a snapshot of the Language group at the Inspector's narrowest width.
- `source.settings.picker-script-direction` **[GAP]** (#8350) — Script (ISO 15924, scripts already used first) and Direction use the same picker. Test (to write): test_script_and_direction_use_the_same_picker_8350.
- `source.settings.picker-scope` **[GAP]** (#8350) — the picker writes to the item, or to the folder or project when the person chooses "for the whole folder" (the #8321 line above). Test (to write): test_picker_writes_to_the_chosen_scope_8350.
- `source.settings.picker-inherit-first` **[GAP]** (#8350) — the picker's first choice is Inherit, worded with what it would inherit and from where ("Inherit (from folder Yi: Yi)", "from project: Spanish", "not set above"); choosing it clears the item's own value. Same for Script and Direction. Test (to write): test_inherit_choice_names_source_and_clears_own_value_8350.

### Every unit answers four questions (owner 2026-12-21, #8335, #8321; DRAFT)

The owner's ruling: if bugs are found for Yi they will be found for every script, so the source model must carry language, script, characters and words properly for any document. The sign lines above (`source.sign.*`) are the inventory this section relies on; it does not copy them.

- `source.unit.four-answers` **[GAP]** (#8321, #8335) — every unit of text (page, region, line, word, sign) answers four questions, each with where the answer came from (file, folder, project, person, guess) and how sure: language (ISO 639-3, or Glottolog), script (ISO 15924), direction (inline direction and line or column progression, including vertical text with columns right to left or left to right), and its characters. Test (to write): test_every_unit_answers_four_questions_with_source_and_confidence_8321.
- `source.unit.character-kinds` **[GAP]** (#8335) — every character is exactly one of: a Unicode code point (stored NFC); a sign with no code point (an image, a private id, a description and an optional mapping to an encoded form); a variant of an encoded character. Display, search and export keep all three. Test (to write): test_character_kinds_survive_display_search_export_8335.
- `source.unit.inventory-per-script` **[GAP]** (#8335) — the project keeps a character and sign inventory per script with counts, built from the readings. Test (to write): test_inventory_per_script_counts_8335.
- `source.unit.words-by-script-rule` **[GAP]** (#8335) — a word is found by the script's rule, not by spaces alone: spaceless scripts (Han, Japanese, Thai, Lao, Burmese, Khmer, Balinese, Javanese, Yi), the Tibetan tsheg, the Ethiopic wordspace, Syriac and Arabic joining, Mongolian vertical text, and abbreviations and MUFI characters in Latin. The rule is data per script, never code per language. Test (to write): test_word_rules_are_data_per_script_8335.
- `source.unit.corpus-audit` **[GAP]** (#8335, #8321) — the corpus harness audits every test-corpus set after import and after each reading: units missing language, script or direction; characters outside the expected inventory; signs with no code point; word counts against the set's ground truth; non-NFC text. Results go to a report per set, and gaps become issues. Test (to write): test_harness_audits_units_per_set_8335.
- `source.unit.named-acceptance-sets` **[GAP]** (#8335) — the acceptance sets are Yi (unencoded classical signs), Mongolian (vertical, columns left to right), Japanese (vertical, right to left), Tibetan (tsheg), Ethiopic, Balinese and Latin with abbreviations; each passes the audit above. Test (to write): test_named_acceptance_sets_pass_the_audit_8335.

### Fichero sets language, script and direction itself, at import (owner 2026-12-21, #8355; DRAFT)

Today a manager script wrote each test set's language, script and direction onto its folder, and the app did nothing on its own even where the source states them. The app takes them from what the source already says, at import, through the one import the app uses (`iiif.md` for manifests), never by hand through the CLI. Each value is kept with its source (manifest, file, folder file, guessed, person), shown in the app and editable with the picker (`source.settings.picker-one-search-field`).

- `source.import.settings-from-iiif-manifest` **[GAP]** (#8355) — a IIIF manifest's `metadata` Language and Scripts (for example "Old Javanese", "Balinese"), its `viewingDirection`, and its `rights` and `requiredStatement` become the item's or folder's language (ISO 639-3 and Glottocode, matched by name), script (ISO 15924), direction and licence, with source "manifest". Test (to write): test_iiif_manifest_sets_language_script_direction_licence_8355.
- `source.import.settings-from-text-formats` **[GAP]** (#8355, #8321, #8339) — PAGE, ALTO, TEI and hOCR state language and direction (`primaryLanguage`, `LANG` with three-letter codes, `xml:lang`, `readingDirection`, `textLineOrder`); import takes them instead of dropping or ignoring them, with source "file". Test (to write): test_alto_lang_urd_sets_urdu_8355.
- `source.import.settings-from-folder-file` **[GAP]** (#8355, #8327) — a folder's metadata file (`set.yaml` beside the files, as the test corpus has) gives its languages, scripts, direction, material, period, licence and use as folder settings on import of that folder, with source "folder file". Test (to write): test_set_yaml_sets_folder_settings_8355.
- `source.import.unstated-is-a-suggestion` **[GAP]** (#8355, #8321) — what nothing states is guessed (script and direction from the image, language from the text) and offered for the person to accept for the whole folder; it is never a silent value, and never replaces a stated one. Test (to write): test_nothing_stated_gives_a_suggestion_not_a_value_8355.
- `source.import.settings-shown-with-source` **[GAP]** (#8355) — every imported value shows its source in the Info pane and can be changed with the picker. Test (to write): test_imported_settings_show_their_source_8355.

## Test matrix

To be filled at approval.

## Decisions

- 2026-12-01 owner (#1798): Bilingual text is kept, and tagged. (moved from the master plan of 2026-11-28, §0.1 (Q47), #8514)

## Open questions

Most were ruled on 2026-09-19: see "Rulings of 2026-09-19" and "Still open" in
`source-model.md`.
- Step 3.5 (the library's languages, one setting resolved page, then project, then library) is after question 1, still unanswered. (#8125) (asked 2026-12-19 in the old build order, §Recipes consolidation order (#8125); moved #8514)
- Step 0.4 (replace the fixtures that look private or copyrighted) is after question 2, still unanswered. (#8125) (asked 2026-12-19 in the old build order, §Recipes consolidation order (#8125); moved #8514)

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
  `segment-editor-crud.md`, "Engine facts not yet shown".

## Triaged from the backlog (2026-10-04)
- `source.dir.above-the-line` **[GAP]** (#5006): a source's page progression (the next page to the left for a right-to-left bound book), the Reader's scroll axis (sideways for vertical scripts) and a long scroll read along its own axis all take their direction from the cascade, and a person can override them for a source or for a pane.

## One owner and the rulings (#8407)

Owner of the language and script chooser (#8350, #8401, #8402): one component; selection and Change Kind stay separate. Owner of the language, script and direction settings is `folders-attributes-prototypes-recipes.md`, "One owner and the rulings (#8407)", which holds the rulings on detection as evidence and on provenance; the settings lines above (`source.settings.*`, `source.import.*`) follow them and are not restated.
