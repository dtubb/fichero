# Loove coverage in the recipe designer and recipe start — Design Spec (#8329)

> Milestone: loove-coverage
> Manual: TBD — part of "Choosing a reader": what the tokenizer coverage figure means and how it steers the choice.
>
> **Status: DRAFT 2026-12-22** (owner asked for it 2026-12-21: Andy Janco's Loove "needs a spec and to be brought into the
> recipe designer and recipe start"). Written from the code: `fichero-server/src/fichero_server/llm/script_coverage.py`,
> `llm/language_coverage.py`, `recipes/assemble.py` (`_rank_key`, `measured_on`, `Measurement`), `recipes/bakeoff.py`.
> Every behaviour is tagged **[GAP]**, **[BUILT]** or **[PARTIAL]**. No code in this step.
> Related: `recipe-designer.md` (the Loove bullet, `designer.filter.coverage-band`, `designer.filter.refuses-unwritable-characters`,
> #6052), `read-any-hand.md` (the bake-off), `languages-scripts-signs.md`, `models-chains-and-projects.md`.

Loove (github.com/apjanco/loove, Hugging Face Space `apjanco/loove`) scores how well each model's tokenizer covers each
language's characters, and how many tokens a language costs. Fichero already reads those published tables and serves them
as "language fit"; the recipe designer and recipe start do not use them yet.

## 1. What Loove measures, and what it does not

**Measures.**

- *Coverage*: for each language, its CLDR exemplar characters are classified against the model's tokenizer into four
  tiers: native token (weight 1.0), embedded in a merge (0.7), byte fallback (0.2), unreachable (0.0). The coverage score
  is the mean weight, 0 to 1 (`TIER_WEIGHTS`, `score_band`: 0.90 excellent, 0.75 good, 0.50 limited, below poor).
- *Fertility*: tokens per character (and per word) on UDHR text. High fertility means the language costs more tokens, so
  more money and more context per page.

**Limits (shown wherever the figure is shown).**

1. Coverage is necessary, not sufficient. A vision-language reader that cannot emit a letter will never write it; one that
   can has still to have seen the script in training. A good tier says "it can write these letters", never "it reads this
   hand well".
2. It is a fact about the tokenizer, not the model's vision, and says nothing of handwriting, damage or layout.
3. It is per modern language and exemplar set; historical orthography (long s, MUFI private-use, polytonic marks) can need
   characters the exemplars omit (`designer.filter.refuses-unwritable-characters`).
4. A closed model that publishes no tokenizer has no row: the answer is "unknown", never a guess
   (`coverage_for_model`: `coverage_score=None`, reason `tokenizer_unavailable`).

Today's code: **[BUILT]** `fetch_andy_coverage`, `_adapt_andy_entry` (`main.weighted_score` to `coverage_score`,
`tierN_count` to `tier_counts`, `fertility`), `ensure_coverage` (Loove first, our own tokenizer second, nothing third),
`ANDY_PROVENANCE = "apjanco/loove"`, `/language-fit` (`api/routes/ai/model_comparison.py`), the Settings matrix.

## 2. Data flow

### 2.1 Fetch and cache — [PARTIAL]

- Source: `ANDY_COVERAGE_BASE/<model>.json`, one file per model (`andy_coverage_filename`: `/` becomes `__`), about 5 MB.
- **Built:** the file is fetched per model, only the asked languages are kept, written into `default_coverage_dir()`
  (`FICHERO_LANGUAGE_COVERAGE_DIR` overrides) as `loove_derived_json`; a failed fetch returns None and the caller falls
  back; the in-process cache holds 4 documents.
- **Gap `loove.cache.versioned`:** the cache entry records the fetch date, the source URL and the file's content hash
  (Hugging Face commit sha when the response gives it); it is refreshed when older than 30 days and the network is
  allowed. A refresh that fails keeps the old entry and says its age.
- **Gap `loove.cache.offline`:** with no network, or the egress gate closed (`test_egress_gate_every_call_site.py`), the
  cached entry is used, labelled "from Loove, fetched <date>". No entry and no network: the band is "unknown". Never a
  heuristic number presented as a measurement.
- **Gap `loove.cache.whole-table-on-request`:** the designer needs a model across the project's languages; one fetch per
  model, all languages needed, not one fetch per language (`ensure_coverage` today asks for one code).
- The fetch is a call to an external host and goes through the egress gate; it sends only a model file name, never a
  project name, language list or page.

### 2.2 Language and script codes — [GAP] `loove.map.languages`

Loove keys its languages by its own code (the code of the row; each row also carries `script` as ISO 15924 and, when
known, `iso639_3`, `glottocode`, `is_historical`). The project's languages are ISO 639-3 and its scripts ISO 15924
(`languages-scripts-signs.md`).

- The match is by `iso639_3` first, the Loove key second; a project language with no row is "no Loove data for this
  language", never matched by a neighbouring language.
- A script is matched on the row's `script`. A language written in more than one script has one row per script when Loove
  lists them; otherwise the row's script is used and the other is "unknown".
- Script variants follow the recipe rule (`script-variants-match-their-parent`, #6733): Fraktur and Gaelic as Latin, Han
  variants apart.
- A project that names a script and no language still gets a figure: the script's exemplar set
  (`SCRIPT_EXEMPLARS`) classified by our own tokenizer path, labelled "ours, not Loove's".

### 2.3 Model ids — [GAP] `loove.map.models`

Loove names tokenizers by Hugging Face repo id; the catalogue (`Card`) names readers by card id, with `card.pin["hf"]` for
the weights' repo (`recipes/assemble.py`). The map is a reviewed table in the repository
(a `loove-models` YAML in the recipes seed folder): `card id` to `Loove model id`, one line each, with `same-tokenizer-as` where a
quantised or fine-tuned copy shares the base's tokenizer (named, not guessed from the name). A card with no line has no
band ("unknown"). Cloud models use the provider's id as Loove spells it (`normalized_model_id`). A Kraken reader has no
tokenizer: its fact is the codec against the glyph inventory (Step 2.3 of `recipe-designer.md`), a different source with
the same band words.

## 3. The recipe designer — [GAP]

When the person names the material's languages and scripts, every candidate reader shows, per language:

- the tier summary and band (`excellent · good · limited · poor · unknown`) as `Card.coverage` (the three-band slot in
  `designer.filter.coverage-band` is these five words reduced: covered = excellent or good, poor = limited or poor, unknown);
- the fertility as a plain cost line ("about 2.4 tokens per character; Latin text costs 0.3");
- the source and date ("Loove, fetched 2026-12-01").

**Warnings** (served by the engine as text, rendered by the app, never composed in Swift):

- **Byte fallback for the script** (`loove.designer.byte-fallback-warning`): when most of the script's exemplars are tier 2
  (tier 2 count over total above half): "This model cannot write <Script name> letters natively: it spells each one as raw
  bytes, so expect slow, costly and error-prone output. Source: Loove, <date>." Example: "This model cannot write Syriac
  letters natively."
- **Unreachable characters** (tier 3 above zero): "This model can never output <n> of the <script> letters (<the
  letters, at most ten>)." This is the refusal of `designer.filter.refuses-unwritable-characters` once the ground truth
  gives the actual character list.
- **Always, under any coverage figure:** "Coverage says what the model can write, not how well it reads your pages."
- Unknown: "No coverage figure for this model." with no band colour.

**Rule: coverage is a filter and a slot, not a score.** A byte-fallback or unreachable reader is not refused by the band
alone (the person may still choose it, and the warning stays on its row). A reader refused for `cannot-write-characters`
is refused on the person's own characters, not on Loove's exemplars. The band is a rank slot below "measured on your pages"
and below period and script fit (section 4).

## 4. Recipe start — [GAP]

`_rank_key` today puts, in order: a reader measured on the project's pages (`cer_measured_here`, in noise-band steps),
period, material, script made-for, language, the published CER (`measured_on` per script on the test corpus, else
`cer_published`), then installed, local, cost. Coverage is not in it. The rule to add:

1. **Measured beats coverage, always.** When the project has checked lines and a reader has been scored on them
   (`cer_measured_here`), the reader order is the measured order; Loove coverage is shown beside it and never reorders
   it. A reader with a good band and a worse measurement ranks below a reader with a limited band and a better one.
2. **No measurement on the project's pages, a measurement on the test corpus for the script** (`Card.measured`): that
   measurement ranks, ahead of coverage.
3. **Neither:** rank by coverage band (excellent, good, limited, poor, unknown), as a slot inside the script-made-for and
   language tier (between `_language_rank` and the published CER), then fertility (lower first) only as a tie-break
   inside a band. Unknown ranks after limited and before poor: no data is not evidence of failure, and is not
   evidence of success.
4. Coverage alone never ranks above a reader made for the project's script, and a benchmark row never lifts a reader past
   the filters (`recipe-designer.md`, section 8).

**Recorded why.** Each chosen reader keeps its reasons in the recipe, in the same list as the existing reasons
(`_choose` in `assemble.py`): `{basis: measured-on-your-pages | measured-on-test-corpus | loove-coverage | published,
cer, pages, coverage_band, coverage_source, fetched}`. The plan shows, for example: "chosen: measured 4.1% on 120 of
your lines (Loove coverage: good)" or "chosen on coverage only (Loove: good, fetched 2026-12-01); not yet measured on
your pages". A recipe re-read later still says which basis it had then.

## 5. Evidence: does coverage predict reading quality? — [GAP] `loove.evidence.coverage-vs-cer`

A table, regenerated from data, never a hand-typed claim: for each (reader, script) with a measured CER in the read-any-hand
bake-off (`Measurement`, the measured-defaults table) and a Loove band for that reader's tokenizer and a
language of that script: coverage score, band, fertility, measured CER, pages. Example row the owner named: Nanonets on
Syriac, 94% CER, set beside its tokenizer tier for Syriac.

- The report states the rank correlation (Spearman) between coverage score and CER over the rows, with the row count, and
  lists every disagreement: good coverage and bad CER (the reader can write it but cannot read it), poor coverage and good
  CER (a tokenizer that mis-tiers, or exemplars that mislead).
- With fewer than 10 rows it prints the rows and no coefficient.
- The finding feeds section 4: if the correlation is weak, coverage stays a last-resort slot; if strong, it earns a
  heavier slot. The slot is changed by a spec edit and a test, not by the report.

## 6. Tests (to write)

- `test_loove_cache_parse` in fichero-server/tests/unit/llm/: a recorded Loove file parses (`_adapt_andy_entry`: tiers,
  score, fertility); a file with no `main` is skipped; a stale entry is refreshed, a failed refresh keeps the old one with
  its age; offline uses the cached entry; no entry offline is "unknown".
- `test_loove_code_mapping` in fichero-server/tests/unit/llm/: `iso639_3` match; a language with no row is "no data"; a script variant matches its
  parent; a language in two scripts picks the asked script.
- `test_loove_model_map` in fichero-server/tests/unit/llm/: every card with a line resolves to a model id; a card without one is unknown; a
  `same-tokenizer-as` card takes the base's row; the table has no id Loove does not publish (checked against a recorded
  index).
