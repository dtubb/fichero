# Audited Action Layer — Design Spec (#1848)

> Milestone: audited-action-layer
> Manual: docs/contributor_manual/guide/05-actions-audit-and-undo.md

> Design-led (Testing Constitution). Creative director owns intent; tests enforce it; code
> makes them pass.
> **Status: APPROVED - 2026-12-06, reviewed by Fable, approved by the manager on the owner's delegation.**
> Tags: **[OK]** built and tested · **[PARTIAL]** built, partly wired or partly proven ·
> **[GAP]** not built (the template's [MISSING]) · **[BROKEN]** the code contradicts the rule.
> Every tag other than [OK] names its issue and sits in exactly one build-order step.

## Intent (the design)

Every change to stored state is **one named, typed action** in one engine registry
(`fichero-server/src/fichero_server/actions/registry.py`, `ActionRegistry`), and
`ActionRegistry.invoke` is the one way to run it, whoever asks: a click, the chat, an MCP
client, the CLI, AppleScript, Shortcuts, a job or a test. `invoke` validates the typed
parameters, checks that the actor may write, runs the change, writes one `ActionAudit` row in
the same transaction (the action fails if the row cannot be written) and then broadcasts the
change (best effort). An action may declare an inverse; one undo route then takes back any
action with no code of its own.

Three rules follow, and they are what this spec tests.

1. **One write path.** A handler that changes stored state without `registry.invoke` is a
   defect, not a second pattern.
2. **One log, one undo.** `ActionAudit` is the only record of who changed what, and
   `POST /api/actions/audit/{audit_id}/undo` the only undo. A second log or a second undo
   route for the same change is a defect; a step here keeps one and deletes the other, and no
   step adds a parallel path.
3. **The model is a user.** The chat and any agent act as a real account with a role, through
   the same actor field a person's click fills. There is no separate agent audit and no
   privileged bypass.

The mechanism is built: the registry holds the engine's actions and `test_action_classes_8500.py` puts
every one in a class (counts are not restated here; they drift). What is left is the handlers that still write outside it, the older logs
that still run beside it, and the doors (chat confirm, Shortcuts, AppleScript) that are only
partly on it. This spec was shrunk to that on review; the long history of each landed fix is in
git and in the closed issues named on each line.

Owned elsewhere, not restated here:

- Taking back one step, the Trash and daily snapshots: `safety/undo-trash-rollback.md`.
  `audit.run-scoped-undo` and `audit.blame-and-rollback-view` were lines here; taking back a
  whole run and a record view over `ActionAudit` are not built and not planned, and that spec
  says so.
- Sign-in, roles and what a role may write: `transport/multiuser-always-on.md`.
- The generated CLI and MCP tools: `harness/surfaces-from-openapi.md`.
- The AppleScript dictionary and its smoke tests: `ui/automation.md`.

## Prior art / best practices

The shape is the command pattern with an audit journal: one typed command object per change, a
single dispatcher, an append-only log with before and after snapshots, and undo as a recorded
inverse command (the same idea as an event-sourced command bus, kept deliberately smaller: the
rows are the truth, the log is the record). The log is tamper-evident by an HMAC hash chain, the
standard construction for append-only audit logs. Tool definitions for the chat are generated
from the registry's JSON Schema, the convention OpenAI-style function tools and MCP both use,
rather than hand-kept.

Earlier documents, now folded in or kept as the manual:

- `docs/contributor_manual/guide/05-actions-audit-and-undo.md` — the contributor manual page.
- `docs/contributor_manual/action-registry.md`, `docs/contributor_manual/architecture/action_layer.md`,
  `docs/contributor_manual/architecture/agent_chat_as_user.md` — reference and architecture notes.
- Removed from the tree earlier, in git history: `agent-work/proposals/duckdb-write-audit-2026-05-15.md`,
  `agent-work/audit-1112-raw-sql-bypasses.md`, `agent-work/status/2026-08-03-claim-write-paths.md`.

## Behaviors

### A. The mechanism (built)

- `audit.registry-is-the-one-write-choke-point` — **[OK]** `GET /api/actions/registry` lists the registered
  actions and `GET /api/actions/audit` the recent audit rows, newest first. A registered action's change runs
  inside `ActionRegistry.invoke` (`actions/registry.py`): unknown name refused, parameters
  validated into the action's model, write access checked, the change and its `ActionAudit` row
  in one transaction. Pinned on a real action (`entity.merge`) through the route and directly:
  `fichero-server/tests/unit/actions/test_action_registry.py`.
- `audit.action-record-not-best-effort` — **[OK]** (#4845) a failed audit write fails the action
  and keeps the change out; a failed broadcast does not fail it. Pinned:
  `fichero-server/tests/unit/actions/test_action_registry.py`
  (`test_a_failed_audit_write_fails_the_action_and_keeps_the_change_out`,
  `test_a_failed_broadcast_does_not_fail_the_action`).
- `audit.actor-cannot-be-forged` — **[OK]** (#3285, #4844, #4843) the actor comes only from the
  authenticated request state (`api/auth.py`, `actor_from_request`); `POST /api/actions/invoke`
  answers 422 to a body that names `actor` or `origin_window`, runs nothing and writes no row;
  a route's own `updated_by` field is ignored. Pinned:
  `fichero-server/tests/unit/security/test_invoke_actor_cannot_be_forged.py`,
  `fichero-server/tests/unit/api/test_routes_kg_inclusion.py`,
  `fichero-server/tests/unit/actions/test_actor_attribution.py`.
- `audit.actor-attribution-is-real-not-hardcoded` — **[OK]** (#4843) undo of a merge, undo of a
  split and the authority link record the real actor, not a fixed word. Pinned:
  `fichero-server/tests/unit/api/test_routes_entity_curation.py`.
- `audit.client-is-attribution-only` — **[OK]** (#4469) the `X-Fichero-Client` header is stored
  on the audit row and is never an input to authorization; no header means no client, not a
  guess. Pinned: `fichero-server/tests/unit/actions/test_client_surface_attribution.py`.
- `audit.owner-only-is-declared-on-the-action` — **[OK]** (#5766) an action registered
  `owner_only` is refused for a non-owner before it runs, and every action whose description
  says owner-only declares it. Pinned:
  `fichero-server/tests/unit/security/test_owner_only_is_declared_to_spec.py`.
- `audit.the-log-is-tamper-evident` — **[OK]** (#2043, #5792) each `ActionAudit` row is chained
  to the one before by an HMAC (`actions/audit_chain.py`); verification finds an edited
  historical row, and the audit route reports the account chain beside the library chain.
  Pinned: `fichero-server/tests/unit/actions/test_action_audit_chain.py`,
  `fichero-server/tests/unit/actions/test_audit_verify_route.py`.
- `audit.params-carry-a-digest-not-content` — **[OK]** (#5057) a create action that takes
  content records a digest through the `audit_params` hook, not the content, and its redo
  restores the same row through its inverse. Pinned:
  `fichero-server/tests/unit/models/test_research_notes_actions.py`
  (`test_a_research_note_audits_a_digest_and_its_redo_restores_the_same_note`) and its siblings
  per create action.
- `audit.wrapping-a-route-preserves-its-openapi-surface` — **[OK]** (#4846) moving a route onto
  `registry.invoke` leaves the OpenAPI document unchanged: no new header parameters, no added or
  removed operation description. Pinned:
  `fichero-server/tests/unit/actions/test_route_wrapping_preserves_openapi.py`.
- `audit.curation-actions-protect-nlp-drafts` — **[OK]** a row touched through an action is seen
  as touched by the NLP draft purge by way of `ActionAudit`. Pinned:
  `fichero-server/tests/unit/api/test_nlp_draft_purge_action.py`.

### B. Undo is one route and is honestly declared (built)

- `audit.undo-redo-is-generic` — **[OK]** `POST /api/actions/audit/{audit_id}/undo` takes back
  any undoable action through its declared inverse and redoes an inverse by replaying the
  original action's recorded name and parameters (`actions/undo.py`). Pinned:
  `fichero-server/tests/unit/actions/test_action_registry.py` (`test_undo_reverses_merge`,
  `test_unmerge_undo_remerges_same_entities`).
- `audit.undoable-actions-declare-a-real-inverse` — **[OK]** an action registered undoable
  round-trips through that route (`entity.split` restores the aliases it moved;
  `entity.link_authority` removes the links it made and restores a rejection it withdrew). Pinned:
  `fichero-server/tests/unit/api/test_routes_entity_curation.py`
  (`test_split_is_undoable_via_the_existing_undo_endpoint`,
  `test_link_authority_undoes_through_the_generic_undo_route`),
  `fichero-server/tests/unit/knowledge/test_kg_enrich_link_undo.py`.
- `audit.non-undoable-actions-say-so` — **[OK]** an action with no inverse is registered not
  undoable (`entity.batch_curation`). Pinned:
  `fichero-server/tests/unit/api/test_routes_entity_curation.py`
  (`test_batch_curation_is_registered_not_undoable`).
- `audit.one-operation-has-one-undo` — **[OK]** (#4864) `entity.delete`, `claim.delete` and
  `document.batch_exclude` write their `ActionAudit` row and no `MutationLog` row, and the older
  mutation undo refuses a row the action layer owns rather than restore half of it. Pinned:
  `fichero-server/tests/unit/kg/test_mutations.py`
  (`test_an_owned_operation_writes_one_trail_not_two`).

### C. The write path beneath the registry (built)

- `audit.write-path-is-thread-safe` — **[PARTIAL]** (#2508) every library write goes through one
  shared, locked `Database` per package; the activity store, the batch store, the scheduler and
  the file watcher no longer open a connection per operation (they use the managed connection),
  and raw connections outside the persistence layer fail a guard. Built and green: the store folds
  below. Not built (checked 2026-12-27): `test_single_connection_guardrail.py` and
  `test_db_access_guardrail.py` are red on the tree as it stands. The first names `servers.py:381`
  (step 1.5). The second names 27 hits in 11 files: `api/routes/mcp/servers.py` and
  `security/mcp_secrets.py` (step 1.5), `db/app_backup.py`, `db/kg_mentions.py`,
  `db/page_text_change.py`, `knowledge/trash_visibility.py`, `llm/region_lines.py` (step 1.17, `audit.raw-db-access-is-gone-from-db-kg-and-llm-files`) and
  `execution/pause_all.py`, `maintenance/converted_readings.py`, `models/packed_words.py`,
  `recipes/done.py` (step 1.18, this behaviour); each hit moves behind a typed method or the file joins `ALLOWLIST`
  with its reason. Test (to write): none new; both guards pass. Pinned:
  `fichero-server/tests/unit/scripts/test_single_connection_guardrail.py`,
  `fichero-server/tests/unit/db/test_activity_store_folded_5645.py`
  (`test_the_store_holds_no_connection_of_its_own`),
  `fichero-server/tests/unit/db/test_batch_store_folded_5645.py`,
  `fichero-server/tests/unit/scripts/test_db_access_guardrail.py`.
- `audit.raw-db-access-is-gone-from-db-kg-and-llm-files` — **[PARTIAL]** (its test file exists; the case below is owed) (#2508) `db/app_backup.py`, `db/kg_mentions.py`, `db/page_text_change.py`, `knowledge/trash_visibility.py` and `llm/region_lines.py` hold no raw connection access or SQL string outside the persistence layer: each moves behind a typed method or joins `ALLOWLIST` with its reason. Test (a case to add): fichero-server/tests/unit/scripts/test_db_access_guardrail.py (a new case in the existing file) names no hit in those five files. Step 1.17.
- `audit.no-fetch-after-the-lock` — **[OK]** (#6601) a read off the shared connection fetches
  inside `Database._lock`. Pinned: `fichero-server/tests/unit/db/test_shared_connection_lock.py`.
- `audit.write-policy-durable` — **[OK]** (#4161) the agent-write policy's rules and records
  are stored in the engine's own database and are the same after a restart. Pinned:
  `fichero-server/tests/unit/api/test_agent_write_policy_is_durable.py`. Step 1.16 removes the
  routes that file's submit, approve and audit cases call and keeps its two rule-durability cases,
  so this pin stays.

### D. One write path: what still writes outside it

- `audit.request-without-user-is-refused` — **[OK]** (#3129, #2980) a request-bound action
  with no authenticated user is refused; `"system"` is the actor only for a scheduler or a job
  (ruled, roadmap question 38). Today `actor_from_request` in `api/auth.py` returns `"system"`
  when the request has no user. Tests to write: a request with no user is refused and writes no
  row; a scheduled job records `"system"`; the bootstrap and session contract cases of #2980.
  **Built:** `actor_from_request` in `api/auth.py` answers 401 when the
  request has no user; a job's `ActionContext` keeps the default actor `"system"`. Tests:
  `fichero-server/tests/unit/actions/test_actor_attribution.py::test_multiuser_off_request_state_keeps_system_actor`,
  `fichero-server/tests/unit/security/test_invoke_actor_cannot_be_forged.py::test_an_invoke_whose_request_has_no_user_is_refused_and_writes_no_row`,
  `fichero-server/tests/unit/actions/test_actor_attribution.py::test_a_job_context_records_system`. A loopback bootstrap request resolves to the owner with
  multiuser on or off, as the manager ruled on 2026-12-06 and the owner may revisit: its edits record
  `owner`, pinned by `fichero-server/tests/unit/security/test_auth_bootstrap_hardening.py::test_a_loopback_bootstrap_invoke_records_the_owner_as_actor`. A multiuser
  session records its username and a viewer is refused:
  `fichero-server/tests/unit/security/test_mutation_authz.py::test_audited_create_mutations_enforce_multiuser_write_authz`.
- `audit.every-mutating-route-uses-the-registry` — **[OK]** (#4831) every mutating route
  under `api/routes/kg/` and `api/routes/entity/` calls `registry.invoke` in its own body.
  `scripts/check_routes_use_action_layer.py` finds 7 violations and 5 read-only by-design routes
  among 43 (2026-12-06). Decided on review: the three long ones (`rebuild_kg`, `train`,
  `apply_prediction_run`) become job-shaped actions (the action records the start and the job
  id, the job does the work outside the write transaction); the two PyKEEN model-store routes
  and `refresh_external_authority` write derived stores or a cache, not the library, and are
  classed by-design with that reason; `undo_mutation` goes in step 1.2. The behaviour is [OK]
  when the guard reports no violation. Pinned:
  `fichero-server/tests/unit/scripts/test_check_routes_use_action_layer.py`.
  Was: `undo_mutation` is deleted (`undo.one-path.one-engine-door`, #7255).
  Ruled by the manager, 2026-12-15: `verify_prediction` is not by-design; it records a person's
  verdict and notes, which the audited record and undo must hold wherever the row lives, so it
  owes a registered action. Built: `refresh_external_authority` and `delete_trained_model` are
  classed by-design in `scripts/routes_action_layer_allowlist.json`, each with its reason.
  `verify_prediction` runs the undoable action `pykeen.verify_prediction`, whose audit row holds the
  verdict and notes before and after and whose inverse is `pykeen.restore_prediction`
  (`fichero-server/tests/unit/api/test_routes_kg_pykeen.py`,
  `test_undoing_a_verdict_puts_the_earlier_verdict_and_notes_back`). `rebuild_kg`, `train` and
  `apply_prediction_run` start the job-shaped actions `kg.rebuild`, `pykeen.train` and
  `kg.predictions.apply` (`knowledge/long_job.py`). The action writes the job's row and the audit
  row that holds the job id and the request, in one transaction; the route then does the work outside
  it and the row ends done or failed (`fichero-server/tests/unit/api/test_routes_kg_rebuild.py`,
  `test_routes_kg_pykeen.py`, `test_routes_kg_predictions_apply.py`). The three are not undoable, each
  with its reason at its registration. Run from any other door (`POST /api/actions/invoke`, MCP,
  AppleScript) each of the three is refused with a 409 and writes no job row and no audit row
  (`test_a_job_start_action_run_from_another_door_is_refused_and_leaves_no_row`). Each route still answers with the work's result, so the request
  lasts as long as the work: training whose request returns at once is `kg.predict.training-is-a-job`
  in `kg/kg-predictions.md` (#7366), which also removes the apply route (#7365). The guard finds 0
  violations and 7 by-design routes among 41 (2026-12-15)
  (`test_the_real_allowlist_holds_no_violation`).
- `actions.no-residual-direct-mutations` — **[PARTIAL]** (#4084) (checked 2026-12-27: `test_the_ratchet_holds_on_the_real_tree` is red on two new bare handlers in `api/routes/mcp/servers.py`, see `actions.ratchet-is-green-on-the-real-tree`) no handler anywhere under
  `api/routes/` writes outside a registered action without a recorded class and reason.
  `fichero-server/scripts/audit_routes_outside_action_layer.py` lists 341 of 567 mutating
  handlers with no `registry.invoke` in their body (2026-12-27: 312 sit in the baseline, by package
  document 59, system 58, workflow 49, ai 40, auth 33, ingest 30, workflow-execution 8, mcp 12, the rest
  smaller). This spec's step makes the list
  a ratchet over the whole tree: each handler is classed (action, read-only, setting, job, owner
  question) and the count of unclassed or direct writers may only fall. Moving a
  package's handlers onto actions is a step in the spec that owns that package. Pinned (the
  list itself): `fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py`.
  Built: `audit_routes_outside_action_layer.py --check` fails on a bare handler that is in
  neither the allowlist nor `fichero-server/scripts/routes_outside_action_layer_baseline.json`,
  and on a baseline entry that is now classed, calls `registry.invoke` or
  is gone, so the unreviewed count can only fall
  (`test_the_ratchet_holds_on_the_real_tree`). A handler outside `kg/` and `entity/` is classed
  in `fichero-server/scripts/routes_outside_action_layer_classes.json` (`read-only`, `setting`,
  `job` or `owner-question`, with a reason); `--check` fails on another class, an empty reason
  or a classed handler that is no longer bare
  (`test_the_ratchet_refuses_a_class_outside_the_list_or_one_with_no_reason`). Seventeen handlers
  are classed today.
  The update, duplicate, delete and reorder routes of a saved search, which wrote beside their
  registered `savedsearch.*` actions, run them
  (`fichero-server/tests/unit/api/test_routes_search.py`, `TestSavedSearchRoutesRunTheirActions`).
  The surface diff of `audit.only-the-action-surface-reaches-capabilities` counts a classed handler as reviewed.
  Not built: a class or an action for each of the 312. The four classes are honest only for a handler
  that does not write library rows; a handler that does is moved onto an action in the spec that owns
  its package and meanwhile sits in the `needs-action` list of `actions.needs-action-is-counted`, so a
  step never stamps a real writer `setting` to empty the baseline.
- `actions.ratchet-is-green-on-the-real-tree` — **[BROKEN]** (#4084) the whole-tree ratchet, the single-connection guard and the MCP surface diff pass on the tree as it stands. Checked 2026-12-27: `supply_mcp_server_secrets` and `take_migrated_mcp_secrets` in `fichero-server/src/fichero_server/api/routes/mcp/servers.py` are bare handlers in neither the baseline nor the classes file, and the first runs `app_db.conn.execute("CHECKPOINT")` outside the locked seam, which fails `test_the_ratchet_holds_on_the_real_tree`, `test_single_connection_guardrail.py` and `test_every_mutating_operation_the_mcp_and_cli_expose_is_in_the_contract_and_in_the_registry_or_the_remainder`. Step 1.5 classes the two in `scripts` data (`take_migrated_mcp_secrets` only reads, so read-only; `supply_mcp_server_secrets` a setting whose reason says that for a legacy row it strips the stored secret values out of the database for good and keeps them in memory, the app already holding them from `take-migrated`), adds `AppDatabase.checkpoint()` (takes the database's lock, as `checkpoint_app_db()` does at quit) and has both callers use it, and moves the legacy-row read in `security/mcp_secrets.py` behind a typed `AppDatabase` method. Tests to write: none new; the three existing tests pass.
- `actions.needs-action-is-counted` — **[GAP]** (#4084) a handler that really writes library rows has no honest class among the four, so a fifth class `needs-action` exists: the handler is listed in the classes file with the owning spec and an issue number, and the ratchet counts those entries with a ceiling that may only fall, so classing a batch never hides a writer. Test (to write): `test_audit_routes_outside_action_layer.py` adds a case that a `needs-action` entry with no spec and no issue is refused, one that raises the count past the recorded ceiling fails, and one that leaves the ceiling alone passes. Step 1.24.
- `actions.document-and-system-handlers-are-classed` — **[GAP]** (#4084) each baseline handler under `api/routes/document/` and `api/routes/system/` is classed (action, read-only, setting, job or owner question, with a reason) or runs `registry.invoke`, and leaves the baseline. Each handler is classed, runs `registry.invoke`, or is listed `needs-action` (`actions.needs-action-is-counted`); no baseline entry remains for those two packages. Test (to write): `test_audit_routes_outside_action_layer.py` asserts the baseline holds none of those two packages and that every new class reason names the handler function it was read from. This line holds the documents, annotations, artifacts and folders handlers (step 1.12); `actions.document-hands-to-transfer-handlers-are-classed` (step 1.25), `actions.system-actions-to-conversion-handlers-are-classed` (step 1.30) and `actions.system-projects-to-storage-handlers-are-classed` (step 1.31) hold the rest.
- `actions.workflow-and-ai-handlers-are-classed` — **[GAP]** (#4084) the same for `api/routes/workflow/`, `api/routes/workflow_execution/` and `api/routes/ai/`. Test (to write): the same file asserts the baseline holds none of them. This line holds the workflows, batch, chains and schedules handlers (step 1.13); `actions.tasks-triggers-execution-handlers-are-classed` (step 1.26), `actions.hpc-keys-providers-handlers-are-classed` (step 1.27) and `actions.inference-comparison-claims-handlers-are-classed` (step 1.28) hold the rest.
- `actions.document-hands-to-transfer-handlers-are-classed` — **[GAP]** (#4084) the handlers in `api/routes/document/` outside documents, annotations, artifacts and folders (hands, notes, organize, segments, source settings, templates, transfer) are classed, run `registry.invoke` or are `needs-action`. Test (to write): `test_audit_routes_outside_action_layer.py` asserts the baseline holds none of them. Step 1.25.
- `actions.system-actions-to-conversion-handlers-are-classed` — **[GAP]** (#4084) the handlers in `api/routes/system/` for actions, the registry, activity, agent memory, chat and conversion are classed, run `registry.invoke` or are `needs-action`. Test (to write): `test_audit_routes_outside_action_layer.py` asserts the baseline holds none of them. Step 1.30.
- `actions.system-projects-to-storage-handlers-are-classed` — **[GAP]** (#4084) the handlers in `api/routes/system/` for projects, recipes, registries, settings and storage are classed, run `registry.invoke` or are `needs-action`. Test (to write): `test_audit_routes_outside_action_layer.py` asserts the baseline holds none of them. Step 1.31.
- `actions.tasks-triggers-execution-handlers-are-classed` — **[GAP]** (#4084) the handlers in `api/routes/workflow/` for tasks and triggers and all of `api/routes/workflow_execution/` are classed, run `registry.invoke` or are `needs-action`. Test (to write): `test_audit_routes_outside_action_layer.py` asserts the baseline holds none of them. Step 1.26.
- `actions.hpc-keys-providers-handlers-are-classed` — **[GAP]** (#4084) the handlers in `api/routes/ai/` for hpc, cloud caps, provider keys, providers and local models are classed, run `registry.invoke` or are `needs-action`; the hpc and key handlers are reviewed by a second model. Test (to write): `test_audit_routes_outside_action_layer.py` asserts the baseline holds none of them. Step 1.27.
- `actions.inference-comparison-claims-handlers-are-classed` — **[GAP]** (#4084) the handlers in `api/routes/ai/` for local inference and model comparison, and in `claim/`, `citation/`, `research/` and `search/`, are classed, run `registry.invoke` or are `needs-action`. Test (to write): `test_audit_routes_outside_action_layer.py` asserts the baseline holds none of them. Step 1.28.
- `actions.auth-handlers-are-classed` — **[GAP]** (#4084) the handlers in `api/routes/auth/` are classed, run `registry.invoke` or are `needs-action`, each class signed off by a second, higher-tier reviewer. Test (to write): `test_audit_routes_outside_action_layer.py` asserts the baseline holds none of them. Step 1.29.
- `actions.ingest-handlers-are-classed` — **[GAP]** (#4084) the handlers in `api/routes/ingest/` are classed, run `registry.invoke` or are `needs-action`. Test (to write): `test_audit_routes_outside_action_layer.py` asserts the baseline holds none of them. Step 1.32.
- `actions.mcp-library-and-top-level-handlers-are-classed` — **[GAP]** (#4084) the handlers in `api/routes/mcp/`, `api/routes/library/`, `find_documents.py`, `training.py` and `workers.py` are classed, run `registry.invoke` or are `needs-action`. Test (to write): `test_audit_routes_outside_action_layer.py` asserts the baseline holds none of them. Step 1.33.
- `audit.research-source-actions` — **[OK]** (#4435) creating a research source is the
  undoable action `research.source.create`
  (`fichero-server/tests/unit/models/test_research_notes_actions.py`, `test_create_source_is_undoable`).
  Built: `POST /api/research/tools/browser-save` (`api/routes/research/tools.py`) fetches the
  page outside the action and imports it through `research.browser_save`: one audit row, taken
  back through the inverse `document.delete`
  (`test_a_browser_save_writes_one_audit_row_and_its_inverse_takes_the_document_back`).
- `audit.cli-writes-go-over-http` — **[OK]** (#2888, #4847) the CLI reaches no capability in
  process: no import of the database, the registry or a route function, only types, HTTP
  importers and a short reasoned allowlist of modules that cannot write a library. Pinned:
  `fichero-cli/tests/test_cli_reaches_capabilities_only_over_http.py`
  (`test_the_cli_reaches_no_capability_in_process`).

### E. One log, one undo: the duplicates that still run

- `audit.one-log-not-two` — **[OK]** (#7228) (checked 2026-12-27: `test_mutation_log_names_its_actor.py`, `kg/test_mutations.py` and the NLP-draft purge cases in `api/test_routes_documents.py` pass) `MutationLog` is not written and
  `POST /api/kg/mutations/{id}/undo` does not exist. The writes in `entities.py`, `documents.py`,
  `claim/curation.py`, `claims.py` and `db/migrations/runner.py` and the mutations route module
  are deleted, and the Mac client has no call to the route. Still open: the merge, split and
  authority-link writes in `api/routes/kg/entity_curation.py` write `EntityMergeAudit` rows
  (#7229), and the tests that read them are not yet converted.
  Keep `ActionAudit` and the registry undo: each remaining writer runs through a registered
  action (undoable, or not undoable with its reason), then the writes, the route and its client
  calls are deleted; old rows stay readable. Tests to write: no source file constructs a
  `MutationLog`; the document-delete cascade and the NLP-draft purge each write one
  `ActionAudit` row and no other trail.
  Built: the merge, split and authority-link writes no longer write `EntityMergeAudit` rows
  (#7229, `audit.merge-history-reads-the-action-record`) and the tests that read them are converted.
- `audit.merge-history-reads-the-action-record` — **[OK]** (#7229) an entity merge, split
  or authority link writes one trail. Today each also writes an `EntityMergeAudit` row
  (`api/routes/kg/entity_curation.py`), `GET /api/kg/entity-curation/audit` lists that table,
  and `POST /api/kg/entity-curation/audit/{audit_id}/undo` is a second undo door that the Mac
  client's `EntityService` still calls. Keep `ActionAudit`: the history list reads it, the
  client undoes through `POST /api/actions/audit/{audit_id}/undo`, the NLP-draft purge reads
  only `ActionAudit`, then the table's writes and the two routes are deleted. Tests to write: a
  merge writes one row in one table; the history lists it with its actor; its undo through the
  registry route restores both entities; the generated client has no entity-curation undo call.
  Built: `knowledge/merge_history.py` `merge_records` reads the `ActionAudit` rows of
  `entity.merge`, `entity.split` and the authority link, and the rows an older library holds in
  `EntityMergeAudit` (read only); `curation_guard` and the NLP-draft purge read it, and
  `migrate_authority_links` reads it once for all entities. The two entity-curation undo routes
  are deleted (`test_a_merge_writes_one_action_row_and_no_entity_merge_audit`,
  `test_the_history_list_reads_the_action_row_with_its_actor`,
  `test_undo_through_the_actions_route_restores_both_entities`,
  `test_the_generated_contract_has_no_entity_curation_undo_path` in
  `fichero-server/tests/unit/api/test_merge_history_reads_the_action_record.py`).
- `audit.agent-write-policy-is-one-gate` — **[BROKEN]** (#7230) (ruled 2026-12-06: fold it in) a
  model's write is allowed, held or refused in one place, inside `registry.invoke`, and the
  decision is on its `ActionAudit` row. Today `/api/agents/write*` and
  `/api/policies/orchestration*` (`api/routes/workflow/orchestration.py`,
  `llm/orchestration_policy.py`) keep their own rules and their own `agent_write_audit`, no
  library write passes through them, and the chat and MCP write through the registry without
  consulting them: a second gate that gates nothing. Definition (decided 2026-12-27):
  (a) *a model actor* is a call whose `ActionContext.by_model` is true; the field is set only by
  server code, the chat loop (`actions/chat_tools.py`) and the MCP tool routes (`api/routes/mcp/tools.py`,
  as `via_mcp` is, #4869), never from a header, a body or an actor name, and `client` stays attribution
  only (`audit.client-is-attribution-only`); (b) *held* means the action is not run and no library
  row changes: `invoke` writes one audit row with `decision: held`, keeps the call under a hold id
  (in memory, 15 minutes, a restart drops it) and answers 409 with the hold id; *refused* writes a row
  with `decision: refused` and answers 403; an allowed call's row carries `decision: allowed`; (c) a
  held call is released by one route, the confirm request of `audit.chat-tools-share-the-registry`
  (step 2.2), so the policy hold and the chat hold are one mechanism, not two. A person's call
  (`by_model` false) is never consulted. Tests to write:
  a new file `test_agent_write_gate.py` under `fichero-server/tests/unit/actions/`: a rule that holds an action for a
  model actor stops it in `registry.invoke`, writes no library change and answers 409 with a hold id;
  the decision is read from the audit row; a person's call with the same rule runs; a header or an
  actor name cannot set `by_model`. Step 1.8.
- `audit.undo-guard-refuses-the-generic-reason` — **[GAP]** (#7231) a new baseline entry whose reason is the generic "no undo registration" is refused. `scripts/check_undo_coverage.py` is a pinned check, so the refusal is built in the unpinned test, not in the script. Test (to write): `test_check_undo_coverage.py` adds a case that a gaps map with one extra generic entry fails the ceiling check and the real map passes. Step 1.7.
- `audit.undo-reasons-decided-for-kg-research-documents` — **[GAP]** (#7231) each gap under `/api/kg`, `/api/research`, `/api/documents`, `/api/hermeneutics` and `/api/claims` carries a decided reason or an undo, each read from its handler and naming the handler function. Test (to write): `test_check_undo_coverage.py` holds the count of generic reasons in those paths to zero and each decided reason to a handler it names. Step 1.9; the research, documents and claims paths are `audit.undo-reasons-decided-for-research-documents-claims` (step 1.19).
- `audit.undo-reasons-decided-for-workflows-providers` — **[GAP]** (#7231) the same for `/api/workflows`, `/api/workflow-execution`, `/api/providers`, `/api/model-comparison`, `/api/local-inference`, `/api/images`, `/api/batches` and `/api/chains` (`/api/local-inference` holds no generic entry today); this line holds the workflow, workflow-execution, batch and chain paths (step 1.10), and `audit.undo-reasons-decided-for-providers-models-images` the rest (step 1.20). Test (to write): the same file holds those paths to zero.
- `audit.agent-write-policy-routes-and-table-are-gone` — **[PARTIAL]** (its test file exists; the case below is owed) (#7230) the 2026-12-06 ruling removes the second gate's own write path: `/api/agents/write`, `/api/agents/write/approve` and `/api/agents/write/audit*` are deleted once the engine gate is built, with no Mac client call left (none exists today, checked 2026-12-27). The rule routes `/api/policies/orchestration*` are not removed: they are the only way to create, change and delete the rules the gate reads, and move onto registered actions (`audit.policy-rules-are-registered-actions`). The `agent_write_audit` table stays and is no longer written, as `EntityMergeAudit` was left read-only; old rows stay readable and the ruling does not delete the record of past decisions. Test (a case to add): fichero-server/tests/unit/api/test_routes_orchestration.py (a new case in the existing file) replaces its submit, approve and audit cases with a case that the three routes answer 404 and the generated contract has no such path; the two rule-durability cases of `test_agent_write_policy_is_durable.py` stay. Step 1.16.
- `audit.policy-rules-are-registered-actions` — **[GAP]** (#7230) creating, changing and deleting an agent-write rule runs the registered actions `policy.rule.create`, `policy.rule.update` and `policy.rule.delete`, each undoable, so a rule change is on the one log and takes one undo. Test (to write): a new file `test_policy_rule_actions.py` under `fichero-server/tests/unit/actions/`: each of the three writes one `ActionAudit` row through its route and is taken back by `POST /api/actions/audit/{audit_id}/undo`. Step 1.34.
- `audit.undo-reasons-decided-for-research-documents-claims` — **[GAP]** (#7231) each gap under `/api/research`, `/api/documents` and `/api/claims` carries a decided reason or an undo, read from its handler. Test (to write): `test_check_undo_coverage.py` holds the generic reasons in those three paths to zero. Step 1.19.
- `audit.undo-reasons-decided-for-providers-models-images` — **[GAP]** (#7231) each gap under `/api/providers`, `/api/model-comparison`, `/api/local-inference` and `/api/images` carries a decided reason or an undo. Test (to write): `test_check_undo_coverage.py` holds those paths to zero. Step 1.20.
- `audit.undo-reasons-decided-for-actions-annotations-canvas` — **[GAP]** (#7231) each gap under `/api/actions`, `/api/activity`, `/api/annotations`, `/api/artifacts`, `/api/auth`, `/api/bibliography` and `/api/canvas` carries a decided reason or an undo. Test (to write): `test_check_undo_coverage.py` holds those paths to zero. Step 1.11.
- `audit.undo-reasons-decided-for-chat-entities-ingest` — **[GAP]** (#7231) each gap under `/api/chat`, `/api/citations`, `/api/claim-links`, `/api/classifications`, `/api/entities`, `/api/export`, `/api/folders`, `/api/hpc`, `/api/ingest` and `/api/integrations` carries a decided reason or an undo. Test (to write): `test_check_undo_coverage.py` holds those paths to zero. Step 1.21.
- `audit.undo-reasons-decided-for-libraries-mcp-policies-projects` — **[GAP]** (#7231) each gap under `/api/libraries`, `/api/local-models`, `/api/mcp-servers`, `/api/notes`, `/api/policies`, `/api/agents`, `/api/projects`, `/api/references`, `/api/registries` and `/api/registry` carries a decided reason or an undo; entries for the routes step 1.16 deletes or step 1.34 moves onto actions are removed. Test (to write): `test_check_undo_coverage.py` holds those paths to zero. Step 1.22.
- `audit.every-mutating-op-has-an-undo-surface-or-says-why-not` — **[PARTIAL]** (#7231, #4907)
  every mutating operation is undoable or records a decided reason why not.
  `scripts/check_undo_coverage.py` is green against a baseline of 546 gaps
  (`scripts/check_undo_coverage_known_gaps.json`); the five reviewed in #4907 carry a true
  reason, most of the rest carry the generic "no undo registration". Pinned (the guard and the
  reviewed five): `fichero-server/tests/unit/scripts/test_check_undo_coverage.py`. Test to
  write: the guard refuses a baseline entry with the generic reason.
  Built: of 548 baseline entries, 263 carry the generic reason (279 before); sixteen were given a
  decided reason read from their handler, and two tests hold the count to a ceiling that may only be
  lowered and each decided reason to the registry. Built note (#8071): the matrix and undo guards also scan `fichero/fichero-core/Sources`.
  (`test_the_generic_reason_may_only_fall`,
  `test_each_decided_gap_says_what_it_is_and_names_a_true_action`). Not built: the refusal inside
  `scripts/check_undo_coverage.py`, a pinned check whose edit is the maintainer's, and a decided
  reason for the 263. Decided (2026-12-27): the 263 are worked in batches of at most about 40 by path prefix (steps 1.9 to 1.11 and 1.19 to 1.23; each batch has its own behaviour above, and this one is the last, step 1.23, ceiling zero); the guard's JSON is in `[loop.approved_pinned]` at a fixed blob, so each batch is a maintainer step whose new blob the manager approves (#6466).

### F. Every door opens onto the one registry

- `audit.only-the-action-surface-reaches-capabilities` — **[PARTIAL]** (#4847, #4866) (red on 2026-12-27: the surface-diff test names `PUT /api/mcp-servers/{server_id}/secrets` and `POST /api/mcp-servers/secrets/take-migrated`, two handlers added after the remainder was last set; step 1.5 classes them, which turns the test green with no further edit, so the old step 2.1 is deleted) agents,
  the CLI and MCP reach a mutating capability only through a registered action. Built: every
  write in `mcp/tools.py` goes through `registry.invoke` and a source scan with an empty bypass
  list holds it (`fichero-server/tests/unit/api/test_mcp_tools_write_through_registry.py`); the
  CLI half is `audit.cli-writes-go-over-http`. Not built: a guard that diffs the mutating
  operations the generated CLI and MCP tools expose against the registry, so a tool onto a
  handler that writes outside an action is named. Built: a guard diffs the mutating operations the generated CLI surface and the generated MCP tools expose against the contract and the route scan; an exposed operation must be a mutating operation of the contract, have a route function, and either call `registry.invoke` or be in the remainder, else it is named (`test_every_mutating_operation_the_mcp_and_cli_expose_is_in_the_contract_and_in_the_registry_or_the_remainder`, `test_the_surface_diff_names_a_handler_that_writes_outside_the_registry`).
- `audit.chat-may-run-any-action-its-role-may-after-confirm` — **[PARTIAL]** (its test file exists; the case below is owed) (#1847) once the person confirms, the chat runs any action the person's role may run (owner-only and destructive ones included), not four allowlisted writes. Test (a case to add): fichero-server/tests/unit/actions/test_chat_tools_loop.py (a new case in the existing file) adds a case that a confirmed owner-only action runs for an owner and is refused for a viewer.
- `audit.chat-confirm-card-is-shown-in-the-app` — **[PARTIAL]** (its test file exists; the case below is owed) (#1847) the Mac chat shows a held call as a card with what it will change and two buttons, and sends the person's answer. Test (a case to add): a new case in fichero/Tests/Unit/general/Services/ChatServiceDTOMappingTests.swift (a new case in the existing file) that a held-call event builds a card whose confirm sends the confirm request.
- `audit.every-action-has-one-class` — **[PARTIAL]** (#8500) (red on 2026-12-27: `classification.merge_restore` and `training.start_names_here` reach no class in `test_every_registered_action_has_exactly_one_class`; step 1.15) every registered action has exactly one class,
  decided by one table (`fichero-server/src/fichero_server/actions/action_classes.py`), in this order: owner-only is **protected**;
  read-only is **read**; a named protected action (accepting, merging, marking ground truth, rights, keys, caps,
  deleting for good, moving between machines) is **protected**; a named proposal (an agent's own record, outside
  every count) is **propose**; an undoable write, or a named job start, cancel or restore, is **run** (reversible or
  discardable, under the grant's cap). An action the table does not reach fails the guard, so a new write is
  classed by its author. Agents hold read, propose and run by grant; protected always needs the person
  (`secdeps.agent.protected-needs-the-person`). *Test:* `fichero-server/tests/unit/actions/test_action_classes_8500.py`.
- `audit.chat-tools-share-the-registry` — **[PARTIAL]** (#1847, #2016, #5761) the chat reaches
  the engine's capabilities as tools generated from the registry (`actions/chat_tools.py`), each
  call through `registry.invoke` as the signed-in person; the loop is on by default
  (`FICHERO_CHAT_TOOLS=0` turns it off); an external MCP server's read-only tools go through the
  audited action `mcp.call_tool` (`actions/mcp_chat.py`). Today every read-only action and four
  allowlisted writes (`workflow.run`, `entity.create`, `entity.update`, `claim.create`) run with
  no confirm, and every other change is refused. Ruled (roadmap question 37): the chat may
  change data, with a confirm. Not built: a mutating call is held, shown in the transcript with
  what it will change, and runs only after the person confirms it; the allowlist then becomes
  "any action the person's role may run", owner-only and destructive ones included only after
  the confirm. Contract (decided 2026-12-27, so the app codes against it): the held call comes on the
  chat stream as the event `tool_call_held` with `{hold_id, action, summary, params}`; the person answers
  with `POST /api/actions/holds/{hold_id}/confirm` (runs the call as the person who made the chat
  request and answers its result; another person gets 403) or `POST /api/actions/holds/{hold_id}/decline`
  (runs nothing); the hold is the one of `audit.agent-write-policy-is-one-gate`. Order, so a shipped
  build never stalls a chat write with no button to press: step 2.2 builds the hold and the two routes
  behind the app setting `chat_hold_writes`, default off, so the four allowlisted writes keep running;
  step 2.7 builds the card; step 2.6 then turns the setting on and widens the allowlist to the role check. Pinned (what is built): `fichero-server/tests/unit/actions/test_chat_tools_loop.py`,
  `fichero-server/tests/unit/api/test_action_chat_tools.py`,
  `fichero-server/tests/unit/mcp/test_mcp_tools_reach_the_chat_5761.py`.
- `actions.drop-resolves-to-typed-action` — **[OK]** (#3707) every drop (associate, merge,
  move or copy, export) runs a typed, undoable action. `document.move` exists; an artifact, an
  annotation and a page have no move action, so a drop of one has nothing audited to call.
  Tests to write: each of the three moved by its action and taken back by the undo route. Built: `annotation.relink` and `artifact.move` (404 and no audit row when the artifact or the target document is missing) and `document.move` for a page, each taken back by `POST /api/actions/audit/{audit_id}/undo` (`fichero-server/tests/unit/api/test_action_layer_batch3.py`, `TestDropMovesAreAuditedAndUndoable`).
- `audit.app-intents-use-typed-entities-not-raw-ids` — **[OK]** (#3304) every intent in
  `fichero/fichero/Intents/FicheroActionIntents.swift` already runs through
  `invokeAuditedAction` onto the registry, and `DeleteDocumentIntent` takes a typed document.
  Not built: `MergeEntitiesIntent`, `RunWorkflowIntent` and `CreateAnnotationIntent` still take
  raw string ids, and `DeleteDocumentIntent` deletes with no confirmation. Tests to write
  (Swift): each intent parameter that names a record is an `AppEntity` with a query; the delete
  intent asks before it runs. Built: `MergeEntitiesIntent`, `RunWorkflowIntent` and `CreateAnnotationIntent` take `AppEntity` parameters (`DocumentAppEntity`, `EntityAppEntity`, `WorkflowAppEntity`), and `DeleteDocumentIntent` calls `requestConfirmation` before it invokes; pinned by a source scan in `fichero/Tests/Unit/mac/AppleScriptSurfaceTests.swift` (`ActionIntentsTypedEntitiesTests`, green on the macOS runner, landed 697ca7eba, closing comment of #8201).
- `audit.applescript-is-a-door-onto-the-action-layer` — **[PARTIAL]** (#5262) an AppleScript verb
  that changes a library is generated from the registry and runs through
  `POST /api/actions/invoke`, gated and audited like the CLI and MCP; only verbs about windows
  and views are written by hand. Today the dictionary (`fichero/fichero/Fichero.sdef`) and its
  run commands are hand-written. Test to write: an invoke carrying `X-Fichero-Client: applescript` writes one audit row whose client is `applescript` (`fichero-server/tests/unit/actions/test_client_surface_attribution.py` holds the generic case; step 2.5 adds the `applescript` value). A full run of one verb through osascript against a live engine is the smoke of `ui/automation.md` (`scripts/ux_smoke.py`), which that spec owns; it is not a unit test, and `ActionVerbsRunThroughInvokeTests` is a source scan. Built: `scripts/check_sdef_current.py` writes one verb per registered action into `Fichero.sdef`, `FicheroDebug.sdef` and `Services/AppleScript/ActionVerbTable.swift` and its `ActionVerbRows<N>.swift` files and fails when they drift; `FicheroActionCommand` sends the verb's JSON through `ActionLibraryService.invokeAction(name:paramsJSON:client:)` (in `AppleScriptSupport.swift`), which calls the shared `invokeAction(name:params:originWindow:client:)` in `ActionInvokeService.swift`, the one invoke call the app also uses, with the header `X-Fichero-Client: applescript` (a source scan in `ActionVerbsRunThroughInvokeTests`, not run on a Mac by this spec).
### Acceptance (end to end, on a scratch library)

1. One entity merge made from the Mac window, one from the CLI and one from an MCP tool each
   write one `ActionAudit` row, in one table, that names the signed-in person and the client,
   and each is undone by `POST /api/actions/audit/{audit_id}/undo`.
2. `POST /api/actions/invoke` with no authenticated user is refused; an action a scheduled job
   runs records `"system"`.
3. `scripts/check_routes_use_action_layer.py` reports no violation, the whole-tree list has no
   unclassed handler (a `needs-action` entry is counted, names its spec and issue, and the count only falls), no code writes `MutationLog` or `EntityMergeAudit`, and
   `scripts/check_undo_coverage.py` has no entry with the generic reason.
4. In the chat, a request that changes data shows what it will change and waits; after the
   confirm it runs as the signed-in person and can be undone.

## What the person sees

The layer has no window of its own; the person meets it through four doors. Opener: the Edit menu's Undo (⌘Z) reverses the last
audited change in the window; the Shortcuts app and Siri run the App Intents; a script run in Script Editor or `osascript` runs
an AppleScript verb; the chat transcript shows each tool call.
- Empty: with nothing to undo the Undo item is disabled.
- Loading: an intent or a verb waits on the engine's answer; the chat shows the tool call while it runs.
- Error: a refused action (a permission or tier refusal, a validation failure) is shown in the engine's words: as the script
  error text for an AppleScript verb, as the intent's error in Shortcuts, as the refusal line in the chat.
- Acceptance: each door's change has one audit row naming its client, and undoing it from the app leaves the library as it was
  (the end-to-end list below).

## Build order

Stage 1 is tier 1 work. Stage 2 is tier 7 work in this milestone (the retired build order). Steps are small and one-area. Step N.x is
wave N: a step never depends on a later wave, and steps that touch the same file run in order through `After:`. Steps marked done are
built and tested (checked 2026-12-27) and are kept so the numbering holds.

### Stage 1 — One write path, one log, one undo

#### Step 1.1 — a request-bound action with no user is refused; "system" is for jobs only (#3129, #2980)
- Status: done
- Behaviours: `audit.request-without-user-is-refused`
- Tests: fichero-server/tests/unit/security/test_invoke_actor_cannot_be_forged.py, fichero-server/tests/unit/actions/test_actor_attribution.py
- Files: fichero-server/src/fichero_server/api/auth.py
- Done when: done (tests pass)
- Size: S

#### Step 1.2 — MutationLog and its undo route retire; ActionAudit is the one log (#7228)
- Status: done
- Behaviours: `audit.one-log-not-two`
- Tests: fichero-server/tests/unit/api/test_mutation_log_names_its_actor.py, fichero-server/tests/unit/kg/test_mutations.py, fichero-server/tests/unit/api/test_routes_documents.py
- Files: fichero-server/src/fichero_server/api/routes/kg/
- Done when: done (tests pass)
- Size: M

#### Step 1.3 — merge, split and authority link write one trail; the entity-curation audit routes go (#7229)
- Status: done
- Behaviours: `audit.merge-history-reads-the-action-record`
- Tests: fichero-server/tests/unit/api/test_routes_entity_curation.py, fichero-server/tests/unit/api/test_merge_history_reads_the_action_record.py
- Files: fichero-server/src/fichero_server/knowledge/merge_history.py
- After: 1.2
- Depends on: 1.2
- Done when: done (tests pass)
- Size: M

#### Step 1.4 — the last kg and entity routes: job-shaped actions for the long ones, a recorded class for the rest (#4831)
- Status: done
- Behaviours: `audit.every-mutating-route-uses-the-registry`
- Tests: fichero-server/tests/unit/scripts/test_check_routes_use_action_layer.py
- Files: fichero-server/src/fichero_server/api/routes/kg/
- After: 1.2
- Depends on: 1.2
- Done when: done (tests pass)
- Size: M

#### Step 1.5 — the whole-tree ratchet, the single-connection guard and the MCP surface diff are green again (#4084)
- Behaviours: `actions.ratchet-is-green-on-the-real-tree`, `audit.only-the-action-surface-reaches-capabilities`
- Tests: fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py, fichero-server/tests/unit/scripts/test_single_connection_guardrail.py, fichero-server/tests/unit/api/test_mcp_tools_write_through_registry.py
- Files: fichero-server/src/fichero_server/api/routes/mcp/servers.py, fichero-server/src/fichero_server/security/mcp_secrets.py, fichero-server/src/fichero_server/db/app.py, fichero-server/scripts/routes_outside_action_layer_classes.json
- Done when: `take_migrated_mcp_secrets` is classed read-only and `supply_mcp_server_secrets` a setting, each with a reason (the setting's says it strips a legacy row's stored values from the database for good and that the app already holds them from `take-migrated`); `AppDatabase.checkpoint()` takes `_lock` and both `servers.py` and `checkpoint_app_db()` call it; the legacy-row read in `mcp_secrets.py` sits behind a typed `AppDatabase` method; `test_db_access_guardrail.py` reports no hit in `servers.py` or `mcp_secrets.py`; the three tests pass with the baseline no larger
- Size: M

#### Step 1.6 — a research browser save is an audited action with an inverse (#4435)
- Status: done
- Behaviours: `audit.research-source-actions`
- Tests: fichero-server/tests/unit/models/test_research_notes_actions.py
- Files: fichero-server/src/fichero_server/api/routes/research/tools.py
- Done when: done (tests pass)
- Size: S

#### Step 1.7 — a new generic undo reason is refused, built in the unpinned test (#7231)
- Behaviours: `audit.undo-guard-refuses-the-generic-reason`
- Tests: fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- Files: fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- Done when: `test_check_undo_coverage.py` holds the ceiling check in one helper and a new case shows a gaps map with one extra generic entry fails it and the real map passes; `scripts/check_undo_coverage.py` is not edited (pinned)
- Size: S

#### Step 1.8 — the agent-write policy is evaluated inside registry.invoke (#7230)
- Behaviours: `audit.agent-write-policy-is-one-gate`
- Tests: a new test_agent_write_gate.py in fichero-server/tests/unit/actions/, fichero-server/tests/unit/api/test_agent_write_policy_is_durable.py
- Files: fichero-server/src/fichero_server/actions/registry.py, fichero-server/src/fichero_server/llm/orchestration_policy.py, fichero-server/src/fichero_server/actions/chat_tools.py, fichero-server/src/fichero_server/api/routes/mcp/tools.py, and the new test_agent_write_gate.py
- After: 1.1
- Depends on: 1.1
- Done when: `ActionContext.by_model` is set only by the chat loop and the MCP tool routes; a rule that holds an action stops a model actor's call in `registry.invoke` (not run, no library change, one audit row with `decision: held`, a hold id kept, answer 409); refused writes `decision: refused` and answers 403; allowed writes `decision: allowed`; a person's call is untouched; a header or an actor name cannot set `by_model`; `test_invoke_actor_cannot_be_forged.py` and `test_agent_write_policy_is_durable.py` still pass
- Size: M

#### Step 1.9 — undo reasons decided for the kg and hermeneutics gaps (#7231)
- Behaviours: `audit.undo-reasons-decided-for-kg-research-documents`
- Tests: fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- Files: scripts/check_undo_coverage_known_gaps.json, fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- After: 1.7
- Depends on: 1.7
- Done when: no entry under `/api/kg` or `/api/hermeneutics` (36) carries the generic reason: each is undoable or says why not, read from its handler, and names the handler function and the ceiling is lowered to match. This is a maintainer step: `scripts/check_undo_coverage_known_gaps.json` is pinned in `[loop.approved_pinned]`, so the manager approves its new blob (#6466).
- Size: M

#### Step 1.10 — undo reasons decided for the workflow, workflow-execution, batch and chain gaps (#7231)
- Behaviours: `audit.undo-reasons-decided-for-workflows-providers`
- Tests: fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- Files: scripts/check_undo_coverage_known_gaps.json, fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- After: 1.9
- Depends on: 1.9
- Done when: no entry under `/api/workflows`, `/api/workflow-execution`, `/api/batches` or `/api/chains` (30) carries the generic reason, each read from its handler and the ceiling is lowered to match. This is a maintainer step: `scripts/check_undo_coverage_known_gaps.json` is pinned in `[loop.approved_pinned]`, so the manager approves its new blob (#6466).
- Size: M

#### Step 1.11 — undo reasons decided for the actions, activity, annotation, artifact, auth, bibliography and canvas gaps (#7231)
- Behaviours: `audit.undo-reasons-decided-for-actions-annotations-canvas`
- Tests: fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- Files: scripts/check_undo_coverage_known_gaps.json, fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- After: 1.10
- Depends on: 1.10
- Done when: no entry under `/api/actions`, `/api/activity`, `/api/annotations`, `/api/artifacts`, `/api/auth`, `/api/bibliography` or `/api/canvas` (32) carries the generic reason, each read from its handler; `/api/auth` entries are reviewed by a second model and the ceiling is lowered to match. This is a maintainer step: `scripts/check_undo_coverage_known_gaps.json` is pinned in `[loop.approved_pinned]`, so the manager approves its new blob (#6466).
- Size: M

#### Step 1.12 — classify the document handlers in documents, annotations, artifacts and folders (#4084)
- Behaviours: `actions.document-and-system-handlers-are-classed`
- Tests: fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- Files: the document handlers in documents, annotations, artifacts and folders (entries only) in fichero-server/scripts/routes_outside_action_layer_baseline.json, fichero-server/scripts/routes_outside_action_layer_classes.json, fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- After: 1.24
- Done when: no baseline handler in `api/routes/document/documents.py`, `annotations.py`, `artifacts.py` or `folders.py` (32) remains. Each handler is classed with a reason that names the function it was read from, or runs `registry.invoke`, or is listed `needs-action` with its owning spec and an issue; the baseline only shrinks and the `needs-action` ceiling only falls.
- Size: M

#### Step 1.13 — classify the workflows, batch, chains and schedules handlers (#4084)
- Behaviours: `actions.workflow-and-ai-handlers-are-classed`
- Tests: fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- Files: the workflows, batch, chains and schedules handlers (entries only) in fichero-server/scripts/routes_outside_action_layer_baseline.json, fichero-server/scripts/routes_outside_action_layer_classes.json, fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- After: 1.25
- Done when: no baseline handler in `api/routes/workflow/workflows.py`, `batch.py`, `chains.py` or `schedules.py` (31) remains. Each handler is classed with a reason that names the function it was read from, or runs `registry.invoke`, or is listed `needs-action` with its owning spec and an issue; the baseline only shrinks and the `needs-action` ceiling only falls.
- Size: M

#### Step 1.14 — the baseline is empty: the last handlers are classed and the whole-tree list holds none unreviewed (#4084)
- Behaviours: `actions.no-residual-direct-mutations`
- Tests: fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- Files: the last entries in fichero-server/scripts/routes_outside_action_layer_baseline.json, fichero-server/scripts/routes_outside_action_layer_classes.json, fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- After: 1.33
- Done when: the baseline file is `[]`, every bare handler carries a class and a reason, the `needs-action` entries are all named with spec and issue and counted by the ceiling, and Acceptance 3 holds
- Size: S

#### Step 1.15 — the two unclassed actions get a class (#8500)
- Behaviours: `audit.every-action-has-one-class`
- Tests: fichero-server/tests/unit/actions/test_action_classes_8500.py
- Files: fichero-server/src/fichero_server/actions/action_classes.py
- Done when: `classification.merge_restore` (reached by undo alone, so `run`, never `protected`, so an agent's undo is not blocked) and `training.start_names_here` (a job start, so `run`) each reach one class and `test_every_registered_action_has_exactly_one_class` passes
- Size: S

#### Step 1.16 — the agent-write submit, approve and audit routes are removed; the table stays and is no longer written (#7230)
- Behaviours: `audit.agent-write-policy-routes-and-table-are-gone`
- Tests: fichero-server/tests/unit/api/test_routes_orchestration.py, fichero-server/tests/unit/api/test_agent_write_policy_is_durable.py
- Files: fichero-server/src/fichero_server/api/routes/workflow/orchestration.py, fichero-server/src/fichero_server/llm/orchestration_policy.py, fichero-server/tests/unit/api/test_routes_orchestration.py, fichero-server/tests/unit/api/test_agent_write_policy_is_durable.py, fichero-server/scripts/routes_outside_action_layer_baseline.json, fichero-server/tests/contracts/openapi.json, fichero-server/tests/contracts/endpoints.json, docs/contributor_manual/api-reference/openapi.json, fichero/fichero-api-client/Sources/FicheroAPIClient/openapi.json, fichero-cli/src/fichero_cli/openapi_surface_generated.py, fichero-mcp/src/fichero_mcp/openapi_tools_generated.py
- After: 1.8, 1.5
- Depends on: 1.8, 1.5
- Done when: `/api/agents/write`, `/api/agents/write/approve` and `/api/agents/write/audit*` answer 404 and the contract, the Mac client, the generated CLI and MCP tools have no call to them; `/api/policies/orchestration*` is untouched; the `agent_write_audit` table stays, is no longer written and old rows stay readable; the two rule-durability cases still pass; the removed handlers leave the baseline
- Size: M

#### Step 1.17 — the first five raw-database hits behind typed methods or reasoned allowlist entries (#8911)
- Behaviours: `audit.raw-db-access-is-gone-from-db-kg-and-llm-files`
- Tests: fichero-server/tests/unit/scripts/test_db_access_guardrail.py
- Files: fichero-server/src/fichero_server/db/app_backup.py, fichero-server/src/fichero_server/db/kg_mentions.py, fichero-server/src/fichero_server/db/page_text_change.py, fichero-server/src/fichero_server/knowledge/trash_visibility.py, fichero-server/src/fichero_server/llm/region_lines.py, fichero-server/tests/unit/scripts/test_db_access_guardrail.py
- Done when: the guard names no hit in those five files: each SQL string moves behind a typed method, or the file joins `ALLOWLIST` with a reason that says why it is persistence-layer code
- Size: M

#### Step 1.18 — the last four raw-database hits behind typed methods or reasoned allowlist entries; the guard is green (#8912)
- Behaviours: `audit.write-path-is-thread-safe`
- Tests: fichero-server/tests/unit/scripts/test_db_access_guardrail.py
- Files: fichero-server/src/fichero_server/execution/pause_all.py, fichero-server/src/fichero_server/maintenance/converted_readings.py, fichero-server/src/fichero_server/models/packed_words.py, fichero-server/src/fichero_server/recipes/done.py, fichero-server/tests/unit/scripts/test_db_access_guardrail.py
- After: 1.17, 1.5
- Depends on: 1.17, 1.5
- Done when: `test_no_new_raw_db_access_outside_persistence_layer` and `test_single_connection_guardrail.py` both pass; no hit remains in those four files
- Size: M

#### Step 1.19 — undo reasons decided for the research, documents and claims gaps (#8913)
- Behaviours: `audit.undo-reasons-decided-for-research-documents-claims`
- Tests: fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- Files: scripts/check_undo_coverage_known_gaps.json, fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- After: 1.11
- Depends on: 1.11
- Done when: no entry under `/api/research`, `/api/documents` or `/api/claims` (40) carries the generic reason, each read from its handler and the ceiling is lowered to match. This is a maintainer step: `scripts/check_undo_coverage_known_gaps.json` is pinned in `[loop.approved_pinned]`, so the manager approves its new blob (#6466).
- Size: M

#### Step 1.20 — undo reasons decided for the provider, model, local-inference and image gaps (#8914)
- Behaviours: `audit.undo-reasons-decided-for-providers-models-images`
- Tests: fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- Files: scripts/check_undo_coverage_known_gaps.json, fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- After: 1.19
- Depends on: 1.19
- Done when: no entry under `/api/providers`, `/api/model-comparison`, `/api/local-inference` or `/api/images` (24) carries the generic reason, each read from its handler and the ceiling is lowered to match. This is a maintainer step: `scripts/check_undo_coverage_known_gaps.json` is pinned in `[loop.approved_pinned]`, so the manager approves its new blob (#6466).
- Size: M

#### Step 1.21 — undo reasons decided for the chat, citation, claim-link, classification, entity, export, folder, hpc, ingest and integration gaps (#8915)
- Behaviours: `audit.undo-reasons-decided-for-chat-entities-ingest`
- Tests: fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- Files: scripts/check_undo_coverage_known_gaps.json, fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- After: 1.20
- Depends on: 1.20
- Done when: no entry under those ten paths (37) carries the generic reason, each read from its handler and the ceiling is lowered to match. This is a maintainer step: `scripts/check_undo_coverage_known_gaps.json` is pinned in `[loop.approved_pinned]`, so the manager approves its new blob (#6466).
- Size: M

#### Step 1.22 — undo reasons decided for the library, local-model, mcp-server, note, policy, agent, project, reference and registry gaps (#8916)
- Behaviours: `audit.undo-reasons-decided-for-libraries-mcp-policies-projects`
- Tests: fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- Files: scripts/check_undo_coverage_known_gaps.json, fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- After: 1.21, 1.16, 1.34
- Depends on: 1.21, 1.16
- Done when: no entry under `/api/libraries`, `/api/local-models`, `/api/mcp-servers`, `/api/notes`, `/api/policies`, `/api/agents`, `/api/projects`, `/api/references`, `/api/registries` or `/api/registry` (37) carries the generic reason; entries for routes 1.16 deleted or 1.34 moved onto actions are removed, the rest read from their handler and the ceiling is lowered to match. This is a maintainer step: `scripts/check_undo_coverage_known_gaps.json` is pinned in `[loop.approved_pinned]`, so the manager approves its new blob (#6466).
- Size: M

#### Step 1.23 — undo reasons decided for the last gaps: schedule, search, setting, source, storage, task and trigger; the ceiling is zero (#8917)
- Behaviours: `audit.every-mutating-op-has-an-undo-surface-or-says-why-not`
- Tests: fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- Files: scripts/check_undo_coverage_known_gaps.json, fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- After: 1.22
- Depends on: 1.22
- Done when: no baseline entry carries the generic reason and the ceiling is zero and the ceiling is lowered to match. This is a maintainer step: `scripts/check_undo_coverage_known_gaps.json` is pinned in `[loop.approved_pinned]`, so the manager approves its new blob (#6466).
- Size: M

#### Step 1.24 — a needs-action class: a handler that writes library rows is listed, counted and never hidden (#8918)
- Behaviours: `actions.needs-action-is-counted`
- Tests: fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- Files: fichero-server/scripts/audit_routes_outside_action_layer.py, fichero-server/scripts/routes_outside_action_layer_classes.json, fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- After: 1.5, 1.16, 1.34
- Depends on: 1.5, 1.16
- Done when: `--check` accepts the class `needs-action` only with an owning spec and an issue number, counts those entries against a recorded ceiling that may only fall, and the three new cases of the behaviour pass
- Size: S

#### Step 1.25 — classify the remaining document handlers: hands, notes, organize, segments, source settings, templates and transfer (#8919)
- Behaviours: `actions.document-hands-to-transfer-handlers-are-classed`
- Tests: fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- Files: the remaining document handlers: hands, notes, organize, segments, source settings, templates and transfer (entries only) in fichero-server/scripts/routes_outside_action_layer_baseline.json, fichero-server/scripts/routes_outside_action_layer_classes.json, fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- After: 1.12
- Depends on: 1.12
- Done when: no baseline handler in `api/routes/document/` remains (27). Each handler is classed with a reason that names the function it was read from, or runs `registry.invoke`, or is listed `needs-action` with its owning spec and an issue; the baseline only shrinks and the `needs-action` ceiling only falls.
- Size: M

#### Step 1.26 — classify the tasks, triggers and workflow-execution handlers (#8920)
- Behaviours: `actions.tasks-triggers-execution-handlers-are-classed`
- Tests: fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- Files: the tasks, triggers and workflow-execution handlers (entries only) in fichero-server/scripts/routes_outside_action_layer_baseline.json, fichero-server/scripts/routes_outside_action_layer_classes.json, fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- After: 1.13
- Depends on: 1.13
- Done when: no baseline handler in `api/routes/workflow/` or `api/routes/workflow_execution/` remains (20). Each handler is classed with a reason that names the function it was read from, or runs `registry.invoke`, or is listed `needs-action` with its owning spec and an issue; the baseline only shrinks and the `needs-action` ceiling only falls.
- Size: M

#### Step 1.27 — classify the hpc, cloud-cap, provider-key, provider and local-model handlers (#8921)
- Behaviours: `actions.hpc-keys-providers-handlers-are-classed`
- Tests: fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- Files: the hpc, cloud-cap, provider-key, provider and local-model handlers (entries only) in fichero-server/scripts/routes_outside_action_layer_baseline.json, fichero-server/scripts/routes_outside_action_layer_classes.json, fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- After: 1.26
- Depends on: 1.26
- Done when: no baseline handler in `api/routes/ai/hpc.py`, `cloud_caps.py`, `provider_keys.py`, `providers.py` or `local_models.py` (25) remains; the hpc and key handlers are reviewed by a second model. Each handler is classed with a reason that names the function it was read from, or runs `registry.invoke`, or is listed `needs-action` with its owning spec and an issue; the baseline only shrinks and the `needs-action` ceiling only falls.
- Size: M

#### Step 1.28 — classify the local-inference, model-comparison, claim, citation, research and search handlers (#8922)
- Behaviours: `actions.inference-comparison-claims-handlers-are-classed`
- Tests: fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- Files: the local-inference, model-comparison, claim, citation, research and search handlers (entries only) in fichero-server/scripts/routes_outside_action_layer_baseline.json, fichero-server/scripts/routes_outside_action_layer_classes.json, fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- After: 1.27
- Depends on: 1.27
- Done when: no baseline handler in `api/routes/ai/` remains, nor in `claim/`, `citation/`, `research/` or `search/` (24). Each handler is classed with a reason that names the function it was read from, or runs `registry.invoke`, or is listed `needs-action` with its owning spec and an issue; the baseline only shrinks and the `needs-action` ceiling only falls.
- Size: M

#### Step 1.29 — classify the auth handlers (accounts, pairing, sandbox access) (#8923)
- Behaviours: `actions.auth-handlers-are-classed`
- Tests: fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- Files: the auth handlers (accounts, pairing, sandbox access) (entries only) in fichero-server/scripts/routes_outside_action_layer_baseline.json, fichero-server/scripts/routes_outside_action_layer_classes.json, fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- After: 1.28
- Depends on: 1.28
- Done when: no baseline handler in `api/routes/auth/` (33) remains; each class is a security judgement, so the batch is read and signed off by a second, higher-tier reviewer before it lands. Each handler is classed with a reason that names the function it was read from, or runs `registry.invoke`, or is listed `needs-action` with its owning spec and an issue; the baseline only shrinks and the `needs-action` ceiling only falls.
- Size: M

#### Step 1.30 — classify the system handlers: actions, registry, activity, agent memory, chat, conversion (#8924)
- Behaviours: `actions.system-actions-to-conversion-handlers-are-classed`
- Tests: fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- Files: the system handlers: actions, registry, activity, agent memory, chat, conversion (entries only) in fichero-server/scripts/routes_outside_action_layer_baseline.json, fichero-server/scripts/routes_outside_action_layer_classes.json, fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- After: 1.29
- Depends on: 1.29
- Done when: no baseline handler in `api/routes/system/actions.py`, `actions_registry.py`, `activity.py`, `agent_memory.py`, `chat.py` or `conversion.py` (26) remains. Each handler is classed with a reason that names the function it was read from, or runs `registry.invoke`, or is listed `needs-action` with its owning spec and an issue; the baseline only shrinks and the `needs-action` ceiling only falls.
- Size: M

#### Step 1.31 — classify the system handlers: projects, recipes, registries, settings, storage (#8925)
- Behaviours: `actions.system-projects-to-storage-handlers-are-classed`
- Tests: fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- Files: the system handlers: projects, recipes, registries, settings, storage (entries only) in fichero-server/scripts/routes_outside_action_layer_baseline.json, fichero-server/scripts/routes_outside_action_layer_classes.json, fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- After: 1.30
- Depends on: 1.30
- Done when: no baseline handler in `api/routes/system/` remains (32). Each handler is classed with a reason that names the function it was read from, or runs `registry.invoke`, or is listed `needs-action` with its owning spec and an issue; the baseline only shrinks and the `needs-action` ceiling only falls.
- Size: M

#### Step 1.32 — classify the ingest handlers (#8926)
- Behaviours: `actions.ingest-handlers-are-classed`
- Tests: fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- Files: the ingest handlers (entries only) in fichero-server/scripts/routes_outside_action_layer_baseline.json, fichero-server/scripts/routes_outside_action_layer_classes.json, fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- After: 1.31
- Depends on: 1.31
- Done when: no baseline handler in `api/routes/ingest/` remains (30). Each handler is classed with a reason that names the function it was read from, or runs `registry.invoke`, or is listed `needs-action` with its owning spec and an issue; the baseline only shrinks and the `needs-action` ceiling only falls.
- Size: M

#### Step 1.33 — classify the mcp, library and top-level handlers (#8927)
- Behaviours: `actions.mcp-library-and-top-level-handlers-are-classed`
- Tests: fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- Files: the mcp, library and top-level handlers (entries only) in fichero-server/scripts/routes_outside_action_layer_baseline.json, fichero-server/scripts/routes_outside_action_layer_classes.json, fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- After: 1.32
- Depends on: 1.32
- Done when: no baseline handler in `api/routes/mcp/`, `library/`, `find_documents.py`, `training.py` or `workers.py` (26) remains. Each handler is classed with a reason that names the function it was read from, or runs `registry.invoke`, or is listed `needs-action` with its owning spec and an issue; the baseline only shrinks and the `needs-action` ceiling only falls.
- Size: M

#### Step 1.34 — agent-write rule changes are registered, undoable actions (#8928)
- Behaviours: `audit.policy-rules-are-registered-actions`
- Tests: a new test_policy_rule_actions.py in fichero-server/tests/unit/actions/
- Files: a new policy_rules.py in fichero-server/src/fichero_server/actions/, fichero-server/src/fichero_server/api/routes/workflow/orchestration.py, the new test_policy_rule_actions.py, fichero-server/scripts/routes_outside_action_layer_baseline.json
- After: 1.16
- Depends on: 1.16
- Done when: `policy.rule.create`, `policy.rule.update` and `policy.rule.delete` are registered and undoable, the three rule routes call `registry.invoke`, each writes one audit row and is taken back by the undo route, and the rule-durability cases still pass
- Size: M

### Stage 2 — Every door opens onto the one registry

#### Step 2.2 — the chat holds a mutating call until the person confirms it in the transcript, behind a setting (#1847)
- Behaviours: `audit.chat-tools-share-the-registry`
- Tests: fichero-server/tests/unit/actions/test_chat_tools_loop.py, fichero-server/tests/unit/api/test_action_chat_tools.py
- Files: fichero-server/src/fichero_server/actions/chat_tools.py, fichero-server/src/fichero_server/api/routes/system/actions.py, fichero-server/tests/contracts/openapi.json, fichero/fichero-api-client/Sources/FicheroAPIClient/openapi.json, fichero-server/tests/unit/actions/test_chat_tools_loop.py
- After: 1.1, 1.8
- Depends on: 1.1, 1.8
- Done when: with the app setting `chat_hold_writes` on, a mutating call the chat makes is held (the `tool_call_held` event with `{hold_id, action, summary, params}`), runs only after `POST /api/actions/holds/{hold_id}/confirm` from the signed-in person who made the request, and runs nothing after `.../decline`; with the setting off (the default) the four allowlisted writes run as today; the regenerated contract holds the two routes
- Size: M

#### Step 2.3 — move actions for an artifact, an annotation and a page, so a drop has one to call (#3707)
- Status: done
- Behaviours: `actions.drop-resolves-to-typed-action`
- Tests: fichero-server/tests/unit/api/test_action_layer_batch3.py
- Files: fichero-server/src/fichero_server/api/routes/
- Done when: done (tests pass)
- Size: M





#### Step 2.4 — App Intents take typed entities and the delete intent asks first (#3304)
- Status: done
- Behaviours: `audit.app-intents-use-typed-entities-not-raw-ids`
- Tests: fichero/Tests/Unit/mac/AppleScriptSurfaceTests.swift
- Files: fichero/fichero/Intents/FicheroActionIntents.swift
- Done when: done (`ActionIntentsTypedEntitiesTests` green on the macOS runner, issue #8201)
- Size: S





#### Step 2.5 — an invoke from the AppleScript client writes an audit row naming it (#5262)
- Behaviours: `audit.applescript-is-a-door-onto-the-action-layer`
- Tests: fichero-server/tests/unit/actions/test_client_surface_attribution.py
- Files: fichero-server/tests/unit/actions/test_client_surface_attribution.py
- Done when: a new case invokes a registered action with the header `X-Fichero-Client: applescript` and the audit row's client is `applescript`; the end-to-end osascript run stays with `ui/automation.md` (`scripts/ux_smoke.py`) and the behaviour stays partial
- Size: S

#### Step 2.6 — the chat holds writes by default and, after a confirm, may run any action the person's role may run (#1847)
- Behaviours: `audit.chat-may-run-any-action-its-role-may-after-confirm`
- Tests: fichero-server/tests/unit/actions/test_chat_tools_loop.py
- Files: fichero-server/src/fichero_server/actions/chat_tools.py, fichero-server/tests/unit/actions/test_chat_tools_loop.py
- After: 2.2, 2.7
- Depends on: 2.2
- Done when: `chat_hold_writes` defaults on, the four allowlisted writes are held too, the allowlist is replaced by the role check, a confirmed owner-only action runs for an owner and is refused for a viewer
- Size: S

#### Step 2.7 — the Mac chat shows a held call as a card with Confirm and Decline (#1847)
- Behaviours: `audit.chat-confirm-card-is-shown-in-the-app`
- Tests: fichero/Tests/Unit/general/Services/ChatServiceDTOMappingTests.swift
- Files: fichero/fichero/Services/ChatService.swift, fichero/fichero/Views/Chat/ChatView.swift, fichero/Tests/Unit/general/Services/ChatServiceDTOMappingTests.swift
- After: 2.2
- Depends on: 2.2
- Done when: a `tool_call_held` event shows a card naming what will change; Confirm and Decline send `POST /api/actions/holds/{hold_id}/confirm` and `.../decline`; the new case is green on the macOS runner
- Size: M

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | n | the rule lives in the engine | — |
| Availability (Swift) | y | each intent reaches the registry with typed parameters (step 2.4) | `fichero/Tests/Unit/mac/` (to write) |
| Backend (pytest) | y | invoke contract, audit not best-effort, actor, chain, generic undo | `fichero-server/tests/unit/actions/`, `fichero-server/tests/unit/security/test_invoke_actor_cannot_be_forged.py`, `fichero-server/tests/unit/api/test_routes_entity_curation.py`, `fichero-server/tests/unit/kg/test_mutations.py` |
| Guardrail (Python scan) | y | routes call the registry; undo coverage; one shared connection; whole-tree list | `scripts/check_routes_use_action_layer.py`, `scripts/check_undo_coverage.py`, `fichero-server/tests/unit/scripts/test_check_routes_use_action_layer.py`, `fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py`, `fichero-server/tests/unit/scripts/test_single_connection_guardrail.py` |
| MCP | y | every MCP write goes through `registry.invoke`; external tools reach the chat through an action | `fichero-server/tests/unit/api/test_mcp_tools_write_through_registry.py`, `fichero-server/tests/unit/mcp/test_mcp_tools_reach_the_chat_5761.py` |
| CLI | y | the CLI changes a library only over HTTP | `fichero-cli/tests/test_cli_reaches_capabilities_only_over_http.py` |
| Click-around (XCUITest, Mac) | n | no window of its own; undo in the window is `safety/undo-trash-rollback.md` | — |
| iPhone (iOS) | n | — | — |
| iPad | n | — | — |
| Load (#4634) | n | — | — |

Hard gate: `scripts/check_routes_use_action_layer.py`, `scripts/check_undo_coverage.py` and the whole-tree
ratchet (`test_the_ratchet_holds_on_the_real_tree`) run in the `check_*.py` sweep and the unit tier; step 1.5 turns the ratchet green again.

## Decisions

- 2026-12-27 manager (engineering): steps 1.1 to 1.4, 1.6, 2.3 and 2.4 are built and pinned; every other step is open. The 263 generic undo reasons (the test ceiling and the JSON agree; an earlier line said 284) and the 312 baseline handlers are worked in batches of at most about 40 by path prefix, in order, because each batch edits the same data file; the order is in each step's `After:`.
- 2026-12-27 Fable review (independent), each finding checked in the code before acting. Accepted and built into the steps: (1) `test_db_access_guardrail.py` is red and unowned, so `audit.write-path-is-thread-safe` is [PARTIAL] and steps 1.5, 1.17 and 1.18 own the 27 hits; (2) a model actor is `ActionContext.by_model`, server-set like `via_mcp`, never from `client`; held, refused and the release path are defined in `audit.agent-write-policy-is-one-gate`; (3) 1.16 is narrowed to the ruling (submit, approve, audit routes), the rule routes move onto registered actions (1.34), the table stays and is no longer written, the durability pin stays, and the regenerated files are listed; (4) the undo JSON is pinned, so its steps are maintainer steps and 1.7 builds the refusal in the unpinned test; (5) and (6) the batches are split to about 40 handlers or entries, with a `needs-action` list (1.24) so no real writer is stamped `setting`; auth gets a second reviewer; (7) the chat hold sits behind `chat_hold_writes`, default off until the card (2.7) exists, and 2.6 turns it on; (8) step 2.1 is deleted, since 1.5 turns the surface diff green; (9) 2.5 is a Python attribution test, the osascript run stays with `ui/automation.md`; (10) the smaller points (checkpoint on `AppDatabase`, the MCP secrets reason, `After: 1.5` dropped from 1.7, the two classes of 1.15, stale counts and the stale hard-gate line trimmed, the app-intents [OK] cites #8201).
- 2026-12-27 manager (engineering): the step headers keep the umbrella issue each behaviour names (#7231, #4084, #7230); each step's own issue is found by its title and its `step:` label, as the sync does. Nothing in the review was rejected.
- 2026-12-27 manager (engineering): a chat call is held by the engine, which answers with the held call and takes a separate confirm request, so every client (app, test) uses one rule; the confirm card in the app is its own step (2.7) so the engine half has an app half.
- 2026-12-27 manager (engineering): the agent-write policy ruling of 2026-12-06 stands (fold it into `registry.invoke`); #7230 no longer waits on the owner.

- 2026-12-01 owner: q.37 #1847: may the chat change data? Answer: Yes, with a confirm. (moved from the questions list, #8514)
- 2026-12-01 owner: q.38 #3129: a request with no user? Answer: Refused. (moved from the questions list, #8514)

## Open questions for the creative director

None open.

Answered and folded into the behaviours above: the agent-write policy folds into the registry, its rules checked inside `registry.invoke` for a model actor, the decision on the `ActionAudit` row, its own routes and table removed (2026-12-06, step 1.8); a request with no user is refused (question 38,
`audit.request-without-user-is-refused`); the chat may change data with a confirm (question 37,
`audit.chat-tools-share-the-registry`); the older mutation undo retires and `MutationLog` stops
being written (2026-10-04, `audit.one-log-not-two`); the long kg routes become job-shaped
actions and the cache and model-store routes are by-design (`audit.every-mutating-route-uses-the-registry`);
undo by run is not built and not planned (`safety/undo-trash-rollback.md`).
