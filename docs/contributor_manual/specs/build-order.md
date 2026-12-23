# Build order — which milestone the harness works, top to bottom

> ONE ordered list, read by `builder milestone`, `builder queue` and the loop (spec `harness/issues-and-labels.md`): the
> harness briefs the first milestone here that still has open issues, unless a person names one. The owner orders the whole
> list, by dragging it in the console (`builder status`, Milestones), which commits this file on branch `build-order` as a
> tiny batch the loop checks and lands; the order the loop uses is the landed one. `builder triage --order` proposes
> additions at the end, as a diff, never writes it. `Parked` is not ordered: buckets and lists that are not milestones.
>
> One source per fact (owner 2026-12-03). This file is the only order of milestones. The reasons for the order are the
> master plan's (`roadmap/master-plan-2026-11-28.md`, section 7). The phases, dates, releases and lane counts are
> `roadmap.yaml`'s, which names each phase's milestones in this file's order (`builder roadmap check` refuses a list
> that is not). The owner's rulings on issues are `roadmap/questions.yaml`'s answers; a line below cites one as
> `question N`.
>
> Ordered 2026-12-01 (manager, for the owner; questions 31 to 52): seven tiers, one finished before the next, then the
> standing tracks that run beside every tier. Within a tier the milestones go fewest open `[GAP]` and `[BROKEN]` first.
>
> One exception to "one finished before the next" (owner ruling 2026-12-08): tier 2, `recipes-run` and `activity` (lines 9 and
> 10), is worked beside tier 1 from 2026-12-08, not after it, so Alpha 1 (20 December: Find Regions, Find Lines and Read
> on 200 pages) can be met. Tier 1 keeps its lanes. `source-model` stays in tier 1 and does not hold Alpha 1. Tiers 3 to
> 7 keep the rule.
>
> A second exception (owner ruling 2026-12-15, #7819): the knowledge graph and the entity taxonomy come early and are worked on
> for Alpha. Tier 6's knowledge milestones (lines 21 to 32) are worked beside tiers 1 to 5 from 2026-12-15, in their own lanes
> (`roadmap.yaml`, phase `knowledge`), not after tier 5. Their order by step, across milestones, is the table "The Alpha order"
> of kg/entities-things-and-places.md, the umbrella spec for entities, things and places; this file still orders the milestones.
> Alpha 1 has no fixed date (owner ruling 2026-12-15): it ships when the first taxonomy and knowledge screens land.

## Format

The builder chooses work from this file by itself, so the format is fixed:

- Tiers: one bullet per tier, in order: `- tier <N> · <name> · planned: <names or none>`. `planned` names
  milestones the tier will hold that are not on GitHub yet (`roadmap.yaml` plans them); they get no line in the In order
  list until they exist.
- Standing tracks: one bullet per track: `- track <id> · <name> · milestone: <names, comma-separated, or none> · <how it is worked>`.
- In order: one numbered line per milestone, every tier's milestones in tier order, then the tracks' milestones:

  `<n>. ` + the milestone in backticks + ` — <tier N | track id> · GAP <g> · BROKEN <b>[ · Spec: <path>][ · Also: <path>, <path>] — <text>`

  `GAP` and `BROKEN` count the behaviour bullets tagged `[GAP]` or `[BROKEN]` (`issue_reconcile.parse_bullets`, the
  bullet's first tag) in the line's `Spec` and `Also` files; `-` when the line names no spec. `Spec` is the one spec
  whose build order places the milestone's issues (`builder milestone`); `Also` lists the others it owns. Paths are
  under `docs/contributor_manual/specs/`. The text after the last ` — ` is for people; it has no backticks and no
  `Spec:`. Within a tier the lines go fewest `GAP` + `BROKEN` first, ties in the order they had; `-` lines go last.
- Parked: bullets, not ordered.

A console reorder keeps each line's text, so a line dragged into another tier keeps its old tag until it is edited.
Counts recounted 2026-12-03 (milestone audit; eleven lines changed); the lines were not re-sorted, the order is the owner's. Recount when a spec's tags change.

## Tiers

- tier 1 · the source model and the engine under it: documents, pages, the segment store, attributes and kinds; launch, the transport, audited writes, live updates, undo and trash, getting pages in; how the code is laid out, with the Swift core module that lets unit tests run without the app · planned: entities-things-and-places (the umbrella spec's own steps, beside tiers 1 to 5; owner 2026-12-15, #7819; it replaces entity-taxonomy, planned 2026-12-10 and never created)
- tier 2 · the runner and Activity: the job queue, recipe runs, pause and resume, the Activity pane · planned: none
- tier 3 · segments: geometry, readings and the segment editor · planned: segments-and-geometry, segment-editor (their issues sit on source-model meanwhile)
- tier 4 · reading and learning: read any hand, the readers, ground truth scored on the marked pages; the learning loop (correct, measure, train, keep only if better) and the places it trains · planned: none
- tier 5 · recipes: the processing model first (one vocabulary, what each step makes, names generated from Set Up's answers, the finished source: source/processing-model.md), then the Recipe Designer, the Recipes window, recipe runs and recipes that run by themselves, in the words recipe, step, tool, instructions and ingredients · planned: none
- tier 6 · structured data and the knowledge graph: entries, entity cards on the attributes system, the graph · planned: structured-data, attributes-and-prototypes, kg-entities-and-statements
- tier 7 · the rest: sharing, search, export, explore, the shell, engine and providers, testing and release · planned: capture (#373, question 32), citations-and-bibliography (after export-roundtrip; spec export/citations-and-bibliography.md, written 2026-12-11)

## Standing tracks

- track builder-speed · builder speed and the one-path removals (architecture/one-path.md; speed specs harness/builder-throughput.md and perf/multi-machine-reliability.md) · milestone: Builder, test-environment-contract · its own lane beside every tier: slow tests nightly, a fast tier per step, hosted checks within the [ci] caps (question 51)
- track security-deps · security and dependencies · milestone: Security and dependencies · its own lane beside every tier (roadmap.yaml phase security-deps): a weakness or an outdated package is cheapest the week it is found, so this track always has a lane. Inside it, by risk: remote code execution and secret exposure; authentication and authorisation; transport; update path and signing; dependency vulnerabilities; algorithm agility; scanner baselines; routine updates
- track reds-on-integration · the reds on integration · milestone: none · a red on integration comes back as a brief to the lane that made it
- track owner-bugs · the owner's bugs · milestone: none · the owner-bugs lane of the queue
- track engine-bugs · the engine's bugs, log errors and speed · milestone: Bugs - Testing - Lint - Engine, Bugs - Log Errors, Performance - Engine · by bug and priority, one issue at a time, beside every tier (#3929: question 36); speed by perf/engine-and-runner-speed.md (the token-free bench) and perf/app-speed.md. Buckets, so no In order line

## Recipes consolidation order (review of 2026-12-19, #8125)

> One order of one-day steps for the recipes, runs, vocabulary, languages, errors and teaching work, from the review of
> 2026-12-19 (the two reviews are kept with the manager's data). It is not a milestone list and the builder does not read
> it: `## In order` below is the only order of milestones, and a step here becomes work when an issue for it is filed on
> its milestone. Parts, not stages, so that no spec's "Stage N" is confused with it. The order puts measurement and the
> error contract first (part 0: fixtures, the step-outcome ledger, the generic checks), then runner reliability (part 1,
> with the translation completion fix), the vocabulary and tiers (2), generic chainable steps with no language assumed (3),
> the collapse of the default workflows into steps with settings (4), the Recipes window (5), one Compare (6) and teaching
> per step (7). **Lane marks:** **[O]** is for one long-context lane working step after step (the steps share files and each
> depends on the one before); **[P]** is independent and can go to parallel workers. Test names are proposals except where
> a spec names them. Steps 0.1 to 0.4 are the brief of #8125 and are not filed twice.

### Part 0: measure, the error contract, the language fixtures

| # | Step | Spec lines | Files | Test | Lane |
|---|---|---|---|---|---|
| 0.1 | Shared fixtures for five script families, with provenance and the render script | #8125; add a section to `source/languages-scripts-signs.md` | a new languages folder in the server's test fixtures, one sub-folder per family | `test_every_family_fixture_has_provenance_and_renders` | P |
| 0.2 | The 17 per-step-kind tests over the five families; known failures as strict expected failures naming their line | `correct-measure-distil.md` section F; `source.onboard.defaults.matrix-measured` (#5969) | a new `test_step_kinds_across_scripts` in the languages unit tests | the 17 tests themselves | O |
| 0.3 | The ratchet and the generated coverage table | #8125 | `scripts/`, the contributor manual's testing page | `test_no_step_kind_loses_a_script_family` | P |
| 0.4 | Replace the fixtures that look private or copyrighted (after question 2) | none yet; add to the Testing Constitution | the files in question 2 | `test_every_fixture_has_a_provenance_line` | P |
| 0.5 | The step contract gains `errors` and `languages`; every step kind declares both and its measure | `correct-measure-distil.md:175` (`stepcontract.every-step-declares-six`), `:189`; #5545; master plan 3.6 | `fichero-server/src/fichero_server/recipes/jobs.py` (the `Job` dataclass, `DISTIL`) | `test_every_step_kind_declares_measure_errors_and_languages` | O |
| 0.6 | The step-outcome ledger: one row per step per page, written by both the workflow path and the Python-routine path | a new section in `runner-reliability.md`; `recipes-run.md` (what a run records) | `fichero-server/src/fichero_server/recipes/runner.py` (`_run_card`, `_run_workflow`), a new outcomes module in the recipes package, the schema | `test_every_card_kind_writes_one_outcome_row_per_page` | O |
| 0.7 | Generic output checks: empty, repetition, script mismatch, refusal, anchoring, length ratio; pure functions with no language list | `stepcontract.errors.generic-checks`; `engine-silent-failures.md` (its 13 GAP lines) | a new output-checks module in the recipes package; delete the marker lists in `fichero-server/src/fichero_server/workflows/tools/output_quality.py:49-72` | step 0.2's test 17 turns green in five families | O |
| 0.8 | Wire the checks into reading, normalise, translate, names and catalogue as row warnings; `extraction_invariants` becomes a warning | the same | `fichero-server/src/fichero_server/recipes/runner.py`, `fichero-server/src/fichero_server/workflows/builder.py` (after `tool_fn`) | `test_a_wrong_script_answer_is_a_warning_on_the_row` | O |
| 0.9 | Rates over time: error and warning rate per step kind, model and language, served and shown on Activity's Recipes tab | `activity-pane.md` (the Recipes tab lines) | a route under `/api/recipes/`; `fichero/fichero/Views/Activity/Pane/ActivityRecipesView.swift` | `test_rate_by_week_counts_failures_and_warnings` | P |
| 0.10 | One edit-distance and one error-rate function, on grapheme clusters; word error rate skipped without spaces | `training-and-evaluation.md` (scorers) | `fichero-server/src/fichero_server/workflows/transcription_accuracy.py`; remove the copies in `llm/multilingual.py`, `compare_readings.py:212`, `training/evaluation.py:481` | step 0.2's test 15 | P |

### Part 1: runner reliability

One lane, in this order; each touches `fichero-server/src/fichero_server/recipes/runner.py` or `fichero-server/src/fichero_server/execution/jobs.py`.

| # | Step | Spec lines | Files | Test | Lane |
|---|---|---|---|---|---|
| 1.1 | `_did_no_page` counts real pages for every card kind; the three-in-a-row rule reads the ledger | `recipes-run.md` (halting); `compute/runner-reliability.md` | `fichero-server/src/fichero_server/recipes/runner.py:1546-1573` | `test_a_python_step_losing_some_pages_does_not_stop_the_run` | O |
| 1.2 | Use `MAX_ATTEMPTS` or delete it: a page that fails three times is set aside with a reason | `activity-pane.md:3289` | `fichero-server/src/fichero_server/execution/jobs.py:79`, `:2886` | `test_a_page_failing_three_times_is_set_aside_with_its_reason` | O |
| 1.3 | Honour or remove `timeout_seconds`; a step that exceeds it fails as a typed kind | `runner-reliability.md` (failure kinds) | `fichero-server/src/fichero_server/workflows/builder.py:639`, `types.py:631` | `test_a_tool_past_its_time_fails_as_timed_out` | O |
| 1.4 | The automatic re-read decides by failure kind, not by matching message text | `runner-reliability.md` | `fichero-server/src/fichero_server/workflows/page_retry.py:21-34`, `fichero-server/src/fichero_server/llm/failure.py` | `test_retry_is_decided_by_kind_whatever_the_words` | O |
| 1.5 | A `disk-full` kind; the rate-limited row says paused | `runner-reliability.md:191`, `:864`, `:1098` | `fichero-server/src/fichero_server/llm/failure.py`; the spec line | `test_disk_full_pauses_with_its_sentence` | O |
| 1.6 | The resume guard holds across processes | `compute/runner-reliability.md` | `fichero-server/src/fichero_server/api/routes/workflow_execution/core.py:573` | `test_two_resumes_of_one_run_start_one` | O |
| 1.7 | Verify, then fix, a child sub-workflow's checkpoint on resume | `compute/runner-reliability.md` | `fichero-server/src/fichero_server/workflows/subworkflow.py` | `test_a_resumed_parent_does_not_rerun_a_finished_child` | O |
| 1.8 | A recipe run says paused where a step says paused | `recipes-run.md:907` | `fichero-server/src/fichero_server/recipes/runner.py` | `test_recipe_run_and_step_use_one_word_for_paused` | O |
| 1.9 | The failure alert is shown by the app | `runner-reliability.md:607-642`, `:849` | the app's `RunFailurePrompt` and its caller | an app test that a failed run presents it | P |
| 1.10 | A shipped workflow that fails to parse fails the build's test, not silently at launch | `compute/runner-reliability.md` | `fichero-server/src/fichero_server/workflows/default_workflows.py:102-117` | `test_every_shipped_graph_parses` | P |
| 1.11 | Cloud batch retry is reached from the runner | `recipe-steps-at-scale.md:235`, `:272` | `fichero-server/src/fichero_server/recipes/runner.py` | `test_failed_batch_lines_are_retried_once` | P |
| 1.12 | The 100-page and 5,000-page runs, on synthetic pages, recording memory and time | `recipes-run.md:272`, `:392`, `:402`; `runner-reliability.md:431-441` | a slow test and its fixture maker | `test_100_pages_finish_and_memory_stays_flat` | P |
| 1.13 | Translation completion is per language and per source reading: English complete, add French, correct one source segment, and only the necessary outputs rerun (codex review of 2026-12-19) | `recipes-run.translate.done-is-per-language-and-source` [BROKEN] (#6212, #6452); `processing-model.md`, "Steps that chain" | `fichero-server/src/fichero_server/recipes/done.py` | `test_translation_done_is_per_language_and_source` | O |

### Part 2: one vocabulary, and tiers

| # | Step | Spec lines | Files | Test | Lane |
|---|---|---|---|---|---|
| 2.1 | (**pointers done 2026-12-19, #8125**; approval of the ruling stays open) Approve `processing-model.md` (question 3); replace the eight vocabulary copies with pointers; fix `workflows.md:54` and question 8, `architecture/vocabulary.md`, the glossary | section 3 | docs only | `test_the_ruling_sentence_appears_in_one_spec` (a docs guard) | O |
| 2.2 | Names are written into the recipe | `processing-model.md` build order, Stage 1 (Steps 1.1 to 1.3) | `fichero-server/src/fichero_server/recipes/names.py`, `start.py` | `test_step_carriers_name_no_language` (named in the spec) | O |
| 2.3 | "Stage" leaves the screen: "Choose the Steps", "Skip This Step" | `recipe-designer.md:192`, `:162` | `fichero/fichero/Models/SetupFlow.swift:37` and the stage pages | a string test | P |
| 2.4 | Activity rows say the step and the tool in words; `ask-a-model` has a name | `activity-pane.md` (`activity.names.*`, `:1391`) | the row naming in the engine and `ActivityMonitorRow` | `test_no_row_is_named_from_a_shipped_graph` | P |
| 2.5 | Step and tool tiers: `Job.tier`, `ToolDef.tier` from `features.yaml`; lists and the palette filter by them | `release-channels-and-feature-tiers.md:295-312` (#5299); master plan 2.2; `recipe-tools.md:146` | `fichero-server/src/fichero_server/recipes/jobs.py`, `fichero-server/src/fichero_server/workflows/types.py:688`, `features.yaml`, the palette | `test_a_dev_tier_tool_is_not_offered_on_a_release_build` | P |
| 2.6 | Tiers for the 17 step kinds that have none | the table at `release-channels-and-feature-tiers.md:315-322` | `features.yaml` | `test_every_step_kind_has_a_tier` | P |
| 2.7 | Delete the dead views and the "Create Chain" placeholder | the review of 2026-12-19, the workflow editor | the four dead view families; `ContentView+DetailLayout.swift:240` | the build passes; a guard that no view is unreferenced | P |

### Part 3: no language assumed, and chainable steps

One lane for 3.1 to 3.6 (they share `start.py`, `answers.py` and the carriers); the sweep in 3.7 to 3.9 is parallel, one worker per file group, each turning expected failures from step 0.2 green.

| # | Step | Spec lines | Files | Test | Lane |
|---|---|---|---|---|---|
| 3.1 | Normalise profiles as data; a generic profile; the neutral carrier | `processing-model.md` section G; build order Stage 2 (Steps 2.1, 2.2) | a new folder of normalise profiles under the recipes seed data, `start.py:45-54`, a new `normalise.json` | `test_level_prompts_come_from_a_profile` (named in the spec) | O |
| 3.2 | Translate as a generic step with `from` and `into`; the neutral carrier; no default target | `recipe-designer.md` section 6b; `:900` | `start.py:787`, `text_translate.py:62`, `translate.py:109`, a new `translate.json` | `test_a_translation_records_its_language` | O |
| 3.3 | Chains: `translate_into` becomes a list of hops; each hop a step that reads the hop before; a step kind may appear more than once | conflict 8; #7162 | `fichero-server/src/fichero_server/recipes/answers.py:127`, `:220-243`; `stages.py:140-144`; `recipe.py` | step 0.2's test 8 (two hops, each tied to the source line) | O |
| 3.4 | Every derived reading ties to its source segment | `source.tie.*` (#6415, #6443); `processing-model.md:374-379` | `fichero-server/src/fichero_server/workflows/tool_outputs.py`, the writers of normalise and translate output | `test_every_reading_of_a_line_points_at_that_line` | O |
| 3.5 | The library's languages (after question 1): one setting; a helper that resolves page, then project, then library | `languages-scripts-signs.md:246-247` | `fichero-server/src/fichero_server/llm/language_policy.py`, `lang_detect.py:66-79` | `test_no_tool_defaults_to_a_language` (a guard over tool signatures) | O |
| 3.6 | Helpers say which languages they know; none substitutes English | `processing-model.md` build order Stage 2 | `fichero-server/src/fichero_server/knowledge/spacy_ner.py:372`, `spacy_svo.py`, `llm/multilingual.py`, `language_guess.py` | `test_helpers_say_the_languages_they_know` (named in the spec) | O |
| 3.7 | The sweep, text tools: cleaning, reflow, passes, consistency, entity writer | `processing-model.md` section L | `text_cleaning.py`, `text_passes.py`, `text_reflow.py`, `ocr_cleanup.py`, `consistency_check.py:40`, `_entity_writer.py:296` | step 0.2's tests 6, 9 and 12 | P |
| 3.8 | The sweep, extraction and dates | `processing-model.md` section L | `extractors.py:1789`, `:2771-2787`, `histdate.py`, `diary_entries.py`, `catalogue_step.py:298-420`, `split_chapters.py:20` | step 0.2's test 11; `test_a_language_name_maps_to_its_registry_code` | P |
| 3.9 | The sweep, vision and prompts | `processing-model.md` section L | `vision_base.py`, `handwriting.py`, `transcribe_review.py`, `economy_htr.py`, the 15 workflow files | `test_no_shipped_prompt_names_a_language` | P |
| 3.10 | The bake-off passes every language | `training-and-evaluation.md:824-913` | `fichero-server/src/fichero_server/recipes/bakeoff.py:413` | `test_a_two_language_project_tells_readers_both` | P |
| 3.11 | The app: translation targets and locales from the engine | `processing-model.md` section L | the three files there | an app test that the list is the engine's | P |

### Part 4: one step for many saved graphs

Depends on Stages 2 and 3. One lane: every step edits the same folder and the same resolver.

| # | Step | Spec lines | Files | Test | Lane |
|---|---|---|---|---|---|
| 4.1 | Old ids resolve: a table from each retired id to a step with a setting | `processing-model.md` section J, rules 1 to 3; build order Stage 7 (Step 7.1) | `fichero-server/src/fichero_server/workflows/default_workflows.py`, a new alias table | `test_every_shipped_graph_maps_to_a_step_and_old_ids_resolve` (named in the spec) | O |
| 4.2 | Readers: the 11 reading graphs become two steps plus profiles | section J rows 1 to 4 | the `transcribe_*` files; `recipes/seed/` profiles | a test that the old graph and the step would send the same request | O |
| 4.3 | Lines and regions: five graphs become two steps | section J | the `detect_regions*` files | the same comparison | O |
| 4.4 | Images: seven graphs become operations of one step | section J | the image files; the recipes package's prepare modules | the same comparison | O |
| 4.5 | The five built-in recipes | section J | `fichero-server/src/fichero_server/recipes/seed/` | `test_built_in_recipes_check_clean` | O |
| 4.6 | The six step kinds with both a graph and a Python routine keep one; the routine is registered as a Tool | the review of 2026-12-19, the default workflows | `fichero-server/src/fichero_server/recipes/runner.py:2040-2080`, the registry | `test_every_step_kind_has_one_way_to_run` | O |
| 4.7 | The 16 empty tool definitions (after question 5) | `processing-model.md` section K; `recipe-tools.md` | the registry | `test_every_registered_tool_runs` | P |
| 4.8 | Place in a Gazetteer runs, using the existing geo tool | the review of 2026-12-19, the default workflows | `start.py` (`WORKFLOW_FOR_JOB`) | `test_gazetteer_step_is_not_by_hand` | P |
| 4.9 | Remove the test-only executor and the dead `models.Run`; chains have one caller | the review of 2026-12-19, the model | `fichero-server/src/fichero_server/workflows/executor.py`, `fichero-server/src/fichero_server/models/__init__.py:1382` | the suite passes | P |

### Part 5: the Recipes window

| # | Step | Spec lines | Files | Test | Lane |
|---|---|---|---|---|---|
| 5.1 | The main window's Workflows mode is hidden | `recipes-window.md` Step 1.1 | `fichero/fichero/App/Menus/ViewMenuCommands.swift:176-185` | an app test | P |
| 5.2 | The Recipes scene and its ways in | Steps 1.2, 1.3 | the app's scene file; a new Recipes window folder in the app's views | an app test that the window opens | O |
| 5.3 | The Inspector's groups and words | Step 1.4 | `fichero/fichero/Views/Onboarding/RecipeStepsView.swift` | a string test | O |
| 5.4 | The engine reads a recipe library; a copy keeps its origin | `recipes-window.md:171-189` | a route under `/api/recipes/` | `test_a_copied_recipe_remembers_its_origin` | O |
| 5.5 | The step list; List and Canvas for a step | Steps 2.1, 2.2 | the new window; the existing canvas | an app test | O |
| 5.6 | The server runs one tool alone; the Tools list | Steps 4.1 to 4.3 | a route; the palette | `test_one_tool_runs_alone_on_a_selection` | P |
| 5.7 | The step's error and warning rate beside it | `stepcontract.errors.generic-checks` | the new window | an app test | P |

Regenerate `specs/_issue-actions/recipes-window.txt` before 5.1: it predates the 12-18 rulings.

### Part 6: one Compare

After the Models window's search is fixed (`models-and-compute-window.md:575`, BROKEN) and "runs on" is honoured (`ai.where.runs-on-is-honoured`, BROKEN).

| # | Step | Spec lines | Files | Test | Lane |
|---|---|---|---|---|---|
| 6.1 | Name the three compares in one spec section; rename the surfaces | the review of 2026-12-19, the table of canonical specs | docs; app strings | a docs guard | P |
| 6.2 | The 8 broken bake-off lines, one a day in the order of the 16-reasons table | `training-and-evaluation.md:459-476`, `:824-913` | `fichero-server/src/fichero_server/recipes/bakeoff.py`, `BakeoffSection.swift` | the tests those lines name | O |
| 6.3 | Compare on your pages says "agreement" without truth and a score with it, for any step kind with a measure | `recipe-designer.md:1113-1137` | `fichero-server/src/fichero_server/recipes/samples.py` | `test_compare_never_calls_agreement_a_score` | O |
| 6.4 | Prompt-compare history is stored | the review of 2026-12-19, Compare | `fichero-server/src/fichero_server/workflows/model_comparison.py` | `test_history_survives_a_restart` | P |
| 6.5 | Compare two runs is reachable or removed | the review of 2026-12-19, Compare | the Activity views | an app test | P |

### Part 7: teaching, per step

| # | Step | Spec lines | Files | Test | Lane |
|---|---|---|---|---|---|
| 7.1 | The egress check on every training upload | the master plan, section 4.7 item 1 | `fichero-server/src/fichero_server/training/job.py`, `hf_vision_lora_train.py`, the egress module | `test_no_training_upload_without_the_egress_check` | P |
| 7.2 | A measure for every step kind is computed from corrections, on held-out pages | #5545; step 0.5 | `fichero-server/src/fichero_server/training/evaluation.py`, `held_out.py` | `test_every_model_step_kind_scores_on_held_out_pages` | O |
| 7.3 | Fine-tune and Distil are two declared sources; the teacher is a model, a step or a sequence of steps | `recipes-window.md` section D; conflict 5 | `fichero-server/src/fichero_server/recipes/jobs.py:163-186`, `train_offers.py:27-51`, `kraken_set.py:157` | `test_a_teacher_can_be_a_step_or_a_sequence` | O |
| 7.4 | Adoption is generic: any step kind's trained model can be pinned and undone | `recipes-window.md:419-433` | `fichero-server/src/fichero_server/training/evaluation.py:904`, `fichero-server/src/fichero_server/recipes/cards.py:71`, `model_nodes.py:30-31` | `test_use_this_and_undo_for_a_step_that_is_not_reading` | O |
| 7.5 | The gate uses the step's own measure | `distillation.md` | `fichero-server/src/fichero_server/training/gate.py:19` | `test_the_gate_reads_the_step_kinds_measure` | O |
| 7.6 | The Teach tab | `recipes-window.md` Step 3.1, then 5.1 to 5.6 | the Recipes window; retire `TrainingStartSheet` and the `training-window.*` ids | an app test | O |
| 7.7 | The loop as a recipe step | #5539, #6052; the master plan, section 4.7 item 3 | `fichero-server/src/fichero_server/recipes/` | `test_the_loop_runs_one_round_and_stops_at_the_gate` | O |
| 7.8 | The first student beyond reading: names (the spaCy trainer is started and adoptable) | #5536; the master plan, section 4.7 item 4 | `fichero-server/src/fichero_server/training/spacy_names_local.py` | `test_a_names_student_trains_gates_and_is_adopted` | P |
| 7.9 | The second: modernisation, measured by character error rate against corrected normalisations | the master plan, section 4.7 item 4 | a new trainer | the same shape of test | P |
| 7.10 | Regions: the YOLO student gets a node, an evaluation and a gate | the review of 2026-12-19, per-step training | `fichero-server/src/fichero_server/training/yolo_local.py` | the same shape of test | P |

### Part 8: spec consolidation (docs only; can start on day one beside Stage 0)

One Opus lane, one spec a day, each ending with the builder's spec checks passing and no behaviour id lost (a script compares ids before and after).

| # | Step | Lane |
|---|---|---|
| 8.1 | `models-chains-and-projects.md` split into the homes of the review of 2026-12-19, the table of canonical specs; a table of where each section went | O |
| 8.2 | `activity-pane.md` split into rows and names, the window, throttle and lanes, automatic work, history; runner controls move to `runner-reliability.md` | O |
| 8.3 | The five teaching specs become three (the contract, the loop, the places); one threshold table | O |
| 8.4 | `wide-onboarding.md` merged into `recipe-designer.md`; the Train page becomes a pointer; the missing Step 20.4 fixed | O |
| 8.5 | `training-window.md`, `automation.md`, `windows-models-recipes-training.md` reduced to pointers | O |
| 8.6 | The step contract's errors and languages sections written into `correct-measure-distil.md` (**done 2026-12-19**, section F, #8125); every spec's test matrix gains a "script families" column | O |
| 8.7 | `build-order.md`, `roadmap.yaml` and the `_issue-actions/` files regenerated | O |

### Order and lanes in short

- **Opus lane A (specs):** 8.1 to 8.7, then 2.1.
- **Opus lane B (engine, in order):** 0.2, 0.5 to 0.8, then 1.1 to 1.8, then 2.2, then 3.1 to 3.6, then 4.1 to 4.6, then 7.2 to 7.5 and 7.7.
- **Opus lane C (app, after lane B reaches Stage 3):** 5.2 to 5.5, 7.6, 6.2 and 6.3.

### Needs an issue

No issue number exists yet for: steps 0.5 to 0.10 (0.1 to 0.4 are #8125); every step of part 1 except those whose spec line
cites one (1.5 and 1.8 cite `runner-reliability.md` and `recipes-run.md` lines; 1.13 cites #6212); steps 2.2 to 2.4 and
2.7; steps 3.1 to 3.4 and 3.6 to 3.11 (3.2 and 3.3 cite #7162, 3.4 cites #6415 and #6443); every step of part 4; the 16 tool
definitions with no code (4.7, after the owner's answer); the replacement of the fixtures that look private or copyrighted
(0.4, after the owner's answer); steps 5.4 and 5.7; steps 6.1, 6.4 and 6.5; steps 7.1, 7.3, 7.4, 7.5 and 7.7 to 7.10. Step tiers
(2.5 and 2.6) have an issue already: #5299.

### Work for a long-context Opus lane

Lane A (specs): 8.1 to 8.7, then 2.1. Lane B (engine, in order): 0.2, 0.5 to 0.8, then 1.1 to 1.8 and 1.13, then 2.2, then
3.1 to 3.6, then 4.1 to 4.6, then 7.2 to 7.5 and 7.7. Lane C (app, after lane B reaches part 3): 5.2 to 5.5, 7.6, 6.2 and
6.3. Every step marked P goes to a parallel worker as its part opens.

## Milestone audit (2026-12-03)

Every open GitHub milestone (110), from the manager's export of 2026-12-03, where this file places it, its spec, and
whether the spec is in the builder's format (tagged behaviours and a `## Build order` with steps). Names here are plain
text so the builder's readers of this file see no new milestone. `Place` MISSING means neither In order nor Parked names
it: a later landing of the audit places or retires each. `Closed` counts this audit's done, duplicate and obsolete
verdicts (`audit/issue-verdicts-<n>.jsonl`, applied by the manager); `Retired` is yes when the milestone itself closes.
`Finished` is yes only with no open issue and no `[GAP]`, `[BROKEN]` or `[PARTIAL]` line. `Lane` is the lane branch on
origin, not the live queue, which this audit cannot read; `no lane` means none. GAP and BROKEN are counted as the
In order lines count them, on the spec named here.

Placed 2026-12-06 (owner): code-organization, in tier 1 at line 7, with the Swift core module in its spec (GAP 13 to 34); the
in-order numbers from 7 on moved down one with it.

Placed 2026-12-08 (manager, runner and learning spec review): remote-compute, in tier 4 at line 15 after read-any-hand, with the
learning loop's spec (compute/distillation.md); the in-order numbers from 15 to 43 moved down one with it. The counts of
lines 9, 10 and 15 were recounted that day.

Placed 2026-12-09 (review of predictions and kinds, for the owner): ontological-layer and things-and-their-lives, in tier 6 at
lines 25 and 26 after people-and-lives; kg-predictions, a new milestone, at line 30 after kg-enrichment; hermeneutic-layer, in
tier 7 at line 36 after concepts-and-terms. The in-order numbers from 25 on moved down with them (two, three, then four). The
counts of kg-enrichment were recounted that day.

Placed 2026-12-09 (manager, with the Settings window's first spec): settings-window, in tier 7 at line 34 after export-roundtrip;
the in-order numbers from 34 to 56 moved down one with it, in the table below too.

Placed 2026-12-10 (manager, from the owner's rulings of that day and two reviews, the Fichero Server surface review and the
Recipes window and training proposal): recipes-window, in tier 5 at line 18 before workflows, no longer planned; the in-order
numbers from 18 on moved down one with it, in the table below too. Added to lines that exist, each marked spec queued where
its spec is not written yet: the server API spec, its surface guard and removal batches A and B (line 2), libraries and the
registry (line 4), the server code layout moves (line 7), the Activity and Models panes hidden in the main window, the 47
job kinds and tasks into jobs (line 10), audio and video sources (line 14), training as part of a step, with training-window
superseded as a window (line 15), the recipe tools (line 17), the SPARQL surface and notes (line 21), citations and
bibliography (line 34), integrations (line 35), the UX review of the 27 capabilities with no clear home in the app (line 40),
maintenance and repair and the API renames by area (line 50). Why: every server capability gets a spec with a server half
and an app half, and a guard flags what the app does not do yet; with no users, routes and server code are cleaned up now;
landings follow this order, tiers 1 and 2 first. The server API spec was written the same day and is line 2's Also, its
21 gaps counted on that line (GAP 9 to 30). The recipe tools spec was written the same day and is line 17's Also (GAP 8 to
13, BROKEN 4 to 5). The libraries and registry spec was written the same day and is line 4's Also (GAP 15 to 17,
BROKEN 5 to 6). The audio and video sources spec was written on 2026-12-11 and is
line 14's Also (GAP 71 to 75, BROKEN 0 to 4). The notes spec was written on 2026-12-11 and is line 21's Also (GAP 11 to 15,
BROKEN 0 to 2); it takes over the three note lines of ui/write-layer.md, one of them a gap (write-layer GAP 6 to 5). The two extensions of the review's item 6 were written on 2026-12-11: the job kinds in ui/activity-pane.md (line 10, GAP 30 to 32,
BROKEN 0 to 1) and the SPARQL query surface in kg/kg-store-and-query.md (line 21, GAP 15 to 18, BROKEN 2 to 3). The server code layout was written on 2026-12-11 as section J of
harness/code-organization.md (line 7, GAP 34 to 44), after the Swift core module in its order. The Recipes window was written on
2026-12-11 (line 18, GAP 12 to 47): the training spec's lines moved into it (line 15, GAP 71 to 43), and the bar's three
lines for tools, ingredients and Edit Instructions joined ui/workflows.md (line 19, GAP 20 to 23).

Placed 2026-12-13 (from the owner's direction of that day, paraphrased: one canonical spec and system for recipes, steps, tools and naming, the taxonomy of
what steps make, the entity taxonomy and the node system, tied into the source model): source/processing-model.md, as line 16's
Also (GAP 9 to 50, BROKEN 0 to 6), worked before wide onboarding because every later tier 5 line shows its names. It took over
five naming lines of source/recipe-designer.md with their ids and the words section of ui/windows-models-recipes-training.md; the
other specs keep a pointer. The owner ruled on its seven questions the same day: the rename table approved and made exhaustive,
Activity says what is done and on what, saved graphs' and tools' names in details only with the recipe editor showing all, the
recipe's name generated and renamable, the run's row the recipe's name alone, a level with no profile dimmed with its reason, and
transliteration built by a standard. No step waits on a question. Its build order, in the order the builder takes it:

1. Step 2.1: a neutral carrier for Normalise and Translate, level prompts from a profile per language and script, the levels offered (one with no profile dimmed, with the reason), one default. Fichero Server.
2. Step 2.2: the helpers say which languages they know (detection, document cues, the catalogue's dates and markers). Fichero Server.
3. Step 1.1: one name per step and per target run, from the rename table, written into the recipe; words while running for every step. Fichero Server.
4. Step 1.2: the recipe's name in words; every step lists its tools; the tools' names table; a review named by what it reviews. Fichero Server. After 1.1.
5. Step 1.3: the table made exhaustive: the levels with their specialist terms, a project's own level, reading by line, word and character as three steps offered by the script, every step and target named. Fichero Server. After 1.1.
6. Step 3.1: the table of what each step makes, served; every reading says its language and script; stored types map to rows. Fichero Server. After 1.1.
7. Step 3.2: finished worked out from the recipe; the kinds of names are the project's entity types; a mention says its reading. Fichero Server. After 3.1.
8. Step 3.3: transliteration as its own step, a standard chosen per language and script, by rule where the standard is a table, the reading says its script and standard. Fichero Server. After 2.1 and 3.1.
9. Step 4.1: the recipe designer works end to end, four projects from answers to finished pages. Fichero Server. After 1.2, 2.1 and 3.2.
10. Step 5.1: the words on every screen, saved graphs' names only as details, the run's row and the running row, finished on the source. App. After 1.2 and 3.2.
11. Step 5.2: Set Up shows steps and the recipe editor shows all; Set Up to a finished source, seen in the app. App. After 4.1 and 5.1.
12. Step 6.1: optional steps, off until asked: Propose Tags (a person accepts each tag), Describe Images, the optional text steps, the optional organise steps. Fichero Server. After 3.1. Ruled 2026-12-13.
13. Step 7.1: the map of every shipped saved graph to its step as data, with old ids still opening; one reading step for many readers; segmenters and image operations as a step's settings. Fichero Server. After 1.2 and 2.1. Ruled 2026-12-13.
14. Step 7.2: the text and knowledge saved graphs fold into their steps; the five pipelines become built-in recipes. Fichero Server. After 6.1 and 7.1.

Steps 12 to 14 are engine work and may run beside the app steps 10 and 11. One question of the spec is open and gates none of
them: which of the 16 tool definitions with no implementation are wanted (its section K has a recommendation for each).

Translate as a step of its own stays source/recipe-designer.md Steps 20.2 and 20.3 and source/recipes-run.md Step 7.2, after
step 6 above. The surfaces that show the names follow step 3 in their own specs (recipes-run 7.1, activity-pane 12.1,
segment-actions 1.7, segment-editor-crud 1.41); the specs that waited on the designer's old Steps 20.1 and 20.4 now wait on the
processing model's Steps 1.1 and 1.2. Line 16's Spec stays the wide-onboarding spec; the manager points it at the
processing model while its steps are worked, if the builder needs the one Spec path to place them.

Placed 2026-12-11 (from the owner's rulings of 2026-12-10 and the review of schedules and triggers): automation, in tier 5 at
line 19 after recipes-window, no longer MISSING; the in-order numbers from 19 on moved down one with it, in the table below
too. Its spec is source/recipes-run-by-themselves.md, written that day (GAP 38); ui/automation.md, which it supersedes, is the
line's Also until the older schedules and file triggers are removed (GAP 3, BROKEN 2). Placed after recipes-window as the
review asks, not by its counts.

Planned 2026-12-11 (from the owner's ruling of 2026-12-10 that bibliography and its extraction need a review and a spec, and
the review of that day): citations-and-bibliography, a new milestone of tier 7, after export-roundtrip. Its spec is
export/citations-and-bibliography.md, written that day (GAP 37, its four questions not ruled yet). The milestone is not on
GitHub yet, so by this file's format it is named in tier 7's planned list and has no In order line and no row in the table
below; once it exists it takes the line after export-roundtrip, and the in-order numbers after it move down one. Its Stage 1
(Copy Citation from attributes that exist) needs no import, no network and no model and can land ahead of the tier.

Planned 2026-12-11 (from the owner's instruction of 2026-12-10, late, paraphrased: the entity work is wanted in use, so it
moves earlier where that is safe; #7493): entity-taxonomy, a new milestone of tier 1, directly after source-model and beside
the runner and recipes lanes of tiers 2 to 5. It is not on GitHub yet, so by this file's format it is named in tier 1's
planned list and has no In order line and no row in the table below; once it exists it takes line 9, after source-model, and
the in-order numbers after it move down one. Safe here means no change to the segment store or to the runner's contracts,
tests first, nothing turned off.
What it reads from tier 1: a node's kind and attributes (source/attributes-and-prototypes.md Steps 1.1 to 1.3), whose lines
that spec tags built except the one resolver with language, which is partial. Nothing else of the source model is read.
What it holds, all Fichero Server work on that resolver: source/structured-data.md Steps 2.1 (an entity carries a kind and
fields; things and works are kinds), 2.2 (the taxonomy is a tree of kinds; a person is never under a thing), 2.5 (books: the
copy and the work; parts as links) and 2.6 (several categories, trees about people, memberships as training rows, starter
trees). Those steps carry the card and taxonomy lines of attributes-and-prototypes.md (its Steps 4.1 to 4.3, less the
questions answered from evidence), four lines of kg/kg-entities-and-statements.md section L and one of
kg/ontological-layer.md; 13 of their lines are gaps and one is partial.
Its write set, in fichero-server/src/fichero_server unless said: models/node_prototypes.py, the entity and classification
models in models/knowledge.py, api/routes/document/classifications.py, api/routes/entity, resources/prototypes, and their
tests; the records are the prototypes (classification values of the prototype dimension) and, on the entity record, a kind,
its attributes and their sources. The table names were not traced. It must not overlap the source-model lane on
models/node_prototypes.py and the document record, nor the knowledge graph lanes on the entity record (kg-store-and-query,
kg-confidence-and-provenance, people-and-lives, reconstruct-the-record, kg-rendering, kg-readable-representation); it
touches nothing of the recipes-run and activity lanes. The lanes are the table's, read from branch names; the live queue
was not read.
Kept later, each for one reason: structured-data.md Stage 1 and Steps 2.3, 2.4 and 2.7 need entries cut from lines of the
segment store by a model run as a recipe step; its Stages 3 and 4 (the table, the workbook, the card in the Inspector, the
taxonomy browser with counts) need those entries and Step 2.4; attributes-and-prototypes.md Step 2.1 changes what a recipe run
reads, a runner contract, so it follows recipes-run; the rest of kg/kg-entities-and-statements.md makes names by extraction
runs and stays in tier 6; kg/kg-entity-inspector.md shows the card of Step 4.1 and keeps its line. Tier 6's planned
milestones stay for those parts.

Audited so far: observable-data-layer and transport-http-uds (verdicts file 1), audited-action-layer,
engine-startup-lifecycle, importer and undo-trash-rollback (verdicts file 2). The rest are listed, not yet audited.

| Milestone | Place | Spec | Builder format | GAP | BROKEN | Open | Closed | Retired | Finished | Lane |
|---|---|---|---|---|---|---|---|---|---|---|
| about | MISSING | ui/about.md | no | 9 | 0 | 4 | - | no | no | no lane |
| activity | in order 10 | ui/activity-pane.md | yes | 32 | 1 | 54 | - | no | no | lane-activity |
| affordances-and-commands | MISSING | ui/affordances-and-commands.md | yes | 47 | 1 | 41 | - | no | no | no lane |
| ai-settings | in order 51 | ai/ai-settings.md | no | 19 | 8 | 46 | - | no | no | no lane |
| App - Release & Distribution | parked | - | no spec | - | - | 3 | - | no | no | no lane |
| applescript | MISSING | - | no spec | - | - | 2 | - | no | no | no lane |
| audited-action-layer | in order 3 | harness/audited-action-layer.md | converted | 3 | 5 | 14 | 0 (1 reopened, 1 moved) | no | no | lane-burn-audited-action-layer |
| automation | in order 19 | source/recipes-run-by-themselves.md | yes | 41 | 2 | 3 | - | no | no | no lane |
| Bugs - Crashes | parked | - | no spec | - | - | 2 | - | no | no | no lane |
| Bugs - Log Errors | track | - | no spec | - | - | 11 | - | no | no | no lane |
| Bugs - Testing - Lint - Engine | track | - | no spec | - | - | 12 | - | no | no | no lane |
| Bugs - Testing - Lint - SwiftUI | parked | - | no spec | - | - | 20 | - | no | no | no lane |
| Bugs - Tests - API Surface & Test Harness | parked | - | no spec | - | - | 1 | - | no | no | no lane |
| Bugs - Tests - Engine | parked | - | no spec | - | - | 6 | - | no | no | no lane |
| build-notes-inspector | MISSING | source/build-notes-inspector.md | no | 0 | 2 | 0 | - | no | no | no lane |
| Builder | in order 58 | harness/building-fichero-locally.md | yes | 172 | 41 | 94 | - | no | no | no lane |
| cand 14 | parked | - | no spec | - | - | 10 | - | no | no | no lane |
| cand 16 | parked | - | no spec | - | - | 12 | - | no | no | no lane |
| canvas-organize | MISSING | ui/canvas-organize.md | yes | 51 | 0 | 0 | - | no | no | lane-canvas-organize (parked; resumes once its build steps are filed, a later landing of this audit) |
| capture | MISSING | - | no spec | - | - | 6 | - | no | no | lane-burn-capture |
| checking | MISSING | source/checking.md | no | 0 | 0 | 0 | - | no | yes | no lane |
| cloud-permission-and-spend | in order 33 | ai/cloud-permission-and-spend.md | yes | 1 | 0 | 7 | - | no | no | no lane |
| code-organization | in order 7 | harness/code-organization.md | yes | 44 | 0 | 2 | - | no | no | no lane |
| concepts-and-terms | in order 38 | explore/concepts-and-terms.md | yes | 44 | 0 | 17 | - | no | no | lane-concepts-and-terms |
| Developer - Dev Experience | parked | - | no spec | - | - | 3 | - | no | no | no lane |
| docs-citations-bibliography | MISSING | docs/docs-citations-bibliography.md | no | 1 | 0 | 6 | - | no | no | no lane |
| editable-reader | MISSING | source/editable-reader.md | no | 0 | 0 | 1 | - | no | no | no lane |
| Engine - Embed - iOS/iPad | parked | - | no spec | - | - | 6 | - | no | no | no lane |
| Engine - Onboarding, Connection & Pairing | parked | - | no spec | - | - | 2 | - | no | no | no lane |
| Engine - Sharing - Multi-Library | parked | - | no spec | - | - | 1 | - | no | no | no lane |
| engine-startup-lifecycle | in order 4 | harness/engine-startup-lifecycle.md | converted | 17 | 6 | 23 | 8 (5 placed here, 2 moved out, 5 filed) | no | no | lane-burn-engine-startup-lifecycle |
| explore | in order 49 | explore/explore.md | yes | 23 | 0 | 15 | - | no | no | no lane |
| export-pipeline | in order 52 | - | no spec | - | - | 15 | - | no | no | no lane |
| export-roundtrip | in order 35 | export/exporter.md | yes | 10 | 1 | 3 | - | no | no | lane-export-roundtrip |
| github-hygiene | MISSING | - | no spec | - | - | 0 | - | no | yes | no lane |
| hermeneutic-layer | in order 39 | kg/hermeneutic-layer.md | yes | 12 | 2 | 7 | - | no | no | no lane |
| historical-text-normalization | in order 53 | source/historical-text-normalization.md | no | 13 | 0 | 19 | - | no | no | no lane |
| Hygiene & Structure - Engine and Python | parked | - | no spec | - | - | 1 | - | no | no | no lane |
| iiif | MISSING | source/iiif.md | yes | 28 | 4 | 18 | - | no | no | lane-iiif |
| image-enhancement | in order 12 | source/image-enhancement.md | yes | 4 | 0 | 8 | - | no | no | no lane |
| importer | in order 5 | importer/importer.md | yes | 10 | 5 | 29 | 0 (1 reopened) | no | no | lane-burn-importer |
| Inspector View | parked | - | no spec | - | - | 1 | - | no | no | no lane |
| iPhone | parked | - | no spec | - | - | 9 | - | no | no | no lane |
| Keyboard Navigation | parked | - | no spec | - | - | 1 | - | no | no | no lane |
| kg-confidence-and-provenance | in order 25 | kg/kg-confidence-and-provenance.md | yes | 27 | 4 | 7 | - | no | no | lane-kg-confidence-and-provenance |
| kg-enrichment | in order 31 | kg/kg-enrichment.md | yes | 9 | 0 | 15 | - | no | no | no lane |
| kg-predictions | in order 32 | kg/kg-predictions.md | yes | 43 | 3 | 16 | - | no | no | no lane |
| kg-entity-inspector | in order 30 | kg/kg-entity-inspector.md | no | 16 | 3 | 16 | - | no | no | no lane |
| kg-interactions | MISSING | kg/kg-interactions.md | no | 7 | 0 | 0 | - | no | no | no lane |
| kg-lenses-and-the-inspector | MISSING | - | no spec | - | - | 3 | - | no | no | no lane |
| kg-readable-representation | in order 21 | kg/kg-paragraph-realisation.md | yes | 3 | 0 | 25 | - | no | no | lane-kg-readable-representation |
| kg-rendering | in order 24 | kg/kg-rendering.md | yes | 16 | 4 | 7 | - | no | no | lane-kg-rendering |
| kg-store-and-query | in order 22 | kg/kg-store-and-query.md | yes | 18 | 3 | 4 | - | no | no | lane-kg-store-and-query |
| kg-tables | in order 29 | kg/kg-tables.md | no | 27 | 2 | 42 | - | no | no | no lane |
| Later (post-release) | parked | - | no spec | - | - | 8 | - | no | no | no lane |
| layers-on-the-source | MISSING | ui/layers-on-the-source.md | no | 23 | 0 | 0 | - | no | no | no lane |
| Library View | parked | - | no spec | - | - | 2 | - | no | no | no lane |
| library-view-modes | in order 43 | ui/library-view-modes.md | yes | 43 | 8 | 79 | - | no | no | no lane |
| Lint - Structural Debt - SwiftUI | parked | - | no spec | - | - | 0 | - | no | yes | no lane |
| Mac App Store — Sandbox & Distribution | parked | - | no spec | - | - | 3 | - | no | no | no lane |
| menus-and-commands | in order 45 | ui/menus-and-commands.md | yes | 19 | 3 | 15 | - | no | no | no lane |
| model-selector-consistency | MISSING | - | no spec | - | - | 0 | - | no | yes | no lane |
| modes-to-panes | in order 42 | ui/modes-to-panes.md | no | 11 | 2 | 22 | - | no | no | no lane |
| Next release | parked | - | no spec | - | - | 64 | - | no | no | no lane |
| observable-data-layer | in order 1 | harness/observable-data-layer.md | converted | 2 | 4 | 8 | 0 | no | no | lane-burn-observable-data-layer |
| ontological-layer | in order 27 | kg/ontological-layer.md | yes | 19 | 0 | 5 | - | no | no | no lane |
| panes | MISSING | source/panes.md | yes | 10 | 2 | 8 | - | no | no | no lane |
| panes-workspaces | in order 41 | ui/panes-workspaces.md | yes | 81 | 11 | 109 | - | no | no | no lane |
| people-and-lives | in order 26 | kg/people-and-lives.md | yes | 48 | 0 | 18 | - | no | no | lane-people-and-lives |
| Performance - Engine | track | - | no spec | - | - | 18 | - | no | no | no lane |
| Performance - SwiftUI | parked | - | no spec | - | - | 13 | - | no | no | no lane |
| preview-image-editing | MISSING | ui/preview-image-editing.md | no | 12 | 1 | 8 | - | no | no | no lane |
| preview-magnifier | MISSING | ui/preview-magnifier.md | no | 3 | 0 | 5 | - | no | no | no lane |
| preview-surface | in order 46 | ui/preview-surface.md | no | 15 | 2 | 24 | - | no | no | no lane |
| read-any-hand | in order 14 | source/read-any-hand.md | yes | 75 | 4 | 33 | - | no | no | lane-read-any-hand |
| reader-overlay-frame-identity | MISSING | ui/reader-overlay-frame-identity.md | no | 3 | 0 | 3 | - | no | no | no lane |
| reader-view | in order 47 | ui/reader-view.md | no | 34 | 3 | 27 | - | no | no | no lane |
| readers-measured | in order 13 | source/readers.md | yes | 17 | 3 | 11 | - | no | no | lane-readers-measured |
| reading-markup-annotations | MISSING | ui/reading-markup-annotations.md | no | 10 | 0 | 11 | - | no | no | no lane |
| recipes-window | in order 18 | ui/recipes-window.md | yes | 47 | 0 | - | - | no | no | no lane |
| recipe-designer | in order 16 | source/wide-onboarding.md | yes | 9 | 0 | 93 | - | no | no | no lane |
| recipes-run | in order 9 | source/recipes-run.md | yes | 17 | 0 | 65 | - | no | no | lane-recipes-run |
| reconstruct-the-record | in order 23 | kg/reconstruct-the-record.md | yes | 20 | 0 | 10 | - | no | no | lane-reconstruct-the-record |
| release-and-versioning | in order 56 | harness/release-and-versioning.md | no | 15 | 0 | 12 | - | no | no | no lane |
| release-channels | MISSING | - | no spec | - | - | 6 | - | no | no | no lane |
| remote-compute | in order 15 | compute/distillation.md | yes | 43 | 0 | 47 | - | no | no | lane-remote-compute |
| research | in order 50 | ui/research.md | yes | 27 | 8 | 43 | - | no | no | lane-research |
| research-operations | in order 37 | ui/research-operations.md | yes | 35 | 0 | 14 | - | no | no | lane-research-operations |
| responsiveness | MISSING | - | no spec | - | - | 5 | - | no | no | no lane |
| search | in order 48 | ui/search.md | yes | 50 | 21 | 15 | - | no | no | no lane |
| Search View - Saved Searches | parked | - | no spec | - | - | 1 | - | no | no | no lane |
| search-correct-and-fast | in order 40 | ui/search.md | yes | 50 | 21 | 10 | - | no | no | lane-search-correct-and-fast |
| Security and dependencies | in order 59 | transport/cryptography-policy.md (also harness/dependencies.md) | yes | 29 | 0 | - | - | no | no | no lane |
| segment-representations | in order 11 | source/segment-representations.md | yes | 8 | 1 | 13 | - | no | no | lane-burn-segment-representations |
| settings-window | in order 36 | ui/settings-window.md | yes | 8 | 12 | 13 | - | no | no | no lane |
| Sharing & Pairing — Dead-Simple UX | in order 34 | source/sharing-two-macs.md | yes | 5 | 1 | 40 | - | no | no | no lane |
| sharing-people-and-machines | MISSING | - | no spec | - | - | 2 | - | no | no | no lane |
| Sidebar & Launch Performance | parked | - | no spec | - | - | 8 | - | no | no | no lane |
| sidebar-crud | in order 44 | ui/sidebar-crud.md | no | 51 | 4 | 39 | - | no | no | no lane |
| source-model | in order 8 | source/source-model.md | yes | 152 | 3 | 201 | - | no | no | lane-burn-source-model |
| SwiftUI/Engine - OpenAPI | parked | - | no spec | - | - | 3 | - | no | no | no lane |
| test-environment-contract | in order 57 | testing/test-environment-contract.md | no | 11 | 5 | 27 | - | no | no | no lane |
| Testing Overhaul — Never Again | parked | - | no spec | - | - | 2 | - | no | no | no lane |
| things-and-their-lives | in order 28 | kg/things-and-their-lives.md | yes | 10 | 0 | 5 | - | no | no | no lane |
| training-window | in order 15 (Also) | ui/training-window.md | yes | 2 | 0 | 0 | - | no | no | no lane (superseded as a window 2026-12-10: training is part of a step, drawn by recipes-window) |
| transport-http-uds | in order 2 | transport/transport-http-uds.md | converted | 30 | 0 | 9 | 2 | no | no | lane-burn-transport-http-uds |
| ui-test-harness | in order 55 | testing/ui-test-harness.md | no | 8 | 1 | 16 | - | no | no | no lane |
| ui-testing-strategy | in order 54 | testing/ui-testing-strategy.md | no | 9 | 0 | 22 | - | no | no | no lane |
| undo-trash-rollback | in order 6 | safety/undo-trash-rollback.md | converted | 12 | 7 | 14 | 2 (1 placed here) | no | no | lane-burn-undo-trash-rollback |
| UX - Library & Reading Surface | parked | - | no spec | - | - | 2 | - | no | no | no lane |
| UX - Mac | parked | - | no spec | - | - | 7 | - | no | no | no lane |
| version-and-contract-integrity | MISSING | harness/version-and-contract-integrity.md | no | 9 | 0 | 3 | - | no | no | no lane |
| workflow-node-config | in order 17 | ui/workflow-node-config.md | no | 13 | 5 | 12 | - | no | no | no lane |
| workflows | in order 20 | ui/workflows.md | yes | 23 | 9 | 53 | - | no | no | no lane |
| write-layer | MISSING | ui/write-layer.md | no | 5 | 0 | 7 | - | no | no | no lane |
| xcode-build-configs | MISSING | testing/xcode-build-configs.md | no | 6 | 0 | 4 | - | no | no | no lane |

Placed 2026-12-15 (from the owner's direction of that day, paraphrased: put the entity work on one good spec that builds on what
is built, consolidates specs, milestones and issues and has a good build order; 3D models, archaeological data and library
entries; SPARQL and export; rights and permissions of cultural property; the graph searched from the search field; #7819):
kg/entities-things-and-places.md, the umbrella spec. It keeps the entity taxonomy in kg/ontological-layer.md and every child
spec's lines where they are, folds kg/project-gazetteer-and-names.md in with its ids unchanged, and adds lines of its own (ids
etp.*) for lives of every kind, the track of a thing on a map, 3D models, archaeological data, library entries, the data model
as RDF, outside sources behind one interface, searching the graph, rights on entities and statements, and a screen for every
capability. Its milestone, entities-things-and-places, is not on GitHub yet, so by this file's format it is named in tier 1's
planned list and has no In order line and no row in the table above; it replaces the planned entity-taxonomy, whose four steps
of source/structured-data.md (2.1, 2.2, 2.5, 2.6) are rows 13 to 16 of the umbrella's Alpha order: all four stay early, beside
the taxonomy, as the owner ruled on 2026-12-10 (#7493) and again on 2026-12-15 (R29 of that spec).
No In order line moved and no count changed: the knowledge milestones keep lines 21 to 32 and are worked early by the second
exception at the head of this file. The safety rule of 2026-12-11 for the entity work stands: no change to the segment store
or to the runner's contracts, tests first, nothing turned off.

## Mac interface quality (#8203)

Not a milestone: the steps that build the #8203 interface rulings, which sit on the milestones the specs name (the
milestone audit above has no line for #8203). Names here are plain text, as in the audit, so the builder's readers of
this file see no new milestone. The specs are `ui/keyboard-shortcuts.md` (steps 1 to 5), `ui/icons.md` (step 6),
`ui/menus-and-commands.md`, section "The menu bar" (steps 7 and 8), `ui/accessibility.md` (steps 9 to 13) and
`ui/drag-and-drop.md` (steps 14 to 16); the search keys are `search.keyboard.command-f-finds` in `ui/search.md`. The
guards and the order come from the 2026-12-19 interface review (section 7, guards; section 9, build order), with the
order changed where the owner's #8203 rulings came later. Every step is one worker day or less, Swift or script only,
tests first.

### Guards

Each is a ratchet in the repo's idiom: a baseline that only shrinks, a self-test and a wrong-case fixture. G1 to G3 fix
guards that exist and come first. Baselines are the review's counts of 2026-12-19; each is recounted the day its guard
lands, and that count is the baseline.

| Guard | What it checks | Baseline and ratchet | Step |
|---|---|---|---|
| G1 shortcut scan reads the whole app | every chord, whoever mints it: `MenuShortcutUniquenessTests` drops its two file-name lists, scans everywhere, resolves the button types that mint chords (`PreviewModeButton`, `SidebarModeButton`, `LibraryLayoutButton`, the markup tool buttons) and reads the chords minted from data | today it misses ⌃⌘H minted twice (`ViewMenuSortAndModeSections.swift:145`, `SegmentMenuCommands.swift:179`); the allowlist takes that one entry with #8203 and is empty again after step 3 | 1 |
| G2 standard chords are reserved | no command takes a chord in Apple's keyboard table; each reserved chord names the one command allowed to hold it, or none (`shortcuts.standard-chords-reserved`) | `systemReservedChords` grows from 8 entries to the table; today's holders (⌥⌘M, ⌥⌘W, ⇧⌘W, ⌘G, ⇧⌘G, ⇧⌘A, ⌘I, ⌥⌘I, ⌘L, ⌘R) listed by file and line, shrink-only | 2 |
| G3 tests follow the decision | `MenuShortcutUniquenessTests.pageMenuChordsAreUnique` and `projectMenuChordsAreUnique` pin ⌘L, ⌘R and ⇧⌘D; `MenuTerminologyBoundaryTests` lines 30 and 34 require "Move Files..." with three ASCII dots | none: corrections, replaced by one table test | 2 |
| G4 one command table | every menu-bar and context-menu item is a row: id, title, icon, chord, group, surfaces; until every menu renders from it, a count of title and label literals in `Commands` bodies and `.contextMenu` closures | the count per file (22 "Delete" buttons, 18 "Delete" labels, 9 "Open in Window"), shrink-only | 5, 6 |
| G5 three dots | no title ends in ASCII `...`; a title ends in `…` only when it opens a sheet, panel or window (the second half a reviewed list) | 26 sites, shrink-only | 2 |
| G6 one icon per meaning | a title has one symbol app-wide and a symbol in a menu one meaning (`icons.one-symbol-per-command`, `icons.one-meaning-per-symbol`) | three titles with two symbols (Inspector, Compare Models, Capture Document) plus named exceptions, shrink-only | 6 |
| G7 one state idiom in menus | no hand-placed checkmark in a `Commands` body, a `Menu` or a `.contextMenu`; no `Toggle` titled "Show …" or "Hide …" | 16 sites, shrink-only | 7 |
| G8 tooltips do not type chords | a tooltip gets its chord from the command, in the order ⌃⌥⇧⌘ (`shortcuts.tooltip-from-command`) | 11 sites, among them the Join tooltip's ⌘J, shrink-only | 5 |
| G9 tap gestures are controls | `.onTapGesture` on a view that is not a control carries the button trait and a label, or is a `Button` (`accessibility.tap-targets-are-buttons`) | 55 sites in 45 files, shrink-only | 10 |
| G10 no invisible controls | `Button("")` and a `Button` at opacity 0 fail unless hidden from accessibility with a menu item holding the same chord (`accessibility.no-invisible-controls`) | 4 sites, the hidden ⌘F button among them | 4 |
| G11 motion | a repeating animation, a symbol effect or `withAnimation` in a file that does not read Reduce Motion through one shared helper (`accessibility.reduce-motion`) | 53 files less the 5 that read it, shrink-only | 12 |
| G12 text size | `.font(.system(size:` (`accessibility.text-follows-the-size-setting`) | 72 sites in 49 files, shrink-only | 12 |
| G13 accessibility audit in UI tests | each main surface (window, Settings, Models, Activity, Set Up) passes `performAccessibilityAudit()` (`accessibility.every-ui-flow-ends-with-an-audit`) | the first run's issue list, shrink-only; runs on the Mac UI leg | 13 |
| G14 rotors and segment labels | the Reader and Source expose their rotors; a segment's label holds its ordinal and reading (`accessibility.rotors`, `accessibility.segment-says-its-reading`) | none (new), unit tests on pure values | 10, 11 |
| G15 drop table | each drop site is a row of one table: payloads, target, outcome, highlight; no target accepts a payload it then discards (`dnd.table-of-payloads-and-targets`, `dnd.no-silent-swallow`) | 16 sites; Chat and Citations as known silent acceptors | 14, 15 |
| G16 manual appendix is the table | `docs/reference_manual/3-appendix-c-keyboard-shortcuts.md` equals the chord table (`shortcuts.manual-appendix-is-the-table`) | none: the docs build writes it | 5 |
| G17 empty states use one view | a "No …" or "Nothing …" text as a container's only content (`accessibility.empty-states-differ`) | 81 sites, shrink-only | 13 |

### Order

Guards that are wrong first, then the decided chords, then icons, the View menu, accessibility, and drag and drop.

| Step | What | Tests |
|---|---|---|
| 1 | The shortcut guard's blind spots (G1). It then fails on ⌃⌘H; allowlist it with #8203. (`shortcuts.minted-once`) | `MenuShortcutUniquenessTests`: one inline-source case per button type that mints chords; a chord minted in an unlisted file is found; the scan count stays above a floor |
| 2 | The stale guards, the reserved table and the three dots (G2, G3, G5) | `MenuShortcutUniquenessTests` with the reserved table; `MenuTerminologyBoundaryTests` lines 30 and 34 read "Move Files…"; `test_check_ellipsis.py` |
| 3 | The decided chords in one commit (`shortcuts.decided-chords-built`, `shortcuts.tools-free-or-none`): ⌃⌘H off the Hand item, ⌥⌘V off the Select tool, the reserved holders of G2 moved off; the allowlist from step 1 empty | `MenuShortcutUniquenessTests`, `MenuShortcutBoundaryTests`, `PageMenuTests` |
| 4 | Find (`shortcuts.find-submenu`, `search.keyboard.command-f-finds`): Edit › Find ▸ with Find… ⌘F in the focused pane, Find Next ⌘G, Find Previous ⇧⌘G, Use Selection for Find ⌘E and Search the Project ⌥⌘F; the hidden ⌘F button goes (G10) | `FindMenuTests.swift` (⌘F and ⌥⌘F each minted once, on a menu item); `SearchKeyboardTests.swift`; `test_check_invisible_controls.py` |
| 5 | The chord table as a value; tooltips and the manual appendix read it (`shortcuts.one-table`, `shortcuts.tooltip-from-command`, `shortcuts.one-spelling`, `shortcuts.manual-appendix-is-the-table`; G4's first half, G8, G16) | `MenuTableTests.swift` (each chord minted once, at its home); a formatter test (⌃⌥⇧⌘ order, no chord gives no parentheses); `test_check_tooltip_chords.py`; the appendix check |
| 6 | Icons: one symbol per command from one table (`icons.one-table`, `icons.one-symbol-per-command`, `icons.one-meaning-per-symbol`, `icons.group-never-mixed`, `icons.symbols-available`; G4's second half, G6) | `CommandSymbolTableTests.swift`, `MenuGroupIconTests.swift`, `test_check_symbol_meanings.py`; `ToolbarSymbolsTests` reads the same table |
| 7 | The View menu's one state idiom (G7): a `Picker` for each mode group, Show / Hide titles for panes and bars, no hand-placed checkmark | `test_check_menu_checkmarks.py`; `ViewMenuStateIdiomTests.swift` (each pane item's title flips with its binding; each mode group is one `Picker`) |
| 8 | The bar as "The menu bar" section lists it: Format after Edit, the Read and Knowledge comment retired, View › Pane ▸ with Next Pane and Previous Pane, at the chords `shortcuts.pane-navigation-keys` gives | `MenuBarOrderTests.swift` (the source order of the `Commands` body); `PaneMenuTests` extended (Next Pane visits every leaf once); one UI test that reads the bar's titles in order |
| 9 | Tab is control traversal (`accessibility.tab-is-control-traversal`, `accessibility.focus-lands-somewhere-visible`): the window stops taking Tab for pane cycling now that step 8 gives panes their keys | a focus test that Tab moves between controls inside a pane with Full Keyboard Access; the step 8 pane test still passes |
| 10 | The contract table and the segment label (`accessibility.labels-and-values-follow-the-contract`, `accessibility.segment-says-its-reading`, `accessibility.tap-targets-are-buttons`; G9, G14's first half) | `SegmentAccessibilityLabelTests.swift`; G9's self-test; the existing segment box identifiers still pass |
| 11 | Rotors and the canvases' list twins (`accessibility.rotors`, `accessibility.canvases-have-a-list-twin`; G14's second half) | `ReaderRotorTests.swift` (entry lists are pure values); `CanvasAccessibleListTests.swift`, as the graph's list test does |
| 12 | Motion and text size behind their counting guards (`accessibility.reduce-motion`, `accessibility.text-follows-the-size-setting`; G11, G12) | the two guard self-tests; a test that the motion helper gives no animation with Reduce Motion on |
| 13 | Contrast, colour, announcements, empty states and the audit leg (`accessibility.increase-contrast`, `accessibility.never-colour-alone`, `accessibility.changes-are-announced`, `accessibility.empty-states-differ`, `accessibility.settings-controls-are-named`, `accessibility.every-ui-flow-ends-with-an-audit`; G13, G17) | the G17 self-test; one UI test per main surface ending in `performAccessibilityAudit()` with a shrinking known-issues list |
| 14 | The payload table written first as a test (G15), then the between-projects grammar and the Dock sheet (`dnd.table-of-payloads-and-targets`, `dnd.between-projects-copies`, `dnd.dock-drop-asks-link-copy-move`, `dnd.dock-drop-says-what-happened`) | `test_check_drop_targets.py`; a table test that no target accepts a payload it then discards, Chat and Citations as known gaps; a Dock drop test that the sheet's choice reaches the import |
| 15 | The silent targets and the drops between panes (`dnd.no-silent-swallow`, `dnd.between-panes`) | the step 14 table test with its known gaps removed |
| 16 | Path drops, spring loading and drags out (`dnd.pane-head-path-takes-drops`, `dnd.spring-loaded-folders`, `dnd.content-drags-out-as-files`, `dnd.export-carries-the-right-file`) | one table row and one test per new target or source |

## In order

1. `observable-data-layer` — tier 1 · GAP 2 · BROKEN 4 · Spec: harness/observable-data-layer.md — live updates that reach every window; every pane the source model fills reads through this (#6309, #4913, #4825, #8141)
2. `transport-http-uds` — tier 1 · GAP 30 · BROKEN 0 · Spec: transport/transport-http-uds.md · Also: architecture/server-api.md — how the app reaches the engine; every request rides on it (#4560, #4561, #4790). Its iPhone and iPad issues (#3278, #3279, #3281, #3282) are tier 7 work in this milestone. Beside it (owner 2026-12-10), architecture/server-api.md, a draft the owner approves (GAP 21 of this line's 30, its six questions not ruled yet): the Fichero Server API as fifteen areas in the product's words, one name per thing, one door per write, and for every server capability a spec with a Fichero Server half and an app half. With it the surface guard (check_endpoint_coverage_matrix, a class on every entry): of 1,033 operations the app calls 706, and of the 327 others 115 are app-todo, 83 not for the app, 73 to remove and 56 to merge, so what the app does not do yet is one flagged list; 99 operations have no spec, a count that may only fall. After the guard, removal batches A (30 operations) and B (about 16): with no users yet, now is when routes are removed, merged and renamed; both wait on the owner's answer to the surface review's question 1
3. `audited-action-layer` — tier 1 · GAP 3 · BROKEN 5 · Spec: harness/audited-action-layer.md — every write through one audited action; undo and the record stand on it (#3129, #7228, #7229, #4831, #4084, #7230; questions 37 and 38); the second logs and undo routes go first. The chat, App Intents and AppleScript doors (#1847, #3304, #5262) are tier 7 work in this milestone
4. `engine-startup-lifecycle` — tier 1 · GAP 17 · BROKEN 6 · Spec: harness/engine-startup-lifecycle.md · Also: source/libraries-and-registry.md — the app owns the engine and launches in seconds; nothing in any tier runs if launch does not (#3947, #5228, #4538, #3989, #3362, #5628, #5272; question 35). Beside it (2026-12-10), source/libraries-and-registry.md, a draft the owner approves (GAP 2 and BROKEN 1 of this line's counts): what a library is on disk and in the registry, open, close, release and resolve by name, and the one word for what a person opens (the registry and library operations have no spec today); the CLI command named open closes the library today
5. `importer` — tier 1 · GAP 10 · BROKEN 5 · Spec: importer/importer.md — getting pages in, which the source model holds. Stage 1 keeps one import path for each job and deletes the duplicates (#7240, #7241, #5220, #3288, #7242); #4609 is an early step (question 33). Capture and clip have their own milestone and spec; #5544 is split (question 50), its storage half is #7248.
6. `undo-trash-rollback` — tier 1 · GAP 12 · BROKEN 7 · Spec: safety/undo-trash-rollback.md — taking things back, so a wrong edit to the source model is never final: undo, the Trash as a folder, daily snapshots; the safety specs are folded into this one spec (question 31), and what is broken comes first (#5858, #7250 to #7256)
7. `code-organization` — tier 1 · GAP 44 · BROKEN 0 · Spec: harness/code-organization.md — how the code is laid out and kept tidy, foundational (owner 2026-12-06): first the Swift core module, a package the shared types move into out of view code so unit tests run with no app host and the check needs no runner with a screen (Stages 0, 4 and 5); the guards and the tree in small steps beside the feature lanes (#6608, #6606). Added 2026-12-10: the server code layout moves, after the Swift core module and after the removal batches (so dead code is not moved): one logic package per area, routers thin, nothing outside api importing from it; three counts that only fall (470 audited actions defined in routers, 53 modules outside api that import a router, 56 private names imported across routers) and nine pure moves, the two unwritten guards first. Written 2026-12-11 as section J and Stage 6 of the spec, a draft the owner approves (GAP 10 of this line's counts); recounted on the tree, where the last two counts read 57 and 86 by a scan of every import statement, so each baseline is what its guard counts the day it lands
8. `source-model` — tier 1 · GAP 154 · BROKEN 5 · Spec: source/source-model.md · Also: source/segment-metadata.md, source/segment-actions.md, source/ground-truth.md, source/segments-and-geometry.md, source/readings-and-apparatus.md, source/languages-scripts-signs.md, source/formats-and-training.md, ui/layers-on-the-source.md — the source model: documents, pages, the segment store, attributes and kinds, which every other part reads and writes; #5906 first (question 34). The segment issues (tier 3) sit here until the segment milestones exist on GitHub. First inside it (owner 2026-12-10), because the entity taxonomy reads them: a node's kind and its attributes, which are source/attributes-and-prototypes.md Steps 1.1 to 1.3 (the declarations, the kind walk and the value walk in one resolver, templates from prototypes and the shipped prototypes). Read in that spec on 2026-12-11, seven of their eight lines are tagged built; the eighth, the one resolver with language, is partial, and its per-segment half stays in Step 5.1 here because it needs the segment store. So the planned milestone entity-taxonomy can start directly after this line with nothing ahead of it Added 2026-12-13 (owner): the reading font is chosen on the source, the recipe and the project, nearest first, and the pane keeps only its size (source/languages-scripts-signs.md, Fonts; Steps 5.3 and 5.4).
9. `recipes-run` — tier 2 · GAP 17 · BROKEN 0 · Spec: source/recipes-run.md · Also: compute/runner-reliability.md — the runner: a recipe run from Start to the summary; how any run fails, pauses and goes on; the job queue, lanes and throttle; speed first in its lane (pages flow, Kraken in batches on one model, cloud calls in flight; #7335, #7336, #7329, #7334); Run Step's list of steps (#7327) after audited-action-layer; steps at scale. Worked beside tier 1 from 2026-12-08, for Alpha 1 (owner ruling 2026-12-08)
10. `activity` — tier 2 · GAP 32 · BROKEN 1 · Spec: ui/activity-pane.md — the Activity pane and window, the one job model; a recipe run is one top row with its steps and jobs beneath it; the tree of any depth, the Inspector, the verbs (#7330, #7328), after observable-data-layer. Worked beside tier 1 from 2026-12-08, for Alpha 1 (owner ruling 2026-12-08). Added 2026-12-10: the main window hides the Activity pane and the Models pane, each in its own window only, with no windowing redesign (owner 2026-12-10); the table of the job kinds, written 2026-12-11 from the registry (52 kinds; the review counted 47), each with its name on screen, its lane and what stops it, with three draft lines the owner approves (GAP 2 and BROKEN 1 of this line's counts: one kind shows its id for a name, seven names are proposed); and the 15 task routes fold into activity jobs, each start an action that reports as a job
11. `segment-representations` — tier 3 · GAP 8 · BROKEN 1 · Spec: source/segment-representations.md — tier 3, not tier 1: none of its 17 issues adds to the segment store; seven read what the store holds (#4762 to #4767, closed 2026-12-02 by 0a0ced4ddc) and the rest are the editor and the overlays (#6734 to #6739, #6725, #4890, #4418). Slice 0 is approved and the milestone may merge into source-model (question 31)
12. `image-enhancement` — tier 4 · GAP 4 · BROKEN 0 · Spec: source/image-enhancement.md — the pages made fit to read (Step 1.1 landed first)
13. `readers-measured` — tier 4 · GAP 14 · BROKEN 3 · Spec: source/readers.md — each reader measured per script, the default chosen from the measures (2026-11-20 review) Added 2026-12-13 (owner): Stage 0 comes first and makes the comparison of readers work from its button to a changed step, with the measures by name (Steps 0.1 to 0.6; the lines are compute/training-and-evaluation.md's, which also holds the table of why it fails today); Steps 1.4 and 1.5 make the readers offered follow the chosen languages and scripts by one rule, with no case written for a named language or script.
14. `read-any-hand` — tier 4 · GAP 78 · BROKEN 7 · Spec: source/read-any-hand.md · Also: compute/correct-measure-distil.md, source/audio-and-video-sources.md — flagship: any historian teaches Fichero a hand on their own Mac with no setup, and sees, measured blind on their own held-out pages and said in plain words, how well it is read, which lines to trust and how it compares with the readers they could use (the journey, Steps 2.7 to 2.11; automatic means teaching, measuring and switching are recipe steps: in the recipe they run by themselves wherever the recipe puts them, out of it the person runs them later on a selection). Stage 0 (Steps 0.1 to 0.5) is measurement with no product code and comes first; the shared contract correct, measure, distil (Steps 1.1 to 4.2) is built before this spec's Step 1.5, Step 2.6 and Step 2.7; Stage 3 (the same scribe, the hand's part of a date) sits beside the journey; Stage 4 is the builder's internal bar of five parts on 24 blind hands, not published (#7362). After it (2026-12-10), source/audio-and-video-sources.md, a draft the owner approves (GAP 4 and BROKEN 4 of this line's counts): sources with a time line, import, the transcribe tool (Whisper, Apple Speech or a cloud provider), segments coded by time and a player with its transcript (2 tools and 2 feature flags exist, the source view does not); the transcript the tool makes has no times today, and a video that could not be read has its failure saved as its text Added 2026-12-13 (owner): Stage 5 is built first and is not held by the measurement: it repairs the built path from a correction to a taught, measured, switched reader (Steps 5.1 to 5.4; the table of where the path stops today is in the spec).
15. `remote-compute` — tier 4 · GAP 43 · BROKEN 0 · Spec: compute/distillation.md · Also: compute/remote-compute.md, ui/training-window.md — teach: train or distil from corrections on this Mac, Hugging Face Jobs or a cluster, keep a model only if it measures better (question 25). Training is part of a step (owner 2026-12-10): a person fine-tunes a step in the Recipes window, so ui/training-window.md is superseded as a window. On 2026-12-11 its lines for the tree, the one held-out set, the end score, the trend, the actions and the switch moved to ui/recipes-window.md with their ids (line 18, 28 of this line's GAP count with the eight lines dropped with the window); two lines stay there, for small screens and for MCP and the command line. The loop those lines draw stays here, and Models and Providers keeps the models, a trained one with where it came from
16. `recipe-designer` — tier 5 · GAP 50 · BROKEN 6 · Spec: source/wide-onboarding.md · Also: source/processing-model.md — the processing model first, then wide onboarding. The processing model (written 2026-12-13; the owner ruled on its seven questions the same day, so no step waits on a question) is the one place that defines recipe, step, tool, instructions, ingredients and makes, what each step makes by kind, level, language and script, how that meets names and statements, the finished source, transliteration by a standard, and how a recipe, a step and a run are named from Set Up's answers. Its first eleven steps, engine before app: 1.1 names written into the recipe; 1.2 the recipe's name, every step lists its tools, the tools' names, a review named by what it reviews; 1.3 the table made exhaustive, with levels, a project's own level and reading by line, word and character; 2.1 Normalise from a profile per language and script, a neutral carrier, one default; 2.2 the helpers say which languages they know; 3.1 the table of what each step makes; 3.2 finished worked out from the recipe, name kinds from the project's types; 3.3 transliteration; 4.1 the designer end to end on four projects; 5.1 the app shows the generated names and the running row; 5.2 Set Up shows steps, the editor shows all, and Set Up to a finished source in the app. Then, ruled the same day, three more engine steps: 6.1 optional steps, with a step that proposes tags and one that describes images; 7.1 and 7.2 the shipped saved graphs collapsed into their steps, a reader or a setting standing for each, nothing dropped. Then wide onboarding; the recipe phases R1 to R5 go into its build order first
17. `workflow-node-config` — tier 5 · GAP 13 · BROKEN 5 · Spec: ui/workflow-node-config.md · Also: source/recipe-tools.md — a step's tool and its settings. Before it (2026-12-10), source/recipe-tools.md, a draft the owner approves (GAP 5 and BROKEN 1 of this line's counts): the catalogue of the tools a step can use (154 registered, 138 that run), the 27 named in no other spec, each with its name, what it takes and makes, the kind of model it needs and its release state, which the app applies for two of ten groups today
18. `recipes-window` — tier 5 · GAP 47 · BROKEN 0 · Spec: ui/recipes-window.md — one Recipes window (owner 2026-12-10; the spec is a draft the owner approves): the main window's Workflows mode moves there, hidden in the main window first and mounted in the window from the views that exist; the words are recipe, step, tool, instructions and ingredients; training is part of a step, fine-tuned there with its runs and results (the training spec's lines moved in on 2026-12-11, 20 GAP and one PARTIAL, their server half included; the loop is remote-compute's, tier 4); Models and Providers keeps the models; tools also run from the run bar and the context menu, which waits on Fichero Server running one tool alone (checked 2026-12-11: it cannot; a run names a saved step). Written 2026-12-11: six stages, the first three with no server change; the review's six open questions are written as positions pending the owner. The step's Language group and Translate as a step of its own wait on the approval of source/languages-scripts-signs.md, which stays with source-model for its built lines
19. `automation` — tier 5 · GAP 41 · BROKEN 2 · Spec: source/recipes-run-by-themselves.md · Also: ui/automation.md — recipes that run by themselves (owner 2026-12-10: schedules and triggers stay as a capability with a UX and a spec; batches retire). The spec is a draft the owner approves, written 2026-12-11 (GAP 38 of this line's 41, its four questions not ruled yet): Fichero Server keeps one runs-by-itself record per recipe, with five audited actions on the one action route and a set time as one waiting job of the queue, armed when the project opens; the app sets it in a group of the Recipes window's Inspector and one sheet, and Activity lists it. Its server stages 1 and 2 need only tier 2's queue and can land in a tier 2 lane if one is free; its app steps follow the Recipes window. Stage 5 removes the older schedules and file triggers (17 operations, the second scheduler and watcher, the app's Automation views), which with stages 1 and 2 unblocks retiring batches. ui/automation.md is superseded and describes the older surface until that stage (GAP 3 and BROKEN 2 of this line's counts)
20. `workflows` — tier 5 · GAP 23 · BROKEN 9 · Spec: ui/workflows.md — the recipe editor and bar (the old word is workflow)
21. `kg-readable-representation` — tier 6 · GAP 3 · BROKEN 0 · Spec: kg/kg-paragraph-realisation.md — the buildable steps sit in the realisation spec; the rulings stay in kg/kg-readable-representation.md
22. `kg-store-and-query` — tier 6 · GAP 18 · BROKEN 3 · Spec: kg/kg-store-and-query.md · Also: source/notes.md — one link table of names, statement ends as ids, counts in SQL, bounded walks (2026-11-20 review). Added 2026-12-11, section G of the spec, a draft the owner approves (GAP 3 and BROKEN 1 of this line's counts): the SPARQL query surface, its console kept as a window of its own, with results as a table that opens entities, saved queries and examples; the console drops the server's sentence on an error today. The list of outside endpoints stays with kg-enrichment. Beside it, source/notes.md, a draft the owner approves (GAP 4 and BROKEN 2 of this line's counts): a person's notes, their links through the one typed link, backlinks and notes on a document (9 operations, most called by the app, and the note actions); linking two notes is not audited today, the app can make no link, and a document's note is a second record that merges into the one note
23. `reconstruct-the-record` — tier 6 · GAP 20 · BROKEN 0 · Spec: kg/reconstruct-the-record.md — flagship: the cross-archive check set first, then the graph of people, places and events measured on it (correct, measure, distil: Step 0.4 and Step 2.4)
24. `kg-rendering` — tier 6 · GAP 16 · BROKEN 4 · Spec: kg/kg-rendering.md — the graph drawn, inspected and read (2026-11-20 review)
25. `kg-confidence-and-provenance` — tier 6 · GAP 27 · BROKEN 4 · Spec: kg/kg-confidence-and-provenance.md — what a confidence means, where it came from, the extractor taught on this Mac (2026-11-20 review)
26. `people-and-lives` — tier 6 · GAP 48 · BROKEN 0 · Spec: kg/people-and-lives.md — exploring an archive from a person: the person record, the biography from fragments, the stitch bench, the life band; kinds of thing and relation in kg/ontological-layer.md (correct, measure, distil: Step 3.4 and Step 5.2)
27. `ontological-layer` — tier 6 · GAP 20 · BROKEN 0 · Spec: kg/ontological-layer.md — kinds of thing as a set, hybrids, the sources' own word standing alone, one model of a life for every kind, and the screens that show and edit kinds; its lines of November are built in people-and-lives (2026-12-09 review)
28. `things-and-their-lives` — tier 6 · GAP 10 · BROKEN 0 · Spec: kg/things-and-their-lives.md — exploring an archive from a thing: the object record, transactions, the provenance chain with its gaps; after people-and-lives and ontological-layer (owner 2026-12-03)
29. `kg-tables` — tier 6 · GAP - · BROKEN - — knowledge and finding
30. `kg-entity-inspector` — tier 6 · GAP - · BROKEN - — knowledge and finding
31. `kg-enrichment` — tier 6 · GAP 9 · BROKEN 0 · Spec: kg/kg-enrichment.md — authorities one name at a time and in bulk, the sources by kind, RDF and JSON-LD out and in (2026-12-09 review; predictions moved to kg-predictions)
32. `kg-predictions` — tier 6 · GAP 43 · BROKEN 3 · Spec: kg/kg-predictions.md — what the graph suggests, as suggestions with reasons a person decides: suggested links, the lost record, dating the undated, read this next, the silences; the journey for anyone, by itself, as recipe steps (Stage 4); Stage 1 makes the built predictor honest first (2026-12-09 review)
33. `cloud-permission-and-spend` — tier 7 · GAP 1 · BROKEN 0 · Spec: ai/cloud-permission-and-spend.md — caps in Settings, images to the cloud, a refusal with a way through
34. `Sharing & Pairing — Dead-Simple UX` — tier 7 · GAP 5 · BROKEN 1 · Spec: source/sharing-two-macs.md — spec APPROVED with 27 steps; rename the milestone to sharing-two-macs when triage runs
35. `export-roundtrip` — tier 7 · GAP 10 · BROKEN 1 · Spec: export/exporter.md — what is exported comes back on import (2026-11-20 review). After it (2026-12-10), export/citations-and-bibliography.md, a draft the owner approves, written 2026-12-11 for the planned milestone citations-and-bibliography (GAP 37, not counted on this line; its four questions not ruled yet): one citation record per document read from its attributes, with an archival form first; one import and one export; look-up by DOI or ISBN off until allowed per project; the step Find References on the job queue; the Inspector's Citation section with Cite As and Copy Citation. Of the 23 operations counted in the tree (the surface review counted 19), ten stay, seven go and six move to links
36. `settings-window` — tier 7 · GAP 8 · BROKEN 12 · Spec: ui/settings-window.md — the Mac Settings window as a standard one that holds only preferences: the dead controls and the words first (Stage 1, no ruling needed), then the sidebar made native and deep links, then History, Snapshots and the MCP servers out to their own places. Beside it (2026-12-10), spec queued, ui/integrations.md: other apps (DEVONthink, Bookends, Tinderbox) and MCP servers, the list, import and export, adding a server and loading its tools into recipes (23 operations with no spec today)
37. `research-operations` — tier 7 · GAP 35 · BROKEN 0 · Spec: ui/research-operations.md — the research pilot: the builder drives it through the Fichero MCP now (Stage 0); then leads, steps, the brief, catalogue adapters and the Pi and Claude Code hook-up
38. `concepts-and-terms` — tier 7 · GAP 44 · BROKEN 0 · Spec: explore/concepts-and-terms.md — exploring an archive from a word or an idea; the historian's layer in kg/hermeneutic-layer.md (correct, measure, distil: Step 1.6 and Step 3.7)
39. `hermeneutic-layer` — tier 7 · GAP 12 · BROKEN 2 · Spec: kg/hermeneutic-layer.md — the historian's own readings: sections A to C here, section D in concepts-and-terms (2026-12-09 review)
40. `search-correct-and-fast` — tier 7 · GAP 50 · BROKEN 21 · Spec: ui/search.md — search that finds what it says and answers in time (2026-11-20 review)
41. `panes-workspaces` — tier 7 · GAP - · BROKEN - — the shell. Added 2026-12-10: the UX review of the 27 capabilities the server has and whose home in the app is unclear (the surface review's draft placement), the homes that decide windows first
42. `modes-to-panes` — tier 7 · GAP - · BROKEN - — the shell
43. `library-view-modes` — tier 7 · GAP - · BROKEN - — the shell
44. `sidebar-crud` — tier 7 · GAP - · BROKEN - — the shell
45. `menus-and-commands` — tier 7 · GAP - · BROKEN - — the shell
46. `preview-surface` — tier 7 · GAP - · BROKEN - — the shell
47. `reader-view` — tier 7 · GAP - · BROKEN - — the shell
48. `search` — tier 7 · GAP - · BROKEN - — knowledge and finding
49. `explore` — tier 7 · GAP - · BROKEN - — knowledge and finding
50. `research` — tier 7 · GAP - · BROKEN - — knowledge and finding
51. `ai-settings` — tier 7 · GAP 30 · BROKEN 2 · Spec: ui/models-and-compute-window.md — engine and providers. Added 2026-12-10, engine work of this tier: spec queued, harness/maintenance-and-repair.md (what repairs a library and when: the six task kinds, orphan cleanup, the one migration mechanism that stays), built with the fold of tasks into activity jobs; and the API renamed by area (workflows to recipes, claims to statements, content-representations to readings, hermeneutics to interpretations), one family per step after the removals and after the owner's answer to the surface review's question 6 Added 2026-12-13 (owner): the Models and Providers window is this milestone's spec, so its steps can be placed; Stage 7 holds the owner's two rulings of that day (one add control with a remove, one search field with a scope bar, the two filters, Default Models as one table) and makes search, the measured figures and Compare work (Steps 7.1 to 7.5).
52. `export-pipeline` — tier 7 · GAP - · BROKEN - — output
53. `historical-text-normalization` — tier 7 · GAP - · BROKEN - — output
54. `ui-testing-strategy` — tier 7 · GAP - · BROKEN - — testing and release
55. `ui-test-harness` — tier 7 · GAP - · BROKEN - — testing and release
56. `release-and-versioning` — tier 7 · GAP - · BROKEN - — testing and release
57. `test-environment-contract` — track builder-speed · GAP 11 · BROKEN 5 · Spec: testing/test-environment-contract.md — tests never touch the person's real engine registry, libraries or keys (#5266 registers temp libraries in the real registry); the builder's checks rest on it, so the builder's lane works it
58. `Builder` — track builder-speed · GAP 172 · BROKEN 41 · Spec: harness/building-fichero-locally.md — the harness itself (the milestone was dev-workflows in this file and dev-orchestration-harness on GitHub until the Phase 0 batch); worked beside every tier, with the one-path removals (architecture/one-path.md)
59. `Security and dependencies` — track security-deps · GAP 29 · BROKEN 0 · Spec: transport/cryptography-policy.md · Also: harness/dependencies.md — security and dependency work from specs and issues: the open security issues by risk class first, then the embedded OpenSSL floor and the hybrid key exchange, keys that can be replaced, a weekly read of every package, pin and toolchain, and a known vulnerability worked the day it is found

## Parked

- `Next release` (98 issues) and `cand 16` (18) — grab-bags, not specs: triage files each issue into its spec's milestone and these close.
- `Bugs - *`, `Performance - *`, `Lint - Structural Debt - *` — ops buckets, worked by bug and priority, never as a lane; the three engine ones in track engine-bugs.
- `UX - *`, `Engine - *`, `App - *`, `Developer - *`, `Hygiene & Structure - *`, `SwiftUI/Engine - *`, `Mac App Store — *`, `Testing Overhaul — *`, `Inspector View`, `Library View`, `Keyboard Navigation`, `Search View - *`, `Sidebar & Launch Performance` — older area buckets, not specs: worked by bug and priority (lead ruling 2026-11-02).
- `cand 14`, `Later (post-release)`, `iPhone`, `HF`, `ACENet` — not worked now (lead ruling 2026-11-02).
