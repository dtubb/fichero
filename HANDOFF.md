# Handoff: step 1.1 (#7232, observable.one-refresh-route)

State: both commits are made; the work is complete apart from the checks listed below.
- 09c2cf5ae2 engine: `source_setting.set` and `.clear` on a node name the node and every document below it in `document_ids`
  (`_node_and_below` in source_settings.py). Test: fichero-server/tests/unit/api/test_source_setting_event_names_the_pages_below.py (passes).
- df57da3fce app: the two notification names, `SegmentChangeObserver` and the runner's forced reload are deleted.
  The Reader coordinator (`followSegmentStore`) and `ReadingOrderStore.follow` re-read when `SegmentStore.revisions` moves.
  `SourceDirectionRow` keys its task on the page revision. `SegmentStore` now handles the `source_setting` domain.
  Tests were rewritten in ImportedPageDrawsItsBoxesTests and ReadingOrderStoreTests, plus new OneRefreshRouteScanTests.

Ran: the new engine test (passes); test_source_settings.py (5 route tests get a 403 because my --basetemp is outside the
allowed library roots; the cause is the environment, not this change); check_observer_pattern, check_store_wholesale_reload,
check_test_assertions (clean); ruff on the changed Python files (clean); swiftlint on changed files (only lines that were already there).
NOT run: any Swift test (workers may not build), so the Swift tests are unverified.

Notes for the reviewer:
- `SegmentEditRunner.run` still takes `documentId`, now unused; every caller passes it.
- ReadingOrderStore re-reads its level after its own move too, because the engine's reading_orders events carry segment ids and bump the page revision.
- No rebase onto the land branch was done; the brief names none and there is no network.
- Spec lines were left for the landing to mark [OK] via the `Behaviour:` trailer.
