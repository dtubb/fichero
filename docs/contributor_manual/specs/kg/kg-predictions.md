# Predictions in the knowledge graph — suggested links, the lost record, dating the undated, read this next, the silences — Design Spec (#7364)

> Milestone: kg-predictions
> Spec: kg/kg-predictions.md
> Manual: TBD — a "What Fichero suggests" section, written for a historian: what a suggestion is and how it looks
> unlike something a source says; how to open its reasons and the pages they rest on; accepting, rejecting with a
> reason and undoing; what the link-suggestion model learned from and how to teach it again; the lost record, the
> inferred date, Read Next and Named in Passing.
>
> Design-led (Testing Constitution). **Status: DRAFT 2026-12-09** (from the owner's direction of 2026-12-09,
> paraphrased below; the owner approves). The link predictor was built on the Fichero Server about a year ago and
> never got a user experience. This file is the ONE home of every prediction behaviour (ids `kg.predict.*`). It
> takes over the prediction lines of `kg/kg-enrichment.md`, `kg/kg-entities-and-statements.md` and
> `explore/networks.md` (table "Retired ids" below); those files keep one-line pointers. Kinds of thing are
> `kg/ontological-layer.md`'s; a person's record, the stitch bench and the life band are `kg/people-and-lives.md`'s;
> a thing's record and chain are `kg/things-and-their-lives.md`'s; gaps found by rule, dating from parallels and
> identity across archives are `kg/reconstruct-the-record.md`'s. This file cites their ids and never restates them.
> Tags: **[OK]** built and pinned by a test · **[PARTIAL]** built in part · **[GAP]** designed, not built ·
> **[BROKEN]** built and contradicting the line. Every non-[OK] line cites an issue. All logic is in the Fichero
> Server; the app draws the generated client's answers; text a person reads says "Fichero Server".

## For a historian

A historian reads a few hundred pages and holds, in their head, guesses the pages never state: these two men were
probably kin; this unsigned letter answers one that is lost; this loose sheet must fall between two dates because
of who is alive in it; that box is where the rest of the story will be. Fichero can make the same kind of guess from
everything the project holds, and it can say why.

A suggestion is never a fact. It is drawn differently from anything a source says (dashed, hollow, labelled with
the method that made it), it is in no count, no biography and no export until you accept it, and every suggestion
opens to the lines and pages it rests on. Where Fichero is not sure it says so in words, and where it has not yet
been measured on your project it says that too. You accept, reject with a reason, or leave it; each can be undone.
What you accept becomes your inference, signed by you, never a source's statement.

## Owner direction 2026-12-09 (paraphrased)

1. The link predictor and the kinds of thing exist on the Fichero Server and never got a user experience. Review
   and spec all of it in the template so builders can work through it when tier 6 comes.
2. Aim high: features that would astonish historians and the field. Each claim is cited to its page; the doubtful
   is shown as doubtful. The owner ranks the list (Open questions, 1).
