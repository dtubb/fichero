# Guide, by task

> 🤖 *AI Drafted (Not reviewed)*

The full user manual is still being written. Until it is published, this page is an index by task: what you want to do, and the workflow that does it. Each link opens that workflow's reference page, which lists its steps in order and the instructions each step gives a model. The reference pages are generated from the app, so they describe what this build does.

New here? Start with [Getting started](getting-started.md).

## Prepare the photographs

- Turn pages the right way up: [Rotate / Auto-Orient Images](reference_manual/tool_references/workflows/rotate-auto-orient-images.md).
- Two pages in one photograph: [Split Pages](reference_manual/tool_references/workflows/split-pages.md).
- Faint ink or low contrast: [Enhance Images](reference_manual/tool_references/workflows/enhance-images.md).
- Get pages ready for a reader in one step: [Prepare Images for OCR](reference_manual/tool_references/workflows/prepare-images-for-ocr.md).

Each writes new images and leaves your photographs unchanged.

## Find the lines on a page

A reader needs to know where the lines are. Three line finders ship with Fichero:

- [Detect Segments (Apple Vision)](reference_manual/tool_references/workflows/detect-segments-apple-vision.md): on the Mac, fast, suited to print and typescript.
- [Detect Segments (Kraken)](reference_manual/tool_references/workflows/detect-segments-kraken.md): on the Mac, baselines and line regions from Kraken's segmenter, often better on older hands and dense pages.
- [Detect Segments (VLM)](reference_manual/tool_references/workflows/detect-segments-vlm.md): a vision model you choose, for pages the other two miss.

You can draw, reshape, join and split lines by hand in the Preview.

## Transcribe

- Not sure what a page holds: [Classify Script](reference_manual/tool_references/workflows/classify-script.md), or let [Transcribe (Auto-Detect)](reference_manual/tool_references/workflows/transcribe-auto-detect.md) choose.
- Typescript and print: [Transcribe Typescript](reference_manual/tool_references/workflows/transcribe-typescript.md).
- Handwriting, on the Mac with no API key: [Transcribe (Kraken)](reference_manual/tool_references/workflows/transcribe-kraken.md).
- Modern handwriting (letters, notes, diaries, forms): [Transcribe Manuscript](reference_manual/tool_references/workflows/transcribe-manuscript.md).
- Historical handwriting: [Transcribe HTR](reference_manual/tool_references/workflows/transcribe-htr.md).
- Archaic or specialist scripts, one careful pass over the whole page with a model you choose: [Transcribe Paleography](reference_manual/tool_references/workflows/transcribe-paleography.md).
- Presets for particular hands: [Paleografía Española (s. XVI–XVII)](reference_manual/tool_references/workflows/paleografia-espanola-s-xvixvii.md), [Paleografía Española (s. XVIII–XIX)](reference_manual/tool_references/workflows/paleografia-espanola-s-xviiixix.md), [English Secretary Hand (16th–17th C.)](reference_manual/tool_references/workflows/english-secretary-hand-16th17th-c.md), [Latin Paleography](reference_manual/tool_references/workflows/latin-paleography.md).
- A review of an existing transcription against the image: [Review the Reading](reference_manual/tool_references/workflows/review-the-reading.md).
- Recordings: [Transcribe Audio](reference_manual/tool_references/workflows/transcribe-audio.md).

Every transcription workflow is listed under [Every Workflow](reference_manual/tool_references/workflows/index.md).

## Measure a reader on your own pages

A reader that does well on one hand can do badly on the next. Correct a few pages by hand first. Then, in Set Up, **Compare on your pages** measures each reader (Kraken, Apple Vision, a model run on the Mac, a cloud model) by character error and word error against your corrected pages, and measures the line finders by how many of your corrected lines each one finds. Choose the reader from those numbers, then run it over the rest.

## Translate and normalise

- [Translate](reference_manual/tool_references/workflows/translate.md), [Translate to English (Historical)](reference_manual/tool_references/workflows/translate-to-english-historical.md) and [Translate the Reviewed Transcription](reference_manual/tool_references/workflows/translate-the-reviewed-transcription.md).
- Modern spelling beside the text as written: [Modernización (Spanish)](reference_manual/tool_references/workflows/modernizacion-spanish.md).

In Set Up, "Into what" takes several levels at once: as written, abbreviations expanded, normalised spelling, modernised, and a translation. Each becomes its own run.

## Find people, places, dates and events

- Names: [Extract Entities](reference_manual/tool_references/workflows/extract-entities.md). For a folder of text files, [NER per-page (local)](reference_manual/tool_references/workflows/ner-per-page-local.md).
- Dates: [Work Out Dates](reference_manual/tool_references/workflows/work-out-dates.md).
- Events on a timeline: [Extract Events (Timeline)](reference_manual/tool_references/workflows/extract-events-timeline.md).
- Places, with coordinates for a map: [Extract Geo](reference_manual/tool_references/workflows/extract-geo.md).
- Statements (who did what, where and when): [Extract SVO → Claims](reference_manual/tool_references/workflows/extract-svo-claims.md).

Each name and statement is kept with the line it was read from, so you can go from any entry in the knowledge graph back to the words on the page. Correct a name or a statement from its mark in the Inspector.

## Catalogue and structure

- A description of each folder: [Catalogue](reference_manual/tool_references/workflows/catalogue.md) and [Regesto (Archival Abstract)](reference_manual/tool_references/workflows/regesto-archival-abstract.md).
- Tables and accounts as rows: [Extract Table](reference_manual/tool_references/workflows/extract-table.md) and [Accounts → Spreadsheet (CSV)](reference_manual/tool_references/workflows/accounts-spreadsheet-csv.md).
- A diary as dated entries: [Diary Entries](reference_manual/tool_references/workflows/diary-entries.md).

## Search

Search a project or a folder by keyword or by meaning. Results show the passage with the matched words marked.

## Export

[Export to Desktop (MD + DOCX + XLSX)](reference_manual/tool_references/workflows/export-to-desktop-md-docx-xlsx.md) writes a folder or a whole project as Markdown, a Word document and an Excel workbook. It uses no model.

## Undo and the Trash

⌘Z takes back the steps taken in the front window, and the Edit menu names them. Deleted items go to the project's Trash, where **Put Back** returns them. **Empty Trash…** is the one step that cannot be undone.

## Reference

- [Workflows and tools](reference_manual/tool_references/index.md): every workflow and every tool, generated from the app.
