# The test corpus

Status: DRAFT 2026-12-21 (the owner asked for it; for independent review). Step 1 (this spec, `set.schema.json`, `fichero-server/tests/corpus_index.py`) is built.
Issue: #8327. Related: read any hand (#8302, #8317), source model and import/export (#8318), recipes per language (#8323), Source view (#8325).

## 1. What it is for

The test corpus is the input to Fichero's test harness, the harness that also shows Fichero in use. Each set is real material with ground truth, used to test:

1. **Import:** every format and tool variant comes in without loss (PAGE, ALTO, hOCR, TEI, line image + text, Tesseract box, YOLO labels, IIIF).
2. **The source model:** pages, regions, lines, words, reading order, language, script, direction and their inheritance are stored as the file says.
3. **Export and round trip:** what goes out matches what came in (#8318), in each format.
4. **Readers:** Kraken, open and closed models, scored per set against ground truth (character error rate, capped per line).
5. **The app:** each view shows the set correctly (direction, reading order, wrong-script flags), checked by screenshot.
6. **Training:** checked lines train specialised models per script and hand; held-out sets measure them.

It is also how we find what to add: the index (section 4) shows the gaps.

## 2. Where it lives

- The working copy: `/Volumes/Fichero Lab/Test Corpus/` on the iMac (the Lab disk). The owner's copy: `Fichero Sources/Fichero Test Corpus` on Files. Not in the repository: most sets are large and some are licensed for research only.
- The repository keeps only: this spec, the set schema, the index tool and its tests, and the small synthetic and CC0 sets that are fixtures already.

## 3. One folder per set, described like a recipe

Each set is one folder (a set often mixes languages, scripts and hands, so folders by language would split it). Its name is readable: `<Language> - <what it is> (<format notes>)`.

Each folder has a `set.yaml` that uses the **same keys as recipes** (`fichero-server/src/fichero_server/recipes/seed/review-profiles/*.yaml`, `suits:`: `languages`, `scripts`, `material`, `period`), so a set can be matched to the recipe that should read it, and a recipe can be tested on the sets it suits:

```yaml
id: es-popayan-bills-1701          # stable, lowercase
title: Spanish - Popayán bills of sale, 1701-1705
suits:
  languages: [es, la]              # ISO 639 (639-3 when there is no 639-1)
  scripts: [Latn]                  # ISO 15924
  material: [handwriting]          # handwriting | print | typescript | text (`MATERIALS` in recipes/assemble.py; a mixed set lists several)
  period: [1701, 1705]             # years
  hands: [procesal]                # ids from `HANDS` in recipes/hands.py, when known
layout:
  direction: [ltr]                 # ltr | rtl | ttb | btt | mixed
  line_order: [ttb]                # columns: rtl (Chinese) or ltr (Mongolian)
  features: [marginalia, tables, several-hands, interlinear, rotated, columns, illumination, damage]
kind: [notarial]                   # what the documents are: manuscript, register, letters, book, newspaper, form, inscription...
ground_truth:
  level: line                      # page | region | line | word | glyph | layout-only | none
  formats: [pagexml]               # pagexml | alto2 | alto4 | hocr | tei | gt-txt | tesseract-box | yolo | iiif
  tool: Transkribus                # what made it
  checked: true                    # checked by a person (true) or machine output (false: closed-unchecked etc.)
  transcription: diplomatic        # diplomatic | normalised | expanded | mixed
pages: 120
lines: 3400
source:
  name: ...
  url: ...
  citation: ...
licence: CC-BY-4.0                 # SPDX, or research-only, or owner-private
use: [test, train]                 # test | train | publish (screenshots): what the licence allows
split: test                        # test | train | dev | none: held-out sets stay held out
added: 2026-12-21
findings:                          # what this set has shown (issue numbers)
  - "#8321 imported page took the project's language"
```

`README.md` stays for people; `set.yaml` is for the harness. Owner sources (`licence: owner-private`) are never published, never fixtures, never uploaded.

## 4. The index, generated

A tool (`fichero-server/tests/corpus_index.py <corpus>`) reads every `set.yaml`, checks it against `set.schema.json` (beside this spec) and the ISO 15924 codes it knows, and the licence rules (section 6), and writes:

- `INDEX.md`: one table of all sets, and counts by language, script, material, period, direction, ground-truth level and format.
- `GAPS.md`: the targets in section 5 that no set meets yet.
- `by/` views as symbolic links, never copies: `by/script/Arab/`, `by/language/la/`, `by/material/print/`, `by/direction/rtl/`, `by/format/alto4/`, `by/period/1600-1699/` (one per century the set's years touch). One set appears under each value it has. So "organised by language and by script" both hold without moving folders.

The harness takes a filter, not a path list: `--script Syrc`, `--material print`, `--direction ttb`, `--use train`.

## 5. Coverage targets

A target is met when at least one set with checked ground truth covers it. Short form (the full list, with sources, is in `COVERAGE.md` and the reviews):

- **Material:** handwriting, **early print (incunabula and 16th-18th century books)**, newspapers, typescript, printed forms filled by hand, inscriptions.
- **Scripts:** every script of section 2 of `COVERAGE.md`, plus Cyrillic (Old Russian, Church Slavonic, pre-1918 print), Georgian, Ethiopic, Coptic, Glagolitic, Mongolian, Korean, Vietnamese Nôm, Southeast Asian and Indic scripts, runes, cuneiform (transliteration ground truth), Egyptian (hieroglyphic and hieratic), Linear B, Maya.
- **Directions and layouts:** rtl, vertical with columns right to left (Chinese) and left to right (Mongolian), bottom to top, boustrophedon, mixed directions on one page, interlinear, marginal, rotated, columns, tables.
- **Kinds:** one long document (1,000+ pages) for speed and memory, very large images, faded and damaged pages, a multi-page PDF, a born-digital PDF with a text layer, a IIIF manifest.
- **Formats:** each of section 1, item 1, from at least two tools (Transkribus, eScriptorium, Kraken, Tesseract, ABBYY).

### Early printed books (owner 2026-12-21: "we are all HTR, not books, why not old books as well")

Print is where readers are good and imports are large; it tests speed, layout (columns, headers, catchwords, signatures, marginal notes, woodcuts) and old type (Fraktur, blackletter, long s, ligatures, Greek and Hebrew type, Arabic lithography, Chinese woodblock). Candidate open sets (check each before use):

- GT4HistOCR: German and Latin early print, 15th-19th c., line images + text, CC-BY 4.0 (Zenodo).
- OCR-D ground truth: German early print, PAGE XML, CC-BY (GitHub, OCR-D/gt_structure_*).
- Incunabula Reichenau, CREMMA Early Modern Books, FoNDUE chapbooks, old Greek print (HTR-United, CC-BY / CC-BY-SA).
- Swedish Fraktur (Riksarkivet), pre-1918 Russian print in the old orthography (MIT).
- Arabic print and lithographs: source to find (OpenITI / KITAB OCR ground truth).
- Chinese woodblock and Japanese print: the Genji set; more to find.

## 6. Rules

1. Originals are never changed: every set is read-only; the harness works on copies in libraries under `Fichero Lab/Libraries/`.
2. One library per purpose (corpus, formats, owner collections, scale, languages); a harness run names its library.
3. Unchecked machine output (open or closed models) may be a test reference, labelled `checked: false`, scored apart, never trained on until checked.
4. A set's licence decides `use`: research-only sets are test only; owner sets are never published.
5. Every finding on a set becomes an issue with a test, and is listed in the set's `findings`.
6. A new set needs `set.yaml` before the harness will read it; the index tool fails on a set without one, and writes nothing until every set passes.
7. A set with `use: train` has `checked: true`; an `owner-private` set never lists `publish`; a `research-only` set is `use: [test]` only. The index tool fails on a set that breaks one.

## 7. Steps

1. [OK] This spec in `docs/contributor_manual/specs/testing/test-corpus.md`, the schema (`set.schema.json`) and the index tool with tests (sets in a temporary folder: valid, missing keys, unknown script code, `by/` links made and replaced). Engine-free.
2. [MISSING] The manager writes `set.yaml` for the existing sets (on the Lab disk) and runs the index; the first GAPS.md goes in the next COVERAGE review.
3. [MISSING] The harness filters by `set.yaml` (`--script`, `--material`, `--use`), and scores per set into `Fichero Lab/Results/`.
4. [MISSING] Add early print sets and the review's ranked additions, a few at a time, each with a finding run.

## One owner (#8407)

Corpus spec and manifest (#8300, #8327): one corpus catalogue, this spec. Execution harness (#8302, #8307, #8335, #8367): one harness, in which audits, user runs and app runs are scenarios; #8307's module exists, so check it before adding another. The other issues are closed into these as their work lands.

## See also (#8409)

The campaign that imports, sets, reads, scores and reports on every set here is owned by `ui/research-operations.md`, "K. Campaigns"; the harness filters of step 3 above feed it.