3. Entities are not only people. Objects, places, spirits, saints and hybrids are first-class, and every feature
   here applies to every kind (`kg.predict.every-kind-alike`; the kinds are `kg/ontological-layer.md`'s).
4. Much is already built and already specced: build on it and point at it; the build order is the gap only.
5. The screens are specced as behaviours a builder can build and test, not as "surface it".

## Anyone, on their own archive (owner 2026-12-09; paraphrased)

The point, as for reading hands, is that anyone can do this for their own work: a historian with no knowledge of
machine learning brings an archive, and Fichero finds the entities of every kind, joins identities, dates pages
and proposes missing records; asks them to check a few; learns from what they accept and reject, on their Mac;
measures itself blind on their own held-out material; and says in plain words how good it is and which suggestions
to trust. All of it by itself, with nothing to set up and no machine-learning word on screen. It is a feature of
the app, not a publication. The loop is the shared one, correct, measure, distil
(`compute/correct-measure-distil.md`); this spec fills its contract (`kg.predict.contract-fills-it`) and builds no
second loop. "By itself" means a recipe step that runs on new material and can run where the recipe says
(`kg.predict.each-is-a-recipe-step`, `kg.predict.same-suggestions-wherever-it-ran`). The journey as behaviours is
section I.

The journey, the same for each of the six features and for every kind of entity:

| Moment | What the person meets | Owned by |
|---|---|---|
| **First archive** | pages are read; names of every kind are found and drawn on the page | `layers.entities.shown-on-text-and-image`, `kg.names.measured` |
| **First entities** | names add up to records; likely same-entity joins wait as proposals | `people.record.mentions-add-up-to-a-person`, `things.record.mentions-add-up-to-a-thing`, `people.record.link-is-a-proposal-with-reasons` |
| **First checks** | "Check these 20": the least sure first, one gesture each, a progress line | `correct.ui.least-sure-first`, `correct.ui.one-gesture`, `correct.ui.progress-line`, `people.bench.decide-by-key`, `kg.predict.review-list-group` |
| **It learns** | a row in Activity; nothing to choose; a tenth of what was checked is held back | `kg.predict.training-is-a-job`, `measure.heldout.unit-is-declared`, `loopstate.activity-groups-the-loop` |
| **It says how good it is** | "Of 40 ties you confirmed that it had not seen, it ranked 31 in its first ten. Trust Strong; check Possible." | `kg.predict.measured-on-held-out`, `kg.predict.strength-in-words`, `measure.error.range-is-stated`, `loopstate.models-row-shows-four` |
| **It gets better, and says so** | after more checks: "Better than last time: 31 of 40, was 24." A new model is used only when it measured better; fewer of its suggestions need correcting | `loopstate.switch-only-when-measured-better`, `loopstate.correction-rate-falls`, `kg.predict.retrained-when-the-graph-moves` |
| **Nothing leaves** | figures and held-out sets stay on this Mac | `measure.stays-on-this-machine`, `people.quality.own-project-only` |

## Intent (the design)

Six things a historian can do, each resting on the graph the project already holds, each of any kind of entity:

| # | The feature | What the historian sees | Owned here | Rests on (owned elsewhere) |
|---|---|---|---|---|
| 1 | **The lost record** | "A letter from A to B, between March and June 1702, about the mill, is not held": who, to whom, when, about what, each with its evidence | `kg.predict.lost-record-*` | `record.gap.implied-records-are-inferences` |
| 2 | **Dating the undated** | "Between 1702 and 1709": one line per reason (who was alive, who held the office, what is spoken of as past) | `kg.predict.date-*` | `record.date.proposed-from-parallels`, the hand in `source/read-any-hand.md` |
| 3 | **One identity, every spelling** | One record across spellings, languages and boxes; doubtful joins drawn as doubtful | `kg.predict.identity-support-is-one-reason` only | `people.record.*`, `people.bench.*`, `people.view.life-band`, `kg.entity.variant-spellings-proposed`, `things.record.same-thing-reasons` |
| 5 | **Read this next** | Unread pages ranked by how likely they hold what the historian is after, with why; a run starts from the list | `kg.predict.read-next-*` | `research.ops.learn.kg-proposes-terms` |
| 6 | **The archive's silences** | Those named only in passing, as property or as the object of an act, listed with their own records | `kg.predict.silences-*` | `people.record.unnamed-people-are-kept`, `explore.care.silences-are-visible` |
| 7 | **Across archives** | The same entity in another project or an authority file, with consent and provenance | nothing new | `record.link.*`, `xcorpus.link.*`, `people.xarchive.*`, `people.privacy.a-person-record-never-leaves-unasked`, `kg.enrich.*` |

(4, the same scribe across documents, is `source/read-any-hand.md`'s and `xcorpus.link.same-hand`.)

Under all six sits one thing: **a suggested link** between two entities, made by a named method (the link-suggestion
model, similar wording, a stated rule), stored as a suggestion with its reasons, decided by a person. The code lives
in `fichero-server/src/fichero_server/knowledge/pykeen_predictor.py`, `knowledge/pykeen_inference.py`,
`api/routes/kg/pykeen.py`, `api/routes/kg/predictions.py` and `api/routes/kg/review.py`; in the app, in
`Services/EntityService+KnowledgeGraph.swift` and the unreachable `HeuristicReviewSheet.swift`.

## Prior art (what we adopt)

- **Knowledge-graph embedding for link prediction** (TransE, Bordes et al. 2013; RotatE, Sun et al. 2019; the
  PyKEEN library, Ali et al. 2021) with its standard measures, filtered hits at 10 and mean reciprocal rank on
  held-out triples. Adopted as built: TransE by default. What the field warns of is adopted too: these models are
  weak on small, sparse graphs, so a model that does not beat a plain baseline on the project's own held-out
  statements offers nothing (`kg.predict.measured-on-held-out`).
- **Six Degrees of Francis Bacon**: an inferred tie is shown as inferred, with a confidence the scholar controls,
  and scholars correct it. Adopted as the drawing rule and the decision.
- **The factoid model** of prosopography: what a source says is kept apart from what the editor concludes. An
  accepted suggestion is the editor's conclusion (`kg.predict.accept-makes-a-persons-inference`).
- **Terminus post quem and ante quem**, the diplomatist's method of dating by what a document presupposes; and
  constraint-based dating of charters (the DEEDS project) for the idea that each bound is a stated reason.
- **Selective prediction** (El-Yaniv and Wiener 2010): a method may abstain; an abstention is said, not hidden.
- **Active learning** (uncertainty and expected-yield sampling) for Read Next: the next page to read is the one
  most likely to change what is known. Adopted as a ranked list a person starts, never a run that starts itself.
- **Reading against the grain** (Trouillot, *Silencing the Past*; Hartman; Fuentes): the archive's silences are
  made by who wrote. Adopted as a list that finds who is only spoken about, and never invents a name or a voice.
- **Not adopted:** a model that writes facts into the graph; a score shown as a probability of truth; a generated
  biography or summary (`people.bio.no-model-prose`).

## What exists today (read at `4e3fcbf32f`, 2026-12-09)

Built on the Fichero Server, with what each lacks. "MCP/CLI" means the generated tool and command exist.

| Capability | Code | Tests | MCP/CLI | In the app | Lacks |
|---|---|---|---|---|---|
| Train the link model (TransE, CPU, saved beside the project) | `knowledge/pykeen_predictor.py` `train_model`, `POST /api/kg/pykeen/train` | `tests/unit/kg/test_pykeen_predictor.py` | yes | service method only | runs inside the request; learns from every statement with the object as raw text; no held-out measure |
| Predict for one entity | `predict_for_subject`, `GET /api/kg/pykeen/predict/{entity_id}` | none on the route | yes | service method only | no reasons; score only; rejected ones come back |
| Model loads once per project | `load_model` cache | `tests/unit/kg/test_pykeen_shared_cache.py` | - | - | - |
| A second predictor: jobs, models, stored predictions, verify | `knowledge/pykeen_inference.py`, `/api/kg/pykeen/training-jobs`, `/models/{id}`, `/stored`, `/stored/{id}/verify` | `tests/unit/kg/test_pykeen.py`, `tests/unit/api/test_routes_kg_pykeen.py` | yes | service methods only | held in memory for the whole Fichero Server, not per project, lost on quit (#5181) |
| Review rows: create, list, decide, undo of a decision | `pykeen.create_review`, `pykeen.decide_review` actions | `tests/unit/api/test_routes_kg_pykeen_reviews.py` | yes | service methods only | accepting writes no statement; no reasons list |
| Runs listed; a run applied | `GET /api/kg/predictions`, `POST /api/kg/predictions/{run_id}/apply` | none on either route | yes | service method only | **apply writes statement links above 0.7 with no person** |
| Similar-wording links between statements | `POST /api/kg/predictions/heuristic` | `tests/unit/api/test_routes_kg_predictions.py` | yes | `HeuristicReviewSheet`, unreachable | embeds every statement per call; reject is not stored |
| Retrain after ten review decisions, as a job | `api/routes/kg/review.py` `retrain-link-predictor` | `tests/unit/kg/test_review_queue.py` | - | a row in Activity | counts same-name decisions only |
| Same-entity pairs: candidates, queue, accept, reject, labels | `/api/kg/review/pairs…`, `/graph-candidates`, `/candidates`, `/dedupe`, `/merge`, `/split` | `test_review_queue.py`, `test_kg_dedupe.py`, `test_variant_spellings_to_spec.py`, `test_models_propose_merges_to_spec.py` | yes | entities table merge; no bench | `people.bench.*` (the bench), owned there |
| Triangulation, contradictions, evidence chain | `api/routes/kg/triangulation.py`, `claim_analysis.py` | `test_triangulation.py`, `test_corroboration_is_not_extraction_confidence.py` | yes | triage sheet unreachable (`kg.claim.contradiction-triage`) | used here as reasons |
| Centrality, PageRank, communities, paths, traverse, neighbourhood, similar | `api/routes/kg/graph.py` | `test_graph.py`, `test_graph_reasoning.py` | yes | path and graph views (`kg.render.*`) | a scope and a time (`kg.graph.measures-take-a-scope`) |
| Gaps in a numbered series | `knowledge/implied_gaps.py` | `test_implied_gaps.py` | - | - | the other rules, the list, the lead |
| Scoring a proposed date and place | `knowledge/date_and_place.py` | `test_date_and_place_scorer.py` | - | - | a method that proposes |
| Candidates across archives | `knowledge/cross_archive.py` | `test_cross_archive_candidates.py` | - | - | `record.link.*`, owned there |

Per feature: (1) the series rule and the inference shape exist; the reply rule, the who-to-whom-when fields and the
card do not. (2) The scorer exists; the method and the field do not. (3) Spelling variants, pairs, accept, reject,
merge, split and undo exist on the Fichero Server; the bench, the life band and the blind measurement are
`kg/people-and-lives.md`'s gap. (5) Nothing ranks unread pages. (6) Nothing lists them; unnamed people as records
is `people.record.unnamed-people-are-kept`. (7) The blocking and scoring are built; the decision and the screens are
`kg/reconstruct-the-record.md`'s and `kg/people-and-lives.md`'s gap. What is missing everywhere is the app's
screens and a measure on the project's own held-out statements.

## Foundations this rests on (owned elsewhere, cited here)

- **Where a fact came from: one model, the source model's.** Evidence is source, then page, then segment (a region
  on the image, a line, a word, a stretch of a reading), held as a `SourceAnchor`
  (`source.builds-on-the-anchor`, `source.point.anchor-names-its-segment`, `source.point.by-id-or-span`, owned by
  `source/source-model.md` and `source/segments-and-geometry.md`). A statement is anchored to its passage
  (`layers.statements.anchored-to-a-passage`, `kg.read.cite-to-segment`), and a name to where it is on the page
  (`layers.entities.engine-knows-where-a-name-is`). A reason of a suggestion is a list of those anchors and nothing
  else; this spec adds no second record of where something came from. Opening a reason opens the Reader on that
  segment (`kg.read.sentence-opens-source-highlighted`), and the Reader's names layer
  (`layers.entities.shown-on-text-and-image`, `ui/layers-on-the-source.md`) is where a person sees the entities of a
  page. A suggestion is drawn on no page: it has no ink of its own.
- **A source may be a map or an image.** A place, or an object drawn on a map, is tied to a region of the map as a
  name is tied to a line (`source.geo.place-segment-names-entity`,
  `source.geo.items-and-entities-link-to-locations-on-either-map`, owned by `source/maps-and-georeference.md`). Such
  a region is evidence like any other: a reason may be a map region, a date bound may be the date a map depicts
  (`source.geo.map-depicts-date`), one place across spellings uses the names a place had over time
  (`source.geo.names-over-time`, `names.merge-is-a-proposal`), and a gazetteer match is a claim a person confirms
  (`explore.place.gazetteer-link-is-a-claim`, `gazetteer.links-proposed-confirmed`).
- **Kinds and categories** are `kg/ontological-layer.md`'s and `source/attributes-and-prototypes.md` section 8's
  (`proto.taxonomy.*`), as ruled on 2026-11-21 and 2026-11-30. This spec decides nothing about them.
- **The graph written as prose.** A biography, an object's or a place's history is made by rule from statements,
  every sentence cited, doubt worded as doubt, the original language with its translation
  (`kg.read.biography`, `kg.read.genre.gazetteer`, `kg.para.doubt-is-attribution`, `kg.para.two-paragraphs`,
  `kg.para.no-model-in-the-path`, `people.bio.no-model-prose`; rulings in `kg/kg-readable-representation.md`, steps
  in `kg/kg-paragraph-realisation.md`; for every kind, `ontology.life.one-model-for-every-kind`). An open suggestion
  is never a sentence of it (`kg.para.proposed-is-marked` covers proposed statements; a suggestion is not a
  statement). An accepted one is worded as the historian's inference.
- **Views.** The graph, the life band, the timeline, the map, the network and the tables are Library view modes and
  Reader renditions that share selection and time (`explore.panes.views-are-library-view-modes`,
  `explore.panes.linked-views-share-selection-and-time`, `explore.panes.one-thing-is-a-rendition`); a view a
  historian makes and keeps is a saved view (`explore.saved.is-a-node`, `explore.saved.shareable-as-a-file`). The
  one control "Show Suggested Links" and the one drawing apply in each; this spec adds no view of its own.
- **Searching outside the project.** Looking a name up in an authority file in bulk is `kg/kg-enrichment.md`
  section E; an agent given a goal is the Research window's (`research.window.is-its-own-window`,
  `research.chat.the-agent-proposes-the-person-accepts`, `research.mcp.every-write-is-staged`). A lost record made
  a lead (`kg.predict.lost-record-is-a-lead-never-a-record`) is how this spec hands work to it.

## What the person sees

One vocabulary, in every place: a **suggestion** is drawn dashed and hollow (`explore.inferred.drawn-differently`,
`kg.render.unsure-looks-the-same-everywhere`), carries its method in words ("Link suggestions", "Similar wording",
"Rule: answers a record not held") and a strength in words ("Strong", "Possible", "Weak", "Not yet measured";
`kg.render.bands-come-from-the-engine`), and never a number shown as certainty
(`kg.render.score-is-not-shown-as-certainty`). The verbs are **Accept**, **Reject…** and **Not Now**, the same words
in every menu, button and tooltip (`affordances.commands.one-word-per-verb`).

**Where it lives.**

1. **The Inspector, section "Suggested"**, on any selected entity, under its statements (`kg.entity.select.inspector-shows-entity`).
   Each row is a sentence ("may be: A, godparent of, B"), a dashed leading mark, the strength word and the method.
   Opening a row's disclosure lists its reasons, each a line that opens its page with the words lit
   (`kg.entity.source.row-click-navigates`). Accept, Reject… and Not Now sit on the row and in its context menu
   (`affordances.commands.context-menu-holds-the-objects-commands`). Reject… opens a short menu of reasons. Undo is
   Edit › Undo.
2. **The review list**, group "Suggested" (`kg/review-names-and-statements.md`): the same rows for a folder or a
   page, decided by key as that list is (`review.keyboard-flow`), counted in its progress line (`review.progress-line`).
3. **The tables** (`kg/kg-tables.md`): the Entities table has a "Suggested" column, a count that opens the
   Inspector section; the Statements table has a scope "Suggested" that lists them, dashed. They are in no other row.
4. **The graph and the network**: View › Show Suggested Links, off by default. A suggested link is a dashed, hollow
   line with a legend entry naming the method; choosing it selects the suggestion and the Inspector shows its
   reasons; its context menu holds the three verbs. It adds to no thickness, size or measure.
5. **The Models window**, row "Link suggestions" under the project (`windows.pattern.three-columns`): when it was
   taught, on how many statements about how many names, how it measured, and Teach, Teach Again and Remove. The work
   is a row in Activity (`windows.pattern.work-is-activitys`).
6. **The life page and the life band** (`people.view.life-band`, any kind): a lost record is a hollow mark at its
   inferred span; an inferred date is a hollow span. Each opens its card.
7. **The document's date field** in the Inspector: "between 1702 and 1709, inferred", with a popover of reasons.
8. **The Library**: Knowledge › Read Next… and Knowledge › Named in Passing open ordinary Items lists, each row with
   its reason; Read These starts a recipe run on the selection.

**States.** Empty, with no model: "No suggestions yet. Fichero can learn likely links from the statements you have
checked." and a Teach Link Suggestions… button that opens the Models window row. Empty, with a model: "Nothing
suggested for this name." Too little to learn from: "Not enough checked statements to learn from yet (N of the M
needed)." Loading: a progress line, "Asking the Fichero Server…", and the rows already shown stay. Error: the
reason inline with Try Again (`kg.entity.empty.load-error`); a refused or failed decision is an alert
(`affordances.failure.no-silent-catch`). Stale: "Taught on 12 March, before 240 of your decisions. Teach Again."
Unmeasured or below its baseline: the section says so and offers nothing as Strong.

**iPhone and iPad.** The Inspector section and the review list are the same rows; a swipe shows Accept and
Reject…; the graph toggle is on iPad. Teaching runs on the Mac that hosts the Fichero Server; on iPhone and iPad
the Models row is read-only and says where it runs (`ui/iphone-ipad.md`).

**Acceptance (the whole surface).** On a fixture project with a taught model, a historian selects a name, sees two
dashed rows under "Suggested", opens one to three reasons and from one of them to a page with words lit, accepts
it (it appears among the statements as their own inference, marked), undoes it (it is a suggestion again), rejects
the other with "Wrong person" (it does not come back after Teach Again), turns on Show Suggested Links in the graph
and sees the remaining suggestions dashed and absent from every count.

## Behaviours

### A. One honest predictor on the Fichero Server

- `kg.predict.one-predictor-one-store` — **[BROKEN]** (#7365, #5181) server. One link predictor per project and one
  store of its runs and suggestions, in the project's own database and folder; the second, in-memory predictor
  (`knowledge/pykeen_inference.py`: jobs, models, stored predictions, verify) goes, with its routes, and nothing a
  project predicted is held for the whole Fichero Server or lost on quit. Acceptance: a project's runs and
  suggestions are read back after a restart; a second project sees none of them; one module trains and one
  predicts (a seam counts the code paths). *Test wanted:* test_one_link_predictor.py.
- `kg.predict.suggestion-never-writes` — **[BROKEN]** (#7365) server. No route writes a statement, a link between
  statements or an edge from a prediction without a person's decision. Today
  `POST /api/kg/predictions/{run_id}/apply` saves statement links above 0.7 for every statement in the project.
  It goes; what it found becomes suggestions. Acceptance: after a train and a predict on a fixture, the statement and
  link tables are unchanged; the apply route is gone from the contract. *Test wanted:* test_no_route_applies_predictions.py.
- `kg.predict.per-project-and-rights` — **[BROKEN]** (#7365, #5181) server. Runs, suggestions and decisions are read
  and written under the project's permissions like every knowledge-graph route
  (`source.rights.engine-wide-stores-follow-the-library`); a suggestion never names an entity or rests on a page
  its reader may not see. *Test wanted:* test_one_link_predictor.py.
- `kg.predict.too-little-to-learn-says-so` — **[OK]** with fewer statements than the minimum the trainer trains
  nothing, saves nothing and answers with the reason and the counts. Pinned:
  fichero-server/tests/unit/kg/test_pykeen_predictor.py::test_skips_training_below_minimum_corpus.
- `kg.predict.model-loads-once-per-project` — **[OK]** a project's saved model is read from disk once per process
  and shared by every caller, weights only. Pinned:
  fichero-server/tests/unit/kg/test_pykeen_shared_cache.py::test_same_library_loads_once_across_many_callers,
  fichero-server/tests/unit/kg/test_pykeen_shared_cache.py::test_load_model_uses_torch_weights_only.
- `kg.predict.trained-on-what-a-person-kept` — **[PARTIAL]** (#7366) server. The model learns from statements a
  person accepted or attested, with both ends as entity ids (`kg/kg-store-and-query.md`, Stage 2), never from proposed
  statements, rejected ones, sensitive ones or an object kept as raw text. Built: triples from every statement
  with an object (`_gather_triples`,
  fichero-server/tests/unit/kg/test_pykeen_predictor.py::test_extracts_svo_triples_from_claims); sensitive
  statements left out of the other builder
  (fichero-server/tests/unit/api/test_routes_kg_predictions.py::test_build_minimal_triples_excludes_sensitive_claims_and_deduplicates).
  Not built: the accepted-only rule; ends as ids. *Test wanted:* test_link_predictor_training_job.py.
- `kg.predict.training-is-a-job` — **[PARTIAL]** (#7366) server. Teaching is a queued job on the local model lane:
  a row in Activity with its counts, held by the pause, kept across a quit, cancellable; the request that starts it
  returns at once. Built: the retrain after review decisions is such a job
  (fichero-server/tests/unit/kg/test_review_queue.py::test_the_retrain_after_enough_decisions_is_one_queued_job).
  Not built: `POST /api/kg/pykeen/train` trains inside the request. *Test wanted:* test_link_predictor_training_job.py.
- `kg.predict.run-card-says-what-it-learned-from` — **[PARTIAL]** (#7366) server. Each run keeps: when, the method
  and its settings, how many statements about how many entities of which kinds, the moment of the newest decision
  it saw, its held-out figures, and whether it is in use. Built: a run record and its list
  (`KnowledgePredictionRun`, `GET /api/kg/predictions`). Not built: the counts by kind, the cut-off, the figures.
  *Test wanted:* test_link_predictor_training_job.py.
- `kg.predict.retrained-when-the-graph-moves` — **[PARTIAL]** (#7366) server. The answer for a project says how many
  decisions and statements are newer than the run in use ("stale by N"); a retrain is queued after a stated number
  of new decisions of any kind (a same-entity decision, a suggestion decision, a corrected statement), never while
  one waits. Built: every ten same-entity decisions (`RETRAIN_EVERY_N_LABELS`). Not built: the other decisions; the
  stale count. *Test wanted:* test_link_predictor_training_job.py.
- `kg.predict.runs-on-the-cpu-within-a-budget` — **[PARTIAL]** (#7366, #5370, #4987) server. Teaching runs on the
  CPU (`runtime.pytorch.device-chosen` in `ai/local-runtimes.md` owns any change of device), one at a time, inside
  the memory budget of local model runs, and yields to a person's reading. Built: the CPU is fixed in code. Not
  built: the budget and the yielding. *Test wanted:* test_link_predictor_training_job.py.

### B. A suggestion, its reasons, its strength

- `kg.predict.suggestion-carries-its-reasons` — **[GAP]** (#7367) server. Every suggestion is stored with the
  reasons it rests on, as ids: the statements of the nearest known cases (the same relation between like entities),
  the neighbours the two ends share, the pages that name both, a corroboration or a contradiction
  (`api/routes/kg/triangulation.py`, `claim_analysis.py`), each as the anchor of its segment on its page (a line, a
  word, a region of an image or of a map; "Foundations" above). A suggestion with no
  reason a person can open is not offered. Acceptance: on a fixture, every suggestion returned has at least one
  reason that resolves to a stretch on a page. *Test wanted:* test_suggestion_reasons.py.
- `kg.predict.strength-in-words` — **[GAP]** (#7367, #6766) server. The answer carries a band, strong, possible or
  weak, set from the project's own held-out measure (`kg.render.bands-come-from-the-engine`), and `not measured`
  where there is none; the raw score is kept for sorting and is never the band. The fixed 0.7
  (`kg.confidence.thresholds-replace-the-constants`) goes. *Test wanted:* test_link_predictor_measured.py.
- `kg.predict.measured-on-held-out` — **[GAP]** (#7367, #6386) server. Each run is scored on accepted statements
  held out of its training (filtered hits at 10 and mean reciprocal rank), beside two plain baselines (the most
  frequent object of the relation; shared neighbours); the figures are on the run card. A run that does not beat
  both baselines offers no suggestion and says so. Where the project has a check set
  (`kg.names.measured`, `record.measure.one-report-and-a-gate`) the figures join its report. Acceptance: a fixture
  with a planted pattern scores above both baselines; a shuffled one scores below and returns no suggestion with
  the reason. *Test wanted:* test_link_predictor_measured.py.
- `kg.predict.rejected-is-remembered` — **[PARTIAL]** (#7367) server. A rejected suggestion is never offered again
  for the same two ends and relation, by any method, and rejected ones are negative examples at the next teaching.
  Built: the decision row is kept with its state
  (fichero-server/tests/unit/api/test_routes_kg_pykeen_reviews.py::test_prediction_review_persists_and_transitions).
  Not built: the filter on new suggestions; the negatives. *Test wanted:* test_suggestion_reasons.py.

- `kg.predict.contract-fills-it` — **[GAP]** (#7367, #5941) server. Each suggesting step (suggest links, date the
  undated, find lost records, rank what to read next) declares the six-part contract of
  `stepcontract.every-step-declares-six`: what it makes, what a correction of it is (an accept, a reject with its
  reason, a corrected date), its held-out unit, its error figure, what teaches it and when it is switched. From
  that alone it gets the shared loop: a decision is ground truth kept apart and attributed
  (`correct.truth.apart-and-attributed`), "cannot tell" teaches nothing (`correct.truth.unsure-teaches-nothing`),
  the held-out draw and the figure with its range (`measure.heldout.unit-is-declared`,
  `measure.error.range-is-stated`), accept rates never shown as errors (`measure.rates-are-not-errors`), and a new
  model used only when it measured better (`loopstate.switch-only-when-measured-better`). This spec writes no
  second copy of any of them. *Test wanted:* test_link_predictor_measured.py.

### C. Deciding

- `kg.predict.decide-is-one-audited-action` — **[PARTIAL]** (#7368) server. Accept, Reject and Not Now are each one
  audited action with who and when, each undoable, each telling open windows
  (`review.decision-is-one-audited-action`). Built: `pykeen.decide_review`, with its undo
  (fichero-server/tests/unit/api/test_routes_kg_pykeen_reviews.py::test_prediction_review_persists_and_transitions).
  Not built: creating the row is not undoable; accepting leaves the statement to the caller.
  *Test wanted:* test_suggestion_decisions.py.
- `kg.predict.accept-makes-a-persons-inference` — **[GAP]** (#7368) server. Accepting writes, in the same action,
  one statement whose asserter is the person, whose basis is `inferred`
  (`kg/kg-confidence-and-provenance.md`, section H), and whose provenance names the method, the run and the reasons
  it was accepted on; it cites no page as its source until the person attaches one. It is read everywhere as the
  person's inference (`hermeneutic.shown.as-the-persons-everywhere`), never as a source's statement, and undoing
  the accept removes it. *Test wanted:* test_suggestion_decisions.py.
- `kg.predict.reject-takes-a-reason` — **[PARTIAL]** (#7368) server. A rejection carries one of a short list of
  reasons (wrong entity, wrong relation, wrong time, already stated, cannot tell) and an optional note; the reason
  is kept as a label for teaching (`knowledge/decision_labels.py`). Built: a free note on the decision. Not built:
  the list. *Test wanted:* test_suggestion_decisions.py.
- `kg.predict.models-account-cannot-decide` — **[GAP]** (#7368, #5416) server. A decision by an agent's or a
  model's account is refused; it may read suggestions and their reasons (`people.record.person-decides`).
  *Test wanted:* test_suggestion_decisions.py.

### D. Where a suggestion is seen (the app)

- `kg.predict.inspector-suggested-section` — **[GAP]** (#7369, #4759) app. The Inspector of a selected entity of any
  kind has a section "Suggested" under its statements: one row per open suggestion, strongest first, each a
  sentence with a dashed leading mark, the strength word and the method; the section header counts them; the empty,
  too-little, loading, error, stale and unmeasured states read as "What the person sees" says. a11y:
  `kg.suggested.section`, `kg.suggested.row.<id>`. *Test wanted:* SuggestedLinksSectionTests.swift.
- `kg.predict.row-opens-its-evidence` — **[GAP]** (#7369) app. A row's disclosure lists its reasons in words ("B is
  godparent to two of A's siblings"; "named together on 4 pages"), each opening its page with the words lit through
  the one anchor builder (`kg.entity.source.one-anchor-builder`); a reason whose page the reader may not see says
  so and opens nothing. *Test wanted:* SuggestedLinksSectionTests.swift.
- `kg.predict.decide-in-place-with-undo` — **[GAP]** (#7369) app. Accept, Reject… and Not Now are on the row, in its
  context menu and in the Knowledge menu for the selection; Reject… shows the reasons as a menu; a decided row
  leaves the list and Edit › Undo brings it back; a refusal or failure is an alert naming the reason. a11y:
  `kg.suggested.menu.accept`, `kg.suggested.menu.reject`, `kg.suggested.menu.not-now`.
  *Test wanted:* SuggestedLinksSectionTests.swift.
- `kg.predict.app-reads-the-generated-client` — **[PARTIAL]** (#7369, #3677) app. Every prediction call goes through
  the generated client and a store (`kg.render.one-typed-path-to-the-engine`). Built: service methods for every
  route (`EntityService+KnowledgeGraph.swift`). Not built: they send hand-written paths and return raw data; no
  store; no view reads them. *Test wanted:* SuggestedLinksSectionTests.swift.
- `kg.predict.review-list-group` — **[GAP]** (#7370, #4828) app. The review list of a folder or a page has a group
  "Suggested" holding the open suggestions among its names, decided by the list's own keys and verbs
  (`review.keyboard-flow`, `review.verbs-in-place`, `review.row-shows-its-evidence`), counted apart in its progress
  line. *Test wanted:* SuggestionReviewListTests.swift.
- `kg.predict.tables-show-open-suggestions` — **[GAP]** (#7370) app. The Entities table has a sortable "Suggested"
  column (a count that opens the Inspector section); the Statements table has a scope "Suggested" listing them
  dashed, with the three verbs; no suggestion is a row of any other scope. *Test wanted:* SuggestionReviewListTests.swift.
- `kg.predict.similar-statements-are-one-more-method` — **[PARTIAL]** (#7370, #4828) server and app. Links between
  statements of similar wording are suggestions like any other: the same store, reasons, verbs and drawing, the
  method named "Similar wording"; a rejection is kept. `HeuristicReviewSheet` goes
  (`one-path.app.claim-review-sheets`). Built: the route, for one entity or all, skipping linked pairs
  (fichero-server/tests/unit/api/test_routes_kg_predictions.py::test_heuristic_predictions_filters_existing_links_and_entity_scope);
  the sheet, unreachable. Not built: the one store; it embeds every statement on every call.
  *Test wanted:* test_similar_statement_suggestions.py.
- `kg.predict.drawn-unlike-a-statement` — **[GAP]** (#5551, #5032) app. In the graph of `kg/kg-rendering.md`,
  View › Show Suggested Links (off by default, said in the view's legend when on) draws each open suggestion as a
  dashed, hollow line, never as a sourced link is drawn; choosing one selects the suggestion; its context menu
  holds the three verbs; with the control off nothing suggested is drawn. *Test wanted:* SuggestedLinkDrawingTests.swift.
- `kg.predict.shown-in-the-network` — **[GAP]** (#5551, #5032) app. The network view of `explore/networks.md` obeys
  the same control and drawing; a suggested link adds to no edge weight, node size, measure, community or layout
  force, and the nodes-and-edges tables (`explore.network.as-a-table`) list it under its own kind.
  *Test wanted:* test_network_leaves_suggestions_out_of_measures.py.
- `kg.predict.never-in-a-count-or-export-unasked` — **[GAP]** (#5551, #5032) server. An open suggestion is in no
  count, biography, chain, paragraph, search hit, RDF or GEXF export; an export may include them only when asked,
  each marked as a suggestion with its method. *Test wanted:* test_network_leaves_suggestions_out_of_measures.py.
- `kg.predict.model-row-in-the-models-window` — **[GAP]** (#7371) app. The Models window lists, under the project,
  a row "Link suggestions": its detail shows when it was taught, on how many statements about how many names by
  kind, the held-out figures in a sentence ("of 40 ties you had confirmed and it had not seen, it ranked 22 in its
  first ten"), stale by how much, and Teach, Teach Again and Remove; teaching is a row in Activity and the window
  keeps no job list (`windows.pattern.work-is-activitys`). *Test wanted:* LinkSuggestionModelRowTests.swift.
- `kg.predict.train-says-what-it-will-do` — **[GAP]** (#7371) app. Before teaching, one sentence says what it learns
  from, where it runs and about how long ("Learns from 1,240 checked statements, on this Mac, about a minute;
  nothing leaves the Mac"); with too little it says how much is needed and the button is disabled with that reason
  (`affordances.look.disabled-says-why`). *Test wanted:* LinkSuggestionModelRowTests.swift.
- `kg.predict.nothing-to-set-up` — **[GAP]** (#7371, #5941) app. Nothing about suggestions asks a person to choose
  a model, a setting or a number, and no control is needed to start a teaching: the recipe's step does it
  (`kg.predict.journey.teaches-by-itself`). The row in Models shows the four things every step's row shows
  (`loopstate.models-row-shows-four`) in the journey's sentences (`kg.predict.journey.plain-words-no-model-vocabulary`);
  Teach Again and Remove are there for a person who wants them, and nothing needs them.
  *Test wanted:* LinkSuggestionModelRowTests.swift.
- `kg.predict.mcp-and-cli` — **[PARTIAL]** (#7371, #4760) tools. An agent or a script can teach, read suggestions
  with their reasons and read runs; it cannot decide. Built: generated tools and commands for every route
  (`fichero-cli/src/fichero_cli/openapi_surface_generated.py`). Not built: the refusal; the removed routes leave
  the surface. *Test wanted:* test_suggestion_decisions.py.

### E. The lost record

- `kg.predict.lost-record-from-what-answers-it` — **[GAP]** (#7372, #5032) server. Two rules join the list of
  `record.gap.implied-records-are-inferences` (which owns the list, the inference record and making it a lead): a
  held record that answers, acknowledges or continues one not held ("in reply to yours of", "as I wrote"), and a
  held act that cites one not held. Each yields one inference per lost record, resting on the stretch that implies
  it. Built: the series rule (`knowledge/implied_gaps.py`). *Test wanted:* test_lost_record_inference.py.
- `kg.predict.lost-record-fields-have-reasons` — **[GAP]** (#7372) server. A lost record's inference carries what
  can be said of it, each with its reasons and its own strength: from whom and to whom (the held record's parties,
  reversed, or the cited parties), when (an interval: before the held record, after what it answers, bounded by
  `kg.predict.date-interval-from-what-is-named`), about what (the terms the held record quotes or repeats), where it
  may be (the series, the correspondent's own papers). A field with no reason is absent, not guessed.
  *Test wanted:* test_lost_record_inference.py.
- `kg.predict.lost-record-is-a-lead-never-a-record` — **[GAP]** (#7372) server. A lost record is never a document, a
  statement or an entity's attestation; it is in no count; a person may dismiss it, or make it a lead
  (`research.ops.learn.kg-proposes-terms`), and when the record is found and imported the lead closes onto it.
  *Test wanted:* test_lost_record_inference.py.
- `kg.predict.lost-record-card` — **[GAP]** (#7374) app. A lost record shows as a hollow mark on the life band and
  the timeline at its interval, in the life page's gaps (`people.bio.gaps-are-shown`) and in the review list's
  group "Not held"; its card reads as a sentence ("A letter from A to B, between March and June 1702, about the
  mill, is not held"), each part opening its reasons and their pages, with Dismiss and Make a Lead; empty,
  loading and error states as the Inspector's. *Test wanted:* LostRecordCardTests.swift.

### F. Dating the undated

- `kg.predict.date-interval-from-what-is-named` — **[GAP]** (#7373, #5341) server. For a document with no written
  date, one method returns the widest interval every bound allows: after the earliest date each named entity is
  attested as existing, acting or holding the office it is named with; before the latest; after any event the text
  speaks of as past; within the life of whoever acts. It is stored as `record.date.proposed-from-parallels` stores
  its range (a qualifier with the basis `inferred`, never a written date), and the two methods' ranges are kept
  apart with their names. The hand as evidence is `source/read-any-hand.md`'s. *Test wanted:* test_date_interval_from_constraints.py.
- `kg.predict.date-bounds-are-listed-and-switchable` — **[GAP]** (#7373) server. The answer lists every bound with
  the statements and pages it rests on and their strength; a bound resting on a proposed or doubtful statement is
  marked doubtful and widens nothing by itself; asking again with a bound switched off returns the interval
  without it; bounds that cannot all hold return no interval and name the ones that clash.
  *Test wanted:* test_date_interval_from_constraints.py.
- `kg.predict.date-interval-measured-against-the-written` — **[GAP]** (#7373, #5545) server. On documents whose
  written date a person confirmed, with that date hidden, the method is scored by
  `record.measure.date-and-place-against-the-written` (built: `knowledge/date_and_place.py`) plus one figure of its
  own, the share whose written date falls inside the interval, with the interval's median width; the figures are on
  the method's card and set the strength words. *Test wanted:* test_date_interval_from_constraints.py.
- `kg.predict.date-interval-shown-with-reasons` — **[GAP]** (#7374) app. The document's date field in the Inspector
  reads "between 1702 and 1709, inferred", in the suggestion drawing; its popover lists the bounds in words, each
  opening its page, with a switch per bound; Use as My Dating makes it the person's date, marked as theirs, and
  can be undone; on the timeline (`explore/time.md`) it is a hollow span, counted with the undated until accepted
  (`explore.time.undated-is-counted`). *Test wanted:* InferredDateFieldTests.swift.

### G. Read this next

- `kg.predict.read-next-ranks-unread-pages` — **[GAP]** (#7375) server. For a question a person poses by selecting
  it (an entity, a lost record, a gap in a life or a chain, a term, an open suggestion), one route ranks the
  project's pages that are unread or read only in draft by how likely each holds something on it, from what is
  known without reading them: the catalogue fields and dates, the place in shelf order beside pages that do, the
  names in a draft reading, the hand, the series. Pages already read and checked are not ranked.
  *Test wanted:* test_read_next_ranking.py.
- `kg.predict.read-next-says-why` — **[GAP]** (#7375) server. Each ranked page carries its reasons in words with
  what they rest on ("same box and month as three letters to B"; "draft reading has the surname twice") and a
  strength word; a page with no stated reason is not listed. *Test wanted:* test_read_next_ranking.py.
- `kg.predict.read-next-starts-a-run` — **[GAP]** (#7375) app. Knowledge › Read Next… on a selection opens an Items
  list of the ranked pages, each row with its reason and strength; Read These starts the project's reading recipe
  on the selected rows as any run starts (`source/recipes-run.md`), with its cost said first; nothing is read
  unasked. Empty: "Nothing unread looks likely for this. N pages are unread." *Test wanted:* ReadNextListTests.swift.
- `kg.predict.read-next-is-measured` — **[GAP]** (#7375) server. When pages from a list have been read and checked,
  the list's card says how many of the first N held what was sought, against the same number drawn at random from
  the unread; a ranking that does no better than random says so on the list. *Test wanted:* test_read_next_ranking.py.

### H. The silences, and every kind

- `kg.predict.silences-named-only-in-passing` — **[GAP]** (#7376) server. One route lists the entities of a set
  whose every mention is in a non-acting position: named among goods, as the one spoken about, given, sold, held,
  baptised or buried, never as the one who acts, signs or speaks; with those who have no name
  (`people.record.unnamed-people-are-kept`). Each row carries its mentions and positions, and the count is a range
  where joins are doubtful (`people.card.counts-are-over-answers-with-their-state`). No name, kin or attribute is
  supplied that a source does not give, and a person listed among goods is a person
  (`kg.card.person-is-never-under-thing`, `people.care.a-person-held-in-slavery-keeps-their-own-life`).
  *Test wanted:* test_silences_list.py.
- `kg.predict.silences-view` — **[GAP]** (#7376) app. Knowledge › Named in Passing opens an Items list for the
  selected folder or project: one row per such person or thing, with how they are named, by whom, on how many
  pages; a row opens its life page (`people.life.any-entity-with-a-history`). The list's foot says how many pages
  of the set are unread (`explore.care.silences-are-visible`). Empty: "Everyone named here also acts in some
  record." *Test wanted:* SilencesViewTests.swift.
- `kg.predict.identity-support-is-one-reason` — **[GAP]** (#7376, #6386) server. Where the link model supports that
  two records are one entity (they keep the same company), that support is one labelled reason on the same-entity
  proposal of `people.record.link-is-a-proposal-with-reasons` and `things.record.same-thing-reasons`, beside the
  spelling, the dates and the places; it never accepts, merges or raises a proposal past a doubtful reading
  (`record.confidence.capped-by-the-reading`). *Test wanted:* test_predictions_for_any_kind.py.
- `kg.predict.every-kind-alike` — **[GAP]** (#7376, #1678) server. Every route of this spec takes an entity of any
  kind or set of kinds of `kg/ontological-layer.md` (a person, a place, an object, a spiritual being, a hybrid, an
  entity known only by the sources' own category): a suggested link may join any two, a lost record may be from or
  to an institution or about a thing, a date bound may be a building's or an office's span, the silences list
  things and beings as it lists people. No route refuses or ranks lower for kind
  (`ontology.agency.any-kind-fills-the-agent-role`). *Test wanted:* test_predictions_for_any_kind.py.

### I. The person's journey (the product; owner 2026-12-09)

The same shape as `hands.journey.*` in `source/read-any-hand.md`, for entities, joins, dates, lost records and
suggested links, of every kind. The loop under it is `compute/correct-measure-distil.md`'s
(`kg.predict.contract-fills-it`); these lines are what a person with no knowledge of machine learning meets.

- `kg.predict.journey.one-answer-per-project` — **[GAP]** (#7391, #5941) server. One answer per project gives, for
  each thing Fichero suggests (names of each kind, same-entity joins, dates, lost records, suggested links) and
  for each kind of entity where the figures differ, where the person is on the journey: found and not yet checked
  (how many); asking for checks (how many more teach it); learning; measured (the sentence, below); and whether it
  is better than last time. Every screen of the journey draws this answer (`loopstate.answer-carries-the-measure`)
  and works nothing out for itself. Acceptance: a fixture project at each of the five moments returns that moment
  with its counts for each of the five things. *Test wanted:* test_suggestions_journey_answer.py.
- `kg.predict.journey.plain-words-no-model-vocabulary` — **[GAP]** (#7391, #5836) server. Every sentence of the
  journey is made by the Fichero Server in plain words about the person's own material: "Of 40 joins you checked
  that Fichero had not seen, it got 31 right", "Trust Strong; check Possible", "Better than last time: 31 of 40,
  was 24", "Check 12 more and Fichero can learn from them". No sentence, label, menu item or tooltip of these
  surfaces says model, training, embedding, epoch, threshold, score, precision, recall, hits or calibration; the
  technical figures sit behind Details (`hands.journey.plain-words-no-benchmark-vocabulary` is the same rule for
  hands). Acceptance: a word list is checked against every string the answer can return and against the views'
  string catalogue. *Test wanted:* test_suggestions_journey_answer.py.
- `kg.predict.journey.asks-for-the-checks-that-teach-most` — **[GAP]** (#7391, #6280) server. For each thing it
  suggests, the Fichero Server offers a short list to check (twenty by default): the ones whose answer would teach
  it most, least sure first (`correct.ui.least-sure-first`), spread over kinds so that things, places and beings are
  asked about as people are, with one in ten drawn at random and held back from teaching
  (`measure.heldout.unit-is-declared`). A "cannot tell" is a fine answer and teaches nothing
  (`correct.truth.unsure-teaches-nothing`). *Test wanted:* test_suggestions_journey_answer.py.
- `kg.predict.each-is-a-recipe-step` — **[GAP]** (#7391, #5941) server. "By itself" means a recipe step (Recipe,
  Step, Tool): suggest links, date pages, find lost records, rank what to read next and teach link suggestions are
  each a step in the job registry with its contract (`stepcontract.every-step-declares-six`,
  `stepcontract.every-stage-and-workflow-is-trainable`), beside the steps that exist for finding names
  (`recipes-run.steps.find-names-tag-words`) and joining identities (`people.contract.linking-fills-it`). The
  project's recipe runs them on new material when it arrives (`activity.auto.on-add-from-recipe`), the project
  says so in its list of what runs by itself (`activity.auto.what-runs-by-itself`), and a person can run any of
  them later on a selection, a folder or a kind. Each is a row in Activity. *Test wanted:* test_suggestion_steps_in_the_registry.py.
- `kg.predict.same-suggestions-wherever-it-ran` — **[GAP]** (#7391, #5458) server. Each of those steps runs where
  the recipe says (`compute.run.where`, `designer.place.per-step-place-covers-every-place`): on this Mac, which is
  the default and needs nothing; through a cloud call only where a step's tool needs one and the project allows
  it; or as part of the whole recipe run on a cluster or on Hugging Face Jobs, which sends its results back
  (`compute.job.recipe-is-a-slurm-chain`, `compute.tune.one-trainer-three-places`). Wherever it ran, what lands is
  the same suggestions in the same store with the same reasons (`compute.recipe.done-is-landed`), measured on the
  same held-out decisions by the same loop, and nothing that ran elsewhere decides anything. *Test wanted:*
  test_suggestion_steps_in_the_registry.py.
- `kg.predict.journey.teaches-by-itself` — **[GAP]** (#7392, #5941) server. The recipe decides (owner ruling,
  2026-12-09). Where teach link suggestions, or any other step of this spec, is a step of the project's recipe, it
  runs by itself, the first time and every time after: when a thing Fichero suggests has enough checked decisions
  to learn from, the step runs in the place the recipe puts it, within the recipe's caps and its allow-cloud
  setting (`kg.predict.same-suggestions-wherever-it-ran`), with no offer and no click. The default recipe has the
  step, on this Mac. Where a step is not in the recipe, nothing runs it by itself: the person chooses to run it
  later on a selection, in the place they pick. There is no separate rule for a first teaching. Either way it is a
  row in Activity that can be paused or cancelled, and it yields to a person's reading. *Test wanted:*
  test_suggestions_journey_loop.py.
- `kg.predict.journey.measures-blind-and-says-which-to-trust` — **[GAP]** (#7392, #5545) server. After each
  teaching Fichero tests itself on the person's own decisions that it was not shown, and says the result in one
  sentence with its range (`measure.error.range-is-stated`). The strength words are fitted to that test: Strong is
  used only where, on the held-back decisions, suggestions of that strength were right about nine times in ten,
  and the sentence says so ("Of 20 it called Strong, you had accepted 18"); where the test is too small to say, no
  suggestion is called Strong and the sentence says how many more checks would settle it. The figures stay on
  this Mac (`measure.stays-on-this-machine`). *Test wanted:* test_suggestions_journey_loop.py.
- `kg.predict.journey.takes-over-by-itself-and-says-so` — **[GAP]** (#7392, #4951) server. What was newly learned is
  used only when it measured better than what was in use (`loopstate.switch-only-when-measured-better`); then it
  takes over by itself, says "Better than last time" with both figures, and can be put back in one undo; when it
  is not better the old one stays and the answer says "No better yet" with what would help. Over time the share
  of suggestions a person corrects falls, and the answer shows it (`loopstate.correction-rate-falls`).
  *Test wanted:* test_suggestions_journey_loop.py.
- `kg.predict.journey.app-how-it-is-doing` — **[GAP]** (#7393, #5941) app. Knowledge › How Fichero Is Doing opens one
  page for the project (the same rows as the Models window's, `windows.pattern.opens-on-the-row`): a row for each
  thing Fichero suggests, each with its moment, its sentence, which words to trust, and "Check N" where checks
  would help; a disclosure per row holds Details. Empty: "Nothing found yet. Add pages and Fichero starts by
  itself." Loading and error as the Inspector's. a11y: `kg.journey.page`, `kg.journey.row.<thing>`,
  `kg.journey.check`. *Test wanted:* SuggestionsJourneyTests.swift.
- `kg.predict.journey.app-asks-and-tells-where-you-work` — **[GAP]** (#7393, #5499) app. The ask and the telling
  come to the person where they already are, as status lines and never as alerts (they ask for no decision): the
  review list's head says "Check these 20 and Fichero can learn from them" and opens on them; after a teaching,
  the Inspector's "Suggested" header and the review list's progress line (`correct.ui.progress-line`) carry the
  sentence once ("Fichero learned from your 60 checks: 31 of 40 right, was 24"); on iPhone and iPad the same lines
  are read and the checks are made by swipe. *Test wanted:* SuggestionsJourneyTests.swift.

## Retired ids (2026-12-09)

| Retired id | Was in | Now |
|---|---|---|
| `kg.compare.link-prediction-is-a-suggestion` | `kg/kg-entities-and-statements.md`, Step 7.4 | `kg.predict.suggestion-never-writes`, `kg.predict.suggestion-carries-its-reasons`, `kg.predict.measured-on-held-out` |
| `explore.network.predicted-links-are-suggestions` | `explore/networks.md` | `kg.predict.shown-in-the-network`, `kg.predict.drawn-unlike-a-statement`, `kg.predict.accept-makes-a-persons-inference` |
| the prediction half of `kg.enrich.ux` | `kg/kg-enrichment.md` | `kg.predict.inspector-suggested-section`, `kg.predict.tables-show-open-suggestions` |
| the prediction half of `kg.enrich.mcp-cli` | `kg/kg-enrichment.md` | `kg.predict.mcp-and-cli` |
| the inventory line "PyKEEN link prediction" | `kg/kg-enrichment.md` | "What exists today" above |

## Build order

Server before app; existing routes first; each step ships alone. Stage 1 waits for `kg/kg-store-and-query.md`
Stage 2 (statement ends as ids). Stage 3's steps each wait for the step of another spec named beside them.

### Stage 1 — One honest predictor on the Fichero Server

#### Step 1.1 — One predictor and one store per project; no route writes a link by itself (#7365)
- Behaviours: `kg.predict.one-predictor-one-store`, `kg.predict.suggestion-never-writes`, `kg.predict.per-project-and-rights`
- Tests: test_one_link_predictor.py, test_no_route_applies_predictions.py
- Size: M

Server. Removes `knowledge/pykeen_inference.py`, its routes and the apply route; regenerates the contract.

#### Step 1.2 — Training is a job on what a person kept; the run's card; the CPU and the memory budget (#7366)
- Behaviours: `kg.predict.trained-on-what-a-person-kept`, `kg.predict.training-is-a-job`, `kg.predict.run-card-says-what-it-learned-from`, `kg.predict.retrained-when-the-graph-moves`, `kg.predict.runs-on-the-cpu-within-a-budget`
- Tests: fichero-server/tests/unit/kg/test_pykeen_predictor.py, test_link_predictor_training_job.py
- Depends on: 1.1
- Size: M

Server.

#### Step 1.3 — A suggestion carries its reasons, a measured band in words, and what was rejected stays rejected (#7367)
- Behaviours: `kg.predict.suggestion-carries-its-reasons`, `kg.predict.strength-in-words`, `kg.predict.measured-on-held-out`, `kg.predict.rejected-is-remembered`, `kg.predict.contract-fills-it`
- Tests: test_suggestion_reasons.py, test_link_predictor_measured.py
- Depends on: 1.2
- Size: M

Server. Waits for `compute/correct-measure-distil.md` Steps 1.1 to 2.2 (the contract and the held-out draw).

#### Step 1.4 — Decide with a reason as one audited action with undo; accepting makes the person's inference (#7368)
- Behaviours: `kg.predict.decide-is-one-audited-action`, `kg.predict.accept-makes-a-persons-inference`, `kg.predict.reject-takes-a-reason`, `kg.predict.models-account-cannot-decide`
- Tests: fichero-server/tests/unit/api/test_routes_kg_pykeen_reviews.py, test_suggestion_decisions.py
- Depends on: 1.3
- Size: M

Server.

### Stage 2 — Where a suggestion is seen

#### Step 2.1 — Suggested links in the Inspector, read through the generated client (#7369)
- Behaviours: `kg.predict.inspector-suggested-section`, `kg.predict.row-opens-its-evidence`, `kg.predict.decide-in-place-with-undo`, `kg.predict.app-reads-the-generated-client`
- Tests: SuggestedLinksSectionTests.swift
- Depends on: 1.4
- Size: M

App.

#### Step 2.2 — Suggestions in the review list and the tables; the old sheet goes (#7370)
- Behaviours: `kg.predict.review-list-group`, `kg.predict.tables-show-open-suggestions`, `kg.predict.similar-statements-are-one-more-method`
- Tests: SuggestionReviewListTests.swift, test_similar_statement_suggestions.py
- Depends on: 2.1
- Size: M

App, with one server change (the similar-wording route writes to the one store).

#### Step 2.3 — Drawn unlike a statement in the graph and the network; never in a count (#5551)
- Behaviours: `kg.predict.drawn-unlike-a-statement`, `kg.predict.shown-in-the-network`, `kg.predict.never-in-a-count-or-export-unasked`
- Tests: SuggestedLinkDrawingTests.swift, test_network_leaves_suggestions_out_of_measures.py
- Depends on: 2.1
- Size: M

Server (the counts and exports), then app. Waits for the network view of `explore/networks.md` for its second line.

#### Step 2.4 — The link-suggestion model's row in the Models window; MCP and CLI (#7371)
- Behaviours: `kg.predict.model-row-in-the-models-window`, `kg.predict.train-says-what-it-will-do`, `kg.predict.nothing-to-set-up`, `kg.predict.mcp-and-cli`
- Tests: LinkSuggestionModelRowTests.swift, fichero-mcp/tests/test_mcp_generated.py
- Depends on: 1.2
- Size: M

App and tools. Waits for `ui/windows-models-recipes-training.md` Stage 1 (the three columns).

### Stage 3 — What a historian came for

#### Step 3.1 — The lost record: what a surviving record answers, cites or continues (#7372)
- Behaviours: `kg.predict.lost-record-from-what-answers-it`, `kg.predict.lost-record-fields-have-reasons`, `kg.predict.lost-record-is-a-lead-never-a-record`
- Tests: test_lost_record_inference.py
- Depends on: 1.3
- Size: M

Server. Waits for `kg/reconstruct-the-record.md` Step 3.2.

#### Step 3.2 — Dating the undated: an interval from who and what is named, each bound with its reason (#7373)
- Behaviours: `kg.predict.date-interval-from-what-is-named`, `kg.predict.date-bounds-are-listed-and-switchable`, `kg.predict.date-interval-measured-against-the-written`
- Tests: test_date_interval_from_constraints.py
- Depends on: 1.3
- Size: M

Server. Waits for `kg/reconstruct-the-record.md` Step 1.1.

#### Step 3.3 — The lost record and the inferred date, shown where the historian reads (#7374)
- Behaviours: `kg.predict.lost-record-card`, `kg.predict.date-interval-shown-with-reasons`
- Tests: LostRecordCardTests.swift, InferredDateFieldTests.swift
- Depends on: 3.1, 3.2
- Size: M

App. Waits for `kg/people-and-lives.md` Step 4.1 (the life band) for the mark on the band.

#### Step 3.4 — Read this next: unread pages ranked for a question, with why, and a run started from the list (#7375)
- Behaviours: `kg.predict.read-next-ranks-unread-pages`, `kg.predict.read-next-says-why`, `kg.predict.read-next-starts-a-run`, `kg.predict.read-next-is-measured`
- Tests: test_read_next_ranking.py, ReadNextListTests.swift
- Depends on: 1.3
- Size: M

Server, then app.

#### Step 3.5 — The archive's silences, and every kind alike (#7376)
- Behaviours: `kg.predict.silences-named-only-in-passing`, `kg.predict.silences-view`, `kg.predict.identity-support-is-one-reason`, `kg.predict.every-kind-alike`
- Tests: test_silences_list.py, test_predictions_for_any_kind.py, SilencesViewTests.swift
- Depends on: 1.3
- Size: M

Server, then app. Waits for `kg/people-and-lives.md` Steps 1.1 and 1.3 and `kg/ontological-layer.md` Step 1.1.

### Stage 4 — The person's journey

#### Step 4.1 — The journey as one answer per project, in plain words; the checks that teach most; each a recipe step, the same wherever it ran (#7391)
- Behaviours: `kg.predict.journey.one-answer-per-project`, `kg.predict.journey.plain-words-no-model-vocabulary`, `kg.predict.journey.asks-for-the-checks-that-teach-most`, `kg.predict.each-is-a-recipe-step`, `kg.predict.same-suggestions-wherever-it-ran`
- Tests: test_suggestions_journey_answer.py, test_suggestion_steps_in_the_registry.py
- Depends on: 1.3
- Size: M

Server. Waits for `compute/correct-measure-distil.md` Steps 3.1 and 4.1.

#### Step 4.2 — It teaches itself on this Mac, measures itself blind, says which suggestions to trust, and takes over only when better (#7392)
- Behaviours: `kg.predict.journey.teaches-by-itself`, `kg.predict.journey.measures-blind-and-says-which-to-trust`, `kg.predict.journey.takes-over-by-itself-and-says-so`
- Tests: test_suggestions_journey_loop.py
- Depends on: 4.1
- Size: M

Server.

#### Step 4.3 — The journey where the historian works: the ask, the telling, and one page of how it is doing (#7393)
- Behaviours: `kg.predict.journey.app-how-it-is-doing`, `kg.predict.journey.app-asks-and-tells-where-you-work`
- Tests: SuggestionsJourneyTests.swift
- Depends on: 4.2
- Size: M

App. Stage 4 may be built straight after Stage 1 and Step 2.1; it does not wait for Stage 3.

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | the drawing of a suggestion; the strength words; the sentence of a lost record and of an inferred date | the Swift files named above |
| Availability (Swift) | y | the Inspector section, the menu commands and the Models row are reachable | same |
| Backend (pytest) | y | one store; nothing written undecided; training set; job; reasons; held-out measure; decisions and undo; the lost record; the interval; the ranking; the silences; any kind | the pytest files named above |
| MCP | y | read and teach tools; a decision refused to a model's account | `fichero-mcp/tests/test_mcp_generated.py` |
| CLI | y | the same commands | `fichero-cli/tests/` |
| Click-around (XCUITest, Mac) | y | the acceptance walk of "What the person sees" | to write |
| iPhone (iOS) | y | the Inspector section; swipe to decide | to write |
| iPad | y | the same, and the graph control | to write |
| Load (#4634) | y | teaching on 50,000 statements stays inside the memory budget and leaves the Mac usable; a suggestion list answers in bounded queries | to write |

Hard gate: the same suggestions, with the same reasons and states, from the Fichero Server, MCP, CLI and the app;
no suggestion in any count.

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual + screenshot | y | TBD (the Manual line above) |
| Contributor | developer docs | y | this spec; `docs/contributor_manual/architecture/fichero-server/KG_ENDPOINTS.md` (Step 1.1 removes routes it lists) |
| AI / agent | MCP tool description | y | generated |
| Scripter | CLI `--help` | y | generated |
| Reference | capability/endpoint reference | y | generated |

## Preview harness

`SuggestedLinksPreview` renders the Inspector section from fixed rows in each state (two suggestions, one open to
its reasons; empty with no model; too little; loading; error; stale; unmeasured), and `SuggestedLinkDrawingPreview`
a small graph with one sourced and one suggested link. Both are the source of the manual's pictures.

## Accessibility identifiers

The Inspector section is `kg.suggested.section`, a row `kg.suggested.row.<id>`, a reason `kg.suggested.reason.<id>`;
the verbs are `kg.suggested.menu.accept`, `kg.suggested.menu.reject` and `kg.suggested.menu.not-now`; the graph
control is `kg.suggested.show-in-graph`; the Models row is `models.link-suggestions.row` with
`models.link-suggestions.teach` and `models.link-suggestions.remove`; the cards and lists are `kg.lost-record.card`,
`kg.date.inferred.popover`, `kg.read-next.list`, `kg.read-next.read-these` and `kg.silences.list`.

## UX completeness

| Control (a11y id) | Label | Tooltip/help text | Localized key | Verified by |
|---|---|---|---|---|
| `kg.suggested.menu.accept` | Accept | "Keep this as your own inference. It is not a source's statement." | `kg.suggested.accept` | [MISSING] |
| `kg.suggested.menu.reject` | Reject… | "Say why. Fichero will not suggest it again." | `kg.suggested.reject` | [MISSING] |
| `kg.suggested.menu.not-now` | Not Now | "Leave this suggestion for later." | `kg.suggested.not-now` | [MISSING] |
| `kg.suggested.show-in-graph` | Show Suggested Links | "Draw what Fichero suggests, dashed. Suggestions are in no count." | `kg.suggested.show` | [MISSING] |
| `models.link-suggestions.teach` | Teach / Teach Again | "Learn likely links from the statements you have checked. Runs on this Mac." | `models.links.teach` | [MISSING] |
| `kg.read-next.read-these` | Read These | "Read the selected pages with this project's recipe." | `kg.readnext.read` | [MISSING] |

## Open questions for the owner

1. **Which of the six leads.** Recommendation: the manager's order, 1 to 3 first (the lost record, dating the
   undated, one identity across spellings), because each ends in something a historian can check against a page
   within a minute; then the silences (6), which needs only positions already in the statements; then Read Next (5),
   which needs unread pages with catalogue fields to be worth its measure; across archives (7) last, behind consent.
   Stage 1 and Steps 2.1 and 2.2 come before any of them.
2. **Is the link model worth keeping on a small project?** The field's evidence is that embedding models are weak
   under a few thousand statements. Recommendation: keep it behind its measure (`kg.predict.measured-on-held-out`):
   it offers nothing until it beats two plain baselines on the project's own held-out statements, and the plain
   methods (shared neighbours, similar wording, stated rules) carry the surface until then.
3. **What accepting makes.** Recommendation: the person's inference, basis `inferred`, with no source page
   (`kg.predict.accept-makes-a-persons-inference`), shown apart from sourced statements; the alternative (a sourced
   statement citing the pages of its reasons) reads as if a source said it.
4. **Where Read Next and Named in Passing live.** Recommendation: commands in the Knowledge menu that open ordinary
   Items lists, as written; the alternative is two sidebar rows under each project, which the sidebar's rulings
   (`ui/sidebar-crud.md`) would have to admit.
5. **Keys.** The three verbs reuse the review list's keys. Should Show Suggested Links have a chord? Recommendation:
   none until it is used enough to earn one (`affordances.commands.frequent-has-a-chord`).
6. **Teaching by itself: settled, the recipe decides.** The earlier draft kept the first teaching for the person's
   click. The owner's ruling of 2026-12-09 settles it: a step that is in the recipe runs by itself, wherever the
   recipe puts it and within the recipe's caps and allow-cloud setting, re-teaching included; a step that is not
   in the recipe is run by the person later, on a selection, in the place they pick. No separate first-teaching
   rule (`kg.predict.journey.teaches-by-itself`, `kg.predict.each-is-a-recipe-step`). Using what was learned stays
   behind its measure (`kg.predict.journey.takes-over-by-itself-and-says-so`). Left for the owner: how many checked
   decisions is "enough" before a teaching step runs. Recommendation: the trainer's own minimum for a run at all,
   and no Strong until the held-back test is large enough to say.
7. **One file or two.** The screens are in this file's section D with "What the person sees". If the owner wants
   the knowledge screens (suggestions, kinds, the life page) drawn together, they move to one `ui/` spec with these
   ids kept. Recommendation: keep them here until the life page of `kg/people-and-lives.md` Stage 2 is built, then
   decide with it in hand.
