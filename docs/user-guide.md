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

## Reading a hand

Three kinds of reader can read a line:

- **Kraken models**, on the Mac, each with a card that says the script, period and material it was made for.
- **Models run on the Mac**: Apple Vision, or an open vision model you download.
- **Closed models from a provider** (for example Google, Anthropic or OpenAI), with your own key.

A page goes to a provider only when the project allows its pages to leave this Mac. Before a run starts, Start shows the estimated cost and the project's spending cap; a run that would pass the cap stops and asks.

For one hand, the way to a good reader is a loop:

1. Several readers read the same lines.
2. Where they agree, the line is probably right. Where they disagree, you check the line.
3. Your checked lines are the ground truth the readers are scored against.
4. A small reader is taught on your checked lines.
5. The step switches to the taught reader only if it scores better on pages it never saw, and Undo switches it back.

What works today: step 3 as **Compare on your pages** (above), and the engine can train a Kraken reader on corrected lines and offers it only when it beats the current one. Not done yet ([#8317](https://github.com/dtubb/fichero/issues/8317)): showing where readers agree, the list of disputed lines to check, teaching from the app, and adapters for open vision models.

## Ground truth, and who read each line

- A line is **checked** when a person wrote it, corrected it or marked it as right. Only checked lines count as ground truth.
- An imported PAGE XML, ALTO or TEI file keeps the name of the program that made it. It is not ground truth until you check it.
- Every reading is kept as its own pass, with what made it: a model, an imported file, or you.
- Not done yet ([#8318](https://github.com/dtubb/fichero/issues/8318)): the origin is not yet reliable on every line (text a model wrote can still be recorded as yours), and "checked" is not yet its own state on a line.
- When no ground truth exists for a script, a closed model's unchecked reading may be used as the reference in a test. Such a score is labelled as measured against an unchecked reading, and that reading is never used for teaching until a person has checked it. This is the plan; no screen shows it yet.

## Languages and scripts

- Language, script and writing direction are three separate facts. Set Up asks for them for the project.
- A value set on a project is inherited by its folders, documents and pages, and can be changed at any of those levels. Where a value is shown, it says which level it came from.
- A page can hold several languages and scripts, and a reading's own language wins for that reading.
- Right-to-left scripts are read right to left. Chinese and Japanese historical material defaults to vertical columns that run right to left; you can change the direction in Set Up.
- Not done yet ([#8318](https://github.com/dtubb/fichero/issues/8318), [#8316](https://github.com/dtubb/fichero/issues/8316)): script, language, direction and line progression stored on every line; the direction shown per line; a flag when a line's script does not match its page.

## Import and export (PAGE XML, ALTO, hOCR, TEI)

Fichero reads PAGE XML, ALTO, hOCR and TEI files as a new pass on a page, and writes a page as PAGE XML, ALTO or TEI. Every export comes with a **loss report**: a list of what the page holds that the format could not carry, with a count and a reason. Read it before you rely on a round trip, and keep your original files.

Known losses, found by round-trip probes and not yet fixed ([#8318](https://github.com/dtubb/fichero/issues/8318)):

- hOCR: some characters come back garbled.
- ALTO: word order can come back reversed in right-to-left lines.
- PAGE XML: when a line has alternative readings, the wrong one can be chosen.
- TEI: marginal notes can be lost, and a deletion with its addition can be merged into one.
- In one format or another: confidence, direction, segment types, table cells, expansions of abbreviations and text styles can be dropped.
- Names tagged in an imported file do not yet become entities.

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

For a page's lines and text in an interchange format, see Import and export above. [Export to Desktop (MD + DOCX + XLSX)](reference_manual/tool_references/workflows/export-to-desktop-md-docx-xlsx.md) writes a folder or a whole project as Markdown, a Word document and an Excel workbook. It uses no model.

## Undo and the Trash

⌘Z takes back the steps taken in the front window, and the Edit menu names them. Deleted items go to the project's Trash, where **Put Back** returns them. **Empty Trash…** is the one step that cannot be undone.

## Reference

- [Workflows and tools](reference_manual/tool_references/index.md): every workflow and every tool, generated from the app.
