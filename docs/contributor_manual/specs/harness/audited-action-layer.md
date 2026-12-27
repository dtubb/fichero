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

The mechanism is built: 496 actions are registered (326 undoable, 9 read-only, 21 owner-only,
counted 2026-12-06). What is left is the handlers that still write outside it, the older logs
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
  round-trips through that route (`entity.split` restores the aliases it moved). Pinned:
  `fichero-server/tests/unit/api/test_routes_entity_curation.py`
  (`test_split_is_undoable_via_the_existing_undo_endpoint`).
- `audit.non-undoable-actions-say-so` — **[OK]** an action with no inverse is registered not
  undoable (`entity.link_authority`). Pinned:
  `fichero-server/tests/unit/api/test_routes_entity_curation.py`
  (`test_not_undoable_no_regression_from_bare_route`).
- `audit.one-operation-has-one-undo` — **[OK]** (#4864) `entity.delete`, `claim.delete` and
  `document.batch_exclude` write their `ActionAudit` row and no `MutationLog` row, and the older
  mutation undo refuses a row the action layer owns rather than restore half of it. Pinned:
  `fichero-server/tests/unit/kg/test_mutations.py`
  (`test_an_owned_operation_writes_one_trail_not_two`).

### C. The write path beneath the registry (built)

- `audit.write-path-is-thread-safe` — **[OK]** (#2508) every library write goes through one
  shared, locked `Database` per package; the activity store, the batch store, the scheduler and
  the file watcher no longer open a connection per operation (they use the managed connection),
  and raw connections outside the persistence layer fail a guard. Pinned:
  `fichero-server/tests/unit/scripts/test_single_connection_guardrail.py`,
  `fichero-server/tests/unit/db/test_activity_store_folded_5645.py`
  (`test_the_store_holds_no_connection_of_its_own`),
  `fichero-server/tests/unit/db/test_batch_store_folded_5645.py`,
  `fichero-server/tests/unit/scripts/test_db_access_guardrail.py`.
- `audit.no-fetch-after-the-lock` — **[OK]** (#6601) a read off the shared connection fetches
  inside `Database._lock`. Pinned: `fichero-server/tests/unit/db/test_shared_connection_lock.py`.
- `audit.write-policy-durable` — **[OK]** (#4161) the agent-write policy's rules and records
  are stored in the engine's own database and are the same after a restart. Pinned:
  `fichero-server/tests/unit/api/test_agent_write_policy_is_durable.py`.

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
  handlers with no `registry.invoke` in their body, 328 of them unreviewed (document 61, system
  60, workflow 49, ai 44, auth 33, ingest 30, the rest smaller; 2026-12-15). This spec's step makes the list
  a ratchet over the whole tree: each handler is classed (action, read-only, setting, job,
  owner question) and the count of unclassed or direct writers may only fall. Moving a
  package's handlers onto actions is a step in the spec that owns that package. Pinned (the
  list itself): `fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py`.
  Built: `audit_routes_outside_action_layer.py --check` fails on a bare handler that is in
  neither the allowlist nor `fichero-server/scripts/routes_outside_action_layer_baseline.json`
  (312 handlers today), and on a baseline entry that is now classed, calls `registry.invoke` or
  is gone, so the unreviewed count can only fall
  (`test_the_ratchet_holds_on_the_real_tree`). A handler outside `kg/` and `entity/` is classed
  in `fichero-server/scripts/routes_outside_action_layer_classes.json` (`read-only`, `setting`,
  `job` or `owner-question`, with a reason); `--check` fails on another class, an empty reason
  or a classed handler that is no longer bare
  (`test_the_ratchet_refuses_a_class_outside_the_list_or_one_with_no_reason`). Sixteen handlers
  are classed (four settings, eleven that only read, one job), 312 are in the baseline, and the
  list is 335 of 569 mutating handlers (document 59, system 58, workflow 49, ai 40, auth 33,
  ingest 30, the rest smaller; 2026-12-17).
  The update, duplicate, delete and reorder routes of a saved search, which wrote beside their
  registered `savedsearch.*` actions, run them
  (`fichero-server/tests/unit/api/test_routes_search.py`, `TestSavedSearchRoutesRunTheirActions`).
  The surface diff of step 2.1 counts a classed handler as reviewed. Not built: a class or an action
  for each of the 312.
- `actions.ratchet-is-green-on-the-real-tree` — **[BROKEN]** (#4084) the whole-tree ratchet and the single-connection guard pass on the tree as it stands. Checked 2026-12-27: `supply_mcp_server_secrets` and `take_migrated_mcp_secrets` in `fichero-server/src/fichero_server/api/routes/mcp/servers.py` are bare handlers in neither the baseline nor the classes file, and the first runs `app_db.conn.execute("CHECKPOINT")` outside the locked seam, which fails `test_the_ratchet_holds_on_the_real_tree` and `test_single_connection_guardrail.py`. Step 1.5 classes the two in `scripts` data (a setting, a read) and replaces the raw checkpoint with a typed `Database` method. Tests to write: none new; the two existing tests pass.
- `actions.document-and-system-handlers-are-classed` — **[GAP]** (#4084) each baseline handler under `api/routes/document/` and `api/routes/system/` is classed (action, read-only, setting, job or owner question, with a reason) or runs `registry.invoke`, and leaves the baseline. Test (to write): `fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py` asserts the baseline holds none of those two packages.
- `actions.workflow-and-ai-handlers-are-classed` — **[GAP]** (#4084) the same for `api/routes/workflow/` and `api/routes/ai/`. Test (to write): the same file asserts the baseline holds none of them.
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
  consulting them: a second gate that gates nothing. Tests to write: a rule that holds an
  action for a model actor stops that action in `registry.invoke`; the decision is read from
  the audit row; the submit, approve and audit routes are gone.
- `audit.undo-guard-refuses-the-generic-reason` — **[GAP]** (#7231) `scripts/check_undo_coverage.py` refuses a new baseline entry whose reason is the generic "no undo registration". Test (to write): `fichero-server/tests/unit/scripts/test_check_undo_coverage.py` adds a case that the guard fails on such an entry.
- `audit.undo-reasons-decided-for-kg-research-documents` — **[GAP]** (#7231) each gap under `/api/kg`, `/api/research`, `/api/documents`, `/api/hermeneutics` and `/api/claims` carries a decided reason or an undo. Test (to write): `test_check_undo_coverage.py` holds the count of generic reasons in those paths to zero.
- `audit.undo-reasons-decided-for-workflows-providers` — **[GAP]** (#7231) the same for `/api/workflows`, `/api/workflow-execution`, `/api/providers`, `/api/model-comparison`, `/api/local-inference`, `/api/images`, `/api/batches` and `/api/chains`. Test (to write): the same file holds those paths to zero.
- `audit.agent-write-policy-routes-and-table-are-gone` — **[GAP]** (#7230) `/api/agents/write*`, `/api/policies/orchestration*` and the `agent_write_audit` table are removed once the engine gate is built, with no Mac client call left. Test (to write): `fichero-server/tests/unit/api/test_agent_write_policy_is_durable.py` is replaced by a case that the routes answer 404 and the generated contract has no such path.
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
  reason for the 263.

### F. Every door opens onto the one registry

- `audit.only-the-action-surface-reaches-capabilities` — **[PARTIAL]** (#4847, #4866) (red on 2026-12-27: the surface-diff test names `PUT /api/mcp-servers/{server_id}/secrets` and `POST /api/mcp-servers/secrets/take-migrated`, two handlers added after the remainder was last set; step 1.5 classes them and step 2.1 shows the diff green) agents,
  the CLI and MCP reach a mutating capability only through a registered action. Built: every
  write in `mcp/tools.py` goes through `registry.invoke` and a source scan with an empty bypass
  list holds it (`fichero-server/tests/unit/api/test_mcp_tools_write_through_registry.py`); the
  CLI half is `audit.cli-writes-go-over-http`. Not built: a guard that diffs the mutating
  operations the generated CLI and MCP tools expose against the registry, so a tool onto a
  handler that writes outside an action is named. Test to write: that diff, with the list of
  step 1.5 as its allowed remainder. Built: a guard diffs the mutating operations the generated CLI surface and the generated MCP tools expose against the contract and the route scan; an exposed operation must be a mutating operation of the contract, have a route function, and either call `registry.invoke` or be in the remainder, else it is named (`test_every_mutating_operation_the_mcp_and_cli_expose_is_in_the_contract_and_in_the_registry_or_the_remainder`, `test_the_surface_diff_names_a_handler_that_writes_outside_the_registry`).
- `audit.chat-may-run-any-action-its-role-may-after-confirm` — **[GAP]** (#1847) once the person confirms, the chat runs any action the person's role may run (owner-only and destructive ones included), not four allowlisted writes. Test (to write): `fichero-server/tests/unit/actions/test_chat_tools_loop.py` adds a case that a confirmed owner-only action runs for an owner and is refused for a viewer.
- `audit.chat-confirm-card-is-shown-in-the-app` — **[GAP]** (#1847) the Mac chat shows a held call as a card with what it will change and two buttons, and sends the person's answer. Test (to write): a new case in `fichero/Tests/Unit/general/Services/ChatServiceDTOMappingTests.swift` that a held-call event builds a card whose confirm sends the confirm request.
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
  the confirm. Pinned (what is built): `fichero-server/tests/unit/actions/test_chat_tools_loop.py`,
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
  intent asks before it runs. Built: `MergeEntitiesIntent`, `RunWorkflowIntent` and `CreateAnnotationIntent` take `AppEntity` parameters (`DocumentAppEntity`, `EntityAppEntity`, `WorkflowAppEntity`), and `DeleteDocumentIntent` calls `requestConfirmation` before it invokes; pinned by a source scan in `fichero/Tests/Unit/mac/AppleScriptSurfaceTests.swift` (`ActionIntentsTypedEntitiesTests`), not yet built or run on a Mac.
- `audit.applescript-is-a-door-onto-the-action-layer` — **[PARTIAL]** (#5262) an AppleScript verb
  that changes a library is generated from the registry and runs through
  `POST /api/actions/invoke`, gated and audited like the CLI and MCP; only verbs about windows
  and views are written by hand. Today the dictionary (`fichero/fichero/Fichero.sdef`) and its
  run commands are hand-written. Test to write: one engine verb run through osascript writes
  one audit row that names the AppleScript client. Built: `scripts/check_sdef_current.py` writes one verb per registered action into `Fichero.sdef`, `FicheroDebug.sdef` and `Services/AppleScript/ActionVerbTable.swift` and its `ActionVerbRows<N>.swift` files and fails when they drift; `FicheroActionCommand` sends the verb's JSON through `ActionLibraryService.invokeAction(name:paramsJSON:client:)` (in `AppleScriptSupport.swift`), which calls the shared `invokeAction(name:params:originWindow:client:)` in `ActionInvokeService.swift`, the one invoke call the app also uses, with the header `X-Fichero-Client: applescript` (a source scan in `ActionVerbsRunThroughInvokeTests`); not yet built or run on a Mac.
### Acceptance (end to end, on a scratch library)

1. One entity merge made from the Mac window, one from the CLI and one from an MCP tool each
   write one `ActionAudit` row, in one table, that names the signed-in person and the client,
   and each is undone by `POST /api/actions/audit/{audit_id}/undo`.
2. `POST /api/actions/invoke` with no authenticated user is refused; an action a scheduled job
   runs records `"system"`.
3. `scripts/check_routes_use_action_layer.py` reports no violation, the whole-tree list has no
   unclassed handler, no code writes `MutationLog` or `EntityMergeAudit`, and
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

#### Step 1.5 — the whole-tree ratchet and the single-connection guard are green again (#4084)
- Behaviours: `actions.ratchet-is-green-on-the-real-tree`
- Tests: fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py, fichero-server/tests/unit/scripts/test_single_connection_guardrail.py
- Files: fichero-server/src/fichero_server/api/routes/mcp/servers.py, fichero-server/scripts/routes_outside_action_layer_classes.json, fichero-server/src/fichero_server/db/app.py
- Done when: `take_migrated_mcp_secrets` is classed read-only and `supply_mcp_server_secrets` a setting, each with a reason, and the raw CHECKPOINT call becomes a typed `Database` method; `test_the_ratchet_holds_on_the_real_tree` and `test_single_connection_guardrail.py` pass with the baseline no larger
- Size: S

#### Step 1.6 — a research browser save is an audited action with an inverse (#4435)
- Status: done
- Behaviours: `audit.research-source-actions`
- Tests: fichero-server/tests/unit/models/test_research_notes_actions.py
- Files: fichero-server/src/fichero_server/api/routes/research/tools.py
- Done when: done (tests pass)
- Size: S

#### Step 1.7 — the undo-coverage guard refuses the generic reason (#7231)
- Behaviours: `audit.undo-guard-refuses-the-generic-reason`
- Tests: fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- Files: scripts/check_undo_coverage.py, fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- After: 1.5
- Depends on: 1.5
- Done when: a new baseline entry carrying the generic reason fails the guard, an existing one still passes, and the new test asserts both
- Size: S

#### Step 1.8 — the agent-write policy is evaluated inside registry.invoke (#7230)
- Behaviours: `audit.agent-write-policy-is-one-gate`
- Tests: fichero-server/tests/unit/api/test_agent_write_policy_is_durable.py
- Files: fichero-server/src/fichero_server/actions/registry.py, fichero-server/src/fichero_server/llm/orchestration_policy.py
- After: 1.1
- Depends on: 1.1
- Done when: a holding rule stops a model actor's action in `registry.invoke` and the decision is on the `ActionAudit` row; a person's action is not touched
- Size: M

#### Step 1.9 — undo reasons decided for the kg, research, documents, hermeneutics and claims gaps (#7231)
- Behaviours: `audit.undo-reasons-decided-for-kg-research-documents`
- Tests: fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- Files: scripts/check_undo_coverage_known_gaps.json, fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- After: 1.7
- Depends on: 1.7
- Done when: no entry under those five paths carries the generic reason (each is undoable or says why not, read from its handler) and the ceiling test is lowered to match
- Size: M

#### Step 1.10 — undo reasons decided for the workflow, provider, model, image, batch and chain gaps (#7231)
- Behaviours: `audit.undo-reasons-decided-for-workflows-providers`
- Tests: fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- Files: scripts/check_undo_coverage_known_gaps.json, fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- After: 1.9
- Depends on: 1.9
- Done when: no entry under those eight paths carries the generic reason and the ceiling test is lowered to match
- Size: M

#### Step 1.11 — undo reasons decided for every remaining gap (#7231)
- Behaviours: `audit.every-mutating-op-has-an-undo-surface-or-says-why-not`
- Tests: fichero-server/tests/unit/scripts/test_check_undo_coverage.py
- Files: scripts/check_undo_coverage_known_gaps.json
- After: 1.10
- Depends on: 1.10
- Done when: no baseline entry carries the generic reason; the ceiling is zero
- Size: M

#### Step 1.12 — classify the document and system handlers in the baseline (#4084)
- Behaviours: `actions.document-and-system-handlers-are-classed`
- Tests: fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- Files: fichero-server/scripts/routes_outside_action_layer_baseline.json, fichero-server/scripts/routes_outside_action_layer_classes.json
- After: 1.5
- Depends on: 1.5
- Done when: no baseline handler under `api/routes/document/` or `api/routes/system/` remains: each is classed with a reason or runs `registry.invoke`; the baseline only shrinks
- Size: M

#### Step 1.13 — classify the workflow and ai handlers in the baseline (#4084)
- Behaviours: `actions.workflow-and-ai-handlers-are-classed`
- Tests: fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- Files: fichero-server/scripts/routes_outside_action_layer_baseline.json, fichero-server/scripts/routes_outside_action_layer_classes.json
- After: 1.12
- Depends on: 1.12
- Done when: no baseline handler under `api/routes/workflow/` or `api/routes/ai/` remains; the baseline only shrinks
- Size: M

#### Step 1.14 — classify the remaining baseline handlers (#4084)
- Behaviours: `actions.no-residual-direct-mutations`
- Tests: fichero-server/tests/unit/scripts/test_audit_routes_outside_action_layer.py
- Files: fichero-server/scripts/routes_outside_action_layer_baseline.json, fichero-server/scripts/routes_outside_action_layer_classes.json
- After: 1.13
- Depends on: 1.13
- Done when: the baseline is empty and every bare handler carries a class and a reason
- Size: M

#### Step 1.15 — the two unclassed actions get a class (#8500)
- Behaviours: `audit.every-action-has-one-class`
- Tests: fichero-server/tests/unit/actions/test_action_classes_8500.py
- Files: fichero-server/src/fichero_server/actions/action_classes.py
- Done when: `classification.merge_restore` and `training.start_names_here` each reach one class and `test_every_registered_action_has_exactly_one_class` passes
- Size: S

#### Step 1.16 — the agent-write routes and audit table are removed (#7230)
- Behaviours: `audit.agent-write-policy-routes-and-table-are-gone`
- Tests: fichero-server/tests/unit/api/test_agent_write_policy_is_durable.py
- Files: fichero-server/src/fichero_server/api/routes/workflow/orchestration.py, fichero-server/src/fichero_server/db/app.py
- After: 1.8
- Depends on: 1.8
- Done when: `/api/agents/write*` and `/api/policies/orchestration*` answer 404, the generated contract and the Mac client have no call to them, and old rows stay readable
- Size: M

### Stage 2 — Every door opens onto the one registry

#### Step 2.1 — the surface diff of the CLI's and MCP's mutating operations is green (#4847)
- Behaviours: `audit.only-the-action-surface-reaches-capabilities`
- Tests: fichero-server/tests/unit/api/test_mcp_tools_write_through_registry.py, fichero-cli/tests/test_cli_reaches_capabilities_only_over_http.py
- Files: fichero-server/tests/unit/api/test_mcp_tools_write_through_registry.py
- After: 1.5
- Depends on: 1.5
- Done when: `test_every_mutating_operation_the_mcp_and_cli_expose_is_in_the_contract_and_in_the_registry_or_the_remainder` passes with the remainder no larger
- Size: S

#### Step 2.2 — the chat holds a mutating call until the person confirms it in the transcript (#1847)
- Behaviours: `audit.chat-tools-share-the-registry`
- Tests: fichero-server/tests/unit/actions/test_chat_tools_loop.py, fichero-server/tests/unit/api/test_action_chat_tools.py
- Files: fichero-server/src/fichero_server/actions/chat_tools.py
- After: 1.1, 1.8
- Depends on: 1.1, 1.8
- Done when: a mutating call the chat makes is held with what it will change, runs only after a confirm request from the signed-in person, and is refused after a decline; the four allowlisted writes are held too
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

#### Step 2.5 — AppleScript engine verbs come from the registry and run through /api/actions/invoke (#5262)
- Behaviours: `audit.applescript-is-a-door-onto-the-action-layer`
- Tests: fichero/Tests/Unit/mac/AppleScriptSurfaceTests.swift
- Files: fichero/Tests/Unit/mac/AppleScriptSurfaceTests.swift
- After: 2.1
- Depends on: 2.1
- Done when: an engine verb run in the test writes one audit row that names the AppleScript client, and the suite is green on the macOS runner
- Size: M

#### Step 2.6 — after a confirm the chat may run any action the person's role may run (#1847)
- Behaviours: `audit.chat-may-run-any-action-its-role-may-after-confirm`
- Tests: fichero-server/tests/unit/actions/test_chat_tools_loop.py
- Files: fichero-server/src/fichero_server/actions/chat_tools.py
- After: 2.2
- Depends on: 2.2
- Done when: the allowlist is replaced by the role check; a confirmed owner-only action runs for an owner and is refused for a viewer
- Size: S

#### Step 2.7 — the Mac chat shows a held call as a card with Confirm and Decline (#1847)
- Behaviours: `audit.chat-confirm-card-is-shown-in-the-app`
- Tests: fichero/Tests/Unit/general/Services/ChatServiceDTOMappingTests.swift
- Files: fichero/fichero/Services/ChatService.swift, fichero/fichero/Views/Chat/ChatView.swift, fichero/Tests/Unit/general/Services/ChatServiceDTOMappingTests.swift
- After: 2.2
- Depends on: 2.2
- Done when: a held-call event shows a card naming what will change; Confirm and Decline send the engine's confirm request; the new case is green on the macOS runner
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

Hard gate: `scripts/check_routes_use_action_layer.py` and `scripts/check_undo_coverage.py` run in
the `check_*.py` sweep; the whole-tree ratchet of step 1.5 joins them when it lands.

## Decisions

- 2026-12-27 manager (engineering): steps 1.1 to 1.4, 1.6, 2.3 and 2.4 are built and pinned; steps 1.5, 2.1 and 2.5 and every later step are open. The 284 generic undo reasons and the 312 baseline handlers are worked in three batches each, in order, because each batch edits the same data file.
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
