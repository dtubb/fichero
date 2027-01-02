# An agent sets up a project's reading and knowledge-graph pipelines end to end — Design Spec (#9637)

> Milestone: read-any-hand
> Manual: TBD — a "Set up a project with an agent" section: what to say to your own agent or to Fichero's project
> agent, the nine steps it takes, what it asks you, what a yardstick is and why only you can check it, what the bar
> means, what the three budgets buy, where your pages go, and how to stop it.
>
> **Status: DRAFT, 2027-01-01.** Written from the owner's request of that night, paraphrased: a person can have an
> agent set this up by talking to Fichero, or have one made from scratch, for reading and, the same way, for the
> knowledge graph. Code read on this branch; nothing here was run against a model. Paths are relative to
> `fichero-server/` unless they start with `docs/`, `fichero-mcp/` or `fichero/`.
>
> **Owns / Does not own.** This spec owns the path an agent walks: the nine steps, the tool or recipe action each one
> uses, the yardstick and the bar, comparing variants, the budget tiers, and what the person is asked and told. It does
> not own: guides (`reading/reading-guides.md`, #9562); what a run is (`source/readings-and-runs.md`); training
> (`source/training-window.md`, `compute/distillation.md`); running on other computers (`compute/remote-compute.md`,
> `compute/jobs-and-fine-tuning.md`); choosing and A/B rules (`ai/choosing-and-running-models.md`); caps
> (`ai/cloud-permission-and-spend.md`); the project agent, its grant and its loop (`ui/research-agent.md`, section
> "The project agent"). It cites their lines and does not restate them. Ids here are `agent-setup.*`.

## Intent (the design)

A person has a new project holding only its pages. They tell an agent what they want: "set this up". The agent is
either their own, connected to Fichero over MCP or the command line, or Fichero's project agent. It finds out what the
material is, finds or researches the guides for it, asks the person to check a few pages, builds a recipe, measures it
on those pages, improves it until it meets the bar the person agreed or says plainly that it does not, finds a cheaper
recipe, runs the project, trains small models from what the person checked, and says what it did and what it needs.
It does the same for the knowledge graph. Nothing is done by a script outside Fichero: every step is a recipe action
or an MCP tool that the app's own buttons use.

**One code path.** Reading and extraction differ in the step kind, the guide's kind and what the scorer measures. The
setup record, the yardstick, the comparison, the bar, the budgets, the training sets and the questions are the same
for both.

**The agent proposes; the person decides** four things and no others can be decided for them: what counts as checked
(the yardstick), what bar is good enough, what may leave the Mac and what it may cost, and what is trained on and
released.

## Prior art / best practices (don't invent from scratch)

- **Held-out gold pages** as in HTR-United, CATMuS and the ground-truth practice of `source/ground-truth.md`. Adopted:
  the yardstick is checked by a person, frozen, and never learnt from. Done differently: it is small (a few pages), so
  every figure is given with its item count and a verdict below the floor is "not measured".
- **Champion and challenger with a paired significance test**: `ai.choice.ab.significance-rule`. Reused unchanged.
- **Teacher and student distillation**: `compute/distillation.md`. Reused; extraction gets the same route as reading.
- **In this repository**: the Set Up actions, the recipe's tries and bake-off, the evaluation job, the scorers for
  names and statements, HF Jobs training and reading at scale, and the generated MCP tools (one per route). This spec
  adds only the pieces listed as missing below.

## The nine steps

"Exists" names MCP tools served today (`fichero-mcp/src/fichero_mcp/openapi_tools_generated.py`). "Missing" names the
issue that builds it.

| Step | Reading uses | Extraction uses | Missing |
|---|---|---|---|
| 1 Set up the project | `recipes_questions`, `recipes_suggestions`, `recipes_search_languages`, `recipes_search_scripts`, `recipes_list_hands`, `recipes_save_project_setup`, `recipes_get_project_setup` | the same, with the kinds of names and statements wanted | setup status |
| 2 Find or research guides | none (review instructions only: `recipes_get_review_instructions`) | none | Research a Guide (#9570), one guide schema (#9564), extraction and review guides (#9591) |
| 3 The yardstick | `recipes_choose_samples`, `segments_set_ground_truth` and its two siblings (a person only) | `pages_read_checked`; marking is the person's, in the app | yardstick record; questions |
| 4 Build the recipe | `recipes_assemble`, `recipes_check`, `recipes_use_readers_for_step`, `recipes_use_candidate_for_step`, `check_start_run`, `check_record_verdict` | `recipes_assemble` with the statements step; the same check tools | guides in the steps (#9567, #9591); reasoning level per pass; one review with findings (#9594) |
| 5 Measure and compare | `recipes_try_stage`, `recipes_start_bakeoff`, `evaluation_start`, `evaluation_status`, `segments_compare_readings`, `workflow_execution_compare_runs` | `recipes_try_stage` (names, on a copy of the samples) | extraction scores through the evaluation job; whole-recipe comparison; the bar |
| 6 A cheaper recipe | `recipes_stage_try_price`, `recipes_model_candidates`, `recipes_routes_for_volume`, `recipes_change_cloud_cap` | the same | budget tiers |
| 7 Run the project and gather training sets | `recipes_start_project`, `recipes_run_status`, `recipes_run_summary`, `segments_doubtful_lines`, `reading_at_scale_start`, `training_preview_set` | `recipes_start_project`, `claim_curation_get_unreviewed_queue`, `claim_curation_transition` | checked lines to sets with origin and terms (#9596) |
| 8 Train and offer | `training_start_vision_lora`, `training_start_kraken`, `training_start_gathering_reasons`, `training_start_reasons_ab`, `training_job_status`, `training_take_trained_model_offer` | none on HF Jobs (a local extractor trainer exists) | extraction student on HF Jobs; gaps #9392, #9401, #8439, #9623 |
| 9 Report and ask | `recipes_run_summary`, `activity` tools | the same | one setup report; questions |

## The yardstick

Pages that a person checks: for reading, the lines; for extraction, the names and statements on them, each statement
tied to its line and its quoted words. It starts at 3 to 5 pages (the owner's figure), drawn by hash and spread across
the material (`ai.choice.ab.sample-is-person-checked`): the agent asks for the draw and does not pick pages. Its
checked text is frozen (page ids and a hash). No page in it is ever a training line, an example in a guide or a source
of a rule (`guides.test.key-is-a-persons` refuses the pages a hand's guide learnt from; this spec widens that to every
yardstick page). An agent session cannot check it: the ground-truth actions refuse a model
(`tests/unit/api/test_ground_truth_is_a_reading.py::test_a_model_may_not_mark`). An agent may prepare a draft for the
person to correct; the score then says "key from a machine draft".

**A few pages are not enough to decide everything.** The floors already in force apply: a comparison needs 100 lines on
2 pages, or 50 checked items for a names or statements step (`ai.choice.ab.champion-and-challenger`, `MIN_LINES` in
`recipes/bakeoff.py`), and a trained model is adopted only against at least 15 held-out pages (`NOISE_MIN_PAGES` in
`training/evaluation.py`). Under a floor the answer is "not measured", never a verdict, and the agent asks the person
to check more pages, saying how many and why. The yardstick grows to meet the floor it needs.

## The bar

The person agrees it before the first paid comparison. Fichero proposes, and the person can change:

| Kind | Proposed bar, on the yardstick |
|---|---|
| Reading | characters wrong as written at most 2%; no text that is not on the page; every figure and date right, or flagged for the person |
| Extraction | every statement's quoted words found on its lines; no statement that is not on the page; precision at least 0.95 and recall at least 0.85; each date with its calendar and precision; two mentions joined only as a proposed match until a person accepts |

Every measurement answers met or not met, each part with its figure and its count of items, or "not measured" when
the items are fewer than the floor. "Near perfect" is never said by a model about itself. On a few pages the figure
is wide, and the answer says how wide.

## Measure, compare, keep

A variant is a recipe that differs from the current one in what it names: a guide or its version, a step's model, its
reasoning level, a pass added or removed, a check. The loop: run the variant on the yardstick, score it, screen it on
the fit half of the checked pages, confirm a screened winner once on the sealed report half
(`ai.choice.ab.evidence-then-confirmation`), compare by `ai.choice.ab.significance-rule`, keep the winner with one sentence saying why (the figures, the
cost, the run), and record the loser too. Recorded answers are reused, so scoring again costs nothing
(`ai.choice.ab.replay-costs-nothing`). One challenger is open at a time
(`ai.choice.ab.champion-and-challenger`); variants and tiers are tried one after another. The loop stops at the first of: the bar is met, no variant left to try, the
cap, or the person's Stop (`agent.loop.caps`). The report says how many variants were screened, and which figures
come from the report half.

## Budget tiers

The same comparison run at three price ceilings. A tier's figure is cost per 100 pages, from booked costs where there
are any and the stated estimate where there are none, and the two are never mixed without saying so.

| Tier | What it may use |
|---|---|
| Free | models on this Mac, and an installed agent command-line tool where the person allows it (#9544) |
| Low | open models on Hugging Face Jobs or a provider's batch, and cheap cloud models |
| Best | any model the project allows |

The recommendation is the cheapest variant that meets the bar. When none meets it, the closest of each tier is shown
with what it misses. Caps are the project's own (`agent.workspace.cap-is-the-projects-own`).

## Training sets and HF Jobs

Checked lines and checked statements become training sets per step (`guides.capture.sets-per-step-with-origin`),
each item with its origin and, for a model's item, the provider's terms as recorded
(`guides.capture.provider-terms-recorded-and-shown`). The owner's ruling (2027-01-01): **the person decides** what to
train on, Fichero records and shows and does not refuse, and a trained model is **private to its project** until the
person releases it (`guides.capture.the-person-decides`, `guides.capture.models-private-by-default`).

Two readers are offered from them: a **regular reader** (a vision-language LoRA or a Kraken model, by
`training_start_vision_lora` or `training_start_kraken`) and a **small thinking model** that gives its reasons with
its reading (`training_start_gathering_reasons`, compared by `training_start_reasons_ab`). Extraction gets a **small
extraction model** by the same route. Pages leave the Mac for HF Jobs only with the project's yes
(`training.place.nothing-leaves-until-train`). A trained model is offered as a step's model only when the evaluation
job shows it beats the step's current one past the noise band.

## What the person is told and asked

- **One report per project**, built from counts and records and never from a model's own account: what was set up,
  the guides and their trust lines, the recipe and why each choice was made, the scores against the bar, the cost by
  tier, what ran, what is flagged, what was trained, and what is not done.
- **Questions in one list** (`agent.loop.questions-are-batched`): each with the step it blocks, what is proposed, the
  choices, and the cost of each. The agent goes on with whatever does not depend on the answer. An agent session
  cannot answer a question.

## What the person sees

- **Where it opens.** Set Up gains "Set Up With an Agent"; the project shows the nine steps with their state, for
  Reading and for Knowledge Graph, and the list of questions.
- **Empty.** A project with no pages says "Add pages first". A project nobody has started says what the nine steps
  are, with no figures.
- **Loading.** A step that runs shows its stage, cost so far and Stop.
- **Error.** A step that cannot run says why in words and what would unblock it; it is never shown as done.
- **Acceptance.** On a public corpus set with ground truth, a scripted agent using only MCP tools goes through the
  nine steps with stub models, is refused where only a person may decide, and ends with a recipe, its scores against
  the bar and a report.

## What exists today

| Piece | Where | State |
|---|---|---|
| Set Up by actions: answers, assembled recipe, per-step tries, start | `src/fichero_server/recipes/`, `api/routes/system/recipes.py` | built; `tests/unit/recipes/test_setup_samples_5668.py`, `test_assemble_by_rule.py` |
| One MCP tool per route | `fichero-mcp/` | built; the project agent's own write list holds four actions (`src/fichero_server/actions/chat_tools.py`, `CHAT_WRITE_ALLOWLIST`) and no recipe or training action |
| Reader comparison and held-out evaluation, by CER | `recipes/bakeoff.py`, `training/evaluation.py` | built for reading only |
| Names and statements scorers | `knowledge/names_scorer.py`, `knowledge/statements_scorer.py` | functions with tests; statements have no evaluation route |
| Sums checks on an expert read; exact quotation anchoring | `recipes/expert_read.py`, `tests/unit/workflows/test_quotation_is_checked_exactly.py` | built |
| HF Jobs: reading at scale, Kraken and vision LoRA training, reasons A/B | `remote_read/`, `training/` | built, with the gaps of #8439, #9392, #9401 |
| Guides | `resources/paleography/`, `recipes/seed/review-profiles/` | not one store; no research step (#9570) |
| An agent's writes recorded as the agent's | `fichero-mcp/src/fichero_mcp/server.py` | agent account or client tag under multi-user; recorded as the owner's with multi-user off (#9482) |

## Behaviours

Each step has a reading line and an extraction line.

### 1. Set up the project

- `agent-setup.project.reading-facts` [PARTIAL] (#9640) — an agent reads the setup questions and saves language,
  script, period, document types and discipline, only what it was given; it marks each answer it inferred from the
  pages as inferred, for the person to confirm. Built: the save and the read
  (`fichero-mcp/tests/test_save_project_setup_sends_only_what_is_given.py`,
  `tests/unit/recipes/test_save_setup_assembles_5747.py`). Not built: the inferred mark. Still needed: test_inferred_answers_are_marked.
- `agent-setup.project.extraction-facts` [PARTIAL] (#9640) — the same save holds the kinds of names and statements
  wanted, as data a person can change, never a closed list. Built: the names and statements questions
  (`src/fichero_server/recipes/stages.py`). Still needed: test_extraction_kinds_are_saved_and_open.
- `agent-setup.project.status` [GAP] (#9640) — one read, and one MCP tool, answers for reading and for extraction each
  of the nine steps: done, ready, waiting on you, or blocked, with what is missing in words. Acceptance: on a new
  project step 1 is ready and steps 2 to 9 name what they wait for. Test (to write):
  test_setup_status_names_each_step_and_what_is_missing.

### 2. Find or research the guides

- `agent-setup.guides.reading` [GAP] (#9570, #9564) — for the saved facts the agent gets the reading guide, the review
  guide and their trust lines, or is told none fits and starts Research a Guide with the cost shown. Rules are
  `guides.research.draft-from-sources-only`, `guides.research.sources-checked-by-code` and
  `guides.trust.how-made-recorded-and-shown`; an agent cannot mark a guide reviewed
  (`guides.research.a-person-reviews-each-rule`). Test (to write): test_an_agent_researches_a_reading_guide_by_mcp.
- `agent-setup.guides.extraction` [GAP] (#9591) — the same for the extraction guide, layered base, tradition and
  language, period, discipline, project, each rule cited (`guides.kinds.extraction-steps-take-their-guide`). Test (to
  write): test_an_agent_researches_an_extraction_guide_by_mcp.

### 3. The yardstick

- `agent-setup.yardstick.reading` [PARTIAL] (#9641) — the agent proposes 3 to 5 pages and asks the person to check
  them; only a person's marks count; the checked set is frozen with a hash and left out of every training set and
  example. Built: sample choice and a person-only ground-truth mark
  (`tests/unit/recipes/test_setup_samples_5668.py`, `tests/unit/api/test_ground_truth_is_a_reading.py`); the freeze
  (`training/held_out.py` `freeze_yardstick`, `yardstick.json` with the ids and their SHA-256; it may grow, never lose
  a page; a changed file raises) and `is_held_out` answering true for a frozen page, the one gate every set builder asks
  (`tests/unit/recipes/test_yardstick_9641.py::test_yardstick_pages_are_frozen_and_never_trained_on`). The guide
  test's example refusal is `guides.test.key-is-a-persons` (#9569, a gap): it reads `yardstick_ids`.
- `agent-setup.yardstick.extraction` [PARTIAL] (#9641) — the same pages, with their names and statements checked and
  the page marked checked for each (`kg.teach.page-is-marked-by-a-person`); a page not marked gives precision only.
  Built: the mark and the statements set (`tests/unit/knowledge/test_statements_set_and_scorer.py`);
  `recipes/samples.py` `yardstick_status` (names and statements per page, what is left to check, "key from a machine
  draft" for an unmarked page, "not measured" and how many more pages under the floor of `MIN_ITEMS` items on
  `MIN_PAGES` pages; `tests/unit/recipes/test_yardstick_9641.py::test_extraction_yardstick_says_what_is_left_to_check`);
  `page.mark_checked` and `page.restore_checked` refuse a run or an agent, and
  `claim.transition`, `claim.batch_transition` and `claim.batch_curation` refuse one on a claim of a yardstick page
  (`tests/unit/recipes/test_yardstick_9641.py::test_an_agent_cannot_mark_a_page_checked_or_curate_the_yardstick`).
  Not built: a route or tool that freezes the yardstick or reads `yardstick_status`; `page.unmark_checked`
  (in `actions/`, which may not import the provenance rule from `api/`) still accepts an agent.

### 4. Build the recipe

- `agent-setup.recipe.reading` [PARTIAL] (#9567, #9594) — the recipe is a whole-page read, a staged review, code
  checks and a verdict on each flagged line, each step taking its guide. Built: assembly by rule and the sums checks
  (`tests/unit/recipes/test_assemble_by_rule.py`, `tests/unit/recipes/test_expert_read_checks_9538.py`). Not built:
  the guide in each step, one review with findings. Still needed: test_agent_builds_a_reading_recipe_from_guides.
- `agent-setup.recipe.extraction` [PARTIAL] (#9591, #8358) — the recipe is extract with the guide, a staged review
  with reasons, and code checks: each statement tied to its line and quoted words, each date with calendar and
  precision, identity as candidate matches only. Built: the statements step and exact quotation anchoring
  (`tests/unit/recipes/test_find_statements_candidates_5637.py`,
  `tests/unit/workflows/test_quotation_is_checked_exactly.py`). Still needed:
  test_agent_builds_an_extraction_recipe_from_guides.
- `agent-setup.recipe.reasoning-per-pass` [PARTIAL] (#9639) — each pass of a recipe states its reasoning level (none, low,
  medium, high), an agent can set it, the run records what was sent, and a model that takes none says so. Built: a
  read step's `reasoning` (set by the recipe PUT, checked by the recipe check) reaches the read node, is sent, and is kept
  with the run's episode with a note when the model cannot do as asked
  (`tests/unit/recipes/test_reasoning_per_pass_9639.py::test_each_pass_sends_and_records_its_reasoning_level`).
  Still needed: the same for the review (correct) and the other model passes.

### 5. Measure, compare, keep

- `agent-setup.measure.bar` [PARTIAL] (#9642) — the bar of a project is stored per kind, proposed by Fichero and changed
  only by a person; every measurement on the yardstick answers met or not met per part, with counts, or not
  measured. Built: `recipes/bar.py` (`current`, `store`, `judge`; the bar in `recipe/bar.json`; a part under the floor of
  `MIN_LINES` or `MIN_ITEMS` items on 2 pages reads "not measured" and says how many more; under 15 pages the note says
  the figure is wide; `tests/unit/recipes/test_bar_9642.py::test_a_result_says_met_or_not_against_the_bar`). Not built: a
  route or tool that changes the bar (it must refuse a run or an agent) or reads a verdict.

- `agent-setup.measure.reading` [PARTIAL] (#9644) — a variant of the whole recipe (not only its reader) is run on the
  yardstick and compared with the champion; the verdict, the reason and both results are stored. Built: readers
  compared by one CER and an evaluation job (`tests/unit/recipes/test_bakeoff_readers.py`,
  `tests/unit/training/test_evaluation_job.py`). Still needed:
  test_two_recipe_variants_are_compared_with_a_verdict_and_why.
- `agent-setup.measure.extraction` [PARTIAL] (#9643, #9644) — the evaluation job scores names and statements on the
  yardstick: right, missed, not on the page, tied to its line; variants are compared as for reading. Built: the
  scorers (`tests/unit/knowledge/test_statement_scorer.py`). Still needed:
  test_evaluation_scores_statements_on_the_yardstick.
- `agent-setup.measure.confirmed-on-report-half` [GAP] (#9644, #9353) — a variant screened on the fit half becomes the
  champion only when confirmed on the report half; the result says how many variants were screened. Test (to write):
  test_a_winner_is_confirmed_on_pages_it_was_not_screened_on.

### 6. The cheaper recipe

- `agent-setup.budget.reading` [GAP] (#9645) — variants are grouped into the three tiers with cost per 100 pages and
  their scores; the cheapest that meets the bar is recommended, or the closest with what it misses. Test (to write):
  test_cheapest_variant_that_meets_the_bar_is_recommended.
- `agent-setup.budget.extraction` [PARTIAL] (#9645) — the same table for extraction. Built: a cheapest-as-good rule
  for names (`tests/unit/knowledge/test_names_cheapest_as_good.py`). Still needed:
  test_cheapest_extraction_variant_that_meets_the_bar.

### 7. Run the project, flag, gather training sets

- `agent-setup.run.reading` [PARTIAL] (#9646) — after the person's yes to the cost, the recipe runs on the project;
  flagged lines are one list for the person; their checked lines enter the training set. Built: the run, the summary,
  reading at scale (`tests/unit/recipes/test_what_to_check_after_a_run.py`,
  `tests/unit/remote_read/test_read_at_scale_job.py`). Not built: flags from every check in one list. Still needed: test_flagged_lines_from_every_check_are_one_list.
- `agent-setup.run.extraction` [PARTIAL] (#9646, #8365) — every extraction run ends in the review queue
  (`kg.review.review-trail-and-precision`), failed checks first. Still needed:
  test_failed_extraction_checks_head_the_review_queue.
- `agent-setup.sets.reading` [GAP] (#9596) — the set is built from checked lines with origin and terms; the yardstick
  is never in it. Rules: `guides.capture.sets-per-step-with-origin`. Test (to write):
  test_a_training_set_never_holds_a_yardstick_page.
- `agent-setup.sets.extraction` [GAP] (#9596) — the same for entities and statements. Test (to write):
  test_a_statements_set_never_holds_a_yardstick_page.

### 8. Train a regular reader and a thinking model

- `agent-setup.train.reading` [PARTIAL] (#9392, #9401, #9623) — from the set, an agent starts a regular reader and a
  small thinking model on HF Jobs, follows them, evaluates each on the yardstick and is offered what wins. Built: the
  starts and the adoption rule (`tests/unit/training/test_vision_lora_trainer.py`,
  `tests/unit/training/test_adopt_past_the_noise_band_5700.py`). Not built: evaluating and running a trained model off
  this Mac. Still needed: test_agent_trains_and_is_offered_a_reader.
- `agent-setup.train.extraction` [GAP] (#9647) — a small extraction model is distilled from the checked statements on
  HF Jobs, scored against the step's current model on the yardstick and offered only if better. Test (to write):
  test_extraction_student_trains_on_hf_and_is_offered.

### 9. Report and ask

- `agent-setup.report.reading` [GAP] (#9640) — the setup status read returns the report of this spec for reading, from
  records and counts only. Test (to write): test_setup_report_is_built_from_records.
- `agent-setup.report.extraction` [GAP] (#9640) — the same for the knowledge graph. Test: the same.
- `agent-setup.report.questions` [GAP] (#9638) — a question is recorded with its step, choices and cost, listed by
  MCP, CLI and API, and answered only by a person. Test (to write): test_an_agent_cannot_answer_its_own_question.

### The two agents

- `agent-setup.agent.outside` [GAP] (#9649) — the MCP documentation has one page that walks an outside agent through
  the nine steps by tool name, and one scripted run on a public corpus set with ground truth does it end to end.
  Test (to write): test_agent_sets_up_a_project_end_to_end.
- `agent-setup.agent.inside` [GAP] (#9648) — Fichero's project agent takes the same steps by the same actions, under
  the project's grant and caps (`agent.workspace.per-project-grant`, `agent.loop.runs-the-plan`); it has no action
  the outside agent lacks. Test (to write): test_project_agent_runs_setup_steps_under_grant.
- `agent-setup.agent.is-named` [PARTIAL] (#9482) — every change either agent makes is recorded as that agent's, never
  the owner's (`runs.model.maker-is-never-assumed`). Built: an MCP write uses the agent account under multi-user, and
  tags the client when the owner's credential acts (`fichero-mcp/tests/test_mutating_client_attribution.py`). Not
  built: a single-user library and the project agent. Still needed: test_agent_changes_are_recorded_as_the_agents.

### In the app

- `agent-setup.app.steps-and-questions` [GAP] (#9650) — the app shows the nine steps' states for reading and the
  knowledge graph and the questions with their answers' buttons. Test: AgentSetupProgressTests (to write, in the
  app's unit tests).
- `agent-setup.app.bar-and-variants` [GAP] (#9651) — the app shows the bar, each variant's scores, cost and why it
  was kept or not, by tier. Test: AgentSetupVariantsTests (to write, in the app's unit tests).

## Decisions

- 2027-01-01 owner: a person can have an agent set this up by talking to Fichero, or have one made from scratch
  (`agent-setup.agent.outside`, `agent-setup.agent.inside`).
- 2027-01-01 owner: the same for the knowledge graph; one code path with reading (every extraction line above).
- 2027-01-01 owner, ruling on training: the person decides what to train on; Fichero records and shows origin and
  terms and does not refuse; a trained model is private to its project until released (`agent-setup.sets.reading`,
  `agent-setup.train.reading`).

## Test matrix (paste from `../../TEST-TEMPLATE.md`, tick the legs this surface touches)

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | step states, bar and variant rows | the app's unit tests (to write) |
| Availability (Swift) | y | Set Up With an Agent is reachable | same |
| Backend (pytest) | y | status, yardstick, questions, bar, comparison, tiers, sets, training | `fichero-server/tests/unit` (to write) |
| MCP | y | each new action is a tool; the scripted end-to-end run | `fichero-mcp/tests` (to write) |
| CLI | y | status and questions commands | `fichero-cli/tests` (to write) |
| Click-around (XCUITest, Mac) | y | answer a question; open a variant | to write |
| iPhone (iOS) | n | | |
| iPad | n | | |
| Load (#4634) | y | the status read stays bounded on a large project | `fichero-server/tests/perf` (to write) |

## Documentation matrix (paste from `../../DOC-TEMPLATE.md`, tick the audiences this reaches)

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual + screenshot | y | the maintainer's manual (see `Manual:` above) |
| Contributor | developer docs | y | this spec |
| AI / agent | MCP tool description | y | the tools and the setup page (`agent-setup.agent.outside`) |
| Scripter | CLI `--help` | y | the status and questions commands |
| Reference | capability/endpoint reference | y | generated |

## Preview harness

`AgentSetupPreview` renders nine steps with one blocked, one question and two variants, without the engine, beside
the pure model; it is the source of the manual's screenshots.

## Accessibility identifiers

| Identifier | What it is |
|---|---|
| `agentSetup.entry` | Set Up With an Agent |
| `agentSetup.step.<kind>.<n>` | a step's row, for reading or the knowledge graph |
| `agentSetup.question.<id>`, `agentSetup.question.<id>.answer` | a question and its answer buttons |
| `agentSetup.bar`, `agentSetup.variant.<id>` | the bar, and a variant's row |

## UX completeness

| Control (a11y id) | Label | Tooltip/help text | Localized key | Verified by |
|---|---|---|---|---|
| `agentSetup.entry` | Set Up With an Agent | Have an agent set up this project's reading and knowledge graph | `agentSetup.entry` | [MISSING] |
| `agentSetup.question.<id>.answer` | the choice's name | What this choice costs and changes | `agentSetup.question.answer` | [MISSING] |
| `agentSetup.bar` | Bar | How good a result must be before Fichero calls it done | `agentSetup.bar` | [MISSING] |

## Open questions

For the owner:

1. **The proposed bar** (2%, 0.95 and 0.85). Are these the right starting figures? The research runs should set them:
   the acceptance run is to reach what was reached by hand.
2. **Yardstick size.** The floors mean 3 to 5 pages settle a reading comparison only when the pages are dense, and
   never adopt a trained model (15 pages). Is asking the person to check more, step by step, acceptable?
3. **A question the agent relays.** When a person answers in their own agent's chat, may the agent record it as
   theirs? As written, no: they answer in the app or the command line.

## Plan steps

#### Step 1.1 — A question list only a person can answer (#9638)
- Files: a new questions model, route and actions under `fichero-server/src/fichero_server/`, `fichero-cli/src/fichero_cli/commands/`
- Done when: test_an_agent_cannot_answer_its_own_question

#### Step 1.2 — Each pass states its reasoning level (#9639)
- Files: `fichero-server/src/fichero_server/recipes/recipe.py`, `fichero-server/src/fichero_server/workflows/tools/vision_base.py` (which today sends `reasoning_effort="disabled"` on one path), and the extraction and review tools beside it
- Done when: test_each_pass_sends_and_records_its_reasoning_level

#### Step 2.1 — One setup status and report read (#9640)
- Files: a new setup-status module and route under `fichero-server/src/fichero_server/recipes/`
- After: Step 1.1
- Done when: test_setup_status_names_each_step_and_what_is_missing, test_setup_report_is_built_from_records (a part not built yet reads "not done"), test_inferred_answers_are_marked, test_extraction_kinds_are_saved_and_open

#### Step 2.2 — The yardstick: chosen, checked by a person, frozen, never trained on (#9641)
- Files: `fichero-server/src/fichero_server/recipes/samples.py`, `fichero-server/src/fichero_server/training/held_out.py`
- Done when: test_yardstick_pages_are_frozen_and_never_trained_on, test_extraction_yardstick_says_what_is_left_to_check, test_an_agent_cannot_mark_a_page_checked_or_curate_the_yardstick

#### Step 2.3 — The bar, and met or not met (#9642)
- Files: a new bar module under `fichero-server/src/fichero_server/recipes/`
- After: Step 2.2
- Done when: test_a_result_says_met_or_not_against_the_bar

#### Step 3.1 — Names and statements scored by the evaluation job (#9643)
- Files: `fichero-server/src/fichero_server/training/evaluation.py`, `fichero-server/src/fichero_server/api/routes/evaluation.py`
- After: Step 2.2
- Done when: test_evaluation_scores_statements_on_the_yardstick

#### Step 3.2 — Compare two whole-recipe variants and keep why (#9644)
- Files: `fichero-server/src/fichero_server/recipes/bakeoff.py`, `fichero-server/src/fichero_server/training/gate.py`
- After: Step 2.3, Step 3.1, #8278, #9353 (the paired interval, the measures other than CER, the replay and the fit and report halves are theirs; this step does not build them). Each stored result holds its cost, booked or estimated
- Done when: test_two_recipe_variants_are_compared_with_a_verdict_and_why, test_a_winner_is_confirmed_on_pages_it_was_not_screened_on

#### Step 3.3 — Budget tiers and the cheapest variant that meets the bar (#9645)
- Files: a new tiers module under `fichero-server/src/fichero_server/recipes/`
- After: Step 3.2
- Done when: test_cheapest_variant_that_meets_the_bar_is_recommended, test_cheapest_extraction_variant_that_meets_the_bar

#### Step 3.4 — Flags from every check in one list, extraction failures first in review (#9646)
- Files: `fichero-server/src/fichero_server/recipes/what_to_check.py`, `fichero-server/src/fichero_server/knowledge/`
- Done when: test_flagged_lines_from_every_check_are_one_list, test_failed_extraction_checks_head_the_review_queue

#### Step 4.1 — An extraction student trained on HF Jobs and offered (#9647)
- Files: `fichero-server/src/fichero_server/training/extractor_lora_local.py`, `fichero-server/src/fichero_server/training/hf_jobs.py`
- After: Step 3.1, #9596
- Done when: test_extraction_student_trains_on_hf_and_is_offered

#### Step 4.2 — The project agent runs the setup steps under its grant (#9648)
- Files: `fichero-server/src/fichero_server/actions/chat_tools.py` and the agent loop of `ui/research-agent.md`
- After: Step 2.1, Step 2.3, Step 3.3, and the grant and loop of the project agent (`agent.workspace.per-project-grant`, `agent.loop.runs-the-plan`), not yet built
- Done when: test_project_agent_runs_setup_steps_under_grant

#### Step 4.3 — The MCP setup page and the end-to-end scripted run (#9649)
- Files: `fichero-mcp/README.md`, a new end-to-end test under `fichero-mcp/tests/`
- After: Step 1.1, Step 1.2, Step 3.3, Step 3.4, Step 4.1, #9570, #9591, #9567, #9594, #9596, #9482, #9392, #9401
- Done when: test_agent_sets_up_a_project_end_to_end, test_an_agent_researches_a_reading_guide_by_mcp, test_an_agent_researches_an_extraction_guide_by_mcp, test_agent_builds_a_reading_recipe_from_guides, test_agent_builds_an_extraction_recipe_from_guides, test_agent_trains_and_is_offered_a_reader, test_agent_changes_are_recorded_as_the_agents

#### Step 5.1 — App: the nine steps and the questions (#9650)
- Files: `fichero/fichero/Views/Onboarding/`
- After: Step 2.1
- Done when: AgentSetupProgressTests

#### Step 5.2 — App: the bar and the variants by tier (#9651)
- Files: `fichero/fichero/Views/RecipesWindow/`
- After: Step 3.3
- Done when: AgentSetupVariantsTests
