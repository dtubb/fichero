# Knowledge — Every language for the knowledge steps — Technical Spec (#8183)

> Milestone: kg-all-languages
> Manual: TBD — part of "Names and statements": which languages the knowledge steps can read, how well, and why.
>
> **Status: DRAFT.** Written 2026-12-19 from the owner's words of that day: "french, latin, german, all languages is
> the goal. how do we get there? some are characters, scripts ... left to right, right to left ... it's as complex as
> the source model." Every behaviour below is design, tagged **[GAP]** with #8183.
>
> **Approved and open (#8183, after the second review of 2026-12-19).** Stage 1 and the measuring steps are approved
> for building as written. Open, and not built before the owner answers: the floors that make a language Supported
> (question 1; until then no language is Supported), the page count at which the check set takes over (question 2),
> offering a non-open model (question 3; until then measured by hand only), and the order of families (e) to (g)
> (question 4). The translation routes of section K of `kg/kg-entities-and-statements.md` wait for the review's Q1.

## Intent

The knowledge steps (tokens, entities, merge, statements, paragraph) should work for every language an archive holds,
not for English and Spanish with the rest as an afterthought. "Works" is a measured claim per language and per step,
shown to the person, never a hope.

This spec builds on two others and repeats neither:

- `source/languages-scripts-signs.md` owns how language, script, direction and signs are **recorded** (three facts,
  the cascade, the direction vocabulary, declared signs). This spec reads those records; it adds no field to a
  segment or a reading.
- `source/historical-text-normalization.md` owns what is **done** to text before the knowledge steps see it: the one
  fold, language detection (section E), cross-script name pairs (section C, Step 4.2) and transliteration
  (section G). This spec says where the knowledge steps call those, and what they must do on top.

What this spec owns: the language profile the knowledge steps read, the hard cases each step must survive, the
coverage matrix and its tiers, the models per tier, and the order in which languages are brought in.

## 1. The principle: language comes from data and models, never from code branches

The entities and statements steps are language-agnostic. No step holds an `if language == "es"` or a per-language
module. What differs between languages is carried by:

- **data**: the language profile (section 2), and the language tables;
- **models**: the base multilingual model every language gets, and the specialist a language earns (section 5).

The language tables stay where they are and keep their one job, the words a paragraph prints:
`fichero-server/src/fichero_server/knowledge/language_tables.py` loads
`fichero-server/src/fichero_server/resources/language_tables/` (today two files, a sample and not a list: any language is a data file, **#8479, `graph.lang.any-language-no-list` in `kg/generic-graph.md`**), as
`kg-paragraph-realisation.md` (`kg.para.table-is-data`) says. The profile does not hold printed words; the tables do
not hold segmentation or morphology.

What exists today that this principle keeps: the script of a text is found from its letters
(`script_of_text` in `fichero-server/src/fichero_server/llm/language_policy.py`), its direction is derived from its
script there, and whether a script divides words by spaces is a seed list
(`fichero-server/src/fichero_server/recipes/seed/scripts-without-word-spaces.txt`), all data, none branching on a
language. The spaCy steps (`fichero-server/src/fichero_server/knowledge/spacy_ner.py`,
`fichero-server/src/fichero_server/knowledge/spacy_svo.py`) are where a per-language model choice is made today; they
become one reader of the profile and the model table.

## 2. The language profile

One profile per language, resolved from data. Most of it is **derived** from tables the engine already ships; a small
seed file holds only what cannot be derived. The resolver extends `language_policy.py` (the one place language facts
are resolved); it is not a second resolver.

| Field | Values | Where it comes from |
|---|---|---|
| Language | ISO 639-3 code, with the BCP 47 tag the record uses (two letters where ISO 639-1 has them) and the Glottolog code | the record (`languages-scripts-signs.md`, "Three facts"); `fichero-server/src/fichero_server/recipes/seed/glottolog.txt.gz` |
| Script | ISO 15924; a language may list several (Japanese: Hani, Hira, Kana; Mongolian: Mong, Cyrl) | `fichero-server/src/fichero_server/recipes/seed/language-scripts.txt` (CLDR likely subtags) for the usual one; the seed file for the others |
| Direction | the recorded vocabulary: `ltr`, `rtl`, `ttb` (columns right to left, the owner's "ttb-rl"), `ttb-lr`, plus a `bidi` flag: the language's text routinely mixes directions (Arabic or Hebrew with digits and Latin words) | derived from the script (`_RTL_SCRIPTS`, `_COLUMNS_LEFT_TO_RIGHT_SCRIPTS` in `language_policy.py`); `bidi` set for every right-to-left script |
| Segmentation | `whitespace`; `none` (zh, ja, th, bo, my, km, lo); `clitics` (whitespace words that carry attached articles, prepositions or pronouns: ar, he, fa in part) | `none` from `scripts-without-word-spaces.txt`; `clitics` from the seed file |
| Morphology | `isolating`, `fusional`, `agglutinative`, `polysynthetic` | the seed file, filled from Grambank (CC BY 4.0) where it has the language; a value with no source is left unset, never guessed |
| Historical variants | named variants with their own tag and date range: Latin (classical, medieval, early modern), Old Spanish, Early Modern Spanish, Middle French, Early Modern German, Old Church Slavonic, Classical Chinese, Classical Nahuatl | BCP 47 where it has a code (`la`, `osp`, `frm`, `cu`, `lzh`, `nci`), otherwise a variant subtag; the seed file |
| Mixed with | the languages its documents usually embed, with the usual direction of embedding: Latin inside Spanish (formulae, legal phrases), Nahuatl or Quechua inside colonial Spanish (names, terms, whole testimonies), Arabic inside Spanish (aljamiado, written in Arabic script) | the seed file; a project can add its own |
| Tier | Supported, Measured or Unknown, per step | computed from the coverage matrix (section 4), never typed |

The seed file is one YAML file beside `language-scripts.txt`, `language-profiles.yaml`, holding only the
non-derived fields (extra scripts, clitics, morphology, variants and mixing). A language absent from it still has a
profile: language, script, direction and segmentation all derive, and the rest is unset.

A document that mixes languages is not given one profile. The language cascade already lets a gloss or a passage carry
its own language (`languages-scripts-signs.md`, "It cascades"); the knowledge steps read each span's resolved
language and use that span's profile and model. Where nothing is recorded below the document, the profile's "Mixed
with" list names which languages the detector (`historical-text-normalization.md`, section E) is asked to look for
inside a span, so a Latin formula in a Spanish deed is found and tagged as Latin, not read as broken Spanish.

## 3. The hard cases, and what the pipeline must do

| Case | Languages | What each step must do |
|---|---|---|
| No spaces between words | zh, ja, th, bo, my, km, lo; Classical Chinese | Tokens: a word segmenter from the base model (Stanza and Trankit segment zh, ja, th; spaCy's ja and zh pipelines; for bo and my the base LLM until a segmenter is measured). Every span stored downstream is a character offset into the reading's text, never a word index. A word error rate is not reported for these (already so for reading, `scripts-without-word-spaces.txt`); the bench scores by character span. |
| Right to left and bidi | ar, he, fa, ur, syr; any line mixing them with digits or Latin | Offsets are in logical (reading) order, as the stored text already is (`source.dir.logical-order-stored`). No step reverses, reshapes or reorders text; display order is the Reader's job alone. A span is valid when its characters, read in logical order, are the name; a test feeds a line with a Latin date inside Arabic and checks the entity's offsets against the logical string. |
| Vertical text | ja, zh, ko in `ttb`; mn, mnc in `ttb-lr` (landed, #5173) | Nothing in the knowledge steps depends on layout: they read the reading's text in reading order, which the segments already give (columns in the segments' order, not the boxes'). The step checks only that a vertical page's reading order came from the segment order. |
| Abjads without vowels | ar, he, fa, syr, unvocalised | The same name written with and without vowel points, or with different matres lectionis, must meet in merge. The one fold (`historical-text-normalization.md`, Step 2.1) gains the strip of vowel points and cantillation as data per script; merge compares folded forms. The entity keeps the form as written. |
| Agglutinative and polysynthetic words | tr, fi, hu, eu, qu (agglutinative); nah (polysynthetic) | An entity may be part of a word: a place name with a case suffix (Quechua `Cuzcopi`, "in Cuzco"), a Nahuatl place name with its locative (`-tlan`, `-co`). Entities are character spans that may start or end inside a whitespace word; merge compares the lemma the base model gives, and keeps the inflected form as a mention. Statements read the verb's person and object markers from the base model's morphological features, never from a suffix list in code. |
| Clitics | ar, he; Romance contractions (es `del`, pt `no`, it `nella`) | Tokens splits clitics with the base model's multi-word-token expansion (UD's MWT, which Stanza and Trankit predict), so `وبالقاهرة` gives conjunction, preposition and the place. Offsets still point into the original word. |
| Historical spelling and OCR noise | every historical variant; HTR output | The knowledge steps read the normalised form where one exists (the fold and the normalisation representation, `historical-text-normalization.md`, section A) and point back to the diplomatic text for the mention's offsets. The bench scores each language twice where data allows, clean and noisy (HIPE for the noisy case), as the names bake-off already does for clean and HTR text (`kg.compare.names-candidates-on-the-check-set`). |
| Name variants across scripts | any name met in two scripts: Greek and Latin, Cyrillic and Latin, Arabic and Latin (aljamiado), Mongolian and Cyrillic | Merge uses a romanised key as one signal among several (**`graph.identity.candidates-from-evidence` in `kg/generic-graph.md`, #8479**) to propose a pair, and only proposes: a cross-script pair is never merged without review. The key and the pairs are `histnorm.entities.cross-script-candidates` (#3323, #3313), which this spec consumes and does not redefine. |

## 4. The coverage matrix

A table of language × step × score. The steps are the five knowledge steps: tokens, entities, merge, statements,
paragraph. Each cell holds the score from the knowledge bench (kg-bench-1 and kg-bench-2, the bench runs this spec's
measuring steps produce; no spec or code of that name exists in the tree on 2026-12-19), with the dataset, its
version, the model and the date.

| Step | Public datasets the bench draws on | Score |
|---|---|---|
| Tokens | Universal Dependencies (UD 2.15: 147 treebanks, 78 languages for UDPipe 2's models), including the historical treebanks (Latin ITTB, PROIEL, Perseus, LLCT, UDante; Old French; Ancient Greek; Old Church Slavonic; Classical Chinese; Nahuatl and Mbyá Guaraní) | words F1, lemma accuracy, UPOS accuracy |
| Entities | WikiANN (silver labels, 176 languages in the common split), MultiCoNER II (12 languages: bn, de, en, es, fa, fr, hi, it, pt, sv, uk, zh), HIPE-2022 (historical newspapers and commentaries: de, en, fr, fi, sv) | span F1 per type, strict |
| Merge | CorefUD (about 15 languages, including Ancient Greek, Old Church Slavonic and Ancient Hebrew); the project's own confirmed merges | CoNLL F1 on CorefUD; precision of proposed merges on the check set |
| Statements | SMiLER (14 languages), RED-FM (7: ar, de, en, es, fr, it, zh) | relation F1 |
| Paragraph | no public dataset; the project's check set, read through the language's table | the paragraph checks of `kg-paragraph-realisation.md`; a language with no table is Unknown here by definition |

**Tiers.** A language is **Supported** when every step has a score at or above that step's floor; **Measured** when
at least one step has a score; **Unknown** otherwise. The floors are the owner's (question 1); until ruled, the
matrix shows scores and no language is Supported. A historical variant is its own row: Latin being Measured says
nothing about medieval Latin until medieval Latin is scored.

Public benchmarks measure modern, clean text. A language's tier is computed from them only until the project's own
check set (`fichero-server/src/fichero_server/knowledge/check_set.py`) has enough confirmed pages in that language;
then the check set's score is shown beside it and is the one the floor is judged on.

**The app shows the tier per language**, with the step that holds it back: "Latin: Measured (statements unknown)". Where
a language is picked or shown for the knowledge steps, its tier is shown beside it, and the matrix itself is a
read-only table in the Models and Cluster window, next to each step's measured models.

## 5. Models per tier

Every language gets a **multilingual base**; a language whose scores call for it gets a **specialist**, fine-tuned on
the person's corrections or distilled from a stronger teacher, in the one loop the master plan's section 0.2
describes (direction 1: every step with a specialised model; direction 2: fine-tune and distil are different). A
specialist replaces the base for a language and step only when it beats the base on that cell, through the same
Use This and Undo.

The survey for the base (figures from each project's own pages on 2026-12-19; recheck when Step 1.4 runs):

| Model | Languages | Licence | Runs on a Mac | Notes |
|---|---|---|---|---|
| Stanza | 80, from UD treebanks; NER for far fewer (its Available Models page lists them) | Apache 2.0 (code); each model inherits its treebank's terms | yes, PyTorch on CPU or MPS | tokens with MWT, lemma, features, parse; historical treebanks included |
| UDPipe 2 | 78 languages, 147 treebanks (UD 2.15 models) | code MPL 2.0; models CC BY-NC-SA | yes, TensorFlow on CPU | not open under `OPEN_LICENCES` (`fichero-server/src/fichero_server/recipes/cards.py`): measured by hand as a reference, never bundled or offered, as the names bake-off rules for non-open candidates |
| Trankit | 56 | Apache 2.0 | yes, PyTorch; XLM-R base is about 1 GB in memory | tokens, MWT, lemma, parse, NER for a few languages; check its maintenance before depending on it |
| spaCy | trained pipelines for about 25 languages; `xx_ent_wiki_sm` (multilingual NER, WikiNER) and `xx_sent_ud_sm`; tokeniser rules for many more | MIT (code); each pipeline states its own licence | yes; already a dependency (`spacy_ner.py`) | the fastest; no zh or ja segmentation without their pipelines' extra packages |
| A small multilingual LLM: Qwen3 (0.6B to 8B) or Gemma 3 (1B to 27B) | Qwen3's card claims 119 languages and dialects; Gemma 3's over 140 | Qwen3 Apache 2.0; Gemma under Google's Gemma terms (not in `OPEN_LICENCES`) | yes, MLX (the engine already runs MLX models) | the fallback base for a language no tagger covers (bo, my, syr, nah, qu, gn), and the teacher for distilling a small tagger; a zero-shot NER model (GLiNER, named in the names bake-off) is measured beside it |

The order of preference per cell is data, not code: a table of language × step → model, filled from the matrix, with
the base model as the row every language has.

## 6. The order: by script family, steady and systematic

One script family at a time, not one language at a time: the hard case a family brings (no spaces, right to left,
clitics) is solved once for the family, then each language in it is a measuring step. Each step below is a builder step
of about one day.

| Family | Languages | Datasets | What the family adds |
|---|---|---|---|
| (a) Latin script, left to right | es, la, fr, de, pt, it, en, ca, nl; with historical variants (medieval Latin, Old Spanish, Middle French, Early Modern German) | UD (all), WikiANN (all), MultiCoNER II (de, en, es, fr, it, pt), HIPE-2022 (de, en, fr), CorefUD (ca, de, en, es, fr), SMiLER and RED-FM (de, en, es, fr, it) | the profile, the matrix, the tier in the app; historical spelling; Latin inside Spanish |
| (b) Greek and Cyrillic | el, grc, ru, uk, bg, cu | UD, WikiANN, MultiCoNER II (uk), CorefUD (grc, cu, ru) | merge across scripts through the romanised key |
| (c) Right-to-left abjads | ar, he, fa, syr | UD (ar, he, fa), WikiANN, MultiCoNER II (fa), RED-FM (ar), CorefUD (hbo) | logical-order offsets checked; clitics; unvocalised forms |
| (d) No spaces | zh, ja, th, bo; Classical Chinese | UD (zh, ja, th, lzh), WikiANN, MultiCoNER II (zh), RED-FM (zh) | word segmentation; character-span scoring |
| (e) Indic abugidas | hi, bn, ta, sa | UD, WikiANN, MultiCoNER II (bn, hi) | conjuncts and the fold for them |
| (f) Vertical | mn (traditional script and Cyrillic) | WikiANN (Cyrillic only); the project's check set | `ttb-lr` reading order into the steps; Mongolian-Cyrillic merge |
| (g) Low-resource and Indigenous languages in the archives | nah, qu, gn | UD (Nahuatl, Mbyá Guaraní), WikiANN (each has a Wikipedia); the project's check set first | polysynthetic and agglutinative spans; Nahuatl and Quechua inside colonial Spanish; the LLM base |

## What the person sees

- **Where it opens.** The Models and Cluster window gains a Languages table: one row per language the project holds
  (from the language cascade), one column per knowledge step, each cell the tier word and the score with its dataset.
  The same tier word sits beside a language wherever the app shows a language for the knowledge steps (the Inspector's
  Language & Script section, Set Up's language rows).
- **Empty.** A project with no language recorded or detected shows the table's one line: "No languages found in this
  project yet." A language with no score in any step shows "Unknown" in every cell, never a blank.
- **Loading.** While the bench runs for a language, its cells say "Measuring…" with the step's progress; the earlier
  score stays visible beside it until the new one lands.
- **Error.** A bench run that fails leaves the earlier score and shows the error in words on the cell ("WikiANN could
  not be downloaded: no network"), with Retry; a failed run never turns a Measured cell into Unknown.
- **Acceptance.** A project holding Spanish and Latin text, with Spanish scored for every step and Latin for tokens
  only, shows Spanish with its scores and Latin as "Measured (entities, merge, statements, paragraph unknown)", both in
  the Languages table and beside Latin in the Inspector.

## Behaviours

- `kg.lang.no-language-branch` — **[GAP]** (#8183) the tokens, entities, merge and statements steps hold no comparison
  of a language code against a literal; a guard lists such comparisons under the knowledge and names code and fails on
  a new one. Acceptance: a fixture line `if lang == "es":` in a knowledge module fails the guard with its file and line.
- `kg.lang.profile-resolved` — **[GAP]** (#8183) a language's profile is resolved by the one language resolver from the
  shipped seed tables plus the profile seed file. Acceptance: `es` gives Latn, ltr, whitespace, fusional; `ar` gives
  Arab, rtl with bidi, clitics; `th` gives Thai, ltr, none; a tag absent from the seed file still gives its script,
  direction and segmentation, and leaves morphology unset.
- `kg.lang.profile-variants-and-mixing` — **[GAP]** (#8183) a profile lists its historical variants and the languages
  its documents embed, and the detector is asked for those inside a span with no recorded language. Acceptance: a
  Spanish deed fixture with a Latin formula gets the formula's span tagged `la`, and the entities step reads that span
  with the Latin model.
- `kg.lang.offsets-in-logical-order` — **[GAP]** (#8183) every span the knowledge steps store is a character offset
  into the reading's text in logical order. Acceptance: an Arabic line with a Latin-digit date and a Hebrew line with
  a Latin name each give spans whose sliced text equals the entity's text.
- `kg.lang.tokens-without-spaces` — **[GAP]** (#8183) for a span whose profile says `none`, the tokens step uses the
  base model's word segmenter and the bench scores by character span. Acceptance: a Chinese and a Thai fixture give
  tokens that are not whitespace splits, and the bench reports no word error rate for them.
- `kg.lang.clitics-split` — **[GAP]** (#8183) for a span whose profile says `clitics`, multi-word tokens are expanded
  and each part keeps offsets into the original word. Acceptance: an Arabic word of conjunction, preposition and place
  gives a place entity whose offsets cover only the place.
- `kg.lang.unvocalised-forms-meet` — **[GAP]** (#8183) merge compares names with vowel points stripped by the one fold,
  driven by per-script data. Acceptance: a Hebrew name pointed and unpointed are proposed as one entity, and each
  mention keeps its written form.
- `kg.lang.spans-inside-words` — **[GAP]** (#8183; reconciled with `etp.extract.grounding-is-a-verbatim-slice-with-offsets` by `graph.ground.span-inside-a-word` in `kg/generic-graph.md`, #8479) an entity span may start or end inside a whitespace word, and merge
  compares lemmas. Acceptance: a Quechua fixture with `Cuzcopi` and `Cuzco` gives one place with two mentions.
- `kg.lang.indic-marks-are-kept` — **[GAP]** (#8183) matching keys for merge and dedupe never strip a mark that
  changes a word in its script: Indic vowel signs, nukta, virama, and the zero-width joiner and non-joiner that
  choose a conjunct's form. Today `fichero-server/src/fichero_server/knowledge/dedupe.py` strips combining characters
  and drops marks through a word-character filter, and
  `fichero-server/src/fichero_server/knowledge/language_tables.py` strips combining characters on its own; both move
  to the one fold (`historical-text-normalization.md`), whose strip list is per script and data, and which returns a
  map back to raw offsets. Canonical stored text is never changed; only the matching key is. Acceptance: Devanagari
  pairs that differ only by a vowel sign, by a nukta, by a virama, by a conjunct written with and without a joiner,
  each give two keys, not one; a pair that differs only by a Latin accent still meets. *Test:*
  test_indic_marks_are_kept.py.
- `kg.lang.language-tag-resolved` — **[GAP]** (#8183) a language is resolved from a BCP 47 tag through one lookup in
  `language_policy.py`: a two-letter or three-letter code (ISO 639-1, 639-3, and historic codes such as `osp`,
  `frm`, `lzh`) gives the same profile; region and script subtags are kept, and a script subtag picks the script
  (`mn-Mong` and `mn-Cyrl` stay two profiles of one language); a private-use tag (`qaa` to `qtz`, `x-`) keeps its
  tag and has an unset profile beyond what its text's script gives; `und` means not yet known and is detected per
  span; `zxx` means no linguistic content and the knowledge steps skip it; a mixed span carries each run's tag. A
  language name is never cut to a code: `fichero-server/src/fichero_server/workflows/tools/extractors.py` makes a
  code from a language name's first two letters today ("German" becomes "ge"), and resolves the name through the
  language table instead. An unknown script falls back to the Unicode Script property of the text's letters, not
  to a guess from character names (`script_of_text` reads Unicode names today). Japanese script runs (Han, Hiragana,
  Katakana) are script facts of one language and never three languages. Acceptance: "German" gives `de`, "Greek"
  `el`, "Georgian" `ka`; `deu` and `de` give one profile; `mn-Mong` and `mn-Cyrl` keep their scripts; `zxx` is
  skipped; a Japanese line of kanji and kana is one `ja` span with three script runs. *Test:*
  test_language_tag_resolved.py.
- `kg.lang.display-and-segmentation-tested` — **[GAP]** (#8183) logical order is necessary, not sufficient: the
  paragraph and every web pane isolate inserted words by direction (first-strong isolates), and take their language
  and direction from their content, not from a constant (the knowledge web pane sets English in
  `fichero/fichero/Views/Reader/Knowledge/DocumentKGWebPane+Route.swift` today). Offsets never cut a grapheme
  cluster. An expanded contraction or clitic (es `del`, ar conjunction and preposition) may share one source span
  among its generated tokens; a generated token's text is marked as generated and is never evidence, and its anchor
  is the shared span of the word it came from. Acceptance: one fixture set (a right-to-left line with Latin digits
  and punctuation, a supplementary Han character, a decomposed accent, a contraction) gives the same spans in the
  engine and the app, renders with isolates in the web pane, and `del` gives two tokens with one shared span.
  *Test:* test_language_display_and_segmentation.py; LanguageDisplayTests.swift.
- `kg.lang.matrix-scored` — **[PARTIAL]** (#8183; extended across languages and genres by `graph.measure.cross-language-and-genre` in `kg/generic-graph.md`, #8479) the bench writes one cell per language, step and dataset, with the model,
  the dataset version and the date. Acceptance: a run over two languages and two steps leaves four cells, each with
  those four facts. **Built (#8183):** `knowledge/bench` (`python -m fichero_server.knowledge.bench`) scores UD and WikiANN in five languages and appends one history row per date, sha, dataset, language, step and metric. **Built (#8183):** a committed colonial-Spanish gold set (`colonial-entities`, `colonial-statements`: 28 pages and 5 OCR variants of Bernal Díaz) with a nightly ratchet on its baseline (`test_bench_colonial.py`); scores in `docs/contributor_manual/reports/bench-scores.md`. **Not built:** the model and the dataset version are not in the row; the other datasets; the tier computed from the cells.
- `kg.lang.tier-computed` — **[GAP]** (#8183) a language's tier per step is computed from the matrix and the floors,
  and the check set's score replaces the public one once the check set has enough pages. Acceptance: with floors set,
  a language with every step over gives Supported, one with one score gives Measured, one with none gives Unknown.
- `kg.lang.tier-shown` — **[GAP]** (#8183) the app shows each language's tier and the step that holds it back, wherever
  a language is shown for the knowledge steps, and the matrix in the Models and Cluster window. Acceptance: a project
  with Latin Measured shows "Measured (statements unknown)" beside Latin.
- `kg.lang.base-for-every-language` — **[GAP]** (#8183) every language has a base model per step from the model table;
  one with no tagger gets the local LLM. Acceptance: asking the table for `nah` entities answers the LLM base, with
  its licence and where it runs.
- `kg.lang.measured-latin-script` — **[GAP]** (#8183) family (a) has scores for every step it has data for.
- `kg.lang.measured-greek-cyrillic` — **[GAP]** (#8183) family (b) has scores for every step it has data for.
- `kg.lang.measured-rtl-abjads` — **[GAP]** (#8183) family (c) has scores for every step it has data for.
- `kg.lang.measured-no-space` — **[GAP]** (#8183) family (d) has scores for every step it has data for.
- `kg.lang.measured-indic` — **[GAP]** (#8183) family (e) has scores for every step it has data for.
- `kg.lang.measured-vertical` — **[GAP]** (#8183) family (f) has scores for every step it has data for.
- `kg.lang.measured-archive-languages` — **[GAP]** (#8183) family (g) has scores for every step it has data for, the
  project's check set first.

## Build order

### Stage 1 — The profile, the matrix, the tier (with family a)

#### Step 1.1 — The language profile, resolved from data
- Behaviours: `kg.lang.profile-resolved`, `kg.lang.no-language-branch`, `kg.lang.language-tag-resolved`
- Tests: test_language_profile.py, test_language_tag_resolved.py (to write, in the engine's knowledge unit tests)
- Size: S

#### Step 1.2 — The bench writes the matrix (es and en first)
- Behaviours: `kg.lang.matrix-scored`
- Tests: test_language_matrix.py (to write, in the engine's knowledge unit tests)
- Size: M

#### Step 1.3 — The tier computed and shown
- Behaviours: `kg.lang.tier-computed`, `kg.lang.tier-shown`
- Tests: test_language_tier.py (to write, in the engine's knowledge unit tests)
- Size: M

#### Step 1.4 — The base model for every language
- Behaviours: `kg.lang.base-for-every-language`
- Tests: test_language_models.py (to write, in the engine's knowledge unit tests)
- Size: S

#### Step 1.5 — Family (a): la, fr, de, pt, it, ca, nl measured, historical variants as their own rows
- Behaviours: `kg.lang.measured-latin-script`
- Tests: test_language_matrix.py (to write, in the engine's knowledge unit tests)
- Size: M

#### Step 1.6 — Latin inside Spanish: variants and mixed spans
- Behaviours: `kg.lang.profile-variants-and-mixing`
- Tests: test_language_mixed_spans.py (to write, in the engine's knowledge unit tests)
- Size: M

### Stage 2 — Greek and Cyrillic

#### Step 2.1 — Family (b) measured; cross-script pairs read from `histnorm.entities.cross-script-candidates`
- Behaviours: `kg.lang.measured-greek-cyrillic`
- Tests: test_language_matrix.py (to write, in the engine's knowledge unit tests)
- Depends on: 1.5
- Size: M

### Stage 3 — Right-to-left abjads

#### Step 3.1 — Offsets in logical order, checked on ar and he
- Behaviours: `kg.lang.offsets-in-logical-order`, `kg.lang.display-and-segmentation-tested`
- Tests: test_language_offsets.py, test_language_display_and_segmentation.py, LanguageDisplayTests.swift (to write: the Python ones in the engine's knowledge unit tests, the Swift one in the app's)
- Depends on: 1.4
- Size: S

#### Step 3.2 — Clitics split, and unvocalised forms meet
- Behaviours: `kg.lang.clitics-split`, `kg.lang.unvocalised-forms-meet`
- Tests: test_language_abjads.py (to write, in the engine's knowledge unit tests)
- Size: M

#### Step 3.3 — Family (c) measured: ar, he, fa, syr
- Behaviours: `kg.lang.measured-rtl-abjads`
- Tests: test_language_matrix.py (to write, in the engine's knowledge unit tests)
- Size: M

### Stage 4 — No spaces

#### Step 4.1 — Tokens without spaces, scored by character span
- Behaviours: `kg.lang.tokens-without-spaces`
- Tests: test_language_segmentation.py (to write, in the engine's knowledge unit tests)
- Depends on: 1.4
- Size: M

#### Step 4.2 — Family (d) measured: zh, ja, th, bo, Classical Chinese
- Behaviours: `kg.lang.measured-no-space`
- Tests: test_language_matrix.py (to write, in the engine's knowledge unit tests)
- Size: M

### Stage 5 — Indic abugidas

#### Step 5.1 — Family (e) measured: hi, bn, ta, sa
- Behaviours: `kg.lang.indic-marks-are-kept`, `kg.lang.measured-indic`
- Tests: test_indic_marks_are_kept.py, test_language_matrix.py (to write, in the engine's knowledge unit tests)
- Depends on: 1.5
- Size: M

### Stage 6 — Vertical

#### Step 6.1 — Family (f) measured: mn in both scripts
- Behaviours: `kg.lang.measured-vertical`
- Tests: test_language_matrix.py (to write, in the engine's knowledge unit tests)
- Depends on: 2.1
- Size: M

### Stage 7 — The archives' low-resource and Indigenous languages

#### Step 7.1 — Spans inside words
- Behaviours: `kg.lang.spans-inside-words`
- Tests: test_language_spans_inside_words.py (to write, in the engine's knowledge unit tests)
- Depends on: 1.4
- Size: M

#### Step 7.2 — Family (g) measured: nah, qu, gn, the check set first
- Behaviours: `kg.lang.measured-archive-languages`
- Tests: test_language_matrix.py (to write, in the engine's knowledge unit tests)
- Size: M

Specialists (section 5) are not steps here: each is a fine-tune or distil run in the per-step loop of the master plan's
section 0.2, started when a cell's score is below its floor and the base cannot reach it.

## Decisions

- 2026-12-19 owner: Every language is handled generically, from the source model's language registry. (moved from the master plan of 2026-11-28, §0.3 (6), #8514)
- 2026-12-19 owner (#8183): Entities and statements are scored per language, not once: each language gets a profile, a cell per step in a coverage matrix scored by the knowledge bench, a tier (Supported, Measured, Unknown), a multilingual base model and a specialist per language where its scores call for one, brought in by script family. (moved from the master plan of 2026-11-28, §4.7.1, #8514)

## Open questions for the owner

1. **The floors.** What score must each step reach for a language to be Supported? A starting proposal: tokens words
   F1 0.95, entities span F1 0.70, merge precision 0.90 on the check set, statements F1 0.50, paragraph passing its
   checks; or one floor per step for every language, raised later.
2. **How many confirmed pages make the check set's score replace the public one** for a language (a proposal: 50 pages
   with confirmed names)?
3. **Non-open models as the base.** UDPipe 2's models (CC BY-NC-SA) and Gemma (Gemma terms) are not in
   `OPEN_LICENCES`. Measured by hand only, as the names bake-off rules, or offered with their licence shown?
4. **Families (e) and (f) before (g)?** The archives' Nahuatl, Quechua and Guaraní may matter more to the projects than
   Hindi or Mongolian; the order above follows the owner's list.
5. **The paragraph for a new language.** Each new language table (`fr`, `de`, `la`, ...) is hand-written words for
   printing; written by a contributor per language, or drafted by a model and checked?
