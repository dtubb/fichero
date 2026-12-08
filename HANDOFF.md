# Handoff: step 1.2 (#7228), state at head dc25c03425

## Done
- Rebased the lane onto origin/integration (8 commits, no merge commit). Generated contract-identity files
  (`contract_identity_generated.py`, `ContractIdentity.generated.swift`) conflicted on each pick: took the base's
  side, then regenerated with `sync_openapi_schema.sh` (stub `swift` first on PATH; stub is in the scratch dir).
- `_citation_debt.json` conflict: `architecture/one-path.md` cited the deleted `api/routes/kg/mutations.py:139`;
  it now names the route `POST /api/kg/mutations/{id}/undo` instead. Debt = 210 (same as base), not lowered.
  The message of commit 21689f261f still says "lower" and is therefore inaccurate (not reworded: the loop rebases).
- dc25c03425: regenerated contract identity. `check_contract_identity_current.py` passes,
  `check_spec_citations.py` OK, `regen_engine_embed_filelist.py` changes nothing,
  `tests/unit/kg/test_mutations.py` 4 passed.

## Open (blocking)
WAITING: the pinned check refuses the diff because it "deletes or weakens existing tests" in
`fichero-server/tests/unit/api/test_mutation_log_names_its_actor.py`,
`fichero-server/tests/unit/api/test_routes_entity_curation.py`, `fichero-server/tests/unit/kg/test_mutations.py`.
Those tests asserted the retired MutationLog writes and the deleted `/api/kg/mutations/{id}/undo` route; they cannot
pass against the code #7228 asks for. Replacements already in place: the first file now asserts no source constructs
a `MutationLog`; test_mutations.py asserts one `ActionAudit` row and no `MutationLog` row per delete.
Needs a ruling (manager/owner) that the retired tests may go, or the checker's own retirement marker
(the checker source is not readable from a worker worktree). Do not restore tests that call the deleted route.

## Not run
- `py-check` never finished (over 600 s on the loaded machine; killed). Run it in the foreground if time allows;
  it rewrote `scripts/swiftlint_warning_baseline.json` once: `git checkout --` that file afterwards.
- `swift-check` not run; no hand-written .swift changed (only the generated ContractIdentity file).

## Do not
Delete a test without the ruling, push, merge another lane, hand-edit generated files, run xcodebuild.