- `test_loove_rank_rule` in fichero-server/tests/unit/recipes/: measured on the project's pages beats a better coverage
  band; no measurement ranks by band then fertility; unknown sits between limited and poor; coverage never lifts a reader
  past a script or period filter; the recorded reason names its basis.
- `test_loove_designer_warning` in fichero-server/tests/unit/llm/: byte-fallback text for Syriac names the script and the source date; unreachable
  text lists the letters; the "not how well it reads" line is on every figure; unknown has no band.
- `test_loove_evidence_table` in fichero-server/tests/unit/llm/: the table is built from `Measurement` rows and the cached Loove rows; under 10 rows
  no coefficient.
- Through the real routes (`/language-fit`, the recipe-designer candidates route), not only the helpers.

## 7. Build steps

1. **Cache.** Versioned fetch with date and hash, offline fallback, one fetch per model for all the project's languages
   (`loove.cache.*`). Extends `script_coverage.py` and `language_coverage.py`; no second cache.
2. **Maps.** a `loove-models` YAML in the recipes seed folder, the language/script mapper (`loove.map.*`), a check that every line names a
   real Loove file.
3. **`Card.coverage`.** The band set at discovery from the cache and the maps for the project's languages and scripts
   (`designer.filter.coverage-band`, #6052); Kraken codec band beside it.
4. **Designer rows and warnings.** Tier summary, fertility line, source and date, byte-fallback and unreachable warnings,
   served by the engine, rendered by the app (`loove.designer.*`).
5. **Rank rule and recorded why.** The coverage slot in `_rank_key`, the reason record in `_choose`, measured beats
   coverage (`loove.start.*`).
6. **Evidence report.** The coverage-versus-CER table from the bake-off data (`loove.evidence.coverage-vs-cer`).
7. **Manual page** "Choosing a reader", including the limits of section 1.
