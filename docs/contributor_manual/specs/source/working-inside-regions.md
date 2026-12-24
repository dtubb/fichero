# Source Model — Working inside a page's regions — Design Spec (#8403)

> Milestone: source-model
> Manual: TBD — the user manual's "Editing the lines" section must explain that a drawn or corrected region is where the later steps work, how to run a step or a recipe on one region, what "Reused" means in Activity, and what each flag on a region or a line offers.
>
> Design-led (Testing Constitution). The owner owns this intent; tests enforce it; code makes them pass.
> **Status: DRAFT — written 2026-12-21 from the owner's direction of that day ("update spec (might have to write spec)") on issues #8403, #8399, #8396, #8397, #8398 and #8389, with #8401 and #8382 as the brief names them.** A slice of the source model: read `source-model.md` first, then `segments-and-geometry.md` (what a segment, a pass and the working pass are) and `segment-actions.md` (the one call a run on selected segments goes through). This file changes no behaviour line of those specs; where one of them already owns a behaviour, it is cited here and not written a second time.

## Intent

A person who draws a region, or corrects one a machine proposed, has said where the writing is. Every later step works inside what they said: lines are found inside each region and belong to it, a reader reads those lines in order, and a region where nothing was found is flagged for the person, never passed over. No step makes a whole-page pass that ignores the regions. Any step, or the whole recipe, can be run on one selected region, from the context menu, the Inspector, the command line, MCP and AppleScript, and its result lands on that region. A reading is stored line by line, in reading order, in the script, language and direction the line resolves to. A photograph of several objects (leaves, cards) is cut into objects and text blocks, each turned upright, before any line is looked for. A run is reused only when nothing that changes its answer has changed, and the reuse is shown with a way to run again. Nothing is substituted or dropped without a word: an unknown tool is refused, and a wrong-script, empty or cut-off answer is flagged with the choices a person has.

## Prior art

