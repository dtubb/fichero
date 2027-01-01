# Hands: finding the scripts and hands of a corpus, and what the person sees — Engineering Spec (#8276, #8302)

> Milestone: read-any-hand
> Manual: TBD — a "The hands in your project" section: how Fichero groups lines by hand, how to check a new hand's
> sample, how to merge, split, rename and move lines, and how the reader for a hand is chosen
> Spec: `source/readings-and-apparatus.md` owns what a hand is and how a line names its hand (`source.hand.*`);
> `source/read-any-hand.md` owns teaching a reader for a hand, the same-scribe proposals across a library and the
> hand's part of a date (`hands.journey.*`, `hands.index.*`, `hands.scribe.*`, `hands.date.*`). This file owns finding
> the hands of a project: one vector per line picture, clustering, what a found hand adds to the hand record, the
> evidence per hand, the Hands view and the CLI. It adds no second hand record, attribution, vector store or teacher.

> **Status: DRAFT — written 2026-12-20 by the manager's order of that day (#8276), for the manager's approval.** Tags:
> [OK] built and tested by name · [PARTIAL] exists, not wired or not complete · [GAP] not built. Paths of files this
> spec proposes are written as plain text, never as code paths, until they exist.

## Intent

The owner's question: a corpus has many scripts and hands; how do we find them, and what does the user see?

What the person observes when this is done:

1. After import and line finding, a project has a Hands view: a grid of the hands Fichero found, each shown as a strip
   of sample line pictures with a name, its script, its size, its state, and the reader chosen for it with its measured
   accuracy on that hand.
2. The person can open a hand to see all its lines, merge two hands, split one, rename one and move lines; those edits
   are kept, and finding hands again respects them.
3. Each new hand offers one small task: check these 30 lines. From that sample Fichero measures each reader on the hand
   and routes the hand to the best one, or says that the readers disagree.
4. On a page, a thin coloured bar in the margin shows each line's hand; the inspector says "Hand 3, read by X, measured
   6% on this hand". Lines can be searched and filtered by hand.
5. New pages join the nearest hand or start a new one.

Four rules every line below serves:

1. **A found hand is a claim about script, never about a person.** Who the scribe was is a statement a person makes
   (`source/read-any-hand.md`, section K).
2. **A person's edit outranks the clustering.** A merge, split, rename or move by a person is never undone by finding
   hands again.
3. **One vector per line, made once.** The same vectors serve this spec, the hand index that starts a new reader, and
   the same-scribe proposals.
4. **Scripts and hands are data.** No clustering or routing code names a script.

## What exists (read from the code and the specs)

