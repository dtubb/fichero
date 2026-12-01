# Source Model — Readings and the scholar's apparatus — Design Spec (#TBD)

> Milestone: readings-and-apparatus
> Manual: docs/contributor_manual/guide/02-the-node-model.md (the researcher-facing section authored in the user manual, tracked by this file: part of the "How Fichero represents a source" section: that one patch of ink can carry several readings, which one counts, and how hands, campaigns, damage and a researcher's own notes are recorded.)
>
> Design-led (Testing Constitution). The creative director owns this intent; tests enforce it;
> code makes them pass. **Status: APPROVED 2026-10-26 by the maintainer.** A slice of the source model: read `source-model.md`
> first. Evidence in "Prior art / best practices" below. Every behaviour below is tagged **[GAP]** with its issue; everything
> is design unless the foundation's "What exists today" says otherwise.

## Intent

A segment is ink. This slice is about what people and machines *say* about that ink: what it
reads, who wrote it, in which campaign of writing, how sure anyone is, and what the researcher
thinks of it. All of it is kept, with its author, and none of it overwrites anything else.

It grows from what exists: a reading today is a `ContentRepresentation` (immutable, anchored,
with language, script, producing tool and model, a review state, and human revisions). This
design keeps that record and lets it hang on any segment, not only on a whole document.

## Prior art / best practices

Surveyed 2026-09-19 against primary sources; a fact marked "not verified" was not confirmed.

| Standard or tool | What it holds | What we take | Source |
|---|---|---|---|
| **TEI** (P5) | editorial layers (abbreviation and expansion, original and regularised, error and correction); unclear, gap, supplied, damaged, deleted; scribal hands and changes of hand; critical apparatus | what the model must carry for a TEI export to keep it | https://tei-c.org/release/doc/tei-p5-doc/en/html/PH.html |
| **Leiden conventions** | the editor's brackets and signs for damage, restoration and doubt | signs drawn from recorded facts, never typed into the text | https://en.wikipedia.org/wiki/Leiden_Conventions |
| **OCR-D** | three named levels of transcription, from most faithful to most normalised, with the plain warning that you cannot convert reliably between them | every reading says how normalised it is | https://ocr-d.de/en/gt-guidelines/trans/trLevels.html |
| **Archetype** (was DigiPal; no longer maintained) | the one published model of letterforms: character > allograph > a scribe's own form > the mark on the page, described by component and feature ("ascender: wedged") | the letterform model, whole ("Letterforms") | https://www.digipal.eu/help/digipal-data-model/ |
| **CATMA** (text only) | annotation sets owned by an author; sets can overlap and disagree; one annotation can cover several separate stretches | named, authored mark sets; a mark over several segments | https://catma.de/documentation/tei-export/ |
| **DocLayNet** | pages annotated two or three times on purpose | disagreement is data | https://huggingface.co/datasets/ds4sd/DocLayNet |

Worked examples from philology. They are the test of the design: if one of them needs a special
case, the model is wrong. (The examples for direction and signs are in
`languages-scripts-signs.md`; those for links, page furniture, pictures and maps in
`segments-and-geometry.md`.)

- **Tenth-century Spain: the San Millán glosses.** A Latin codex in Visigothic script. Later
  readers added glosses between the lines and in the margins, in Latin, in early Romance and in
  Basque. Some glosses are single letters written above the words to tell the reader what order
  to read the Latin in. There are abbreviations to expand, and music signs (neumes) nobody can now
  turn into pitches. *Needs:* glosses in another language than the text they gloss; a gloss tied
  to the word it glosses; a second reading order laid over the first; written form versus
  expanded form; a music segment with no transcription; several hands.
  (https://en.wikipedia.org/wiki/Glosas_Emilianenses)
- **Early Arabic.** The scribe wrote the bare letter shapes. Dots that tell letters apart, and
  vowel marks, were often added later, in another ink, by another hand. One undotted word can
  honestly be read several ways. Margins carry collation notes, reading certificates, ownership
  and endowment notes. Right-to-left text with left-to-right numerals inside it. *Needs:*
  campaigns over the same characters, each with its own hand and date; several equally valid
  readings, not one best guess; mixed direction inside a line; typed marginal notes.
- **Aramaic, Syriac, Hebrew.** Papyri and potsherds with damage and gaps. Syriac in three scripts
  with two competing vowel systems. Incantation bowls with the text in a spiral. Palimpsests,
  where the under-text only shows under special light, so one page has several images. The
  Masoretic margin notes. And *ketiv / qere*: the word as written and the word as it is to be
  read, both correct. *Needs:* direction that follows a curved baseline; a reading tied to the
  image it was read from; damage and restoration recorded as facts (so the editor's brackets are
  drawn from the data, not typed into the text); written versus read as a pair.

## The design

### Readings are a set

A segment has any number of **readings**. A reading has:

- its **text** (which may include declared signs: see `languages-scripts-signs.md`);
- its **kind**: *transcription*, *as read aloud* (the qere; the Japanese reading of a
  Chinese text), *transliteration*, *translation*, *description* (what a picture shows),
  *coordinate* (for a map control point), *music* (the notes or neumes of a music segment,
  in the field's encoding), *drawing* (a diagram, a map outline or a letterform as lines that can be scaled and edited:
  an SVG; the SVG kind and the Convert-to-SVG tool that exist today are this kind). A project can add kinds;
- **how normalised it is**, as a named **level** (ruled 2026-10-10). Levels are levels, not kinds:
  an expanded transcription is still a transcription, read further from the ink. Five ship:
  - *graphemic*: letter for letter, letterforms told apart (long s, r rotunda);
  - *as written*: the letters, each abbreviation kept as the scribe wrote it;
  - *expanded*: abbreviations opened (*dha* is *dicha*);
  - *regularised*: u/v, i/j and long s regularised, spelling otherwise kept (this is where the
    normalization spec's planned second text field goes: one reading at level *regularised*, not a
    second field);
  - *modernised*: spelling and punctuation made modern.

  The list is checked like the kinds list and open like it: a project can add its own as part of its
  guideline, and a level outside the list is refused, naming the list. An older spelling is the level
  it means, never a new one: *normalised* (the third level that shipped before 2026-10-10) is
  *regularised*, and *as-written* (the spelling recipes and the setup sheet send) is *as written*.
  Levels cannot be reliably converted into each other, so the level is recorded, never assumed;
  a reading with no level says so.

  The kind *normalized text* that shipped before levels were checked is a transcription at a level
  (*regularised*), and its rows read as that (`source.reading.normalized-text-is-a-level`). An OCR
  clean-up is not a level: it is a correction of the transcription as written.

  > **TEI's `<choice>` is two readings, not normalisation prose** (noted 2026-09-27, for whoever
  > builds TEI import or the reading editor next). `<choice><orig>vnto</orig><reg>unto</reg></choice>`
  > and its siblings (`<sic>`/`<corr>`, `<abbr>`/`<expan>`) are ONE segment carrying TWO readings of
  > different levels — *as written* and *regularised*, or *as written* and *expanded* — whose
  > relationship is stated by the encoder. The model already has both halves: reading kinds, and a
  > reading's normalisation level. So a `<choice>` maps onto two readings of the same segment, and
  > the pair must be written back as a `<choice>` rather than as two unrelated readings. The trap
  > is treating normalisation as a property of THE text: then `<choice>` has nowhere to go but a
  > second field, which is exactly what this spec rules out above, and it gets built twice — once
  > as prose-level normalisation, once as a special case in the TEI reader. Belongs with
  > `source.reading.kinds` and the TEI round trip (`source.format.round-trip-tei`, #4945), not with
  > `historical-text-normalization.md`'s rules, which are about DERIVING a normalised reading, not
  > about carrying one an encoder already made.
  >
  > **Built so far (2026-09-27), and what is owed.** The TEI reader takes a `<choice>`'s AS-WRITTEN
  > side (`orig` / `sic` / `abbr`) for the line's text, keeps the other side verbatim with its
  > character position (the segment's `tei-choice`), and the export's loss report names each one on
  > its own line. It no longer joins both sides into one word (#5130; four DDbDP papyri,
  > `test_tei.py::TestAChoiceIsNotTwoWordsRunTogether`). **Owed:** the pair as TWO readings of one
  > word segment, written back out as a `<choice>`. That waits for word-level segments from TEI.
  > The same holds for an `<app>` that varies PART of a line (a papyrus's one-word `<rdg>`): the
  > `<lem>` is the line's text, the `<rdg>` is kept with its position (`tei-app`) and named by the
  > loss report, and carrying it as a reading of the word is owed with the rest. An `<app>` whose
  > `<lem>` is the whole line still gives the line whole-line readings.
- its **language and script**;
- **what it was read from**: which image of the page, and, for a reading made from another
  reading (a translation, a normalisation), which one;
- its **author**: a person, or a model and run;
- **how sure the machine was**, if a machine made it. If it gave a confidence for each
  character, that is kept on the line's reading; no character segments are made for it;
- **the guideline it follows**, if any (a transcription convention);
- when it was made.

Readings are never edited in place. A correction is a new reading (or a revision of a human
one) that names what it corrects.

### One patch of ink, many conversions

The same segment can be turned into many things, and each is just another reading or another
worked-out thing hanging on it, with its author and what it was made from: a transcription;
an expansion; a translation; a transliteration; a description; a **table of data** (for a
table segment); a **drawing** (for a diagram, a map or a letterform); a vector; a list of
names found. None replaces another. New kinds of conversion are new entries in an open list,
and a new job in a chain, not a change to the model.

### Several readings can all be right

An undotted Arabic word that can honestly be read three ways has three readings of the same
kind, side by side, each with the scholar's certainty. This is different from a machine's
ranked guesses. The model holds both, and does not mix them up.

### Which reading counts

For each kind **at each level**, one reading can be **the chosen one**: what the Reader shows first, what
export writes. Readings compete only with readings of the same kind at the same level (ruled
2026-10-10): a person's expanded reading of a line never replaces the line as written, and a
person's correction as written never retires an expanded reading. A reading with no level competes
at *as written*. Where one answer per kind is asked for (the page's text, segment lists, export, a
training set), it is the answer at *as written*, or, when the kind has no reading there, at the
first level it has. How it comes to be chosen is **the project's rule** (ruled 2026-09-19). In a
*strict* project, which is how every new project starts, only a person chooses: until someone
has, the Reader shows the newest reading and **labels it plainly as a machine's and
unchosen**; search still finds it; an export marks it as machine-made in its loss report. In
a *relaxed* project (a searchable archive, say) the newest reading counts, and a person's
always outranks a machine's. Among machines' readings, an older one never counts while a better one
exists: a reading a person checked comes first, then the one whose reader measured better on this
project, then the newest; the date only breaks ties (#5558). Either way a machine reading is always *shown* as a machine's. Whether a reading was made by a person or a machine is set by the engine from how it
arrived, never claimed by the sender. The choice is itself recorded, with who and when, and
changing it rewrites nothing.

How it is kept: only a person's **deliberate choices** are stored (this segment, this kind,
this reading, who, when; the level is the chosen reading's, so choosing at one level leaves a choice
at another standing). Everything else is worked out when asked. So switching a project
between strict and relaxed changes an answer and rewrites nothing.

**What an audited record may hold** is an open, blocking question (morning file): every
action's record sits in a tamper-evident chain, so a researcher's words stored there could
never be purged. The default taken: reading and segment actions record ids and digests, and
undo restores from the versions kept as ordinary data.

### Written and read

Some ink has two true forms: the abbreviation and its expansion; the word as written and the
word to be read aloud; the Chinese sentence and its reading in Japanese. These are a **pair**
of readings joined as *written* and *read*, not an error and its correction. Corrections
exist too (the scribe wrote it wrong; the editor emends), and are marked as corrections.

### Hands

A **hand** is who put the ink on the page: a named scribe, or "hand B", with a date or period,
a place, a script style, and notes. A hand is a record in the project, shared across sources,
so "everything in hand B" can be asked. A segment, or a campaign of a segment, can name its
hand, with certainty and the author of that judgement. Several scholars can disagree.

A hand is not provenance. Provenance says who made the *record* (a model, a person, a
workflow run). Both are kept, separately, always.

#### What the person sees: assigning a hand (#5161)

- **Opener.** Select one or more lines and open the segment row menu (Order list), the Reader's line menu, or the menu bar's
  Edit › Segments ▸ Hand. The submenu is titled "Hand: <summary>": "No hand", the hand's label, "a + b", or "Mixed".
  ⌃⌘H attributes the selection to the hand chosen last, without opening a menu.
- **Contents.** The project's hands (one button each), then New Hand… (asks for a name, creates the hand, attributes the
  selection to it), then Remove Hand.
- **Empty.** With no hands in the project the list is just New Hand… and Remove Hand; Remove Hand is dimmed when no selected
  line has a hand. The title reads "No hand".
- **Loading.** The hands and the selection's attributions are read when the menu appears and whenever the selection changes;
  until they arrive the menu is in the empty state above. There is no spinner.
- **Error.** If the hands list cannot be read it is shown empty; a line whose attributions cannot be read counts as having
  none. A failed create, attribute or remove shows "That did not happen: <reason>" and changes nothing.
- **Acceptance.** Select two lines of an imported page, choose a hand from the row menu: both lines carry it, the title
  reads that hand's label, and one ⌘Z takes both back. Select a line with hand A and one with hand B: the title reads
  "Mixed".

### Campaigns

One patch of page can carry several **campaigns of writing**: the main ink; the rubric; vowel
marks added a century later; reading-marks pressed in with a stylus; the under-text of a
palimpsest; a modern librarian's pencil. A campaign has a name, an order (what lies over
what), and optionally a hand and a date. Segments belong to a campaign. Two campaigns can
share the same characters (the consonants and their later vowels), and a reading can say
which campaigns it takes in.

### Three different kinds of "sure"

1. **The machine's confidence** in its reading. A number from the model.
2. **The scholar's certainty** about a reading, a hand, a link, a date. A judgement, with a
   reason and an author.
3. **The state of the page**: damaged, faded, lost, erased, overwritten, with how much and
   why (water, a hole, trimming), recorded as a fact about the segment.

They are never merged into one number.

### Where the readers disagree (#5665)

A fourth thing, not one of those three: **agreement** between readers. Read a page with several readers
(Kraken models, Apple Vision, MLX vision models; or one model sampled several times at temperature, the
Mattingly method of 5 runs at 0.7) and the words they disagree on are where correction should go first.
It is agreement, never accuracy: with no checked reference, it says how far readers differ, not who is
right (the comparison route's rule, `api/routes/document/compare_readings.py`).

Before comparing, every reading is brought to one convention, the line **as written** in the CATMuS
sense: abbreviations left unexpanded, spelling and scribal slips kept, u/v and i/j folded, diacritics
decomposed (NFD). Otherwise the comparison shows that one reader expands and another does not, not doubt.
Per line, the medoid reading (the one most like the others) is the reference; each other reading is
aligned to it character by character, and each word of the reference scores the share of readers that
gave exactly that word. The person sees it on the page, word by word: plain where the readers agree,
yellow where some differ, red where most do; a word's variants and who gave each; the page's and each
line's figure; and the next doubtful word to correct. The disagreements a person resolves are the
corrections worth training on.

Editorial facts are recorded as facts: *unclear*; *lost* (with extent); *restored by the
editor*; *supplied* (left out by the scribe); *superfluous*; *deleted by the scribe*; *added
by the scribe* (and where: above the line, in the margin). The editor's brackets and dots
(the Leiden conventions, or a project's own) are **drawn from these facts** when a reading is
shown or exported. They are never typed into the text.

### Letterforms

For palaeography, a character segment can be described in the terms the field uses: the
abstract character; the recognised form of it (allograph); this scribe's way of making it;
and this very mark on the page; with **components and features** ("ascender: wedged"). The
lists of components and features are open. A hand can then be characterised by its marks,
and marks compared across sources. (The model is Archetype's; see "Prior art / best practices".)

### The researcher's own marks

Notes, highlights, checks and tags go on any segment at any level, exactly as they go on a
document: the same records, not a second kind. (The app's ruled mark is a **check**, not a
star; `ui/reading-markup-annotations.md` owns marks, and what follows extends it: routed.) In
addition:

- marks live in **named sets with an author**, so two researchers' annotations of one source
  can overlap, disagree and be shown separately or together;
- one mark can cover **several segments** that are not next to each other;
- a mark can point at a stretch of a reading as well as at a segment. A stretch always names
  the exact reading it was measured on, never "the chosen one". If that reading is replaced,
  the stretch is carried onto the new reading where the words still match, and otherwise
  reported as unplaced. It is never silently re-measured.

### Dates, in any calendar

A date on a page is ink like anything else: a segment with a reading ("the third year of
King Darius"; "12 Baktun 4 Katun…"; "era 1014"; "the feast of Saint John"). What it *means*
is an interpretation, and there can be more than one.

What exists (`histnorm.dates.jdn-core` in `historical-text-normalization.md`; partly built and
tested): a
date is stored as a **range of days on one common count** (the Julian Day Number), never
collapsed to one guessed day, with conversion from the Gregorian, Julian, French Republican,
Hebrew and Islamic calendars, regnal years and Chinese era names, and "explicitly undated"
kept apart from "no date found". It hangs on a whole document.

What this design adds:

- **A date hangs on a segment**, not only on a document: the dating clause of a charter; a
  diary entry's heading; the date in a colophon.
- **A date has three parts, kept apart.** *As written* (a reading, in its own language and
  script). *In its own calendar*, as parts (era, year, month, day, cycle position), with the
  calendar named from an open list. *On the common count*, as a range of days, worked out
  from the second.
- **Calendars are an open list**, like every vocabulary here. Beyond those built: the
  Seleucid era (common in Aramaic and Syriac sources), Babylonian and other regnal
  reckonings, the Spanish era (thirty-eight years ahead; used in tenth-century Iberia),
  Coptic, Ethiopic, Persian, Indian, Japanese and Chinese era names, indictions, Roman
  consular and *ab urbe condita* years, dating by feast days, and the Maya Long Count and
  Calendar Round. A project can add one.
- **A conversion records its assumptions.** Turning a calendar date into days always rests on
  choices: which correlation between the Maya count and ours; whether an Islamic month began
  by sighting or by table; when the year began (January, March, Easter); which king's reign
  and from when. Each interpretation names the rule and the choices it used, its author, and
  the scholar's certainty. Rival interpretations stand side by side, like rival readings.
- **A calendar with no conversion is still a calendar.** A date can be recorded faithfully in
  a calendar Fichero cannot convert. It is then sortable within its own calendar, shown as
  written, and honestly absent from the common timeline until a rule or a person supplies a
  range.
- **Cycles and partial dates are first-class.** "A Tuesday in Lent", a Calendar Round that
  recurs every fifty-two years, a regnal year without a day: each is a set of possible ranges,
  narrowed by other evidence, not an error.
- **The field's formats in and out**: the extended date format (EDTF) for uncertain and
  approximate dates; TEI's dating attributes (calendar, custom dates, dating method); PeriodO
  for named periods ("the Umayyad period") as ranges with an authority. (Named from general
  knowledge; to be checked. The open question of adopting an off-the-shelf date library, #4364
  (`histnorm.dates.adopt-standards-format`), stays with the normalization spec.)
- The timeline, sorting and search use the common count, so sources dated in different
  calendars can be set in one order.

### Descriptions of pictures

A picture, seal, stamp, diagram or map segment has readings of kind *description* (what it
shows; alt text) and may have **classifications** (a seal; a map; music; a portrait), each
with its author and, if a machine made it, its confidence. A description is a reading like
any other: several can exist, one is chosen, none is overwritten.

## Behaviors (every one is **[GAP]**: designed, not built; each cites its issue on milestone `source-model`, 322)

Which step of a recipe makes which reading (its kind, level, language and script) and what it is called on screen is
one table, in `processing-model.md`, section C. The meaning of a level for a script other than Latin comes from that
script's normalisation profile (`processing-model.md`, section G).

Readings
- `source.reading.set` — **[OK]** (#4934; pinned by `tests/unit/api/test_segment_readings.py::TestReadingsAreWritten::test_three_readings_of_one_line_coexist_and_adding_one_changes_no_other`) a segment can have many readings; adding one never changes another.
  Built (slice 8): a segment's readings are listed from two stores by one read
  (`api/routes/document/segment_readings.py`): stored readings, and, for a result whose text was never made
  a reading, a provisional one whose id is `legacy-reading:<artifact_id>:<box_index>`
  (`models/anchors.py::LEGACY_READING_ID_PREFIX`). A stored reading and its provisional twin are listed once,
  and a provisional id is refused on every write
  (`tests/unit/api/test_segment_readings.py::TestTheReadSeamAnswersFromBothStores::test_a_stored_reading_and_its_provisional_twin_are_listed_once`,
  `::TestRefusals::test_a_provisional_reading_id_is_refused_as_a_correction_target`). A create's audit row
  holds the reading's id and a digest of its text, never the text
  (`::TestTheAuditChainCarriesNoText::test_a_create_audits_an_id_and_a_digest_never_the_words`).
  Route: `POST /api/content-representations`.
- `source.reading.follows-split-and-merge` — **[OK]** (#4934; engine; pinned by `tests/unit/api/test_readings_across_split_and_merge.py::TestSplittingALineWithAReading::test_with_no_span_given_the_reading_stays_on_the_kept_part`) splitting or merging a segment that has readings says what
  happens to them in the same action. Split: each part may name the stretch of the reading it takes
  (a character span; a malformed span is refused, not clamped); with none given the reading stays on
  the kept part. Merge: the kept segment gets the members' readings joined in reading order as a new
  reading whose maker is the person who merged; the members' readings stay on their soft-deleted
  segments. Undo of either retracts exactly what it added (`::TestSplittingALineWithAReading`,
  `::TestMergingTwoLinesWithReadings`, eleven tests). Built with one stated consequence (kept by the
  ruling of 2026-09-26 in the build note for slices 8 to 10): a split part keeps its source box's
  place, so each part offers the machine's whole-line text for that box as a provisional reading; it
  is labelled provisional and machine-made, and a person's reading still counts over it. A surface
  that shows it has to say that a reading's scope can be wider than the segment showing it.
- `source.reading.kinds` — **[OK]** (#4934; pinned by `tests/unit/models/test_reading_kinds_and_choices.py::TestTheKindsListIsOpen::test_an_unknown_kind_is_refused_and_the_list_is_named`) a reading has a kind from an extendable list whose shipped defaults
  are: transcription, as read aloud, transliteration, translation, description, coordinate, music,
  drawing. *As written*, *expanded* and *normalised* are levels, not kinds (`source.reading.levels`).
- `source.reading.level-recorded` — **[OK]** (#4934; pinned by `tests/unit/models/test_reading_kinds_and_choices.py::TestTheGrownRecord::test_level_is_never_inferred`) every reading says how normalised it is; the level is
  never inferred or silently converted.
- `source.reading.levels` — **[OK]** (ruled 2026-10-10; pinned by `tests/unit/api/test_reading_levels.py::TestFiveLevelsShip::test_an_unknown_level_is_refused_on_write_and_the_list_is_named`) five levels ship, seeded into the library's
  levels list when it opens (`libraryreadinglevels`, as the kinds are): graphemic, as written, expanded,
  regularised, modernised. A write naming a level outside the list is refused, naming the list; a
  project can add a level. An older spelling is stored as the level it means, at the engine's boundary:
  `as-written` is `as_written`, `normalised` is `regularised` (and a stored `normalised` row reads back as
  `regularised`, never rewritten). Also pinned by
  `tests/unit/api/test_reading_levels.py::TestOldSpellingsAreTheLevelsTheyMean` and
  `::TestFiveLevelsShip::test_the_five_levels_are_seeded_when_a_library_opens`.
- `source.reading.counts-per-level` — **[OK]** (ruled 2026-10-10; pinned by `tests/unit/api/test_reading_levels.py::TestWhichReadingCountsIsPerKindAndLevel::test_a_persons_expanded_reading_does_not_replace_the_line_as_written`) which reading counts is worked
  out per kind AND level (`segment_readings.counting_by_kind_and_level`): a person's expanded reading of
  a line never replaces the line as written, so the page's text, export and the Kraken training set keep
  `dha`. A reading with no level competes at as written. One answer per kind (`counting_by_kind`, what
  the readings list's `counting`, the page's text, segment lists and export read) is the as-written one,
  else the kind's first level. A choice supersedes only the choices at its own level, and a write's
  compare-and-set compares against the reading counting at the level written. Also pinned by
  `::test_choosing_an_expanded_reading_leaves_the_as_written_choice_standing`,
  `::test_writing_an_expanded_reading_is_not_stale_against_the_as_written_one` and
  `::test_a_persons_as_written_correction_still_counts_over_the_files`. Not built: the readings list
  reports one counting answer per kind; a per-level answer on the wire needs a contract change.
- `source.reading.normalized-text-is-a-level` — **[OK]** (#5653; pinned by `tests/unit/api/test_normalized_text_is_a_level.py::TestOldRowsReadAsATranscriptionAtALevel::test_it_counts_at_its_level_beside_the_line_as_written_never_over_it`) the kind `normalized_text` is a
  transcription at level regularised. A row stored under it reads as kind transcription, level
  regularised (its own level kept when it recorded one) wherever readings are listed, counted and
  exported, and the row is never rewritten: one mapping, `readings.canonical_reading_kind_and_level`,
  applied as the reading (`ContentRepresentation`), a choice (`ReadingChoice`) and the readings list's
  item are built. It counts at its level, beside the line as written and never over it. A write under the
  old kind is stored as a transcription at that level; a choice under it is a choice of a transcription.
  A filter that still names it (the readings list's `kind`, whose counting answer is keyed by the kind
  asked for; `counting_texts`; the page's text; the PAGE export's `reading_kind`) is answered with the
  transcription at level regularised, so older callers find what they found; the PAGE export also takes
  a level of the kind (`page_from_library(reading_level=...)`). The writers: the Modernización preset
  writes a transcription at level *modernised* (its prompt asks for modern spelling, accents and
  punctuation, beyond u/v and i/j), its run's artifact typed `modernised`, never `transcription`; a saved
  Analyze step that still names `normalized_text` writes at *regularised*; Clean text writes a
  correction of the transcription as written (kind transcription, level as written), derived from the
  node's as-written reading it cleans when the node has one, beside it. A row updated for another reason
  (a choice superseded) is saved in the new shape, which means the same. Also pinned by
  `tests/unit/api/test_normalized_text_is_a_level.py` (the filter, the PAGE export, writes and choices
  under the old kind) and `tests/unit/workflows/test_text_outputs_are_readings.py::test_clean_text_writes_a_correction_of_the_transcription_as_written`,
  `::test_a_historical_preset_saves_a_reading_of_its_kind`,
  `::test_a_saved_analyze_step_that_still_names_normalized_text_writes_a_transcription_at_a_level`.
- `source.reading.abbreviation-markup-parsed` — **[OK]** (#5651; pinned by `tests/unit/api/test_names_read_expanded_text.py::test_no_markup_reaches_spacy`) a corpus's abbreviation markup in a
  line's text (`dha$.dicha`, `Parq.$^l$.Parroquial`, `$ant:Miguel`, `le:$-`; PAGE `custom` `abbrev
  {offset; length; expansion}`) is read into the line as written (markup gone, abbreviation kept:
  `dha`) and expanded (`dicha`) by `formats/abbreviation_markup.py`. Names and statements (the NLP draft
  at import, the extract-names workflow) are read from each line's expanded reading where one counts,
  else from the text with its markup read; a page with no markup is read exactly as before. The Kraken
  training set holds every line as written, so `$` is never learnt as a letter. Also pinned by
  `tests/unit/formats/test_abbreviation_markup.py`,
  `tests/unit/api/test_names_read_expanded_text.py::test_a_lines_expanded_reading_is_what_names_are_read_from`
  and `tests/unit/training/test_kraken_training_set.py::test_the_set_does_not_learn_abbreviation_markup_as_text`.
  **The import (#5651, built 2026-10-12):** a PAGE import saves each line's abbreviations opened as its own
  reading at level `expanded`, from the inline markup or the line's `custom` abbrev tags, made from (and beside)
  the line as written, which still counts as the page's text; a line with nothing to open gets none. A training
  set, an evaluation, the reasons and the checks read each line as written (`reading_level="as_written"`).
  Pinned by `tests/unit/api/test_page_import_opens_abbreviations_5651.py`. **Search (#5651, built 2026-10-12):** the page's text
  (`page_content`) keeps its lines as the file had them, and what search reads beside it (the standing text,
  `page_text_cache.searched_text`, indexed and embedded with the page) has the abbreviations opened, so a search
  for `dicha` finds the page and no vector is made of markup; the derivation bump (15) re-derives each page
  once, a page with no markup gaining only the stamp. Pinned by
  `tests/unit/api/test_names_read_expanded_text.py::test_search_reads_the_page_with_its_abbreviations_opened`.
  Was `[PARTIAL]` while the import and the search were owed; both are built (the two paragraphs above), each
  with its test in the tree.
- `source.reading.read-from` — **[OK]** (#4934; pinned by `tests/unit/api/test_segment_readings.py::TestReadingsAreWritten::test_the_image_it_was_read_from_is_recorded`) a reading names the image it was read from, and the reading it
  was made from if it has one.
- `source.reading.author-and-guideline` — **[OK]** (#4934; pinned by `tests/unit/api/test_segment_readings.py::TestReadingsAreWritten::test_a_reading_names_its_author_not_only_the_kind_of_author`) a reading names its author (person, or model and
  run) and any guideline it follows.
- `source.reading.corrections-are-new` — **[PARTIAL]** (#4934, #5153; pinned by `tests/unit/api/test_segment_readings.py::TestReadingsAreWritten::test_a_correction_names_its_target_and_leaves_its_text_alone`) a correction is a new reading that names what it
  corrects.
  **And it counts (#5175, 2026-09-28):** a person's correction outranks the reading it names, basis
  `correction`; a chain leaves its last link; ⌘Z brings the corrected reading back; a choice still
  wins; independent readings stay equal alternatives
  (`fichero-server/tests/unit/api/test_a_correction_counts.py::test_a_correction_of_a_persons_reading_does_not_blank_the_line`
  and five more).
  Was `[PARTIAL]` only because #4934 was open when the tags were swept (an `[OK]` under an open issue was
  lowered); #4934 and #5175 are closed and both cited tests are in the tree.
- `source.reading.a-correction-reaches-the-page-text` — **[PARTIAL]** (#5077) a reading correction on a converted page
  reaches the Reader: the Reader shows `Document.page_content`, and a correction to a segment's reading updates it.
  Built: `Document.page_content` is a cache of the page's derived text with one writer, refreshed inside the
  correcting action; undo puts it back and search is embedded again with the corrected text
  (`fichero-server/src/fichero_server/actions/page_text_cache.py`). Tests:
  `fichero-server/tests/unit/api/test_page_content_is_a_cache.py::TestAReadingChangeRefreshesTheCache::test_a_correction_reaches_page_content`,
  `::test_undo_puts_the_cache_back`, `::test_search_is_re_embedded_with_the_corrected_text`. Not built: a Swift test
  that a correction made outside the Reader (the Inspector's Edit…, a segment verb) is then what the Reader's pane
  shows; not seen on screen.
- `source.reading.kraken-line-is-its-own` — **[OK]** (#5500, 2026-10-11) a line Kraken reads carries
  its own reading and nothing else: the page's text is the read lines joined, and each line's reading is
  exactly its own slice of it, so no line shows its neighbour's words. A line Kraken finds but reads as
  empty (a ruled line on the paper) keeps its shape and has no reading and no place in the page's text
  (an empty line in the text shifted every slice after it by one line break). Each reading carries
  Kraken's confidence for the line (the mean of its characters'). `llm/kraken_runtime.recognize_to_geometry`.
  *Test:* `fichero-server/tests/unit/llm/test_kraken_line_reading_5500.py::test_each_line_is_its_own_slice_and_an_empty_line_has_no_place_in_the_text`, `fichero-server/tests/unit/llm/test_kraken_line_reading_5500.py::test_the_confidence_is_the_mean_of_the_lines_characters`.
- `source.reading.correct-a-line` — **[OK]** (#5499) correcting a line takes the segment and its new
  text, nothing more: `POST /api/segments/{segment_id}/correct` `{text}` (CLI `segments correct-line
  <segment_id> --text ...`, MCP `fichero_segments_correct_line`). It is one `representation.create`, the
  action every correction is, so it is audited and undone as one; the engine fills in the document, the
  reading it corrects (the one counting now, or the file's text a provisional reading still lives in)
  and the compare-and-set: when another reading counts than the one the caller read
  (`expected_counting_id`), it is refused with 409 and nothing is written. Who corrects is the caller,
  so a person's correction counts over a machine's reading. The `kind` defaults to `transcription`.
  Left: the bake-off counting a person's readings on a model's pass as ground truth (#4951).
  Pinned by `fichero-server/tests/unit/api/test_correct_a_line.py` (`test_source_reading_correct_a_line__segment_and_text_only`, `…__a_second_correction_corrects_the_first`, `…__undo_brings_the_reading_back`, `…__stale_is_refused_and_nothing_written`, `…__unknown_and_provisional_segments_refused`, `…__empty_text_refused`, `…__the_answer_is_the_reading_not_the_lines_outline`). **App:** **Correct This Line…** on a
  line's menu in the Reader's Lines mode and the Segments and Order lists asks for the words (the reading
  that counts, filled in) and sends the line, the words and the reading shown as `expected_counting_id`
  (`SegmentService.correctLine`, `CorrectThisLine.swift`; `CorrectThisLineTests`); a refusal is said, never
  swallowed. Still owed: ⌘Z for it, which comes with the audited action (segment id plus text) the
  route's answer lacks an audit row for.
  **The answer is the reading (#5697):** a correction answers with the reading it made, without the
  line's outline (`source_anchor.polygon` and `shapes` empty): the correction did not change it, and the segment
  has it. An outline never keeps a point the same as the one before it, wherever an anchor is made or read.
- `source.reading.equal-alternatives` — **[OK]** (#4934; pinned by `tests/unit/models/test_counting_and_working_pass.py::TestStrictProject::test_three_peoples_readings_coexist_and_nothing_counts_until_one_is_chosen`) several readings of one kind can stand as equally
  valid, apart from a machine's ranked guesses.
  Built (`models/readings.py::resolve_counting`, whose docstring records the ruling of 2026-09-26): in a
  strict project with no choice, when more than one person has recorded a reading of a kind, the
  counting answer is `none`; one person's reading, or machines' readings only, still return the
  newest with its basis. A relaxed project takes the newest of several people's readings
  (`tests/unit/models/test_counting_and_working_pass.py::TestRelaxedProject::test_the_newest_of_several_peoples_readings_counts`).
- `source.reading.chosen-is-worked-out` — **[OK]** (#4934; pinned by `tests/unit/models/test_counting_and_working_pass.py::TestALiveHumanChoiceWinsInAnyProject::test_a_superseded_choice_is_history_not_a_vote`) "which reading counts" is worked out from recorded
  human choices, who made each reading, how recent it is and the project's rule; it is never a
  flag stored on a reading, so changing the project's rule rewrites nothing. The choice is made by ONE action, `reading.choose` (`POST /api/segments/{segment_id}/readings/choice` `{kind, representation_id}`, CLI `segments choose-reading`, MCP `fichero_segments_choose_reading`), described here and nowhere else: only a person may (403 for a machine), it is audited and one undo takes it back, and it does not make a machine's reading a person's (`source.reading.machine-is-labelled`). (**built, unrun until an M4 pass**, #5900, `source.compare.pick`: `ReadingChooseParams` / `ReadingChoiceBody`; `test_compare_pick_5900.py`) an optional `expected_counting_id` (absent: the reading that counts now): when another reading counts than the one the caller saw, the choice is to be refused (409, naming the reading that counts) and nothing written, as `segments correct-line` refuses. Every surface that picks a reading, the Inspector's Text list and the Compare readers view included, calls it.
  Built, app half (#5153): the Inspector's Text section marks the reading that counts and says why, and Make This Count sends the audited `reading.choose` with ⌘Z (`fichero/fichero/Models/ReadingChoice.swift`, `fichero/fichero/Models/InspectorText.swift`). Tests: `fichero/Tests/Unit/general/Models/InspectorTextTests.swift` (`basisIsNeverDropped`, `retractedLeftOutCountingMarked`); `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift` (`testChoosingTheFilesReadingOverACorrectionSendsReadingChooseAndUndoes`).
- `source.reading.chosen-follows-project-rule` — **[OK]** (#4934; pinned by `tests/unit/models/test_counting_and_working_pass.py::TestRelaxedProject::test_the_newest_of_several_peoples_readings_counts`) in a strict project only a person chooses the
  reading that counts; in a relaxed project the newest counts and a person's outranks a
  machine's; a new project is strict; the choice is recorded and changing it rewrites nothing.
  Where a person sets the rule is `source.project.record-rule` in `models-chains-and-projects.md`
  (#4951); the Inspector's Text section only says why a reading counts.
- `source.reading.machine-ranked-by-measure` — **[PARTIAL]** (#5558; pinned by `tests/unit/check/test_which_reading_counts_after_the_tie.py`) *Built 2026-10-06: `resolve_counting` ranks machine readings (`readings._best_machines_first`) with what `segment_readings.ReadingMeasures` looks up where a kind has two or more machine readings: checked (the person's newest `check.verdict` on the reading is a confirm, or the reading was made from a page reading, `derived_from_artifact_id`, a person confirmed or marked reviewed, unless the reading's own standing verdict, a person's over a model's whatever the order, is a reject), then the reader's measured CER on this project (`evaluation.measured_here`: the newest evaluation on the model's card scored on this project's pages, the bake-off's own judgement; within one point of CER is a tie, as in the bake-off), then the newest. Only measured readers are compared; a score is never invented, and with no scores the newest counts as before. The page's text, segment lists, the PAGE export and the training set all read it through `counting_by_kind`. Not built: a cloud reader is never measured (the evaluation has no remote target yet, #5533), so between a cloud reading nobody checked and a newer measured re-read the date still decides.* among machines' readings, a checked one counts first, then the one whose reader measured better on this project, then the newest; the date only breaks ties. A person's reading still outranks every machine's.
- `source.reading.ground-truth-is-a-reading` — **[PARTIAL]** (#4947; owner 2026-11-11: "we need a concept of ground truth or best rendition, so we can do A/B testing", ruled: marked on a READING. Code: ground truth is only a pass flag, `SegmentPass.ground_truth`, set by `format.import` or `segment.pass_ground_truth`) a person marks one reading of a segment as its ground truth for that reading's kind and level (one per segment, kind and level; a later mark supersedes, audited, undoable); marking a pass ground truth marks each of its readings. Ground truth is shown on the reading and its row (`source.editor.segment-row-shows-its-facts-as-icons`). Built: `ContentRepresentation.ground_truth_by` and `ground_truth_at`, set by the action `reading.ground_truth` (`PUT /api/segments/{segment_id}/readings/{reading_id}/ground-truth`), which clears the other marks at the same kind and `counting_level`, refuses a model, and undoes to the previous mark. Not built: marking a pass ground truth (`SegmentPass.ground_truth`, set by `format.import` or `segment.pass_ground_truth`) does not mark its readings; the row icon is not shown. *Test:* `fichero-server/tests/unit/api/test_ground_truth_is_a_reading.py`.
- `source.reading.a-b-verdict-between-two-readings` — **[GAP]** (#4947; owner 2026-11-11: "choose this one better than that one", ruled: a pairwise verdict) a person records that one reading of a segment is better than another (who, when, optional reason), audited and undoable; the verdicts feed the machine ranking (`readings._best_machines_first`) beside the measured error rate, and a model's win rate over a set of pages is shown with the bake-off. *Test:* `test_a_b_verdict.py` (not yet written).
- `source.reading.error-rate-against-ground-truth-on-the-segment` — **[GAP]** (#4947; owner 2026-11-11: "calculate character error rate and other ways of working out which is accurate"; historical, modernised and normalised readings compared. Code: `transcription_accuracy.character_error_rate` and `training/evaluation.py` word errors exist for runs and bake-offs, never shown on a segment) every reading of a segment with a ground truth at the SAME kind and level shows its CER and WER against it, under the normalisation policy the project uses; across levels (as written against modernised) the difference is shown as a diff, not an error rate (`source.disagree.levels-as-sides`); a page and a run show the totals. *Test:* `test_error_rate_on_the_segment.py` (not yet written).
- `source.reading.machine-is-labelled` — **[OK]** (#4934; pinned by `tests/unit/models/test_counting_and_working_pass.py::TestALiveHumanChoiceWinsInAnyProject::test_choosing_a_machines_reading_does_not_make_it_a_persons`) a machine's reading is always shown as a machine's,
  and in a strict project as unchosen; exports mark it machine-made.
- `source.reading.maker-set-by-engine` — **[OK]** (#4934; pinned by `tests/unit/api/test_segment_readings.py::TestReadingsAreWritten::test_the_maker_is_the_engines_answer_not_the_callers`) whether a person or a machine made a reading or a pass
  is the existing engine-set `ProvenanceKind` (the one claims use, → #4868, → #4869), not a new
  field, and is never claimed by the sender.
- `source.reading.stretch-names-its-reading` — **[OK]** (#4934; pinned by `tests/unit/api/test_document_derived_text.py::TestAStretchSurvivesTheReadingChanging::test_the_offsets_move_rather_than_being_kept`) a stretch of text names the exact reading it was
  measured on; when that reading is replaced it is carried over or reported unplaced.
- `source.reading.written-read-pair` — **[OK]** (#4934; pinned by `tests/unit/api/test_segment_readings.py::TestReadingsAreWritten::test_a_written_and_read_pair_is_joined_and_can_be_undone`) two readings can be joined as written and read, apart
  from error and correction.
  Built, app half: the Inspector's Text section shows a pair as a pair
  (`fichero/fichero/Models/InspectorText.swift`;
  `fichero/Tests/Unit/general/Models/InspectorTextTests.swift`, `pairsFindTheirPartner`). Not
  built, app half (#5153): making or undoing a pair from the app
  (`git grep -n -E 'representation\.(pair|unpair)' -- fichero/fichero` finds nothing).
- `source.reading.char-confidence-on-line` — **[OK]** (#4934; pinned by `tests/unit/api/test_segment_readings.py::TestPerCharacterDetailRidesOnTheLine::test_a_character_can_be_pointed_at_with_no_character_segment`) per-character positions and confidence ride on a
  line's reading without character segments existing.

Where the readers disagree (#5665; the engine half is worker C's, the app half built against the pinned shape)
- `source.disagree.route` — **[OK]** (#5665; built 2026-10-11, engine: `compare_readings.page_disagreement`; tested in
  `fichero-server/tests/unit/api/test_where_the_readers_disagree_5665.py`) `GET /api/documents/{page_id}/disagreement` answers, read-only:
  `{page_id, readers: [{id, label}], page_agreement, normalised_as, image_width, image_height,
  lines: [{segment_id, reference_reader, text, agreement,
  words: [{text, char_start, char_end, bbox, agreement, variants: [{text, readers}]}]}]}`.
  `image_width` / `image_height` are the pixel size of the image the boxes were measured on (amended
  2026-10-11 so the app scales `bbox` to whatever size it draws the page at; null when no word has a box).
  `readers` are the readings compared, one per reader or per sampled run (`id` stable for the page, `label`
  in words: "Kraken (CATMuS Medieval)", "Comma Qwen 0.8B, run 3"). Lines are in the page's reading order,
  each the reading of one line segment; `reference_reader` is its medoid reading, `text` that reading
  normalised. Words are the reference's words in order; `char_start` / `char_end` index `text`; `bbox` is
  `[x, y, width, height]` in the page image's pixels when the reading places the word, else null. A word's
  `agreement` is the share of readers whose aligned word is exactly its text (0–1; 1 is unanimous); its
  `variants` are every distinct aligned word, the reference's own included, most readers first, each with
  the reader ids that gave it (a reader with nothing aligned there gives ""). A line's `agreement` is the
  mean of its words'; `page_agreement` the mean over the page's words, null with no words. With fewer than
  two readings the answer is 200 with those readers, `lines` empty and `page_agreement` null (the app says
  so); an unknown page is 404. It never says accuracy (`source.disagree.agreement-not-accuracy`). The answer also
  carries `image_width` and `image_height`, the pixel size of the image the boxes are in (null when unknown). The
  readings compared are a line's machine transcriptions as written (a person's reading is a correction, not a
  reader); a reader is a model and the run it read under; a line read by fewer than two is left out. A word has a
  box when the reference reader read the line's word segments one for one.
- `source.disagree.normalised-first` — **[OK]** (#5665; the policy `catmus-as-written` in `transcription_accuracy`,
  also offered by the comparison route; tested as above) every reading is brought to one convention before it
  is compared, the line as written in the CATMuS sense (abbreviations unexpanded, slips kept, u/v and i/j
  folded, NFD), through the existing normalisation policies of `transcription_accuracy`; `normalised_as`
  names the convention compared at.
- `source.disagree.medoid-aligned` — **[OK]** (#5665; `compare_readings.medoid`, `aligned_words`; tested as above) per line, the reading with the least summed edit
  distance to the others is the reference; each other reading is aligned to it character by character
  (the comparison route's alignment, extended from two readings to N) and its words read off that alignment.
- `source.disagree.recipe-step` — **[OK]** (#5665; built 2026-10-11: the job in `recipes/jobs.py`, the Read stage,
  `start.disagreement_runs`: each run is `Read Lines (Kraken lines, vision model)` on the working pass's lines, its
  model the step's, else the recipe's line reader, at `temperature` through the transcribe tool; `readers` in its
  settings read once each; tested in `fichero-server/tests/unit/recipes/test_find_where_readers_disagree_step_5665.py`) "Find where the readers disagree" is a recipe step (job
  `find-where-readers-disagree`, stage Read): it reads the project's pages with the readers the step names, or
  one reader sampled N times at a temperature (5 at 0.7 by default), keeps every reading as a reading of the
  line (`source.reading.set`; none counts over another by being compared), and works out the disagreement.
- `source.disagree.person-chooses-the-readers` — **[PARTIAL]** (#6121; engine: `start.use_readers`, `POST /api/recipes/project/steps/use-readers`; the app's multi-select is
  not built; tested in `fichero-server/tests/unit/recipes/test_disagree_choose_readers_6121.py`) the person picks the readers "Find where the readers
  disagree" compares: two or more distinct readers from the models that read lines or pages. The choice REPLACES the step's reader set (kept as a
  project-scope override, so assembling again keeps it): no reader the rules added is compared besides, and the same model never counts twice, in the
  choice or in the sentence that names what is compared.
- `source.disagree.built-in-with-two-readers` — **[OK]** (#5812, #5816; `start.disagreement_runs`; tested in
  `fichero-server/tests/unit/recipes/test_disagree_needs_no_model_5812.py`) when the plan already has two or more readers of the
  lines (a line reader and a Correct step, or two `readers` pinned on the step), "Find where the readers disagree" needs
  no model and has nothing to run: the disagreement is the line-by-line alignment of the readings the plan makes
  (`source.disagree.medoid-aligned`), worked out when a page is opened (`source.disagree.route` is read-only and keeps
  nothing; Review does not need it stored). The plan lists it under `built_in` (`{step, sentence}`: "built in: worked out
  when you open a page, from the readers above; there is nothing to run"), never under `skipped`, and Ready shows it under
  "Built in" in the plain style of any line (owner ruling: built in is never a warning; Swift test `RecipeRunVisibleTests`,
  `testReady_listsABuiltInStepAsBuiltIn_neverAmongTheSkipped`). No model is searched for, asked for, or warned about.
- `source.disagree.built-in-needs-second-reader` — **[PARTIAL]** (#5812 residue, owner blocker 2026-10-19; engine built, Ready row needs compile) the step is Fichero's own algorithm over the readers' readings, so the plan marks it `built_in` with no model: never "Fichero has no model for it yet", never Choose a model…, and Remove from Plan always works. It joins only when ticked. With two readers in the plan it says which (`compares`, "Compares Kraken with Apple Vision"); with one reader that can be sampled (a vision model) it keeps sampling it (`source.disagree.recipe-step`); with one that cannot (Kraken) it says `needs` "needs a second reader: tick one in Read" and Start skips it with that sentence, never blocking the plan. The Ready row reads `built_in`, `compares` and `needs` (`RecipeStepsView.lines`, tested in `IntoWhatRunsTests`; needs compile after the regen of the three new `RecipeStep` fields); one helper (`start.line_reader_pin`) serves the plan's words and Start, so they look at the same reader (review 319). *Test:* `fichero-server/tests/unit/recipes/test_disagree_needs_no_model_5812.py`. (Not yet written: the other built-in steps, #5812: sweep for the same wording.)
  Built since: the three `RecipeStep` fields are in the generated client and the Ready row reads them
  (`fichero/fichero/Views/Onboarding/RecipeStepsView.swift`). Tests:
  `fichero/Tests/Unit/general/Models/IntoWhatRunsTests.swift` (`aBuiltInComparisonNeverSaysItHasNoModel`). What
  keeps the tag: the sweep of the other built-in steps for the same wording.
- `source.disagree.one-reader-says-which-to-add` — **[OK]** (#5812; `fichero-server/tests/unit/recipes/test_disagree_needs_no_model_5812.py`) with one reader in the plan the step
  cannot compare anything unless that reader is sampled. A vision reader is sampled (`source.disagree.recipe-step`); a reader
  that cannot be (Kraken) is not a reason to choose a model for THIS step: the line names the reader to add ("add a second
  reader, such as a Correct step or a second pinned reader") and offers vision readers only, never a text-model search.
- `source.recipe.every-job-declares-needs-a-model` — **[OK]** (#5812; `recipes/jobs.py` `Job.needs_a_model`, the one source `start.plan_start`
  reads in place of its former `_NO_MODEL_JOBS`; tested in `fichero-server/tests/unit/recipes/test_every_job_declares_a_model_need_5812.py`)
  each registered job says whether it needs a model, yes or no; a job registered without the answer is refused. A "no" job
  never gets a model row, a "has no model" skip, or a finder.
- `source.find.no-finder-for-no-model-jobs` — **[OK]** (#5812) the Ready page and Set Up show no "Choose a model" row or
  finder for a job that needs none (the engine side is `source.recipe.every-job-declares-needs-a-model`; the pure-Swift check
  of the Ready rows is not written).
  Built: `RecipeSetupStore.offersFinder` answers from the job's `needs_a_model`, and the step rows of Ready and Set Up
  ask it before they offer a model (`fichero/fichero/Models/RecipeSetupStore.swift`,
  `fichero/fichero/Views/Onboarding/RecipeStepsView.swift`). Tests:
  `fichero/Tests/Unit/general/Models/ModelFinderStoreTests.swift` (`testEveryModelStepsRowOffersTheFinder_byTheRegistry`:
  a step that runs no model offers no finder). Was `[GAP]`; that test is the Swift check the line above calls unwritten.
- `source.recipe.optional-steps-wait-to-be-asked` — **[OK]** (#5812, owner ruling 2026-10-19; `assemble._correct_left_off`, `assemble.assemble`;
  tested in `fichero-server/tests/unit/recipes/test_optional_steps_wait_to_be_asked_5812.py`) an optional step joins the plan
  only when the person ticks it or says yes: Correct (the Read page's "Have a second model check the reading?" or the step
  ticked), Find where the readers disagree (ticked), and cloud and training until asked. The answer drives the plan, never the plan
  the answer: an unanswered or unticked question gives a plan with no Correct and no disagree step, so no download is queued for
  either; a corrector already at hand does not put Correct in. Ready still says what turning it on would cost.
- `source.disagree.agreement-not-accuracy` — **[PARTIAL]** (#5665; the route's fields say agreement only; a checked
  line is not yet scored as accuracy) the figure is labelled agreement everywhere
  (route, lens, Inspector) unless a person checked the line, as `compare_readings` labels its score.
  Built since (#6453): a line a person corrected gets a separate figure in the route's answer, the error rate
  against the corrected text, beside the agreement (`against_corrected`,
  `fichero-server/src/fichero_server/api/routes/document/compare_readings.py`). Tests:
  `fichero-server/tests/unit/api/test_agreement_is_defined_once_6451.py::test_a_corrected_line_gets_its_own_figure_and_a_page_without_one_shows_none`;
  `fichero/Tests/Unit/general/Models/AgreementDefinitionTests.swift` (`aFigureIsSaidAsAgreementNeverAccuracy`).
  What keeps the tag: the lens and the Inspector show no figure against the corrected text.
- `source.disagree.lens` — **[OK]** (#5665) the Reader's lens "Where the Readers Disagree" shows the page's
  lines, each word tinted by its agreement: plain at 1 (unanimous), yellow from 0.6 up to 1, red below 0.6;
  the page's figure, the readers compared and the convention head it, labelled agreement. **Built
  2026-10-11 (app):** `ReaderLens.disagreement`, `ReaderDisagreementView`, the tint `DisagreementTint`; read
  through `ReadingDisagreementStore`, whose source is the route through the generated client
  (`ReadingDisagreementStore.engine`; a refusal in the engine's words).
  Pinned by `fichero/Tests/Unit/general/Models/ReadingDisagreementTests.swift`. **Built 2026-10-11 (app):** a
  page whose words have boxes is drawn with each word's tint at its `bbox`, scaled from `image_width` /
  `image_height` (else the image's own size) to the size it is drawn at, the same tint mapping, a click
  opening the word's popover (`DisagreementOverlay`); a line with a word that has no box is listed as text
  below the page, as before. Wiring pinned by `fichero/Tests/Unit/general/Models/DisagreementWiringTests.swift`.
  Was `[PARTIAL]` while the engine's route was owed; `source.disagree.route` is built. Tests:
  `fichero/Tests/Unit/general/Models/ReadingDisagreementTests.swift` (`tintMapping`, `tintOnThePage`, `theLens`).
- `source.disagree.popover` — **[OK]** (#5665) clicking a word lists its variants, most readers first,
  each with the readers that gave it by label and how many of how many. **Built 2026-10-11 (app):**
  `DisagreementWordPopover`, its rows from `ReadingDisagreement.variantRows`; pinned as above.
  Was `[PARTIAL]` while the engine's route was owed. Tests:
  `fichero/Tests/Unit/general/Models/ReadingDisagreementTests.swift` (`popoverContents`).
- `source.disagree.inspector` — **[OK]** (#5665) the Inspector shows the page's agreement and each line's,
  as percentages labelled agreement, for a page read by two readers or more. **Built 2026-10-11 (app):**
  `ReadingAgreementInspectorSection`; pinned as above.
  Was `[PARTIAL]` while the engine's route was owed. Tests:
  `fichero/Tests/Unit/general/Models/ReadingDisagreementTests.swift` (`inspectorFigures`).
- `source.disagree.next-doubtful` — **[OK]** (#5665) Page › Next Doubtful Word (⌃⌘G; the Read menu became Page, #5652) and Previous Doubtful
  Word (⇧⌃⌘G) move the selection to the next or previous word below unanimous, in reading order (line by
  line, word by word), wrapping at the page's end; with none, they are disabled. **Built 2026-10-11 (app):**
  `ReadingDisagreement.doubtful(after:)` / `(before:)` and the Read menu's buttons; pinned as above.
  Was `[PARTIAL]` while the engine's route was owed. The menu items are in
  `fichero/fichero/App/Menus/FocusedCommands/DoubtfulWordCommands.swift`. Tests:
  `fichero/Tests/Unit/general/Models/ReadingDisagreementTests.swift` (`navigationOrder`, `noDoubtfulWords`,
  `storeWalksTheSelection`).
- `source.disagree.fewer-than-two` — **[OK]** (#5665) with fewer than two readings the lens says so in one
  line and offers Read with Another Model…, which opens Set Up at the Read stage, where its model is chosen, and
  Find Where the Readers Disagree, which adds the step `find-where-readers-disagree` to the project's plan (the
  project's saved setup read first, the engine's plan saved only once it holds the step, else the engine's words)
  and opens Set Up on it for Start. **Built 2026-10-11 (app):** `RecipeSetupStore.addStep(job:)`; pinned by
  `fichero/Tests/Unit/general/Models/DisagreementWiringTests.swift`.
  Was `[PARTIAL]` while the engine's route was owed. Tests:
  `fichero/Tests/Unit/general/Models/ReadingDisagreementTests.swift` (`fewerThanTwo`);
  `fichero/Tests/Unit/general/Models/DisagreementWiringTests.swift` (`addsTheStep`, `nothingSavedWithoutTheStep`).

- `source.disagree.heat-map-legend-and-cue` — **[GAP]** (#6438, owner 2026-11-08; correction: NO GREEN) the agreement map keeps the three states the lens draws today (`DisagreementTint`: plain at 1, yellow from 0.6, red below 0.6; a word every reader gave gets NO colour) and gains, wherever it is drawn (the Reader lens, the Reader's Content and Lines lenses when the layer is on, the Preview overlay), a **legend** in one line: three swatches, "no colour: all readers agree · yellow: some differ · red: most differ", followed by "Agreement between the readers, not accuracy", so the figure is never read as correctness; and a **non-colour cue** drawn with the colour, always, not only under Differentiate Without Colour: a yellow word carries a dotted underline, a red word a hatched fill, and the word's accessibility label and tooltip say the count ("3 of 5 readers agree", from the existing percent). Acceptance: a page with three readers shows the legend over the map; a red word reads hatched in a grey-scale screenshot; VoiceOver reads the count on the word. *Test:* `DisagreementLegendTests.swift` (not yet written; the legend's words, the cue per tint, the label per word), the existing `ReadingDisagreementTests.swift`.
- `source.disagree.one-map-on-preview-and-reader` — **[GAP]** (#6438) the SAME map is drawn over the Preview's word boxes and in the Reader from the ONE store the project has (`ReadingDisagreementStore`, read once per page; `DisagreementOverlay.boxes` scaled from `image_width` / `image_height` to the drawn rendition the way the word-box layer is scaled, the readers' rendition when the page has edits: `prep.renditions-mark-the-image-readers-use`), with ONE state per window, **Agreement**: a toggle on the Preview's layers menu beside Word Boxes, on the Reader bar, and in View › Layers ▸ Agreement, all three the same flag, so turning it on in the Preview shows it in the Reader and the other way round; the word selected (the store's `selected`), Next and Previous Doubtful Word, and the popover are the same on both surfaces; with fewer than two readings both surfaces say so in the lens's one line (`source.disagree.fewer-than-two`), the Preview in its overlay corner. Acceptance: Agreement on in the Preview tints the Reader's words too; Next Doubtful Word moves the highlight on both; a page with one reader shows the sentence and no colour. *Test:* `AgreementLayerSharedStateTests.swift` (not yet written; one flag, three doors, both surfaces follow; the selection shared), the existing `DisagreementWiringTests.swift`.
- `source.disagree.choose-a-reading-from-the-popover` — **[GAP]** (#6438) a click on a word opens the variants (`DisagreementWordPopover`, most readers first, as built) and each row has a verb: **Use This Word** writes the line's text with that variant in the reference word's place as a new reading of the line through the existing correction path (`InspectorReadingEditor.save`: one `representation.create`, the stale check, ONE audit, one ⌘Z, `segment_id` from the line); **Use This Reader's Line** makes that reader's whole reading count through the existing choice (`POST /api/segments/{segment_id}/readings/choice`, as Compare's Use This). The person's correction is never a reader (`source.disagree.route`), so the map does not recolour from it: a word on a line whose counting reading is a person's is drawn plain with a check cue, "checked by you", and the lens head counts the page's checked lines; no new action or route. Acceptance: Use This Word on a red word writes one reading, the Inspector's Text section shows it counting, ⌘Z removes it and the red returns; Use This Reader's Line changes which reading counts without a new reading; a 409 shows the engine's sentence and reads the page again. *Test:* `DisagreementPopoverVerbsTests.swift` (not yet written; the text composed, the one call per verb, the check cue), the existing `test_correct_a_line.py` and `test_where_the_readers_disagree_5665.py`.
- `source.disagree.levels-as-sides` — **[GAP]** (#6438; with `source.editor.levels-shown-side-by-side-and-switched`, #6429) the map also works with READING LEVELS as its sides: in the Compare component with levels chosen (working text | modernised | translation, the `levels=a,b` selector Step 1.17 adds to the compare answer: the one contract point, named there, none here), the differing words are tinted with the same mapping and the same cue, the legend reading "Difference between the levels, not accuracy", and the popover lists each level's word with the level's name in place of a reader's label; with two sides every differing word is yellow (half agree) and red needs three sides or more, said in the legend's tooltip. The disagreement route is not extended: the Compare answer's per-word `variants` already carry what is coloured (`CompareViewModel.Row.differingWords`). Acceptance: Compare Levels on a page with as_written and modernised colours the modernised words that differ yellow with the dotted cue; a translation as a third side turns a word all three differ on red. *Test:* `CompareLevelsTintTests.swift` (not yet written; the tint and cue from the compare rows, the legend's words), the existing `CompareViewTests.swift`.

- `source.disagree.popover-lists-every-reader-and-the-lines-other-readings` — **[PARTIAL]** (#6451; owner 2026-11-08 21:19 on the dev build: the popover on "Cucharas" showed two rows, "1 of 3" and "1 of 3", and the third reader was missing; iterates `source.disagree.popover` and `source.disagree.choose-a-reading-from-the-popover` (#6438), both untouched. **The cause, from the code:** `compare_readings.page_disagreement` lists the page's readers (`on_lines`: every reader with a reading on ANY line of the working pass) but builds each line's `given` only from the readers that have a reading on THAT line, and `line_disagreement` divides agreement by those; the app's `ReadingDisagreement.variantRows` then prints "n of N" with N = the PAGE's `readers.count`, so a reader with no reading of the line is neither a row nor a "(nothing)" and the counts cannot add up; a reader's reading of a line is absent when it was written on another pass's line, at another level than as written, by a derived tool, by a person (not compared by design) or as a page reading nothing tied to the line (`source.tie.no-reader-writes-unanchored`, Step 3.7 of `models-chains-and-projects.md`), and nothing says which) **the popover lists EVERY compared reader and the figures add up**: the route's answer carries, per line, every reader of the page: a reader whose aligned word is empty stays a `""` variant ("(nothing)" in the row, counted, as today), and a reader with NO reading of the line is listed in a new per-line list `absent: [{reader, why}]` with the why from the writer's record ("read the page, not tied to this line", "read another pass's lines", "left this line out: <reason>" from `mark_unread_reasons`, "no reading"), NOT counted in `agreement` (agreement stays the share of the readers that read the line, `source.disagree.agreement-not-accuracy`); the popover's rows say "n of N" with N = the readers that read the line, each row naming its readers by label, and under them one quiet row per absent reader, "<label>: <why>", so three readers always make three appearances; a failing-first test rebuilds the owner's page (three readers, one with its reading of the line untied) and asserts the three appearances and the sum. **Then, under a divider, the line's OTHER readings** that were not compared, from the segment's own readings list (`GET /api/segments/{segment_id}/readings`, the Inspector's Text section's list, `InspectorText` with its counting answer and basis; the same row model the Levels section of Step 1.17 reads; no new route): the counting reading (the check glyph and its basis word, `InspectorText.Counting`), a person's correction, every other level's counting reading (the level's name as the label), each row labelled "<reader or person> · <level>" and the working text's row badged as `source.editor.levels-section-and-working-text` badges it; every row, a compared reader's line and an other reading alike, has ONE verb, **Make This Count** (`reading.choose` with that reading's `representation_id` and `expected_counting_id`, `source.compare.pick`; a person only, one ⌘Z, 409 re-reads the page), the same verb and words as the Inspector's Text section, so #6438's "Use This Reader's Line" is this verb under this name (`menus.wording-and-icons-one-rule`) and "Use This Word" stays the correction it is. The popover reads from the two existing answers and nothing is copied into the disagreement route. Acceptance: on the owner's page the popover shows "Cucharas · 1 of 2 · Gemini 3.1 Pro", "cucharas · 1 of 2 · Gemini 3 Flash" and "Claude Haiku: read the page, not tied to this line"; after the tie job runs it shows three counted rows "1 of 3"; under the divider the line's modernised reading and the person's correction appear with their labels and Make This Count on each; choosing one moves the Inspector's check and ⌘Z moves it back. *Test:* `test_disagreement_lists_absent_readers_6451.py` (not yet written, red first; the absent list and its why, the sum per line, agreement unchanged), `DisagreementPopoverEveryReaderTests.swift` (not yet written; N from the line, the absent rows, the other readings' rows from the readings list, one verb), the existing `test_where_the_readers_disagree_5665.py` and `ReadingDisagreementTests.swift`. *Spec change:* 2026-11-08 21:25, owner's "improve the spec, then update the code" (the three amendments); the landed bullets untouched.
  Built 2026-11-09 (#6453): the answer lists every compared reader with no reading of a line, with its why, in `absent`
  (`fichero-server/tests/unit/api/test_disagreement_lists_absent_readers_6451.py`); the app's popover counts n of N over the
  line's readers, lists absent readers as "<label>: <why>" and prints the definition on ⓘ (Swift, needs compile). Not built:
  the line's other readings and Make This Count.
  Was `[GAP]`, though the absent readers were built on 2026-11-09. Tests:
  `fichero/Tests/Unit/general/Models/DisagreementPopoverEveryReaderTests.swift` (`anAbsentReaderIsListedWithItsWhy`,
  `nOfNCountsTheReadersOfTheLine`, `aLineWithNoAbsentReaderCountsEveryReader`).

- `source.disagree.agreement-is-character-similarity-defined-once-and-never-accuracy` — **[PARTIAL]** (#6451; manager for the owner 2026-11-08 21:35. **What the code does today** (`compare_readings.page_disagreement`, `line_disagreement`, `aligned_words`, `medoid`; `transcription_accuracy.CATMUS_AS_WRITTEN`, `normalize`, `character_error_rate`): every reading is normalised under `catmus-as-written` (whitespace runs to one space, u/v and i/j folded, diacritics decomposed to NFD; CASE KEPT, PUNCTUATION KEPT, accents kept as marks, abbreviations unexpanded and no expansion table); the line's reference is the MEDOID, the reading with the least summed Levenshtein distance to the others; each other reading is aligned to it character by character and its words read off the alignment; a WORD's agreement is the SHARE of the line's readers whose aligned word is EXACTLY the reference's word (an exact-match count, not a distance); a LINE's agreement is the plain mean of its words'; the PAGE's is the plain mean over every word of the page; the two-reading route `compare_readings` returns the same `distance / reference_chars` as the CER code and only LABELS it "agreement" when neither reading is checked; the app prints "82% agreement" (`ReadingDisagreement.percent`) with no definition anywhere and nothing is ever called accuracy; a CER exists (`character_error_rate`: Levenshtein distance over the reference's normalised characters, refusing an empty reference and a text over `MAX_CER_CHARS`), used against CHECKED lines by `candidate_measure` and `training/evaluation.py`, never beside the agreement figure) **agreement is DEFINED ONCE, as character similarity between the readers, and shown with its definition one tap away**: a reader's agreement with the reference on a line is **1 − d / L**, d the Levenshtein distance between the two normalised lines and L the longer of the two in normalised characters (so the figure is symmetric and stays within 0 and 1); the LINE's agreement is the mean over the line's readers other than the reference; the PAGE's agreement is the LENGTH-WEIGHTED mean of its lines (each line weighted by its reference's normalised length), so a long doubtful line counts for more than a short one and the figures add up from line to page; the word-level figure stays beneath as the WORD's exact-match share ("3 of 5 readers gave this word"), which is what colours the map (`source.disagree.heat-map-legend-and-cue`), never the headline; the convention's handling is stated in words where the figure is: "case and punctuation count; u/v and i/j are one letter; abbreviations as written; diacritics compared as marks", and the formula is ONE TAP AWAY, an ⓘ beside the headline opening the definition line with the two lengths and the distance for the line under the pointer ("1 − 4 / 37 = 89 %"); the words are always "agreement between the readers", NEVER "accuracy", "CER" or "CAR", because no reading is checked (`source.disagree.agreement-not-accuracy`). **Where a corrected text exists** for a line, a person's reading of it (a correction or a reading a person typed, `provenance_kind` human, which the comparison leaves out by design) or a checked reading (`ReferenceTranscription`, the checked lines `candidate_measure` scores), a SEPARATE figure stands beside the agreement, per reader, labelled **"against the corrected text"**: the existing `character_error_rate` of the reader's line against that reading under the same convention, shown as the error rate the engine gives ("error 4 %"), its complement in the tooltip ("96 % of characters right"), and the page's as the length-weighted mean of the lines that have one with the count of lines it covers ("against the corrected text on 12 of 41 lines"); a page with no corrected line shows no such figure and no placeholder. The two-reading route says the same thing: its unchecked figure becomes 1 − d / L labelled agreement and its checked figure stays the CER labelled against the corrected text; both answers carry `definition` as the compare route already does, so the app prints the engine's words and the test reads them. One contract change, named: the disagreement answer's `agreement` fields change meaning to the similarity above and gain `definition` and, per line, `against_corrected: [{reader, error_rate, reference_chars}]`; nothing else moves. Acceptance: a line whose two readers differ by four characters in thirty-seven shows "89 % agreement" and ⓘ opens "1 − 4 / 37"; a page of two lines of 10 and 30 characters at 100 % and 50 % shows 62.5 %, not 75 %; a page with a person's correction on twelve lines shows the error rate against it per reader beside the agreement, labelled, and a page without shows none; the string catalogue has no "accuracy" or "CAR" on these surfaces. *Test:* `test_agreement_is_defined_once_6451.py` (not yet written, red first: the similarity per reader, the line's mean, the page's length-weighted mean, the word share unchanged, the definition string, the against-corrected figure present only where a person's or checked reading exists, the two-reading route's labels), `AgreementDefinitionTests.swift` (not yet written; the headline words, the ⓘ line from the answer's figures, no forbidden word), the existing `test_where_the_readers_disagree_5665.py`, `test_transcript_alignment.py` and `ReadingDisagreementTests.swift`. *Spec change:* 2026-11-08 21:35; `source.disagree.route`, `source.disagree.medoid-aligned` and `source.disagree.agreement-not-accuracy` untouched, iterated here.
  Built 2026-11-09 (engine, #6453): a line's agreement is the mean over the readers other than the reference of 1 − d / L,
  the page's is length-weighted, and the answer carries its definition (never "accuracy"); pinned by
  `fichero-server/tests/unit/api/test_agreement_is_defined_once_6451.py`. Not built: the against-the-corrected-text figure
  from checked references.
  Was `[GAP]`, though the engine half was built on 2026-11-09. Built since: the figure against the corrected text
  where a person corrected the line (`against_corrected`, per line and for the page;
  `fichero-server/tests/unit/api/test_agreement_is_defined_once_6451.py::test_a_corrected_line_gets_its_own_figure_and_a_page_without_one_shows_none`);
  the app reads the engine's definition and shows it from an ⓘ in the word's popover
  (`fichero/fichero/Views/Reader/Disagreement/ReaderDisagreementView.swift`;
  `fichero/Tests/Unit/general/Models/AgreementDefinitionTests.swift`, `theEnginesDefinitionIsRead`). What keeps the
  tag: the same figure from a checked reference (`ReferenceTranscription`), the app's figure against the
  corrected text, and the ⓘ line with the two lengths and the distance for the line under the pointer.

Hands and ink
- `source.hand.record` — **[OK]** (→ #4935) a hand is a project record (name or label, date, place, style, notes)
  shared across sources. Engine side: `models/hands.py`, the audited `hand.create` / `hand.withdraw`, and
  `GET /api/hands/{id}/attributions` for everything in one hand across sources. Tested by
  `fichero-server/tests/unit/api/test_hands.py::test_a_hand_is_a_project_record_shared_across_sources`.
  Built, app half (#5161): the Inspector's Hands section and the Hand menu list the project's hands
  and make one (New Hand…), and Everything in This Hand gathers its attributions in the Segments
  pane (`fichero/fichero/Services/HandService.swift`,
  `fichero/fichero/Views/Inspector/Source/Sections/InspectorHandsSection.swift`;
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`,
  `testEverythingInHandBIsGatheredWithEachLineAndItsJudgement`). Not built: editing a hand's date,
  place, style or notes from the app.
  Route: `POST /api/hands`, `GET /api/hands`.
- `source.hand.attributed` — **[PARTIAL]** (#4935) a segment or campaign names its hand, with certainty and the
  author of the judgement; rival attributions coexist. **Segments: built** (`hand.attribute`, certainty 0–1,
  the judge as `created_by`; a second judgement never replaces the first --
  `test_hands.py::test_rival_attributions_stand_side_by_side`). **Campaigns: owed**, with campaigns.
  **From the file too (approved 2026-09-27):** an EpiDoc `<handShift new>` becomes, on import, a hand
  labelled with its edition ("m2 (p.cair.zen.4.59742)") and an attribution of each line it wrote,
  whose `source` says the file said so. A file's "m1" is its own first hand, so two papyri's "m1" stay
  two hands; merging them is a person's judgement (`test_hands.py::test_two_papyri_s_m1_are_two_hands`).
  Built, app half (#5161): the Inspector's Hands section shows every attribution on the segment,
  rival ones kept, with Attribute and Withdraw as audited actions with ⌘Z
  (`fichero/fichero/Models/InspectorHands.swift`,
  `fichero/fichero/Views/Inspector/Source/Sections/InspectorHandsSection.swift`). Tests:
  `fichero/Tests/Unit/general/Models/InspectorHandsTests.swift`;
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`
  (`testTheHandsSectionShowsTheAttributionAndWithdrawsItUndoably`).
  Route: `POST /api/hands/attributions`.
- `source.hand.not-provenance` — **[OK]** (#4935) the Inspector shows who wrote the ink and who made the record
  as two separate facts. **The engine keeps them apart** (the attribution names the hand; its `created_by` and
  `provenance_kind` name who judged -- `test_hands.py::test_the_hand_is_not_who_made_the_record`); the Inspector
  does not show either yet.
  Built since (#5161; the sentence above is no longer true): the Inspector's Hands section shows the
  ink and the record as separate lines, and an attribution a file made says the file, not who ran
  the import (`fichero/fichero/Models/InspectorHands.swift`;
  `fichero/Tests/Unit/general/Models/InspectorHandsTests.swift`, `inkAndRecordApartRivalsKept`,
  `fromTheFile`). Not yet seen in the running app, which is why the tag stays.
  Was `[PARTIAL]` until 2026-11-30. The tag now follows the code and its tests (the engine's
  `fichero-server/tests/unit/api/test_hands.py::test_the_hand_is_not_who_made_the_record` and the two Swift tests
  above); no run of the app is recorded for it.
- `source.hand.assign-from-every-surface` — **[PARTIAL]** (#5161; owner 2026-11-24) a hand is assigned wherever the text
  is: the selection's hand verbs (a hand from the list, New Hand…, Remove Hand) are in the segment row menu, the Reader's
  line menu and Edit › Segments ▸ Hand, with ⌃⌘H attributing the selection to the hand last chosen; one segment is
  `hand.attribute`, several are one `hand.attribute_many`, Remove Hand is `hand.unattribute` or one `hand.unattribute_many`
  (the file's attribution too, kept in the record), each one audit row and one ⌘Z. *Acceptance:* select two lines of an
  imported page, choose a hand from the row menu, and both lines carry it with one ⌘Z taking it back. *Test:*
  `fichero-server/tests/unit/api/test_inspector_batch_actions_6082.py` and `test_hands.py` (the engine calls the surfaces send, on a real imported papyrus; no engine change was needed),
  `fichero/Tests/Unit/general/Models/HandAssignmentTests.swift` (the call each surface builds; Swift, not run by the worker).
  Built 2026-11-25 (#5161): the row menu and the Reader's line menu (`HandMenu`), Edit › Segments ▸ Hand with ⌃⌘H and
  Remove Hand. Not built: the Source pane's menu, a hand picker on a shortcut, the toolbar icon, the Inspector's own
  verbs on a multi-selection, listing a hand's attributions from a menu. ⌃⌘H checked 2026-11-25: no other `keyboardShortcut("h"` in the app uses it.
- `source.hand.mixed-selection-shows-mixed` — **[PARTIAL]** (#5161; owner 2026-11-24) the selection's hand is shown: "No hand",
  the hand's label, "a + b" when every segment has the same, "Mixed" when they differ
  (`HandAssignment.summary`, `HandAssignmentTests.swift`). Built in the Hand menu's title; not yet in the Inspector.

- `source.campaign.ordered` — **[PARTIAL]** (#4935) a source has ordered campaigns; segments belong to one; campaigns can
  share characters.
  **Built engine-side:** `campaign.create` (ordered by `sequence`), `campaign.assign`, which moves a segment into exactly one and undoes (`fichero-server/tests/unit/api/test_campaigns.py::test_campaigns_are_ordered_and_a_segment_belongs_to_one_moves_and_undoes`). Characters are shared by two campaigns' segments overlapping, not by one segment in two. **Missing:** the app shows none of it yet.
- `source.campaign.reading-says-which` — **[PARTIAL]** (#4935) a reading can say which campaigns it takes in.
  **Built engine-side:** `reading.take_in`; undo restores the earlier answer (`fichero-server/tests/unit/api/test_campaigns.py::test_a_reading_says_which_campaigns_it_takes_in_and_undo_restores_the_earlier_answer`). **Missing:** the app shows none of it yet.

Sureness and damage
- `source.sure.three-kinds` — **[PARTIAL]** (#4935) machine confidence, scholarly certainty and the state of the page
  are separate fields, never combined.
  Was `[GAP]`. Built: the three are kept in three places. A machine's confidence is on the reading; a scholar's
  `certainty` (0 to 1) is on the judgement it qualifies, an editorial fact or a hand attribution
  (`fichero-server/src/fichero_server/models/editorial.py`, `fichero-server/src/fichero_server/models/hands.py`); the
  state of the page is the editorial fact's kind and extent. Tests (the certainty field only):
  `fichero-server/tests/unit/api/test_hands.py::test_certainty_is_a_fraction_and_notes_are_capped`. What keeps the
  tag: no test pins that the three are never combined into one figure, and a scholar's certainty about a reading
  has no field.
- `source.sure.editorial-facts` — **[OK]** (#4935) unclear, lost, restored, supplied, superfluous, deleted and
  added are recorded as facts with extent, reason and author.
  **Built engine-side:** `editorial.record` / `withdraw` with extent, reason, place, certainty and author (`fichero-server/tests/unit/api/test_editorial_facts.py::test_a_fact_is_recorded_with_its_extent_reason_and_author_and_drawn_not_stored`, `fichero-server/tests/unit/api/test_editorial_facts.py::test_a_lost_stretch_with_no_text_is_recorded_by_its_extent`). **Missing:** the app; importers mapping a file's own marks (PAGE `unclear`, TEI `unclear`/`supplied`/`gap`).
  **From a file (2026-09-28, #5179):** `format.import` writes a file's marks as facts on the reading
  it made -- PAGE `unclear {offset;length}`; TEI `<unclear>`, `<supplied>` (lost -> restored,
  omitted -> supplied), `<gap>` (a position; illegible -> unclear with no span), `<surplus>`, `<add>`
  -- `external_import`, `source` "file: <name>", in the import's own action so its undo takes them;
  what cannot be a fact is named in `not_imported` (`fichero-server/tests/unit/api/test_marks_arrive_as_editorial_facts.py`, the Syriac PAGE page and the DDbDP
  papyri). `<del>`, ruled 2026-09-28 (diplomatic): the deleted letters stay IN the reading and a
  `deleted` fact spans them, drawn ⟦ ⟧ -- nested deletions nest -- so a `<subst>` reads both its
  added and its deleted letters, the struck ones marked
  (`fichero-server/tests/unit/api/test_marks_arrive_as_editorial_facts.py::test_deleted_letters_stay_in_the_reading_as_a_deletion_drawn_in_double_brackets`,
  `fichero-server/tests/unit/formats/test_tei.py::TestARealFileAnotherProjectWrote::test_deleted_text_stays_in_the_reading_as_does_added_text`).
  `<delSpan spanTo="#x">` (2026-10-01): a deleted fact on every line it runs through, from where it
  stands to where `x` stands (an `<lb>`, a block, any element with that id), the lines between
  deleted whole; one whose target the file never names, or that ends before it starts, is named
  in `not_imported`
  (`fichero-server/tests/unit/api/test_marks_arrive_as_editorial_facts.py::test_a_deletion_across_lines_is_a_deletion_on_every_line_it_runs_through`,
  on the TEI Consortium's own sample). Still owed: a screen.
  Built since (the screen): the Inspector's Certainty and Damage section lists each fact with where,
  how much, why, who and how sure, draws the line with its signs, and offers Mark and Withdraw as
  audited actions (`fichero/fichero/Models/InspectorEditorial.swift`,
  `fichero/fichero/Views/Inspector/Source/Sections/InspectorEditorialSection.swift`). Tests:
  `fichero/Tests/Unit/general/Models/InspectorEditorialTests.swift`;
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`
  (`testTheCertaintyAndDamageSectionShowsTheFactsDrawnAndWithdrawsOneUndoably`). A Mark from the
  section covers the whole counting reading; a stretch is `source.editor.mark-a-stretch-first-slice`
  in `segment-editor.md`.
  Was `[PARTIAL]`. The "Missing:" sentence in the first paragraph is no longer true: the importers are the
  paragraph "From a file" (#5179, closed) and the app's screen is the paragraph "Built since (the screen)", each
  with the tests it names.
- `source.sure.search-finds-what-stands` — **[OK]** (→ #5179, ruled 2026-09-28: "search must match the
  corrected word X alone") a search finds a line by the text that stands, with every `deleted`
  stretch left out, so a `<subst>` read diplomatically as "XY" (X added, Y struck) is found by X
  alone, in full text and fuzzy search alike. The deleted letters are still in the reading, still
  drawn ⟦ ⟧ in the Reader, and still found by a search for them. Applies to every deletion, not
  only an imported one.
  Built 2026-10-01: the page-text cache keeps the STANDING text (`Document.metadata.page_text_standing`,
  only when it differs) and refreshes it when a deletion is recorded or withdrawn; the search index
  holds it beside the page's passages (scope `standing`, no char span, so its excerpt has no
  highlight rather than a wrong one). Pinned by
  `fichero-server/tests/unit/api/test_search_finds_what_stands.py` (kept, withdrawn, absent, and a
  full-text search finding "Manor" on a page reading "M⟦m⟧anor" beside a page that says it plainly).
  Separate and not fixed here: full-text matching is case-sensitive while the index has a hit
  (#5307).
- `source.sure.brackets-are-drawn` — **[PARTIAL]** (#4935) editorial signs are produced from those facts on display
  and export; they are never stored in a reading's text.
  **Built engine-side:** `editorial/leiden.py` draws the signs when read and never changes the text (`fichero-server/tests/unit/models/test_leiden.py::test_nested_facts_draw_inside_out_and_the_text_is_never_changed`, `fichero-server/tests/unit/models/test_leiden.py::test_a_lost_stretch_with_no_text_is_a_gap_of_its_extent`). **Missing:** the app, and exports.
  **Imported marks draw (2026-09-28, #5179):** the Syriac page's whole-line `unclear` draws an
  under-dot on each of its 12 code points, and a papyrus's mid-line `<gap quantity="13">` draws
  `[--- 13 ---]` where it stands; the stored reading carries no sign (`fichero-server/tests/unit/api/test_marks_arrive_as_editorial_facts.py`).
  **TEI export (2026-10-01, #5179):** the live facts on the reading written are drawn as the
  elements an import reads them from -- `unclear`, `supplied` (lost / omitted), `gap`, `surplus`,
  `del`, `add` -- nested where they nest; one that crosses another's edge is written plain and
  named in the loss report. A page imported, exported and imported again carries the same facts over
  the same letters (`test_marks_arrive_as_editorial_facts.py::test_the_facts_go_back_out_as_tei_and_come_back_the_same`,
  the four DDbDP papyri and the Syriac PAGE page). **PAGE export (2026-10-01):** `unclear` facts
  are written as `custom` `unclear {offset;length}` from the library, replacing the marks kept from
  import, so a withdrawn mark is not written back; the kinds PAGE has no `custom` form for are named
  in the loss report (`::test_a_page_xml_export_writes_the_unclear_facts_as_they_stand_now`).
  Still missing: ALTO (no standard place for these marks), and the app.
  Built since (the app, in part): the Inspector's Certainty and Damage section shows the counting line with its
  signs as the engine draws them (`fichero/fichero/Models/InspectorEditorial.swift`, `drawn`). Tests:
  `fichero/Tests/Unit/general/Models/InspectorEditorialTests.swift`. What keeps the tag: the Reader's own text
  draws no sign, and ALTO; the plain-text exports are `export.text-exports-draw-the-editorial-signs` in
  `export/exporter.md`.
Letterforms
- `source.letterform.chain` — **[PARTIAL]** (#4935) a character segment can name its character, its allograph and
  its scribe's form.
  **Built engine-side:** `letterform.describe` names character, allograph and hand (`fichero-server/tests/unit/api/test_letterforms.py::test_a_mark_names_its_chain_and_features_and_is_gathered_across_hands`). **Missing:** the app shows none of it yet.
  Built since (read-only; the sentence above is no longer true): on a character segment the Inspector's Signs section reads the letterform as character › allograph › hand, then its features and who described it (`fichero/fichero/Models/InspectorSigns.swift`, `fichero/fichero/Services/SignService.swift`). Tests: `fichero/Tests/Unit/general/Models/InspectorSignsTests.swift` (`letterformLines`); `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift` (`testTheSignsSectionReadsACharactersLetterformInWords`). Not built: describing a letterform from the app. Whether letterforms keep their place inside Signs is an open question in `segment-editor.md`.
- `source.letterform.features` — **[PARTIAL]** (#4935) a character segment can carry components and features from
  open lists.
  **Built engine-side:** components and features from open lists; describing again supersedes and undoes (`fichero-server/tests/unit/api/test_letterforms.py::test_describing_a_mark_again_supersedes_and_undo_and_redo_swap_them_back`). **Missing:** the app shows none of it yet.
  Built since (read-only; the sentence above is no longer true): the Inspector's Signs section reads a character's components and features after its chain (`fichero/fichero/Models/InspectorSigns.swift`). Tests: `fichero/Tests/Unit/general/Models/InspectorSignsTests.swift` (`letterformLines`). What keeps the tag: setting components and features from the app.
- `source.letterform.compare` — **[PARTIAL]** (#4935) marks of the same character can be gathered and compared
  across hands and sources.
  **Built engine-side:** `GET /api/letterforms` gathers by character, allograph or hand across sources (`fichero-server/tests/unit/api/test_letterforms.py::test_a_mark_names_its_chain_and_features_and_is_gathered_across_hands`). **Missing:** the app shows none of it yet.

Dates
- `source.date.on-segment` — **[GAP]** (#4936) a date can hang on any segment, not only on a document.
- `source.date.three-parts` — **[GAP]** (#4936) a date keeps its wording, its parts in a named calendar, and a
  range of days on the common count, separately.
- `source.date.open-calendars` — **[GAP]** (#4936) calendars come from an open list a project can extend.
- `source.date.conversion-names-its-choices` — **[GAP]** (#4936) an interpretation names the rule, the choices
  (correlation, month reckoning, start of year, reign), its author and certainty; rival
  interpretations coexist.
- `source.date.unconvertible-is-kept` — **[GAP]** (#4936) a date in a calendar with no conversion is stored,
  shown and sortable within that calendar, and absent from the common timeline.
- `source.date.cycles-and-partials` — **[GAP]** (#4936) a recurring or partial date is a set of possible ranges.
- `source.date.one-timeline` — **[GAP]** (#4936) sorting, search and the timeline use the common count across
  calendars.
- `source.date.feast-days` — **[PARTIAL]** (#5542) a date written as a feast ("dia de San Juan de 1791", "Easter 1700",
  "Michaelmas 1650") is worked out onto the common count: a fixed feast on its day of the year, a movable feast as days
  after Easter (the computus, Gregorian, or the Julian Easter when the source kept the Julian calendar), and the answer
  keeps its reasoning (the rule, Easter's day, the calendar). The table is a data file (`recipes/seed/feast-days.yaml`:
  a name in any language is one more row, nothing named in code). A name that can mean two feasts ("San Juan": the
  Baptist, or the Evangelist) takes the commoner, names the other as an alternative and lowers the confidence; a name the
  table does not hold gives no date. Tests: `tests/unit/workflows/test_feast_days_5542.py`
  (`test_a_movable_feast_is_days_after_easter_in_the_calendar_of_the_source_5542`,
  `test_a_fixed_feast_is_its_day_and_keeps_its_reasoning_5542`,
  `test_a_name_that_can_mean_two_feasts_names_the_other_and_is_less_sure_5542`,
  `test_a_name_in_another_language_is_a_row_of_the_table_5542`,
  `test_a_feast_the_table_does_not_hold_gives_no_date_5542`, `test_the_table_is_sound_5542`). Owed: a page whose
  heading is a feast (`find_page_date` reads numeric and month headings only); regional calendars and the year's start
  at Easter or Lady Day (a January feast in a year that began in March is taken in the year written); the saints' days
  of a diocese; a row per language for the rest of the world's calendars.

Marks and descriptions
- `source.mark.any-level` — **[PARTIAL]** (#4937) notes, highlights, checks and tags go on any segment, using the same
  annotation records a document uses (owner: `ui/reading-markup-annotations.md`).
  Was `[GAP]`. Built: a document's annotation record can name the segments it is about (`targets`,
  `fichero-server/src/fichero_server/api/routes/document/annotations.py`), pinned for a highlight on lines by
  `fichero-server/tests/unit/api/test_marks_on_a_selection.py::test_a_highlight_on_two_selected_lines_keeps_them_and_is_drawn_over_both`.
  What keeps the tag: no test pins a note, a check or a tag on a segment, or a mark on a segment that is not a
  line, and the app sends segment ids for a highlight only.
- `source.mark.authored-sets` — **[GAP]** (#4937) marks live in named, authored sets that can be shown apart or
  together.
- `source.mark.many-segments` — **[PARTIAL]** (#4937) one mark can cover several separate segments, or a stretch of
  a reading.
  Was `[GAP]`. Built: a mark records the segments it is about (`targets`,
  `fichero-server/src/fichero_server/api/routes/document/annotations.py`); a segment of another
  page or an unknown one is refused, a range names both ends in order, and the mark undoes
  (`fichero-server/tests/unit/api/test_marks_on_a_selection.py`). App: a highlight on selected
  lines sends their segment ids (`fichero/fichero/Models/MarkTargets.swift`;
  `fichero/Tests/Unit/general/Models/MarkTargetsTests.swift`). Not built: a note, check or star on
  a selection in the app, and the export of a mark as a PDF annotation; the tool and the PDF
  mapping are `source.editor.marks` in `segment-editor.md`.
- `source.picture.described` — **[PARTIAL]** (#4937) a non-text segment has descriptions and classifications as
  readings, with authors; one is chosen.
  Was `[GAP]`. Built: `description` is one of the shipped reading kinds
  (`fichero-server/src/fichero_server/models/readings.py`), a reading of any kind goes on any segment with its author
  and one is chosen per kind (`source.reading.set`, `source.reading.chosen-is-worked-out`), and the caption and
  describe tools save a page's description as a reading of that kind (#5599;
  `fichero-server/src/fichero_server/workflows/tools/describe.py`). What keeps the tag: no test pins a description
  on a picture segment, the describe tool takes a page and not one region, and classifications have no record.

## Build order

### Stage 1 — Ground truth on a reading, and which machine reading counts

#### Step 1.1 — A person marks one reading of a segment as its ground truth (#4947)
- Behaviours: `source.reading.ground-truth-is-a-reading`
- Tests: fichero-server/tests/unit/api/ (to write: test_ground_truth_is_a_reading), fichero-server/tests/unit/api/test_segment_readings.py (extended)
- Size: M

#### Step 1.2 — Every reading shows its error rate against the segment's ground truth (#4947)
- Behaviours: `source.reading.error-rate-against-ground-truth-on-the-segment`
- Tests: fichero-server/tests/unit/api/ (to write: test_error_rate_on_the_segment)
- Depends on: 1.1
- Size: M

#### Step 1.3 — A person records that one reading is better than another, and the ranking reads it (#4947)
- Behaviours: `source.reading.a-b-verdict-between-two-readings`
- Tests: fichero-server/tests/unit/api/ (to write: test_a_b_verdict), fichero-server/tests/unit/check/test_which_reading_counts_after_the_tie.py (extended)
- Depends on: 1.1
- Size: M

#### Step 1.4 — A cloud reader is measured, so its reading is ranked by measure and not by date (#5558)
- Behaviours: `source.reading.machine-ranked-by-measure`
- Tests: fichero-server/tests/unit/check/test_which_reading_counts_after_the_tie.py (extended)
- Size: M

#### Step 1.5 — A correction made outside the Reader is what the Reader's pane then shows (#5077)
- Behaviours: `source.reading.a-correction-reaches-the-page-text`
- Tests: fichero-server/tests/unit/api/test_page_content_is_a_cache.py (extended), fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift (extended)
- Size: S

#### Step 1.6 — The Inspector's Text section shows which reading a correction corrects (#5153)
- Behaviours: `source.reading.corrections-are-new`
- Tests: fichero/Tests/Unit/general/Models/InspectorTextReadingTests.swift (extended)
- Size: S

### Stage 2 — Where the readers disagree

#### Step 2.1 — The agreement figure is one definition, with the error against the corrected text beside it (#6451)
- Behaviours: `source.disagree.agreement-is-character-similarity-defined-once-and-never-accuracy`, `source.disagree.agreement-not-accuracy`
- Tests: fichero-server/tests/unit/api/test_agreement_is_defined_once_6451.py (extended), fichero/Tests/Unit/general/Models/AgreementDefinitionTests.swift (extended)
- Size: M

#### Step 2.2 — The word's popover lists the line's other readings, each with Make This Count (#6451)
- Behaviours: `source.disagree.popover-lists-every-reader-and-the-lines-other-readings`
- Tests: fichero/Tests/Unit/general/Models/DisagreementPopoverEveryReaderTests.swift (extended), fichero-server/tests/unit/api/test_disagreement_lists_absent_readers_6451.py (extended)
- Size: M

#### Step 2.3 — Use This Word in the popover writes a correction; a line a person corrected is drawn as checked (#6438)
- Behaviours: `source.disagree.choose-a-reading-from-the-popover`
- Tests: fichero/Tests/Unit/general/Models/ (to write: DisagreementPopoverVerbsTests), fichero-server/tests/unit/api/test_correct_a_line.py (extended)
- Depends on: 2.2
- Size: M

#### Step 2.4 — The agreement map has a legend and a cue that is not colour (#6438)
- Behaviours: `source.disagree.heat-map-legend-and-cue`
- Tests: fichero/Tests/Unit/general/Models/ (to write: DisagreementLegendTests), fichero/Tests/Unit/general/Models/ReadingDisagreementTests.swift (extended)
- Depends on: 2.1
- Size: S

#### Step 2.5 — One Agreement layer, the same on the Preview and in the Reader (#6438)
- Behaviours: `source.disagree.one-map-on-preview-and-reader`
- Tests: fichero/Tests/Unit/general/Models/ (to write: AgreementLayerSharedStateTests), fichero/Tests/Unit/general/Models/DisagreementWiringTests.swift (extended)
- Depends on: 2.4
- Size: M

#### Step 2.6 — Compare tints the words that differ between reading levels (#6438)
- Behaviours: `source.disagree.levels-as-sides`
- Tests: fichero/Tests/Unit/general/Models/ (to write: CompareLevelsTintTests), fichero/Tests/Unit/general/Models/CompareViewTests.swift (extended)
- Depends on: 2.4
- Size: M

#### Step 2.7 — The person picks the readers to compare in Set Up (#6121)
- Behaviours: `source.disagree.person-chooses-the-readers`
- Tests: fichero/Tests/Unit/general/Models/ (to write: DisagreeChooseReadersTests), fichero-server/tests/unit/recipes/test_disagree_choose_readers_6121.py (extended)
- Size: S

#### Step 2.8 — Every other built-in step says built in, in the same words (#5812)
- Behaviours: `source.disagree.built-in-needs-second-reader`
- Tests: fichero-server/tests/unit/recipes/test_disagree_needs_no_model_5812.py (extended), fichero/Tests/Unit/general/Models/IntoWhatRunsTests.swift (extended)
- Size: S

### Stage 3 — Hands, campaigns, sureness and letterforms

#### Step 3.1 — A test pins that confidence, certainty and the state of the page are never one figure (#4935)
- Behaviours: `source.sure.three-kinds`
- Tests: fichero-server/tests/unit/api/ (to write: test_three_kinds_of_sure), fichero-server/tests/unit/api/test_editorial_facts.py (extended)
- Size: S

#### Step 3.2 — A campaign names its hand (#4935)
- Behaviours: `source.hand.attributed`
- Tests: fichero-server/tests/unit/api/test_hands.py (extended), fichero-server/tests/unit/api/test_campaigns.py (extended)
- Size: S

#### Step 3.3 — The app shows a source's campaigns and which ones a reading takes in (#4935)
- Behaviours: `source.campaign.ordered`, `source.campaign.reading-says-which`
- Tests: fichero/Tests/Unit/general/Models/ (to write: InspectorCampaignsTests), fichero-server/tests/unit/api/test_campaigns.py (extended)
- Depends on: 3.2
- Size: M

#### Step 3.4 — The hand verbs reach the remaining surfaces, and the Inspector shows a mixed selection's hand (#5161)
- Behaviours: `source.hand.assign-from-every-surface`, `source.hand.mixed-selection-shows-mixed`
- Tests: fichero/Tests/Unit/general/Models/HandAssignmentTests.swift (extended), fichero/Tests/Unit/general/Models/InspectorHandsTests.swift (extended)
- Size: M

#### Step 3.5 — The Reader draws the editorial signs, and ALTO export names what it cannot carry (#4935)
- Behaviours: `source.sure.brackets-are-drawn`
- Tests: fichero-server/tests/unit/api/test_marks_arrive_as_editorial_facts.py (extended), fichero-server/tests/unit/formats/test_alto.py (extended), fichero/Tests/Unit/general/Models/InspectorEditorialTests.swift (extended)
- Size: M

#### Step 3.6 — A letterform is described from the app, and marks of one character are gathered to compare (#4935)
- Behaviours: `source.letterform.chain`, `source.letterform.features`, `source.letterform.compare`
- Tests: fichero-server/tests/unit/api/test_letterforms.py (extended), fichero/Tests/Unit/general/Models/InspectorSignsTests.swift (extended)
- Size: M

### Stage 4 — Dates in any calendar, on a segment

#### Step 4.1 — A page headed by a feast gets its date, and the year's start is a stated choice (#5542)
- Behaviours: `source.date.feast-days`
- Tests: fichero-server/tests/unit/workflows/test_feast_days_5542.py (extended)
- Size: S

#### Step 4.2 — A date hangs on a segment, in three parts kept apart (#4936)
- Behaviours: `source.date.on-segment`, `source.date.three-parts`
- Tests: fichero-server/tests/unit/api/ (to write: test_a_date_on_a_segment)
- Size: M

#### Step 4.3 — Calendars are an open list, and a date with no conversion is kept (#4936)
- Behaviours: `source.date.open-calendars`, `source.date.unconvertible-is-kept`
- Tests: fichero-server/tests/unit/api/ (to write: test_open_calendars)
- Depends on: 4.2
- Size: M

#### Step 4.4 — An interpretation names its choices, and a cycle or a partial date is a set of ranges (#4936)
- Behaviours: `source.date.conversion-names-its-choices`, `source.date.cycles-and-partials`
- Tests: fichero-server/tests/unit/api/ (to write: test_date_interpretations)
- Depends on: 4.3
- Size: M

#### Step 4.5 — Sorting, search and the timeline order segment dates on the common count (#4936)
- Behaviours: `source.date.one-timeline`
- Tests: fichero-server/tests/unit/api/ (to write: test_one_timeline_across_calendars)
- Depends on: 4.2, 4.3
- Size: M

### Stage 5 — The researcher's marks, and descriptions of pictures

#### Step 5.1 — A note, a check or a tag goes on any segment or on several, from the app as from the engine (#4937)
- Behaviours: `source.mark.any-level`, `source.mark.many-segments`
- Tests: fichero-server/tests/unit/api/test_marks_on_a_selection.py (extended), fichero/Tests/Unit/general/Models/MarkTargetsTests.swift (extended)
- Size: M

#### Step 5.2 — Marks live in named sets with an author, shown apart or together (#4937)
- Behaviours: `source.mark.authored-sets`
- Tests: fichero-server/tests/unit/api/ (to write: test_mark_sets)
- Depends on: 5.1
- Size: M

#### Step 5.3 — A picture segment has descriptions and classifications, with authors, and one is chosen (#4937)
- Behaviours: `source.picture.described`
- Tests: fichero-server/tests/unit/api/ (to write: test_a_picture_is_described), fichero-server/tests/unit/models/test_reading_kinds_and_choices.py (extended)
- Size: M

## Test matrix

To be filled at approval. Until then, the real files that hands, campaigns and editorial facts are
tested on:

- **Until the EpiDoc editions are wired in, the TEI Consortium's transcription test file
  (`fichero-server/tests/unit/formats/fixtures/tei_consortium_testtranscr.xml`) is the only real `@hand`
  in the fixtures.** One file, one project's idea of hands.
- **Four DDbDP papyri** (EpiDoc, CC BY 3.0, vendored 2026-09-27; rows in
  `fichero-server/tests/unit/formats/fixtures/corpus/CORPUS.md`, files `ddbdp_greek-papyrus_*.tei.xml`):
  `<handShift new>` (up to three hands a papyrus), `<unclear>`, `<supplied reason="lost">`, `<gap>`,
  `<del>`, `<add>` and `<choice><reg>/<orig>`. They are what `source.hand.*`, `source.campaign.*` and
  `source.sure.editorial-facts` are to be built against. They already found one defect: the TEI reader
  joins both sides of a `<choice>` into one word (`test_tei.py::TestAChoiceIsNotTwoWordsRunTogether`,
  strict xfail, #5130).

## Open questions

Most were ruled on 2026-09-19: see "Rulings of 2026-09-19" and "Still open" in
`source-model.md`.

## History

- **2026-11-30:** `source-survey.md` (survey of the field, 2026-09-19) was folded into the owner
  specs and removed. Held here, in "Prior art / best practices": the editorial standards, the
  transcription levels, the letterform model, authored mark sets, and the worked examples for
  glosses, campaigns, equal readings and written versus read.
- **2026-11-30:** the build note for slices 8 to 10 (readings, the cascade, orders and links) was
  folded into the owner specs and removed. Its slice 8 (readings on segments, which counts) is
  held here: `source.reading.set`, `source.reading.equal-alternatives` and
  `source.reading.follows-split-and-merge`.
- **2026-11-30:** the UX-wiring audit and the Inspector build note (both 2026-09-27) were folded
  into the owner specs and removed. Held here as `Built` notes: the app half of the Inspector's
  Text, Hands, and Certainty and Damage sections, and the letterform read inside Signs
  (`source.reading.chosen-is-worked-out`, `source.reading.written-read-pair`, `source.hand.*`,
  `source.sure.editorial-facts`, `source.letterform.chain`). The Inspector's rulings are in
  `segment-editor.md`.