- **Regions before lines.** PAGE XML and ALTO nest `TextLine` under `TextRegion`, and eScriptorium and Transkribus both let a person draw or correct regions and then segment lines inside them. Fichero adopts the nesting it already stores (a line's parent is its region, `segments-and-geometry.md`, "The ladder") and the order; it differs in flagging a region with no lines and in never falling back to the whole page.
- **Kraken** takes region boundaries as an input to its baseline segmenter; **Apple Vision** takes a region of interest on a text request. Both are used as given: the region is passed to the finder, and where a finder takes only a picture it is given the region's cut picture (`segments-and-geometry.md`, "Its picture").
- **Reuse by a key of the inputs** is how build tools decide what to run again (the key names every input; a missing input in the key is a wrong answer served as right). Fichero already reuses in three places, each with its own shorter key: `source.segment.check-lines.never-twice` (model, rendition hash, line list), `wide.try.start-reuses-a-matching-try` (card, settings, image signature) and the vision readers' `reused_count`. This spec names one key for a run on regions and those three become readers of it.
- **Unicode script property** (UAX #24) decides which script an answer is written in; nothing is invented for it.

## What exists today (read at the land branch, 2026-12-21; found with `git grep`, the code index did not answer)

- A run on selected segments exists in the engine: `POST /api/recipes/project/start` takes `segments` with `steps` (`segment-actions.run-step-on-selection`), and a step that cannot run at the selection's level is refused in words (`segment-actions.step-that-cannot-run-says-why`).
- Find Regions is one function, `find_regions`, with Kraken's segmenter or a YOLO model as provider (`prep.regions.one-find-regions`). When a page has a `page_region`, lines outside the page box are not found (`prep.page.detected-before-lines`, `image.enhance.furniture-lines-never-found`). That is the page's outline, not a region a person drew for the writing.
- Kraken's `segment_lines` takes an image path and a direction and nothing else: it is not given regions. The layout order places a line under a region when the line names one, and among the regions when it names none.
- No route, command or flag named for a region exists; the AppleScript `run workflow` command takes `on documents` only.
- Reuse is counted (`reused_count` reaches Activity) and decided by each tool's own key, as listed under "Prior art".

## The design

### 1. A person's regions are the scope

**Which regions.** On a page, the regions **in scope** are the regions of the working pass that a person drew, or that a machine proposed and a person changed (moved, reshaped, retyped, split, joined) or accepted. A page with no such region runs as it does today: the finder proposes regions and lines together. A page with at least one runs inside them.

**Lines are found inside them.** Find Lines, by any finder (Kraken's segmenter, Apple Vision's lines, a YOLO line model), is given each region in scope and returns that region's lines. The finders go through one function, so the rule is written once. Each line is a child of its region, in the region's reading order, found with the region's direction; its shape is stored in the whole image's fractions (`source.image.page-region`), so nothing moves when the region is redrawn.

**A region with no lines is flagged.** The region carries "no lines found" with the finder's name, the run counts it, and the Check lens lists it. The person's choices: run another finder on it, draw its lines, or mark it "no writing" (a picture, a stamp), after which it is not flagged again.

**Writing outside the regions is said, not searched.** The run reports the fraction of the page's ink outside every region in scope (the free measure of `source.segment.check-lines.ink-outside-measured-free`) and offers "Find lines outside the regions"; lines found that way have no region and never change the person's regions.

**Later steps follow.** Read, the word pass, the missed-line check and every other step that works on lines take the lines of the regions in scope, region by region in reading order.

### 2. Any step or recipe on a selected region

The call is the one `segment-actions.md` specifies, with a region as the selected segment; this section adds what is particular to a region. The doors: the context menu of a region (canvas, outline, Segments list) has **Run on this region ▸** with the recipe's steps in the order the recipe runs them (`segment-actions.menus-offer-steps-in-run-order`) and "Whole recipe"; the Inspector's section for the selected region has the same menu; the command line and MCP take `--region`; AppleScript takes `on regions`.

The result lands on the region: lines become its children, readings sit on its lines, a region-level result (a translation, a table) names the region as its anchor. A second run of **the same tool** on the same region replaces the earlier result of that tool there as the current one: the earlier result is kept as a version and comes back with one ⌘Z. A result of another tool, and anything a person drew, corrected or typed, is never replaced. This does not change `segment-actions.every-run-is-a-new-pass`: the earlier reading stays stored; "replaces" says which of the tool's results is current.

### 3. Readings per line, in the page's script, language and direction

A reading made on a region is stored one reading per line, in the region's reading order, tied to its line segment. A whole-page reading (a vision model given the page) still arrives as a pass with lines: its text is cut into lines and tied to line segments by the existing tie (`source.tie.level-reading-is-tied-to-the-lines`, `source.pass.keeps-its-own-text`); it is never stored as one untied block where lines exist or can be found.

Each line resolves its script, language and direction by the existing cascade (`source.lang.cascade`, `source.inherit.language-and-script-walk-folders`): the line, then its region, then the page, then the folders. The reader is given the resolved values, the reading records them, and the Inspector shows each as set here or inherited, with the level it came from (`source.inherit.answer-says-level-and-source`, #8401). A right-to-left line is stored in logical order.

### 4. Objects and text blocks, turned upright, before lines

A photograph can hold several objects (two leaves, six index cards) and each object several text blocks. Before lines: the objects are found or drawn; then the text blocks in each; then each object and block is given its orientation (a quarter turn and a skew), found by the recipe's orientation card or set by a person; then lines, on the upright picture of each block. Objects and blocks are regions with a kind, so sections 1 and 2 apply to them unchanged. An object may also become a page of its own by the existing split (`prep.split-at-the-gutter`); that is the person's or the recipe's choice, and a kept object stays a region. Geometry stays in the whole image's upright frame (`prep.image.one-upright-frame`).

### 5. Reuse: only when every input is unchanged

A run on a region has a **signature** that names every input that can change its answer:

| Input | What is in the signature |
|-------|--------------------------|
| Image | the content hash of the rendition the tool is given |
| Source settings | the resolved script, language, direction and orientation of the region |
| Regions in scope | each region's id and version; for a step that reads lines, each line's id and version too |
| Tool and model | the tool's name, the model's id and its revision |
| Prompt | the prompt's text hash |
| Recipe config | the step's settings as the recipe holds them |

A stored result is reused only when the signature is equal. One changed input runs the step again, and only where it changed: a redrawn region runs again by itself and its sibling regions are reused. Reuse is shown: Activity's row and the region's Inspector section say "Reused the result of <date>: nothing it depends on changed", with **Run Again Anyway**; the run's counts say how many were reused. `--no-reuse` and `reuse: false` are the same button for the other doors.

### 6. Nothing silent

| What happened | What the engine does | Choices offered |
|---------------|----------------------|-----------------|
| The recipe or the call names a segmenter or reader the engine does not know | refuses before anything runs, naming the unknown name and listing the known ones; the default is never substituted | choose one of the listed |
| A reading's letters are mostly in another script than the line resolves to | keeps the answer as a flagged reading, "wrong script: <found>, expected <resolved>"; it is not the current reading | read again with another model; change the region's script; keep it anyway |
| The answer is empty for a region or line that has ink | flags "empty answer"; no empty reading is stored | read again; another model; mark "no writing" |
| The answer stopped at the model's output limit | flags "cut off at the limit" on the region and on its last line | read again line by line; raise the limit; keep it |

Every flag is on the segment, in the run's counts, in the call's answer, and in the Check lens.

## Behaviors

Scope (section 1)
- `regions.scope.person-regions-are-the-scope` — **[GAP]** (#8403; owner 2026-12-21) on a page whose working pass holds at least one region a person drew, changed or accepted, those regions are the scope of every later step, and a machine's untouched proposal beside them is not. *Acceptance:* a fixture page with one drawn region and one untouched machine region reports exactly the drawn one as in scope; a page with no person region reports none and runs as before. *Test (to write):* `test_person_regions_are_the_scope_8403.py` (engine, unit, recipes).
- `regions.scope.lines-are-found-inside-each-region` — **[PARTIAL]** (#8403; owner 2026-12-21) Find Lines on a page with regions in scope gives the finder each region and never the page as a whole. *Acceptance:* on a fixture with two drawn regions and writing outside both, the finder is called once per region, every line found lies inside a region in scope, and no line lies outside. *Test:* `fichero-server/tests/unit/workflows/test_lines_are_found_inside_regions_8403.py` (engine, unit, workflows). *Built (Kraken lines):* a page with regions a person drew is segmented region by region (`llm/region_lines.py`), a region with no line is listed on the result (`fichero-server/tests/unit/workflows/test_lines_are_found_inside_regions_8403.py`). Not built: Apple Vision and YOLO finders, the choice "Find lines outside the regions".
- `segmentation.lines-in-region` — **[PARTIAL]** (#8433; owner 2026-12-23) line detection can run inside chosen regions with any detector; results are page-coordinate lines in that region's reading order; other regions are untouched. *Built (engine):* `llm/region_lines.py` `choose_regions` (a region id, a list of them, or "all"; an unknown id is refused by name), `ordered_regions` (reading order, rtl as the segmenter's), `replace_lines_in_regions` (only the chosen regions' lines replaced, others kept as the same objects); tests `fichero-server/tests/unit/llm/test_lines_in_region_8433.py`. *Not built:* the CLI and MCP region-id option, the recipe step's "inside regions" option, the app's "Find lines in this region" menu item, and storing the replacement on the page (the segment pass write).
- `regions.scope.every-finder-takes-regions` — **[GAP]** (#8403; owner 2026-12-21) Kraken's segmenter, Apple Vision's lines and a YOLO line model all go through the one function that hands a finder its regions; a finder that cannot take a region is given the region's cut picture. *Acceptance:* a test lists the registered line finders and runs each on the two-region fixture with the same result shape; a finder added without going through the function fails the test. *Test (to write):* `test_every_line_finder_takes_regions_8403.py` (engine, unit, recipes).
- `regions.scope.each-region-has-its-own-lines` — **[GAP]** (#8403; owner 2026-12-21) a line found in a region is that region's child, ordered within it, found with the region's direction, with its shape in the whole image's fractions. *Acceptance:* each fixture line's parent is its region; redrawing the region changes no line's stored shape; a right-to-left region's lines are ordered right to left. *Test (to write):* the same file as `regions.scope.lines-are-found-inside-each-region`.
- `regions.scope.a-region-with-no-lines-is-flagged` — **[GAP]** (#8403; owner 2026-12-21) a region in scope where the finder returns nothing carries "no lines found" with the finder's name, is counted in the run and listed in the Check lens, until it has lines or a person marks it "no writing". *Acceptance:* a blank drawn region is flagged and counted; after "no writing" a second run neither flags nor counts it. *Test (to write):* `test_a_region_with_no_lines_is_flagged_8403.py` (engine, unit, recipes).
- `regions.scope.ink-outside-is-said-not-searched` — **[GAP]** (#8403; owner 2026-12-21) the run reports the fraction of ink outside the regions in scope and finds no line there unless "Find lines outside the regions" is chosen; lines found that way have no region and change no region. *Acceptance:* the two-region fixture's answer carries the figure and zero outside lines; with the choice, outside lines exist with no parent and both regions are unchanged. *Test (to write):* the same file as `regions.scope.lines-are-found-inside-each-region`.
- `regions.scope.later-steps-read-the-regions-lines` — **[GAP]** (#8403; owner 2026-12-21) a step that works on lines (Read, the word pass, the missed-line check) run on a page with regions in scope takes those regions' lines, region by region in reading order. *Acceptance:* Read on the two-region fixture reads each region's lines in order and reads no line outside. *Test (to write):* `test_later_steps_read_the_regions_lines_8403.py` (engine, unit, recipes).

Run on a region (section 2)
- `regions.run.any-step-or-recipe-on-a-region` — **[PARTIAL]** (#8403, #6069; owner 2026-12-21) any step the recipe has, or the whole recipe, runs on one or more selected regions through the one Start call. *Built (engine):* a step on selected segments (`segment-actions.run-step-on-selection`, `fichero-server/tests/unit/recipes/test_run_step_on_segments_6069.py`). Not built: the whole recipe on a region, and Find Lines taking a region. *Acceptance:* Start with one region and no `steps` runs every step of the recipe on that region and on nothing else of its page. *Test owed:* `test_a_recipe_runs_on_a_region_8403.py` (engine, unit, recipes).
- `regions.run.menu-and-inspector-doors` — **[GAP]** (#8403; owner 2026-12-21) app: a region's context menu and the Inspector's section for the selected region both carry "Run on this region ▸" with the recipe's steps in run order, then "Whole recipe", each making the one Start call. *Acceptance:* with one region selected both menus list the same items in the same order, and choosing Read sends that region's id and the Read step. *Test (to write):* `RunOnThisRegionMenuTests` (Swift, the pure rule for the items and the call).
- `regions.run.the-result-lands-on-the-region` — **[GAP]** (#8403; owner 2026-12-21) a run on a region anchors what it makes to that region: lines as its children, readings on its lines, a region-level result naming the region. *Acceptance:* after Find Lines then Read on one of two regions, the other region has no new line and no new reading. *Test (to write):* the same file as `regions.run.any-step-or-recipe-on-a-region`.
- `regions.run.same-tool-replaces-its-earlier-result` — **[GAP]** (#8403; owner 2026-12-21) a second run of the same tool on the same region makes the new result the current one for that tool there; the earlier one is kept as a version and returns with one undo; another tool's result and a person's lines and readings are untouched, and the run says how many of the person's it kept. *Acceptance:* two Kraken line runs on a region leave one current set of Kraken lines, not two; a hand-drawn line in the region survives both; undo restores the first set. *Test (to write):* `test_same_tool_replaces_its_earlier_result_8403.py` (engine, unit, recipes).

Readings (section 3)
- `regions.reading.one-reading-per-line-in-order` — **[GAP]** (#8403; owner 2026-12-21) a reading made on a region is stored as one reading per line, each tied to its line segment, in the region's reading order. *Acceptance:* Read on a three-line region writes three readings whose segments are the three lines in order, and no reading with no segment. *Test (to write):* `test_region_readings_are_per_line_8403.py` (engine, unit, recipes).
- `regions.reading.a-whole-page-reading-is-a-pass-with-lines` — **[GAP]** (#8403, #6443; owner 2026-12-21) a reading made from the whole page arrives as a pass whose text is cut into lines tied to line segments by the existing tie; where the page has regions in scope the lines are tied inside them. *Acceptance:* a stubbed vision answer of five lines on a five-line fixture gives a pass with five tied readings and its own whole text; none is left untied. *Test (to write):* `test_a_whole_page_reading_is_a_pass_with_lines_8403.py` (engine, unit, recipes).
- `regions.reading.script-language-direction-are-resolved-and-recorded` — **[GAP]** (#8403, #8401; owner 2026-12-21) each line's script, language and direction are resolved line, region, page, folders; the reader is given them and the reading records them with the level each came from. *Acceptance:* a Hebrew region on a Latin page gives its lines Hebrew and right-to-left from the region, the reader's input names both, and the stored reading says "region" as the level. *Test (to write):* `test_line_readings_record_resolved_script_8401.py` (engine, unit, recipes).
- `regions.reading.inherited-is-shown-as-inherited` — **[GAP]** (#8403, #8401; owner 2026-12-21) app: the Inspector shows a region's and a line's script, language and direction as set here or as inherited, naming the level, and setting one here stops the inheritance for that fact only. *Acceptance:* a line under the Hebrew region shows "Hebrew, inherited from the region"; setting the line's language leaves its script inherited. *Test (to write):* `InheritedSourceFactRowTests` (Swift, the pure rule for the row's words).

Objects and blocks (section 4)
- `regions.objects.found-or-drawn-as-regions` — **[GAP]** (#8403, #8398; owner 2026-12-21) the objects on a photograph (leaves, cards) and the text blocks in each are found by the recipe's cards or drawn by a person, as regions with a kind, a block the child of its object. *Acceptance:* a fixture photograph of two cards gives two object regions, each with its text blocks as children; a drawn object is kept beside found ones. *Test (to write):* `test_objects_and_blocks_are_regions_8398.py` (engine, unit, recipes).
- `regions.objects.oriented-before-lines` — **[GAP]** (#8403, #8398; owner 2026-12-21) each object and block has an orientation (a quarter turn and a skew), found or set by a person, and the line finder is given its upright picture while shapes stay in the whole image's upright frame. *Acceptance:* a card lying sideways gets a quarter turn; its lines are found, and their stored shapes sit on the card's ink in the whole image. *Test (to write):* `test_blocks_are_oriented_before_lines_8398.py` (engine, unit, recipes).
- `regions.objects.the-order-is-kept` — **[GAP]** (#8403, #8398; owner 2026-12-21) in a recipe that has the steps, they run objects, blocks, orientation, lines; Find Lines asked for a block with no orientation runs the orientation step on it first and says so, and where the recipe has no orientation step it says the block was taken as upright. *Acceptance:* Find Lines on an unoriented block of the sideways card records the orientation step in the run before the lines; the run's words name it. *Test (to write):* the same file as `regions.objects.oriented-before-lines`.

Reuse (section 5)
- `regions.reuse.the-signature-names-every-input` — **[GAP]** (#8403; owner 2026-12-21) a run on a region has one signature made of the rendition's content hash, the resolved source settings, the ids and versions of the regions in scope (and of their lines for a step that reads lines), the tool, the model and its revision, the prompt's hash and the step's recipe settings; the engine's other reuse keys read this one. *Acceptance:* the signature of a fixture run is equal across two computations and differs when any one input in the table of section 5 differs. *Test (to write):* `test_run_signature_names_every_input_8403.py` (engine, unit, recipes).
- `regions.reuse.only-when-every-input-is-unchanged` — **[GAP]** (#8403; owner 2026-12-21) a stored result is reused only on an equal signature. *Acceptance:* an unchanged second run calls no model and counts one reused; one case per input (image, each source setting, a region's version, the model, the prompt, a recipe setting) changes only that input and the model is called. *Test (to write):* `test_reuse_only_when_every_input_is_unchanged_8403.py` (engine, unit, recipes).
- `regions.reuse.a-changed-region-runs-again-by-itself` — **[GAP]** (#8403; owner 2026-12-21) when one region of a page changes, a run on the page runs that region again and reuses its unchanged siblings. *Acceptance:* after one of two regions is redrawn, the finder is called once and the answer counts one run and one reused. *Test (to write):* the same file as `regions.reuse.only-when-every-input-is-unchanged`.
- `regions.reuse.is-shown-with-run-again-anyway` — **[GAP]** (#8403; owner 2026-12-21) app and engine: a reused result is named as reused, with the date of the result, in the call's answer, in Activity's row and in the region's Inspector section, each with Run Again Anyway, which runs with reuse off. *Acceptance:* the answer of a reused run carries `reused` with the stored result's date per region; Run Again Anyway calls the model on an unchanged region. *Test (to write):* the engine half in the same file as `regions.reuse.only-when-every-input-is-unchanged`; `ReusedResultRowTests` (Swift, the row's words and its button).

Nothing silent (section 6)
- `regions.loud.an-unknown-tool-is-refused` — **[GAP]** (#8403, #8382; owner 2026-12-21) a segmenter or reader name the engine does not know is refused before any page is touched, in words that name it and list the known ones; no default is used in its place. *Acceptance:* Start with a misspelt segmenter answers a refusal listing the finders and writes no pass; the same for a reader. *Test (to write):* `test_an_unknown_tool_is_refused_8382.py` (engine, unit, recipes).
- `regions.loud.a-wrong-script-answer-is-flagged` — **[GAP]** (#8403, #8382; owner 2026-12-21) a reading whose letters are, by Unicode script, more than half in a script other than the line's resolved one is stored flagged "wrong script" with the script found and the script expected, and is not the current reading. *Acceptance:* a stubbed Latin answer on a Hebrew line is flagged and the line's current reading is unchanged; a Hebrew answer with a Latin numeral is not flagged. *Test (to write):* `test_a_wrong_script_answer_is_flagged_8382.py` (engine, unit, recipes).
- `regions.loud.an-empty-answer-is-flagged` — **[GAP]** (#8403, #8382; owner 2026-12-21) an empty answer for a region or line that has ink is flagged "empty answer" and stores no empty reading. *Acceptance:* a stubbed empty answer on an inked line leaves the line with its earlier readings and the flag; on a region marked "no writing" nothing is flagged. *Test (to write):* `test_empty_and_cut_off_answers_are_flagged_8382.py` (engine, unit, recipes).
- `regions.loud.a-cut-off-answer-is-flagged` — **[GAP]** (#8403, #8382; owner 2026-12-21) an answer the model stopped at its output limit is flagged "cut off at the limit" on the region and on the last line it reached; the lines before it keep their readings. *Acceptance:* a stubbed answer whose stop reason is the limit flags the region and its last read line, and the unread lines have no reading. *Test (to write):* the same file as `regions.loud.an-empty-answer-is-flagged`.
- `regions.loud.every-flag-offers-its-choices` — **[GAP]** (#8403, #8382; owner 2026-12-21) app and engine: every flag of section 6 and "no lines found" is on the segment, in the run's counts, in the call's answer and in the Check lens, and the app offers that flag's choices from the table of section 6. *Acceptance:* the answer of a run with one of each lists each flag once with its segment; the Check lens row for a wrong-script line offers the three choices. *Test (to write):* the engine half in `test_run_flags_are_counted_8382.py` (engine, unit, recipes); `RegionFlagChoicesTests` (Swift, the choices per flag).

The other doors
- `regions.surface.start-takes-regions-and-reuse` — **[GAP]** (#8403; owner 2026-12-21) `POST /api/recipes/project/start` takes `regions` (segment ids, each a region; anything else is refused naming the id and its kind), with `steps` or without for the whole recipe, and `reuse` (true unless said); its answer carries per region the lines found, `reused`, the flags, and the ink outside. `regions` is `segments` narrowed to regions, one code path. *Acceptance:* a line's id in `regions` is refused; a region's id runs; the answer has the four fields. *Test (to write):* `test_start_takes_regions_8403.py` (engine, unit, api).
- `regions.surface.cli-and-mcp-take-region` — **[GAP]** (#8403; owner 2026-12-21) the command line and MCP, both made from the engine's routes, take `--region <segment id>` (repeatable), `--steps` and `--no-reuse` on the start command and tool, print the flags and the reused count, and the command line exits non-zero on a refusal. *Acceptance:* the generated command and tool list the three options; a run with an unknown segmenter exits non-zero with the engine's words. *Test (to write):* `test_cli_start_takes_region_8403.py` (command line); `test_mcp_start_takes_region_8403.py` (MCP).
- `regions.surface.applescript-takes-on-regions` — **[GAP]** (#8403; owner 2026-12-21) app: the AppleScript `run workflow` command takes `on regions` (a list of segment ids) beside `on documents`, and `without reuse`; it makes the same Start call and returns the run's id. *Acceptance:* the dictionary lists both parameters and a script naming one region starts a run scoped to it. *Test (to write):* `RunWorkflowOnRegionsCommandTests` (Swift).

## What the person sees

- **Where it opens:** right-click a region on the canvas, in the outline or in the Segments list: the context menu has Run on this region ▸ with the recipe's steps in run order and Whole recipe. The Inspector's section for the selected region has the same menu, the region's flags, and its script, language and direction with "inherited from …" where they are.
- **Empty:** with no region selected the menu item is disabled and says "Select a region"; a page with no region a person drew or accepted says "No regions of yours on this page: steps run on the whole page" in the Inspector.
- **Loading:** a run shows in Activity as the step on the region ("Find Lines, 1 region"); the region shows a busy mark until it ends, and a reused region shows "Reused" at once.
- **Error:** a refusal (an unknown segmenter or reader, an id that is not a region, a step that cannot run on a region) is an alert in the engine's words and nothing is changed; a flag (no lines found, wrong script, empty answer, cut off at the limit) is on the region or line and in the Check lens with its choices.
- **Acceptance:** with two regions drawn on a page, Run on this region ▸ Find Lines on the first gives it lines and leaves the second as it was; running it again says "Reused the result of <date>" with Run Again Anyway; redrawing the region and running again finds lines anew.

## Build order

### Stage 1 — The engine works inside regions

#### Step 1.1 — A person's regions are the scope; lines are found inside each
- Behaviours: `regions.scope.person-regions-are-the-scope`, `regions.scope.lines-are-found-inside-each-region`, `regions.scope.every-finder-takes-regions`, `regions.scope.each-region-has-its-own-lines`
- Tests: test_person_regions_are_the_scope_8403.py, test_lines_are_found_inside_regions_8403.py, test_every_line_finder_takes_regions_8403.py
- Size: M

#### Step 1.2 — Empty regions flagged, ink outside said, later steps follow
- Behaviours: `regions.scope.a-region-with-no-lines-is-flagged`, `regions.scope.ink-outside-is-said-not-searched`, `regions.scope.later-steps-read-the-regions-lines`
- Tests: test_a_region_with_no_lines_is_flagged_8403.py, test_lines_are_found_inside_regions_8403.py, test_later_steps_read_the_regions_lines_8403.py
- Size: M

#### Step 1.3 — Start takes regions; the result lands on the region; the same tool replaces its own
- Behaviours: `regions.surface.start-takes-regions-and-reuse`, `regions.run.any-step-or-recipe-on-a-region`, `regions.run.the-result-lands-on-the-region`, `regions.run.same-tool-replaces-its-earlier-result`
- Tests: test_start_takes_regions_8403.py, test_a_recipe_runs_on_a_region_8403.py, test_same_tool_replaces_its_earlier_result_8403.py
- Size: M

#### Step 1.4 — Readings per line, resolved script recorded
- Behaviours: `regions.reading.one-reading-per-line-in-order`, `regions.reading.a-whole-page-reading-is-a-pass-with-lines`, `regions.reading.script-language-direction-are-resolved-and-recorded`
- Tests: test_region_readings_are_per_line_8403.py, test_a_whole_page_reading_is_a_pass_with_lines_8403.py, test_line_readings_record_resolved_script_8401.py
- Size: M

### Stage 2 — Reuse and refusals

#### Step 2.1 — One signature; reuse only when unchanged
- Behaviours: `regions.reuse.the-signature-names-every-input`, `regions.reuse.only-when-every-input-is-unchanged`, `regions.reuse.a-changed-region-runs-again-by-itself`
- Tests: test_run_signature_names_every_input_8403.py, test_reuse_only_when_every_input_is_unchanged_8403.py
- Depends on: 1.3
- Size: M

#### Step 2.2 — Unknown tools refused; wrong-script, empty and cut-off answers flagged
- Behaviours: `regions.loud.an-unknown-tool-is-refused`, `regions.loud.a-wrong-script-answer-is-flagged`, `regions.loud.an-empty-answer-is-flagged`, `regions.loud.a-cut-off-answer-is-flagged`
- Tests: test_an_unknown_tool_is_refused_8382.py, test_a_wrong_script_answer_is_flagged_8382.py, test_empty_and_cut_off_answers_are_flagged_8382.py
- Depends on: 1.4
- Size: M

### Stage 3 — Objects and blocks

#### Step 3.1 — Objects and text blocks as regions, oriented before lines
- Behaviours: `regions.objects.found-or-drawn-as-regions`, `regions.objects.oriented-before-lines`, `regions.objects.the-order-is-kept`
- Tests: test_objects_and_blocks_are_regions_8398.py, test_blocks_are_oriented_before_lines_8398.py
- Depends on: 1.1
- Size: M

### Stage 4 — The doors

#### Step 4.1 — The command line and MCP
- Behaviours: `regions.surface.cli-and-mcp-take-region`
- Tests: test_cli_start_takes_region_8403.py, test_mcp_start_takes_region_8403.py
- Depends on: 1.3, 2.1
- Size: S

#### Step 4.2 — The app: the menu, the Inspector, reuse and flags shown
- Behaviours: `regions.run.menu-and-inspector-doors`, `regions.reading.inherited-is-shown-as-inherited`, `regions.reuse.is-shown-with-run-again-anyway`, `regions.loud.every-flag-offers-its-choices`
- Tests: RunOnThisRegionMenuTests.swift, InheritedSourceFactRowTests.swift, ReusedResultRowTests.swift, RegionFlagChoicesTests.swift, test_run_flags_are_counted_8382.py
- Depends on: 1.3, 1.4, 2.1, 2.2
- Size: M

#### Step 4.3 — AppleScript
- Behaviours: `regions.surface.applescript-takes-on-regions`
- Tests: RunWorkflowOnRegionsCommandTests.swift
- Depends on: 4.2
- Size: S

## Test matrix

| Leg | This surface? | Pins | File (all to write) |
|-----|---------------|------|---------------------|
| Backend (pytest) | y | scope, lines inside regions, per-line readings, objects, the signature and reuse, refusals and flags, the Start call | the `test_*_8403.py`, `test_*_8401.py`, `test_*_8398.py` and `test_*_8382.py` files named on each behaviour |
| Pure rule (Swift) | y | the menu's items and call, the inherited row's words, the reused row, the choices per flag | `RunOnThisRegionMenuTests`, `InheritedSourceFactRowTests`, `ReusedResultRowTests`, `RegionFlagChoicesTests` |
| CLI | y | `--region`, `--steps`, `--no-reuse`, the exit code on a refusal | `test_cli_start_takes_region_8403.py` |
| MCP | y | the generated tool takes `regions` and `reuse` | `test_mcp_start_takes_region_8403.py` |
| AppleScript | y | `on regions`, `without reuse` | `RunWorkflowOnRegionsCommandTests` |

The hard gate at approval: the same region, run from the app, the command line, MCP and AppleScript, gives the same lines, readings, flags and reuse answer.

## Open questions (for the owner; nothing below is ruled)

1. **Which machine regions count.** This draft counts a machine's region as in scope once a person changed or accepted it, and not while it is untouched. Should an untouched machine region on a page that also has a person's region be in scope too?
2. **Writing outside the regions.** This draft says the ink outside and searches it only when asked. Should a recipe be able to switch that search on for every page?
3. **"Replaces".** This draft reads "replace its earlier result for the same tool" as: the new result is current, the earlier one is kept as a version and comes back with undo, and `segment-actions.every-run-is-a-new-pass` stands. If the earlier result should be deleted, that line's acceptance text changes and needs a ruling.
4. **The wrong-script bar.** More than half the letters in another script is this draft's bar; a mixed-script hand (Judaeo-Spanish in Latin and Hebrew letters) may need the bar per project.
5. **Which issue owns which point.** The direction names #8403 for reuse, #8398 for objects and orientation, #8401 for inheritance and #8382 for nothing silent. #8399, #8396, #8397 and #8389 belong to this step and are not tied to a point here; each behaviour cites #8403 until they are.
6. **Objects as pages.** When a found object should become a page of its own by the split and when it stays a region is left to the person or the recipe here; a default per material kind is not proposed.

## One owner (#8407)

Line identity and region scope (#8389, #8396, #8399, #8403): one model, this spec. Cache correctness is kept separate from segmentation quality.