| Piece | Where | State |
|---|---|---|
| The hand record: label, scribe, date, place, style, notes, who made it | `Hand` in `fichero-server/src/fichero_server/models/hands.py` | [OK] (`source.hand.record`) |
| A segment's attribution to a hand, with certainty, who judged, and withdrawal | `HandAttribution` in the same file | [PARTIAL] (`source.hand.attributed`) |
| Audited actions: create and withdraw a hand, attribute one or many segments, unattribute, reattribute | `fichero-server/src/fichero_server/api/routes/document/hands.py` | [OK] |
| Assigning a hand in the app: Edit ▸ Segments ▸ Hand and the row menu | `source/readings-and-apparatus.md`, "What the person sees: assigning a hand" | [PARTIAL] |
| CLI commands for the hands routes | generated into `fichero-cli/src/fichero_cli/openapi_surface_generated.py` | [OK] for the routes that exist |
| Line pictures embedded, a per-project hand index, the nearest-hand choice | `hands.index.nearest-hand-starts-the-new-one` in `source/read-any-hand.md` | [GAP]: its "Not built" names exactly these |
| Same-hand proposals across a library, with evidence | `hands.scribe.*` in `source/read-any-hand.md` | [GAP]; they read the vectors this spec stores |
| The script of a text, and of a page | `script_of` in `fichero-server/src/fichero_server/recipes/language_guess.py` (from text); the step `find-the-script` (from a page's picture) | [OK] per text and per page; none per line picture |
| A vector store with nearest-neighbour search | LanceDB, in the project's vectors folder (`architecture/data-layer.md`) | [OK] for text and knowledge-graph vectors; none for line pictures |
| Density clustering that needs no number of groups | scikit-learn's HDBSCAN; scikit-learn is named in `fichero-server/pyproject.toml` only as part of the Kraken install of the engine bundle | to confirm in step 1.2 that the engine may import it; unused today |
| Error per hand | `compute/correct-measure-distil.md` ("an error rate per step, per hand and per project") | [GAP] there |
| A Hands view, clustering, per-hand routing | none | [GAP] |

Storage needs no new dependency. Clustering needs none if step 1.2 confirms the engine may import scikit-learn; if it
may not, that is a question for the manager before the step goes on. The picture encoder is open question 1.

## Engine

### 1. One vector per line picture

- Every line's crop is embedded once by a small vision encoder and the vector is stored beside the line: the line's
  id, the vector, the encoder's name and version, and the picture's hash. A line whose crop changes is embedded again;
  a new encoder version writes new vectors beside the old until every line has one, then the old are dropped.
- The vectors live in a table of the project's vector store, with the text vectors. They are derived data: deleting
  the table loses nothing a person made, and it is rebuilt from the pictures.
- Embedding is a job on the engine's one jobs table, on this Mac or sent to Hugging Face Jobs as other heavy steps are.
  The manager's estimate, to be measured in step 1.1 and not relied on before: a vector of a few hundred numbers per
  line; 100,000 lines in minutes on a GPU and about an hour on a Mac.
- No vector of a held-out page is in an index a reader is chosen from (the rule of `hands.index`).

### 2. Clustering: script first, then hands

1. **Script.** Each line's script is the one the cascade or a person set for it; else the page's, from
   `find-the-script`; else, where the line has a reading, the script of its text. Hands are clustered within one
   script only, and a line whose script is unknown waits.
2. **Neighbours.** Within a script, each line's nearest neighbours are read from the vector store's index.
3. **Density clustering** over those neighbours, of the kind that needs no number of hands in advance and leaves
   lines it cannot place unassigned. An unassigned line is shown as "no hand yet", never forced into one.
4. **Page and document as a prior.** Lines of one page usually share a hand, so a line is pulled towards its page's
   majority hand; a run of consecutive lines that all sit nearer another hand marks a second hand on that page and is
   kept as such. The strength of the prior is a setting kept with the clustering's record, not a constant in code.
5. **People's edits are constraints.** Lines a person put together stay together; lines a person separated stay
   apart; a line a person moved stays where it was put.
6. **A clustering run is a record:** the encoder, the settings, the constraints used, the number of hands and of
   unassigned lines, and when. Two runs on the same vectors, settings and constraints give the same hands.

### 3. What a found hand adds to the hand record

A hand may also have a reading guide: its signs, letter forms and habits, each rule citing the checked lines it was
seen on, with example lines by reference (`guides.hand.*` in `reading/reading-guides.md`, #9571). The guide is data
beside the hand, found by the hand's id; this spec adds no field for it.

A found hand is a `Hand` row whose maker is the engine, and a line's membership is a `HandAttribution` whose maker is
the engine and whose certainty is the membership strength. Nothing is stored twice. The record gains:

| Field | Meaning |
|---|---|
| `script` | the script the hand was found within |
| `period_style_guess` | a guess at period and style, from the dated pages the hand's lines sit on and the nearest named hands; marked as a guess |
| `samples` | line ids: those closest to the centre, and the outliers |
| `size` | lines and pages |
| `confidence` | how well separated the hand is from its neighbours |
| `state` | `found`, `sample-to-check`, `taught`, `disagreement-high` |
| `reader`, `measured` | the reader routed to this hand and its measured figures on the hand's sample |

People merge, split, rename and move lines. Each is an audited action with undo. A merge keeps one record and marks
the other as merged into it; a split makes a new record and moves the chosen lines; a move is a person's attribution,
which outranks the engine's. An engine attribution a person has replaced is withdrawn, not deleted.

### 4. Evidence per hand, and the route

- For each new hand a **sample** of 20 to 50 lines is drawn: mostly near the centre, some from the edge, spread over
  pages. The sample is the "check these lines" task.
- The **teacher** reads the sample: the strong readers available, their agreement, and the person's review of the
  sample. The checked sample is ground truth for that hand and is held out of any training on it.
- Per hand, the engine records each candidate reader's error on the checked sample and the readers' agreement, and
  **routes** the hand to the best reader by those figures; lines of that hand are then read by that reader. The choice
  and its figures are on the hand record and on each reading's maker.
- A hand whose readers agree poorly, or whose best reader's error is over the project's bar, is marked
  `disagreement-high` and offered for teaching (`hands.journey.*` in `source/read-any-hand.md`); this spec starts no
  teaching of its own.
- Held-out evaluation splits by whole page, never by lines from training pages, and shows no figure below five held-out
  pages per half, phrased per `hands.journey.plain-words-no-benchmark-vocabulary`.
- Before a sample is read or a hand is taught, the cost is estimated from the hand's size and the readers' measured
  cost per line, and shown.

### 5. New pages, and drift

- A new page's lines are embedded and each joins the nearest hand when it is within that hand's measured spread;
  lines that fit no hand wait, and when enough of them are dense together a new hand starts, in state `found`.
- Per hand, the engine watches drift: the distance of newly joined lines from the hand's centre over time, and the
  routed reader's agreement on them. A hand that drifts past its band is flagged for a fresh sample; nothing is
  re-routed without one.

## What the person sees

- **The Hands view.** Opened from the project's sidebar and from View ▸ Hands. A grid of hands; each cell is a strip
  of sample line pictures with the hand's name, script, size (lines and pages), state, and the chosen reader with its
  measured accuracy on this hand.
- **One hand.** Clicking a hand opens all its lines as picture strips, nearest the centre first, with the outliers
  marked. Dragging lines onto another hand moves them; dragging a hand onto a hand merges; selecting lines and
  choosing Split makes a new hand. Rename is in place ("Scribe A, notary hand"). Every one is one undo.
- **The check task.** A new hand shows "Check these 30 lines": picture beside reading, one line at a time, Accept or
  fix. The cost of reading the sample is shown before it starts.
- **Teaching and models.** Each cell attaches the hand's base+adapter models and embeds
  `hands.journey.one-answer-per-hand` (progress, curve, switch/undo), unifying the ask count with
  `source/read-any-hand.md`.
- **On the page.** A thin coloured bar in the margin beside each line shows its hand, with a legend; a line with no
  hand yet has no bar.
- **In the reader's inspector.** "This line: Hand 3, read by X (measured 6% on this hand)", with the membership
  strength and a link to the hand.
- **Search and filter** take a hand: lines, pages and documents in a hand.
- **Empty.** A project with no lines found says "No hands yet: find lines first"; a project whose lines are not yet
  embedded says so with the action that starts it.
- **Loading.** While lines are embedded or clustered the view shows lines done out of lines to do, and the hands
  found so far; hands a person has edited are never hidden by a run in progress.
- **Error.** If embedding or clustering fails the view shows the reason and the last complete result; a hand whose
  sample could not be read says so on its cell.
- **Acceptance.** Import two public sets in different hands of one script and find lines: the Hands view shows two
  hands with sample strips; merging them shows one; undo shows two; finding hands again keeps a line the person moved
  where they put it.

## CLI and MCP

One command group, each an audited action reachable from MCP by the same name:

| Command | Does |
|---|---|
| `hands list` | the project's hands with script, size, state, reader and measured figures |
| `hands show` | one hand: its samples, outliers, lines and evidence |
| `hands merge`, `hands split` | merge two hands; split named lines into a new hand |
| `hands rename` | set a hand's label |
| `hands assign` | move named lines to a hand |
| `hands sample --hand H` | draw, or show, the hand's sample to check, with the cost estimate |
| `hands find` | embed what is missing and cluster, respecting people's edits |

## Behaviours

- `hands.vectors.one-per-line-with-its-encoder` — **[GAP]** (#8276) every line crop is embedded once; the vector is
  stored beside the line with the encoder's name and version and the picture's hash, and is made again only when the
  picture or the encoder changes.
- `hands.vectors.derived-and-rebuilt` — **[GAP]** (#8276) the line-picture vectors are one table of the project's
  vector store, rebuilt from the pictures when missing; the same vectors serve the hand index and the same-scribe
  proposals, and no second set is computed.
- `hands.cluster.script-first-then-density` — **[GAP]** (#8276) hands are clustered within one script, from nearest
  neighbours and a density method that is given no number of hands; a line it cannot place has no hand.
- `hands.cluster.page-context-is-a-prior` — **[GAP]** (#8276) a line is pulled towards its page's majority hand, and a
  run of lines nearer another hand is kept as a second hand on that page; the prior's strength is a recorded setting.
- `hands.cluster.respects-peoples-edits` — **[GAP]** (#8276) finding hands again keeps together what a person merged,
  apart what a person split, and in place what a person moved.
- `hands.cluster.run-is-a-record-and-repeats` — **[GAP]** (#8276) a clustering run records its encoder, settings,
  constraints, hands and unassigned lines, and gives the same hands when run again on the same inputs.
- `hands.records.found-hand-is-a-hand` — **[PARTIAL]** (#8276) a found hand is a hand record made by the engine and a
  line's membership is an attribution made by the engine with its strength as certainty. Built: `Hand` and
  `HandAttribution` in `models/hands.py` and their actions. Not built: the engine as maker, the added fields.
- `hands.records.script-samples-size-confidence-state` — **[GAP]** (#8276) a found hand carries its script, a period
  and style guess marked as a guess, sample lines from the centre and the outliers, its size, its confidence and its
  state.
- `hands.records.merge-split-rename-move` — **[PARTIAL]** (#8276) merging, splitting, renaming and moving lines are
  audited actions with undo; a person's attribution outranks the engine's, which is withdrawn, not deleted. Built:
  attribute, unattribute and reattribute for one or many segments (`api/routes/document/hands.py`). Not built: merge,
  split, rename, the outranking.
- `hands.evidence.sample-per-hand` — **[GAP]** (#8276, #8302) each new hand gets a sample of 20 to 50 lines from its
  centre and its edge across pages; the checked sample is that hand's ground truth and is held out of training on it.
- `hands.evidence.measured-and-routed` — **[GAP]** (#8276, #8302) each candidate reader's error on the checked sample
  and the readers' agreement are recorded per hand, the hand is routed to the best reader, and the choice with its
  figures is on the hand and on each reading's maker.
- `hands.evidence.low-agreement-flagged` — **[GAP]** (#8276) a hand whose readers agree poorly or whose best reader is
  over the project's bar is marked and offered for teaching; no teaching starts by itself here.
- `hands.evidence.cost-before-teaching` — **[GAP]** (#8276) reading a sample or teaching a hand shows its estimated
  cost first, from the hand's size and the readers' measured cost per line.
- `hands.assign.new-pages-join-or-start` — **[GAP]** (#8276) a new page's lines join the nearest hand within its
  spread, wait when they fit none, and start a new hand when enough of them are dense together.
- `hands.assign.drift-watched` — **[GAP]** (#8276) per hand, the distance of newly joined lines and the routed reader's
  agreement on them are tracked; past the band the hand is flagged for a fresh sample and nothing is re-routed
  without one.
- `hands.view.grid-of-hands` — **[GAP]** (#8276) the app has a Hands view per project: a grid of hands, each a strip of
  sample line pictures with name, script, size, state, chosen reader and measured accuracy.
- `hands.view.open-merge-split-rename` — **[GAP]** (#8276) in the app a hand opens to all its lines as picture
  strips; dragging merges or moves, Split makes a new hand, rename is in place, and each is one undo.
- `hands.view.check-task` — **[GAP]** (#8276, #8302) in the app a new hand offers its sample as one task, picture
  beside reading, accept or fix, with the cost shown first.
- `hands.view.margin-bar-and-inspector` — **[GAP]** (#8276) on a page in the app each line has a thin coloured margin
  bar for its hand with a legend, and the reader's inspector names the line's hand, its reader and the measured
  figure on that hand.
- `hands.view.search-and-filter` — **[GAP]** (#8276) lines, pages and documents can be searched and filtered by hand
  in the app.
- `hands.cli.commands` — **[PARTIAL]** (#8276) `hands list`, `show`, `merge`, `split`, `rename`, `assign`, `sample` and
  `find` exist in the CLI and by the same names over MCP, each an audited action. Built: the generated commands for
  the routes that exist. Not built: these eight.

## Test plan

| Area | Test | Shows |
|---|---|---|
| Vectors | test_line_vector_written_once_with_encoder | a line embedded twice has one vector; a changed crop gets a new one |
| Vectors | test_vectors_rebuilt_from_pictures | dropping the table and finding hands again gives the same vectors |
| Vectors | test_held_out_page_not_in_reader_index | a held-out page's vectors are in no index a reader is chosen from |
| Clustering | test_two_synthetic_hands_are_two_clusters | two fake hands (two well-separated vector clouds) give two hands |
| Clustering | test_scripts_are_never_mixed | lines of two scripts with near vectors stay in separate hands |
| Clustering | test_unplaceable_line_has_no_hand | a lone far line is unassigned |
| Clustering | test_second_hand_mid_page_is_kept | a run of lines nearer another hand stays a second hand on its page |
| Clustering | test_recluster_respects_merge_split_move | a person's three edits survive finding hands again |
| Clustering | test_same_inputs_same_hands | two runs give identical hands |
| Records | test_found_hand_is_engine_made_hand_row | no second table; attribution certainty is the membership strength |
| Records | test_merge_split_rename_move_undo | each action and its undo |
| Records | test_person_attribution_outranks_engine | the engine's is withdrawn, not deleted |
| Evidence | test_sample_spans_centre_edge_and_pages | 20 to 50 lines, from both, over several pages |
| Evidence | test_route_picks_lowest_error_reader | fake readers with known errors; the best is routed |
| Evidence | test_low_agreement_hand_is_flagged | disagreeing fake readers mark the hand |
| Evidence | test_cost_shown_before_sample | the estimate is returned before any read |
| New pages | test_new_lines_join_or_start_a_hand | near lines join; a dense far group starts a hand |
| New pages | test_drift_flags_a_fresh_sample | drifting lines flag the hand and re-route nothing |
| App | HandsViewTests | the grid, one hand's lines, merge and split by drag, rename, the states |
| App | HandMarginBarTests | the bar, the legend, the inspector line |
| CLI | test_hands_cli_commands | each command calls its audited action; MCP names match |
| Measured | test_hands_found_on_public_writer_sets | on public sets where the writer is known, the purity and coverage of the found hands, reported and compared with the last night. Compare page-level and line-level clustering and adopt the winner only at ≥85% purity and ≤10% unassigned lines (v1 defaults) |

The measured test uses public writer-labelled sets through the stress corpus and the usage harness (#8302); no private
page is used.

## Build order

### Stage 1 — Engine

#### Step 1.1 — Line-picture vectors (#8276)
- Behaviours: `hands.vectors.one-per-line-with-its-encoder`, `hands.vectors.derived-and-rebuilt`
- Tests: test_line_vector_written_once_with_encoder, test_vectors_rebuilt_from_pictures, test_held_out_page_not_in_reader_index
- Size: M

Also measures the embedding time per 1,000 lines on a Mac and on Hugging Face Jobs, replacing the estimate above. This
step builds the "Not built" part of `hands.index.nearest-hand-starts-the-new-one`'s vectors; that line keeps its id.

#### Step 1.2 — Clustering (#8276)
- Behaviours: `hands.cluster.script-first-then-density`, `hands.cluster.page-context-is-a-prior`, `hands.cluster.run-is-a-record-and-repeats`
- Tests: test_two_synthetic_hands_are_two_clusters, test_scripts_are_never_mixed, test_unplaceable_line_has_no_hand, test_second_hand_mid_page_is_kept, test_same_inputs_same_hands
- Depends on: 1.1
- Size: M

#### Step 1.3 — Found hands as hand records; merge, split, rename, move (#8276)
- Behaviours: `hands.records.found-hand-is-a-hand`, `hands.records.script-samples-size-confidence-state`, `hands.records.merge-split-rename-move`, `hands.cluster.respects-peoples-edits`
- Tests: test_found_hand_is_engine_made_hand_row, test_merge_split_rename_move_undo, test_person_attribution_outranks_engine, test_recluster_respects_merge_split_move
- Depends on: 1.2
- Size: M

#### Step 1.4 — The sample, the measurement and the route (#8276)
- Behaviours: `hands.evidence.sample-per-hand`, `hands.evidence.measured-and-routed`, `hands.evidence.low-agreement-flagged`, `hands.evidence.cost-before-teaching`
- Tests: test_sample_spans_centre_edge_and_pages, test_route_picks_lowest_error_reader, test_low_agreement_hand_is_flagged, test_cost_shown_before_sample
- Depends on: 1.3
- Size: M

#### Step 1.5 — New pages and drift (#8276)
- Behaviours: `hands.assign.new-pages-join-or-start`, `hands.assign.drift-watched`
- Tests: test_new_lines_join_or_start_a_hand, test_drift_flags_a_fresh_sample
- Depends on: 1.3
- Size: S

#### Step 1.6 — The CLI and MCP commands (#8276)
- Behaviours: `hands.cli.commands`
- Tests: test_hands_cli_commands
- Depends on: 1.4
- Size: S

### Stage 2 — App

#### Step 2.1 — The Hands view: grid, one hand, merge, split, rename (#8276)
- Behaviours: `hands.view.grid-of-hands`, `hands.view.open-merge-split-rename`
- Tests: HandsViewTests
- Depends on: 1.3
- Size: M

#### Step 2.2 — The check task (#8276)
- Behaviours: `hands.view.check-task`
- Tests: HandsViewTests
- Depends on: 2.1, 1.4
- Size: M

#### Step 2.3 — The margin bar, the inspector line, search and filter (#8276)
- Behaviours: `hands.view.margin-bar-and-inspector`, `hands.view.search-and-filter`
- Tests: HandMarginBarTests
- Depends on: 2.1
- Size: M

## Open questions for the manager

1. Which encoder: a general small vision encoder, or the reader's own encoder? Step 1.1 can measure both on public
   writer-labelled sets before one is fixed; either must be bundled or fetched as other models are.
2. Is the found hand's script, state and routed reader stored on the hand record, or on a companion record so that the
   hand a scholar names stays free of engine fields?
3. When a person merges a found hand into a hand they named earlier, which label wins by default?
4. Does routing change a line's reader for future runs only, or does it offer to re-read the hand's existing lines?
5. Where does the Hands view sit: its own sidebar item, or a mode of the Segments pane?
