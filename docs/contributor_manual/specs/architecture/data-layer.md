# Data layer: DuckDB, LanceDB, model files and native libraries — Design Spec (milestone data-layer)

> Milestone: data-layer
> Manual: TBD — the user manual must say where a project's data lives, what a snapshot holds, what "set aside" means
> after a crash, and that a project must not live in a synced folder.

> **Status: PROPOSED.** The manager ruled P1 to P7 and the engineering questions on 2026-12-27 (Decisions below); the four product
> questions were ruled by the owner the same day (Open questions). Owner request 2026-12-17, after release 2026.12.17: a bug review of
> the database layer, and whether the library has a spec. It had none. This file reconciles three reviews (the
> database layer, the LanceDB side, model storage and native libraries), all read at integration commit `f4232a82ab`;
> line numbers are from that commit. Tags: [OK] built and a test holds it · [PARTIAL] built in part, or built with no
> test in the repository · [GAP] not built · [BROKEN] built and wrong today.

## Intent

A person's work is never lost and the app always starts. Whatever ends the engine (a quit, a kill, a crash, a power
cut, a full disk), the next launch opens every database, finds every row that was committed, and says in words what
it could not keep. The data layer is three kinds of store, each with one owner, and the native libraries that read
and write them:

- **DuckDB** holds the truth. `app.duckdb` (accounts, devices, roles, settings, model and server settings, the
  account audit) and one `fichero.duckdb` per project (documents, segments, readings, entities, statements, runs,
  jobs, the action audit). Code: `fichero_server/core/duckdb_session.py`, `db/__init__.py`, `db/app.py`,
  `db/manager.py`, `db/migrations/`.
- **LanceDB** holds what is derived from the truth for search: vectors and the full-text index, in the project's
  `vectors/` folder, tables `embeddings`, `kg_entity_embeddings`, `kg_claim_embeddings`. Everything in it can be
  rebuilt from DuckDB. Code: `db/embeddings.py`, `db/vector_swap.py`, the `lance` parts of `db/__init__.py`.
- **Files** hold originals, derived images and models, inside the project's package or the engine's model store.
  Code: `db/storage.py`, `training/landing.py`, `training/mlx_landing.py`, the `llm/` runtime modules.
- **Native libraries** (PDFium, PyMuPDF, torch, MLX, onnxruntime, spaCy and the rest) run inside the engine process
  that holds those stores. A crash or a freeze in one is a kill of every open database, so their locks and their
  seams are part of this spec.

## Ruled

Ruled (recorded here, each with its source):
- One engine process owns a project; nothing else opens its files (#2508, `source.store.one-managed-database`).
- One managed connection per project, every statement under its lock (#2508).
- A library opens after a kill with its saved rows found (#5644, `source.store.saved-is-found-after-a-crash`).
- Provider keys are never written to a database (maintainer, 2026-09-28).
- A snapshot is the database and its vectors, proved by reading it back (`safety.snapshot.holds-the-database`).
- No model is unpickled unless this Mac made it or its hash is pinned (#5981, #5983, #6697).

P1 to P7 (the proposals of the first draft) are ruled in Decisions below, with the reason for each.

## Words

- **store**: one DuckDB file, one Lance folder, or one file tree.
- **managed connection**: the one `Database` the manager holds for a project.
- **clean close**: the last connection closed after a checkpoint; no `.wal` is left.
- **kill**: any end that is not a clean close.
- **replay**: DuckDB reading a `.wal` at open.
- **set aside**: renamed beside the original with the time, kept, and listed for the person.
- **format number**: an integer in the database that only goes up, raised when an older engine must not write.
- **orphan vector**: a Lance row whose DuckDB row is gone.
- **seam**: the one module allowed to import a native library and call it.
- **seed**: the process forked from the engine before any thread exists, which forks every later child.

## Prior art

SQLite's contract (atomic commit, `user_version`, the backup API, "how to corrupt a database") is the model for the
durability and versioning lines. DuckDB's own guidance on concurrency (one writing process; connections are not
shared between threads without a lock), on checkpoints (automatic at a threshold and at clean shutdown; `CHECKPOINT`
on demand) and on storage versions (`storage_compatibility_version`) is followed, not reinvented. Lance's model
(immutable fragments, a manifest per version, optimistic commits with retryable conflicts, `optimize` to compact and
prune) sets the Lance lines. pypdfium2's README says PDFium is not thread-safe and calls must be serialised; the
PDFium lines follow it. What we do differently: one locked connection instead of a cursor per thread, ruled in #2508
after per-thread connections lost writes.

DuckDB's Lance extension was measured by the LanceDB review and is not adopted: DuckDB refuses a transaction that
writes both `fichero.duckdb` and an attached Lance namespace, so it removes neither the two-commit problem nor the
second lock, and it would have to be bundled and signed with every DuckDB bump.

## Behaviors

Each line that is not [OK] ends with the build step that makes it true and the filed issue that owns it. A line
added before its issue is filed says "issue owed" until the issue is filed; no line here says it. A line that
reconciles two reviews keeps one id and names the other as an alias; an alias is not a second rule.

### Which store owns what

- `data.store.duckdb-is-truth` [PARTIAL] — every fact a person made or accepted is a row in DuckDB; nothing is
  only in LanceDB or only in a derived file, and any vector can be rebuilt from its row. Alias:
  `data.cross-store.duckdb-is-truth`. Code: `db/__init__.py:6862-6872` (a vector row is written from a document
  row); the embedders read DuckDB rows only. Guard: a test that deletes `vectors/` and finds every document, reading
  and statement intact. Test: none found. Step 2.7, #8093.
- `data.store.lance-is-derived` [PARTIAL] — a project's `vectors/` folder can be deleted and rebuilt from its
  database, and the app says search is rebuilding meanwhile. Code: re-embed and `db/vector_swap.py`. Test: none found
  for the delete-and-rebuild path. Step 2.7, #8093.
- `data.store.one-process` [PARTIAL] — one engine process holds a project read-write; a second is refused in words
  naming the file (`db/__init__.py:1251-1262`). Behaviour measured on DuckDB 1.5.6 by the review. The wording is
  held with a mocked lock error by `test_connect_reports_actionable_library_lock_error` in
  `fichero-server/tests/unit/db/test_db.py`; what is missing is a test with two real processes.
  Step 4.18, #8081.
- `data.store.one-connect-path` [OK] — every DuckDB connection in the engine is made by `connect_utc`
  (`core/duckdb_session.py:444-478`): UTC, memory share, spill folder, recovery. Test: the AST guard
  `test_every_engine_open_goes_through_connect_utc` in
  `fichero-server/tests/unit/db/test_saved_is_found_after_a_crash.py`, which fails on `duckdb.connect(` outside
  that module. It does not see `from duckdb import connect`; closing that hole is what is left of this line in
  Step 4.5 (#8081).
- `data.store.one-managed-database` [PARTIAL] — (agrees with `source.store.one-managed-database`, #5645) one
  `Database` per project file; a store asks `database_for_file`. Today these call `Database(` outside
  `db/manager.py`: the embed worker (`db/embeddings.py:1981`), the library merge
  (`api/routes/library/registry.py:486-487`, `:600-601`), `transfer/remote.py:382`, `db/storage_snapshots.py:116`
  and `:136`, `workflows/cache.py:146` and `workflows/workflow_store.py:492`. The workflow checkpointer
  (`workflows/checkpointer.py:153`) opens its file with `connect_utc(`, not `Database(`; it is a second allowed
  exception beside the embed worker, as #8056 says. Guard: a test that fails on `Database(` outside
  `db/manager.py` and on `connect_utc(` outside an allow-list. The allow-list is not one entry on the day the
  guard lands: #8056 names `transfer/remote.py:382` and `db/storage_snapshots.py:116`, `:136`, which go first; the
  sites still standing are listed frozen, a new one fails, and removing one shrinks the list down to the embed
  worker and the checkpointer. Step 4.5 (the guard and its frozen list, #8081) and Step 4.16 (the routing, #8056).
- `data.store.package-layout` [PARTIAL] — a project package holds `fichero.duckdb`, `vectors/`, `files/`,
  `storage/`, `models/`, `embedding.json`; this line is the only list. Vectors live in `<package>/vectors`
  (`db/__init__.py:1118`) and nowhere else. Alias: `data.lance.inside-package`. `lance/` is an empty folder still
  created at `api/routes/library/core.py:139`, `transfer/remote.py:380` and `recipes/samples.py:949`, named as the
  store in the `db/manager.py:168-170` docstring, read by nothing and copied by snapshots. Guard: a test that builds
  a project and compares its top level with this line. Step 4.17, #8081.
- `data.store.app-database-made-once` [OK] — (the same rule as the shared-database line at
  `harness/engine-startup-lifecycle.md:89`, named in the table of lines elsewhere) one `AppDatabase` per engine,
  whichever thread asks first. Test: `fichero-server/tests/unit/db/test_get_app_db_once_across_threads.py`.

### Durability

- `data.durability.committed-survives-a-kill` [OK] — a row whose statement returned is present after `kill -9`
  and reopen, in every table, and an indexed lookup, an update and a delete through it work, for plain and unique
  indexes. (Narrows `foundations.db.wal-replay`; agrees with `source.store.saved-is-found-after-a-crash`.) Tests:
  `fichero-server/tests/unit/db/test_saved_is_found_after_a_crash.py` (plain indexes),
  `fichero-server/tests/unit/db/test_unique_index_after_a_crash_8046.py` (update and delete through a unique index
  after a kill, a duplicate refused). #8046 (closed).
- `data.durability.every-schema-change-replays` [OK] — no statement Fichero issues can leave a WAL that the bundled
  DuckDB cannot replay. The condition (measured on DuckDB 1.5.6): an `ALTER` on a table that has a column with a
  non-constant default fails to replay; the table's defaults decide, not the new column's. Held by
  `alter_table` (below), by the checkpoint after the `clients` ALTER, and by the kill matrix:
  `fichero-server/tests/unit/db/test_kill_matrix.py` (the real `clients` table without `key_algorithm`),
  `fichero-server/tests/unit/db/test_wal_poison_recovery.py`. #8041, #8048, #8050 (closed).
- `data.durability.kill-matrix` [PARTIAL] — for each database kind and each migration: build the database at the
  schema before it, run the migration in a child process, kill the child with `-9` at once, reopen; it opens and
  the rows are there. Run on the bundled DuckDB in the gate and before a release (P6). Built (#8048, closed):
  `fichero-server/tests/unit/db/test_kill_matrix.py` (the shapes and one app migration in the normal gate, the rest
  `slow` and `nightly`) and the load leg `fichero-server/tests/perf/test_kill_matrix_load_perf.py`; re-run
  2026-12-27: passes, 6 xfail. Not built: the cases for `sessions`, `mcp_servers` and `invites` are `xfail(strict)`
  because the setup's DROP COLUMN fails with DuckDB's DependencyException. Step 1.12, #8675.
  Built: each shape test asserts what reopens means: the database opens, the committed rows are present, `extra` is there only after an ALTER, and every id is distinct (#8048).
- `data.durability.release-gate-runs-the-built-engine` [PARTIAL] — before Publish and nightly, the built engine is
  started on an app database at the previous release's schema and a project with a backlog of PDFs; thumbnails and
  displays are asked for concurrently; it is killed with `-9` mid-work and restarted; the same pid is alive after
  the derivative queue empties and no new crash report exists. P6 and the kill matrix cover the bundled DuckDB
  only; this is the one gate that would have caught both crashes of 2026-12-17, and the crash review ranks it
  first because `/api/health` answered 74 s before the segfault. Built (#8041, #8049, closed; #8044, the UX gate, is closed and kills nothing):
  `fichero-server/scripts/upgrade_launch_gate.py`, run by `scripts/release-all.sh` before Publish and by the
  daily checks (`daily_tests` in `harness.toml` names `test_upgrade_launch_gate_8041.py` and `_8049.py`), starts the staged engine on a fixture app-support folder with an older `app.duckdb`, answers
  `/api/health` within the budget, is killed with `-9` at three points of the migration and must reopen with the
  seeded row; the output names the database, the migration and the log's last error. A WAL that will not replay
  is set aside and the engine starts (the log and `/api/health` name it); a corrupt `app.duckdb` fails the gate.
  The packaged mode refuses with a message when the engine exits 133 within 2 s, because the sandbox-signed engine
  cannot run standalone. Tests: `fichero-server/tests/unit/scripts/test_upgrade_launch_gate_8041.py`,
  `fichero-server/tests/unit/scripts/test_upgrade_launch_gate_8049.py`,
  `fichero-server/tests/unit/scripts/test_release_all_runs_the_upgrade_launch_gate_8041.py`.
  Built (Step 1.13, #8676): `--mode backlog` (also run by `both`) ingests 12 made-up PDFs, asks for every thumbnail and
  display at once, kills the engine with `-9` mid-work, restarts it, asks again, and after the derivative queue empties
  requires the restarted engine still running, no job running, waiting, paused or stalled, and no Fichero crash report in DiagnosticReports since the gate began. Tests:
  `test_a_kill_under_a_pdf_backlog_with_concurrent_requests_keeps_the_same_pid_alive`, `test_a_new_crash_report_fails_the_gate`
  in `test_upgrade_launch_gate_8049.py`.
- `release.upgrade-launch` [OK] — `release-all.sh` does not reach Publish unless the gate above is green. The gate
  runs under the release interpreter with no PYTHONPATH, so it puts the engine's own `src` on its path and imports
  the engine from its own checkout.
  Test: `fichero-server/tests/unit/scripts/test_release_all_runs_the_upgrade_launch_gate_8041.py`. #8041.
  Test: `fichero-server/tests/unit/scripts/test_upgrade_launch_gate_imports_8495.py`. #8495.
- `release.build-products-path` [OK] — the build command fixes where the built bundle lands, and every script that
  reads it uses that same path (release tooling, no UI half). Test: `fichero-server/tests/unit/scripts/test_build_products_path_8038.py`. #8038.
- `release.signing-never-waits` [OK] — `create-github-release.sh` passes the Sparkle key to `sign_update`
  with `--ed-key-file <(security ...)` (no key file on disk) under a timeout whose error names the Keychain
  prompt; `deploy-appcast.sh` deploys to the tubb.ca site id declared in one place; the appcast is written only
  from a site checkout that was fast-forwarded, and the release refuses when it cannot be. Test:
  `fichero-server/tests/unit/scripts/test_release_signing_and_appcast_deploy_8040.py`. #8040.
- `data.durability.alter-through-one-door` [OK] — every `ALTER TABLE` goes through one helper, which checkpoints
  when the target table has any column whose default is not a constant, read from `duckdb_columns()`. Sites
  today: the shared settings store in `db/` (lines 448-499),
  `db/migrations/schema.py` (23), `db/__init__.py:8998`, `:9117`, `:9194`, `sync_folder.py:109-118`,
  `execution/jobs.py:193-219`. Guard: a test that fails on `ALTER TABLE` in a string in `src` outside the helper.
  Second guard: a test that lists the project tables with a non-constant default (`provider_refs`, `actions`,
  `node_cache` today) and fails when an ALTER targets one outside the helper. Step 1.6, #8673 (#8050, closed).
  Built: `alter_table` in `core/duckdb_session.py`, every site moved to it, the first guard
  (`fichero-server/tests/unit/db/test_alter_through_one_door.py`). Open-time migrations in `db/migrations/schema.py`
  run inside a transaction, so their checkpoint is the open-time `_checkpoint_after_migrations`. Second guard built:
  `test_every_project_table_with_a_non_constant_default_is_altered_only_through_the_helper` in the same file
  (Step 1.6, #8673).
- `data.durability.checkpoint-after-migrations` [PARTIAL] App half not built: the app shows nothing about the checkpoint after an upgrade; Test (to write): <fichero/Tests/Unit/DatabaseDurabilityTests.swift>. — an open that changed the schema ends with one checkpoint
  before the connection is handed out, for the app database and for a project. Tests:
  `fichero-server/tests/unit/db/test_wal_poison_recovery.py` (every app-database ADD COLUMN is followed by a
  checkpoint; schema initialisation ends in a checkpoint; a library killed right after open leaves no migration in
  the WAL; every module that adds a column checkpoints),
  `fichero-server/tests/unit/jobs/test_added_columns_survive_a_reconnect_5814.py`. #8041 (closed).
- `data.durability.app-database-wal-is-short` [PARTIAL] App half not built: the app shows no sign that an account or setting change reached the main file; Test (to write): <fichero/Tests/Unit/DatabaseDurabilityTests.swift>. — an account, device, role or setting change is in the main
  file soon after each such write, not at quit: `checkpoint_threshold` is 256 KB on the app connection. Test:
  `test_a_write_survives_a_kill_even_when_the_wal_is_lost` in `fichero-server/tests/unit/db/test_app_db_backup.py`.
  Engine only; no Swift test is owed (ruled 2026-12-27). #8052 (closed).
- `data.durability.quit-checkpoints-first` [PARTIAL] — at quit the first thing the engine does to its databases is
  checkpoint them, before it stops runs or closes streams.
  Guard: a test that holds a run paused for longer than the app's wait and finds no `.wal` after the kill.
  Step 1.10, #8054 (#8053, closed). Built: `_teardown` signals the SSE streams, then checkpoints the libraries and the app database, then pauses runs, bounded at 3 s; `Database.close` waits at most 5 s for the gate. Test: `fichero-server/tests/unit/api/test_quit_checkpoints_first.py` (the order and the bound; it fakes the run and does not kill the process). Not built: no test kills the engine and looks for a `.wal`
  (Step 1.10, #8054).
- `data.durability.quit-budget` [PARTIAL] — the app waits long enough for the engine's checkpoint: a quit gives the
  engine 5 s before SIGKILL (the engine's own bound is 3 s, `quit-checkpoints-first`), and any restart, by the menu
  or automatic, gives it the 30 s `TerminationDeadlinePolicy.restart` (`engine.restart-waits-for-the-work`,
  #6176); a gone process ends the wait at once. Today quit gives 2 s (`TerminationDeadlinePolicy.swift:41`) and the
  menu restart goes through `stopForRestart` (`EngineProcessControl.swift:10`) and not the 30 s policy. Ruled in
  Decisions. Step 1.10, #8054.
- `data.durability.close-waits-then-closes-everything` [OK] — (is `source.store.close-waits-then-closes-everything`)
  `Database.close` in `db/__init__.py`. Test: `fichero-server/tests/unit/db/test_close_closes_the_embed_worker_6238.py`.
- `data.roles.keyed-by-library-id` [GAP] — owner 2026-12-27, #8697 (Steps 4.12 and 4.14): a person's role in a library is keyed by the library's UUID, so a moved or renamed package keeps its people's roles. The path rows are never deleted. A nullable `library_id` column is added through `alter_table` to `library_roles` and to `library_acl_overrides` (both are keyed by path today, `db/app.py`). When a project opens, the engine, which then knows the UUID, stamps `library_id` on that project's path rows in both tables in one transaction; the migration never opens a project that is not mounted. A lookup is by `library_id` first and by path second, and a row not yet stamped keeps its path-keyed role. The rule "a library with no role rows is owned by whoever opens it" (in `security/` `authz.py` and `api/main.py`) fires only when both lookups are empty and no row anywhere carries this path, so the next opener of an unmigrated library is never made its owner. Two packages with one UUID (a package duplicated in Finder): the second to open is given a new UUID and no roles are copied to it. Test (to write): `test_library_roles_by_id.py` in fichero-server/tests/unit/db (`test_a_library_whose_rows_are_not_yet_stamped_does_not_get_a_new_owner`, `test_a_moved_package_keeps_its_roles`, `test_a_duplicated_package_gets_a_new_id_and_no_roles`).
- `data.durability.local-volume` [PARTIAL] — owner 2026-12-27: a project on a synced folder (iCloud, Dropbox, a File Provider) is refused at create and open, in words that say why and where to move it (not built: today it only warns; #8696, Steps 4.13 and 4.15). It is detected by the file system's own mark (the item is ubiquitous, or carries a File Provider domain), not only by its path, so `~/Documents` and `~/Desktop` under iCloud "Desktop & Documents" are refused; the two path fragments of `db/volume_kind.py` (`/Library/CloudStorage/`, `/Library/Mobile Documents/`) miss them, and a classic `~/Dropbox` folder or Syncthing needs the mark or a named path. A project that already lives in a synced folder is refused for writing, and the alert offers Move to a local folder, which the app does with the engine's project closed. Test (to write): `test_documents_under_icloud_desktop_and_documents_is_synced`. A network
  volume is warned about when it is created and when it is opened, once per library; the engine names the
  volume kind in its log and in `volume_kind` and `volume_warning` on `GET /api/registry/open`. One Mac per package is the supported use.
  Alias: `data.lance.not-cloud-synced`. Tests: `fichero-server/tests/unit/db/test_volume_kind.py`,
  `NewLibraryPanelTests.testOpenWarningIsShownOncePerLibrary` (`fichero/Tests/Unit/general/App/NewLibraryPanelTests.swift`);
  code `db/volume_kind.py`, `fichero/fichero/App/OpenLocationWarning.swift`. #8082 (closed).

### Migrations

- `data.migrations.format-number` [GAP] — every database holds its format number, the engine version that last
  wrote it and the DuckDB storage version. An engine that meets a newer format refuses to open it and says which
  version is needed; it never writes to it (P2). Guard: a test that raises the number and expects the refusal.
  Releases before this one do not check, so the number is first raised no earlier than one release after the one that
  introduces it. The check reads the row on a `read_only=True` connection before `connect_utc`, so a newer file and
  its WAL are left byte-identical (Test (to write): `test_format_number.py::test_a_newer_format_leaves_the_file_and_its_wal_byte_identical`).
  Steps 4.1 (#8075), 4.21 (#8076) and 4.23 (the app's alert).
- `data.backup.project-before-a-format-change` [GAP] — the open that raises a project database's format number first
  writes a snapshot of it, so the previous release, which refuses the new number, has a copy to return to. Today only
  `app.duckdb` is copied before a migration (`data.backup.before-a-migration`). Test (to write):
  `test_a_format_raising_open_writes_a_snapshot_first` in `test_format_number.py` in the db tests. Step 4.1, #8075.
- `data.migrations.new-files-open-in-the-last-release` [GAP] — a database created by this release opens in the
  previous one (the storage version is pinned at create). Measured possible on DuckDB 2.0.1 with
  `storage_compatibility_version='v1.5.0'`. Guard: a release-gate test with the previous release's DuckDB.
  Step 4.11, #8078 (measured in Step 4.2, #8077: a manager qualification in a scratch environment, no landed change).
- `data.migrations.atomic` [PARTIAL] (#8785) — each migration is one transaction; a failure leaves the schema as it was.
  Held by `_run_atomic_migration` (`_run_atomic_migration`, `db/migrations/schema.py`). Not held by `migrate_workflow_table`
  or by the app database's setup (`db/app.py`, autocommit). Step 4.22.
- `data.migrations.failure-is-said` [PARTIAL] — a failed migration is named on `/api/health` and in Activity;
  a failed required one refuses the open (P3). Today: health only, and the open goes on. Step 4.21, #8076.
- `data.migrations.idempotent` [PARTIAL] (#8785) — running the open twice changes nothing the second time. Held for one
  of the app database's eight ALTERs by `fichero-server/tests/unit/db/test_app_db_devices_expires_at_migration.py`;
  for none of the project's about 40 open steps. Guard: a test that opens every database kind twice and compares
  the schema and the statement log. Step 4.22.
The first draft's `data.migrations.only-at-open` is retired (Decisions, 2026-12-27): `_materialize_schema` after a
reconnect and the `ALTER`s at first use are idempotent and go through `alter_table`, so the rule is
`data.durability.alter-through-one-door` with `data.migrations.idempotent`.

- `data.migrations.open-is-bounded` [PARTIAL] — an open's steps do not grow with the project (#5228); a slow one
  is named (`db/__init__.py:1234-1249`). Step 4.5, #8081 and #8056.
- `data.migrations.never-converted-by-a-migration` [OK] — (is `source.store.never-converted-by-a-migration`)
  listed so the two specs agree. Test:
  `fichero-server/tests/unit/models/test_store_never_converted_by_a_migration_to_spec.py`.

### Concurrency

- `data.concurrency.one-writer-lock` [OK] — every statement on the managed connection runs under its lock and is
  read to the end inside it (`db/__init__.py:1935-1995`). Test:
  `fichero-server/tests/unit/db/test_shared_connection_lock.py`.
- `data.concurrency.transaction-is-all-or-nothing` [BROKEN] — a unit of work commits whole or not at all,
  whatever fails inside it. Built (#8055): a connection invalidated after the transaction has begun is not reopened; `_reconnect_after_invalidated` raises, the transaction rolls back and no write is committed (`db/__init__.py:1600-1615`). Test: `fichero-server/tests/unit/db/test_transaction_ends_whole.py`. Status stays [BROKEN] until the rest of the bullet is proven. Was: a reconnect inside a transaction commits its tail without its head
  (`db/__init__.py:1969-1977`); read from the code, not reproduced. Guard: a test that invalidates the connection
  after the second of four writes and finds none of them. Step 1.8, #8055.
- `data.concurrency.transaction-always-ends` [OK] — however a transaction's body ends, including a cancel or
  an interrupt, the transaction is rolled back and its gate released (old finding, before #9508: `db/__init__.py:2339-2374` did neither on a
  `BaseException`; shown on a copy of the control flow). Guard: a test that raises `KeyboardInterrupt` in the body
  and then writes from another thread. Step 1.8, #8055. *Built (#9508):* `db/__init__.py:2378` catches `BaseException`, so an interrupt rolls the outermost transaction back and frees its gate. *Test:* `fichero-server/tests/unit/db/test_transaction_rolls_back_on_interrupt_9508.py`, including `test_a_write_from_another_thread_after_an_interrupt_gets_the_gate_and_commits` (the thread guard).
- `data.concurrency.reads-do-not-wait-for-writers` [OK] — a committed read answers while a writer holds the gate
  (`db/__init__.py:3654-3727`, #4523, #6178). Tests:
  `fichero-server/tests/unit/api/test_health_answers_while_a_writer_holds_the_gate_6178.py`,
  `fichero-server/tests/unit/db/test_get_committed_read_path.py`.
- `data.concurrency.checkpoint-is-outside-every-transaction` [OK] — a checkpoint takes the gate, then the
  lock. (#8053, closed). Built: `quiesce_database`, `checkpoint_all` and `Database.checkpoint` take the gate then the lock, bounded, through `gate_then_lock` (`core/duckdb_session.py`), and the manager lock is released before the checkpoint. Test: `fichero-server/tests/unit/api/test_quit_checkpoints_first.py`.
- `data.concurrency.app-database-steps-are-atomic` [PARTIAL] — an account change that touches several rows never
  loses a row to a kill. Built (#8051, closed): `idx_users_owner` is dropped at open, so `set_password`,
  `set_active`, `set_display_name` and `set_is_owner` are one plain UPDATE and `_update_user_fk_safe` is gone;
  `delete_user` also deletes the user's `clients` rows; test
  `fichero-server/tests/unit/db/test_app_db_account_change_survives_a_kill.py`. `delete_user` stays several commits,
  children first and the user last (DuckDB's foreign-key check does not see deletes made earlier in one
  transaction): a kill leaves a person with fewer credentials, never rows lost under a surviving account, and the
  delete is repeated (ruled 2026-12-27). Not built: `save_chained_account_audit` writes its row and then the
  anchor file apart. Step 1.9, #8674.

The two vector-lock lines of the database review are kept under their LanceDB ids below:
`data.concurrency.lance-one-writer` is `data.lance.one-writer-lock-per-package`, and
`data.concurrency.lance-readers-keep-their-version` is `data.lance.no-zero-grace-cleanup`.

### LanceDB

Measured by the LanceDB review with raw lancedb 0.42.1 following the code's call pattern; `fichero_server` was not
imported and its tests were not run.

- `data.lance.one-engine-process` [PARTIAL] — only the engine process that holds the DuckDB file opens the vector
  folder. Built: `Database.__init__` opens DuckDB first, DuckDB holds the file exclusively, and the forked embed
  child never touches Lance (`db/embed_process.py:255-274`). By reading; no test found. Step 2.7, #8093.
- `data.lance.one-writer-lock-per-package` [BROKEN] — every Lance write, compaction and index build on a package
  holds one process-wide lock, across every `Database` object for that project. Alias:
  `data.concurrency.lance-one-writer`. Today the lock is per `Database` object (`db/__init__.py:1144`), a library
  has at least two (the managed one and the embed worker, `db/embeddings.py:1981`), and four write sites hold none:
  `delete_embedding` (`db/__init__.py:6995-6996`), `entity_vectors.remove` (`knowledge/entity_vectors.py:188-190`),
  `_delete_artifact_embedding_rows` (`db/embeddings.py:1725-1726`) and the migration sweep (`db/embeddings.py:1140`,
  `:1165`). Measured: 6 of 835 writes failed with "manifest was not found". The lock to use exists:
  `vector_swap.package_lock` (`db/vector_swap.py:36`). Step 2.1, #8058.
- `data.lance.replace-is-one-commit` [BROKEN] — replacing a page's, entity's or claim's vectors is one Lance
  commit. Today every replace is a delete and then an add (`db/__init__.py:6871-6872`, `:6902-6903`, `:6563-6570`;
  `db/embeddings.py:854-855`, `:1709-1710`); 14 of 25 kills left 1 to 3 documents with no vectors. The one-commit
  form (`merge_insert`) was verified on the pinned versions. Step 2.2, #8057.
- `data.lance.survives-kill` [PARTIAL] — a kill at any point leaves every table readable. Measured: 0 of 25 kills
  during delete, add and optimize left an unreadable table. No test in the repository holds it. Step 2.7, #8093.
- `data.lance.no-zero-grace-cleanup` [BROKEN] — old table versions are pruned only after a grace period, so a
  search or a write in flight is never broken by a compaction. Alias:
  `data.concurrency.lance-readers-keep-their-version`. Today a replace compacts with `grace=timedelta(0)`
  (`db/__init__.py:6574`) and searches do not take the lock; measured: a reader holding a handle across it gets
  "Not found" on scan and on vector search. Step 2.2, #8057.
- `data.lance.retry-on-conflict` [GAP] — a retryable commit conflict is retried, not surfaced as a failed embed.
  No retry exists; measured: 68 of 701 compactions failed "Rewrite preempted by Delete". Step 2.1, #8058.
- `data.lance.compaction-by-fragments` [PARTIAL] — compaction is triggered by the table's fragment count, and runs
  once after open and at the end of a bulk job. Today an in-memory append counter decides
  (`db/__init__.py:1147`, `:6620-6630`): it resets at each start, does not count deletes, and each `Database` has
  its own. Step 2.17, #8063.
- `data.lance.swap-excludes-writers` [BROKEN] — no write can straddle the re-embed swap. Today the swap excludes
  the managed object only (`db/embeddings.py:1293-1303`); an append on a handle opened before the swap commits the
  old table's manifest into the new folder and the new table is unreadable. Reproduced by the review. Step 2.13, #8058.
- `data.lance.rebuild-keeps-search` [PARTIAL] — any full rebuild builds beside the live vectors and swaps. True
  for a model change; the same-model rebuild drops all three tables first (`db/embeddings.py:1137-1146`), and a
  kill during it leaves few or no vectors with nothing to resume it. Step 2.6, #8062.
- `data.lance.index-builds-do-not-fail-writes` [PARTIAL] — full-text and vector index builds never make an embed
  fail. Full-text builds: conflicts are caught. The float16 retype (`db/__init__.py:6737-6763`) makes an append
  from another handle fail "Append preempted by Merge", measured. Step 2.13, #8058.
- `data.lance.schema-evolves-in-place` [PARTIAL] — a new column is added to an existing table before the append.
  Built as `_coerce_vectors_to_existing_schema`; when it fails the field is dropped without a word, the model stamp
  included. Step 2.6, #8062.
- `data.lance.filters-are-escaped` [PARTIAL] — no caller value reaches a Lance filter unescaped. Built: every
  `.where` and `.delete` string is made in `db/__init__.py`, `db/embeddings.py` or `knowledge/entity_vectors.py`
  with `'` doubled; six hostile values matched and deleted nothing, measured. No test in the repository holds it.
  Step 2.7, #8093.
- `data.lance.no-full-scan-per-search` [PARTIAL] — a search reads no whole column beyond the search itself. Today
  `assert_vector_table_model_compatible` (`db/embeddings.py:1508-1512`) reads every row's model id on every search
  (0.12 s and 49 MB at 200k rows, measured; a `count_rows` filter took 0.011 s). Step 2.17, #8063.

### DuckDB and LanceDB together

- `data.cross-store.write-order` [PARTIAL] — a save commits to DuckDB first and writes its vector after the
  commit, never inside the transaction; a delete removes the vectors first and then the rows, so a kill between
  leaves a row with no vector, which heals. Alias: `data.cross-store.delete-order`. (The database review's draft
  had deletes the other way round; the code and the LanceDB review agree on vectors first.) Held for saves by
  deferred embeds (`defer_embeddings` in `db/embeddings.py`) and for page and single-entity deletes
  (`api/routes/document/documents.py:3357`, then `:3369`; `api/routes/entity/entities.py:1006`, then `:1012`).
  Not held: `_cascade_delete_kg_rows` (`api/routes/document/documents.py:2166`) deletes claims and entities with
  no vector delete, and no code anywhere deletes from `kg_claim_embeddings`. Guard: a test that rolls back a
  transaction and finds no vector for its rows. Step 2.14, #8059.
- `data.cross-store.missing-vectors-heal` [PARTIAL] — a row with text and no current vector is found and queued,
  and after an unclean shutdown the two stores are reconciled once. Aliases: `data.cross-store.missing-detected`,
  `data.cross-store.reconcile-after-crash`. Today pending derivatives resume at open (`db/manager.py:147-161`;
  coverage is read from Lance itself, `db/__init__.py:7190-7212`), a page is re-embedded only when something
  visits it again, entities and claims go by row counts that orphans distort, and nothing runs after a kill.
  Step 2.3, #8059.
- `data.cross-store.orphan-vectors-are-swept` [BROKEN] — a vector whose row is gone (a rollback, a WAL set aside,
  a restore of one store, a delete that skipped it) is found and removed by a named job. Alias:
  `data.cross-store.orphans-detected`. Today the `vector_repair` task (`workflows/task_workers.py:307-385`) removes
  nothing: it re-embeds every page with text, never increments its removed count, and reports 0 vectors from a key
  that does not exist. Step 2.3, #8059.
- `data.cross-store.search-never-shows-a-ghost` [PARTIAL] — a search hit is shown only when its row exists and is
  not in the Trash or excluded. Alias: `data.cross-store.search-hides-orphans`. Built on every search leg by
  `_is_active_document_id` (`db/__init__.py:7347`), by reading; no test was found that holds it, so it is not
  tagged [OK]. Entity and claim orphans are not hidden: a nearest-entity proposal can name an entity that no longer
  exists (`workflows/tools/_entity_writer.py:1975-2018`). Step 2.16, #8059.
- `data.cross-store.snapshot-is-one-moment` [BROKEN] — a snapshot's vectors match its DuckDB copy and its
  `embedding.json`. Today the database is copied under the locks and the vector folder after, with no vector lock
  (`db/storage_snapshots.py:357-368`): 12 of 40 copies failed under write load, which refuses a document delete with
  503; and `embedding.json` is not copied, so a restore across a model change makes every semantic search raise.
  Step 2.4, #8060.
- `data.cross-store.restore-is-atomic` [GAP] — a restore cut short is finished or undone at the next open. Today
  it is three `os.replace` pairs with no marker (`db/storage_snapshots.py:626-658`); a death between them leaves
  the new database with the old vectors, and `vectors-next` and `swap.json` from an interrupted re-embed stay.
  Step 2.5, #8061.
- `data.cross-store.undo-restores-search` [GAP] — undoing a delete makes the page searchable by meaning again.
  Today the undo of a hard delete restores rows, not vectors. Step 2.15, #8059.
- `data.cross-store.swap-survives-a-kill` [OK] — a re-embed's folder swap cut short by a death is finished or
  undone at the next open (`db/vector_swap.py`, `recover`). Alias: `data.lance.swap-recovers`. Test:
  `fichero-server/tests/unit/db/test_vector_swap_is_crash_safe_6122.py`; the review read it and did not run it.

### Recovery

- `data.recovery.always-starts` [PARTIAL] App half not built: the app does not yet show the engine's named problem in a window when a database is damaged; Test (to write): <fichero/Tests/Unit/DatabaseRecoveryTests.swift>. — no state of any database stops the engine from saying what is wrong. A WAL
  that cannot replay is set aside and the engine starts; an app database that still cannot open has the one
  behaviour of `data.recovery.failure-is-not-swallowed`. Tests: `test_wal_poison_recovery.py`,
  `fichero-server/tests/unit/api/test_failed_app_database_is_said_8045.py`. #8041, #8045 (closed).
- `data.recovery.unreplayable-wal-is-set-aside` [OK] — on the bundled DuckDB's replay error, once per file per
  process, the `.wal` is renamed `<file>.wal.unreplayable-<time>`, the database is opened and checkpointed, and the
  engine says what was set aside and where (P1); it is never deleted. The matcher is one constant, `_WAL_REPLAY_FAILURE` = "Failure while replaying WAL file" (`core/duckdb_session.py`):
  any replay failure is set aside, a torn WAL or one a newer DuckDB wrote included. That is the wanted behaviour, since
  nothing is deleted and the engine says what it kept; the kill-matrix fixture proves it, so a DuckDB bump that rewords it fails a test. The
  note says everything written since the last checkpoint (sign-ins, pairings, settings) is in the set-aside file and
  not in the database, and names the newest `app.duckdb` backup. Tests:
  `fichero-server/tests/unit/db/test_wal_poison_recovery.py`
  (`test_connect_utc_sets_an_unreplayable_wal_aside_and_opens`, `test_a_second_failure_on_the_same_file_is_not_set_aside_again`,
  `test_another_internal_error_is_not_swallowed`), `test_app_db_backup.py`. Owner 2026-12-27: the person sees one alert on the window at launch, naming the file and the backup, and one Activity
  note. Built: the engine puts the note in health (`startup_warnings.py`, key `wal_set_aside`, one sentence per file, newline-joined), writes one Activity note per file (`test_set_aside_wal_activity_note.py`), and the app shows one alert per set-aside file at launch (`fichero/fichero/App/Alerts/SetAsideWalAlert.swift`, called from `AppState+HealthCheck.swift`). Tests: `fichero/Tests/Unit/general/App/SetAsideWalAlertTests.swift` (`testASetAsideWalShowsOneAlertNamingTheFileAndTheBackup`, `testTheAlertIsShownOncePerSetAsideFile`). #8041 (closed).
- `data.recovery.failure-is-not-swallowed` [PARTIAL] App half not built: the app does not yet show the open failure and the recovery offer; Test (to write): <fichero/Tests/Unit/DatabaseRecoveryTests.swift>. — when `app.duckdb` cannot open, one thing happens: the engine
  says it on health and ends non-zero. `/api/health`, which answers without the database
  (`engine.launch.health-answers-before-the-rest`, `engine.health.answers-fast-under-load`), answers not ready
  naming `app-db` and the reason; no request retries the open; the process then exits non-zero. Chosen by the
  manager 2026-12-17 over keeping the process up: the exit is what the crash-loop guard counts. Tests:
  `fichero-server/tests/unit/api/test_failed_app_database_is_said_8045.py`. #8045 (closed).
- `data.recovery.project-says-what-to-do` [GAP] — a project that cannot open says why and offers its newest
  snapshot. Today: "Failed to initialize library database" (`db/manager.py:390-395`). Step 4.19, #8080, and the app's alert, Step 4.20.
- `data.recovery.restore-works-on-a-broken-project` [GAP] — a restore does not need the present database to be
  readable; the broken file is kept aside as the "before". Today the restore first exports it
  (`db/storage_snapshots.py:546-553`); read, not run. Step 4.4, #8079.
- `data.recovery.restore-closes-every-connection` [PARTIAL] — a restore refuses while any connection to the file is
  open, and removes a `.wal` left beside the file it replaces. Today only managed connections are closed.
  Step 4.4, #8079.
- `data.recovery.fatal-is-counted` [GAP] — after a DuckDB FATAL the project reconnects once; a second in a session
  stops writes and tells the person to reopen it (`db/__init__.py:1576-1619` reconnects without limit).
  Step 4.19, #8080.
- `data.recovery.indexes-rebuilt-after-replay` [OK] — after a replay every index but the primary key is rebuilt
  before anything checkpoints (#5644), the unique ones too; one that cannot come back is left off and the open
  goes on. Test: `fichero-server/tests/unit/db/test_unique_index_after_a_crash_8046.py`. Retire this line when
  `scripts/repro_duckdb_wal_index.py` prints "clean" on the bundled DuckDB. #8046 (closed).
- `data.recovery.crash-loop-is-seen` [OK] — an engine that dies again and again is stopped and its reason
  shown: a crash every 74 s trips the guard, one crash an hour does not, and a clean restart resets the count. The
  window and the limit are named constants; ruled 2026-12-27: more than 3 restarts in 600 s (Decisions). Before
  this step the guard stopped only above 5 crashes in 60 s, and on 2026-12-17 an engine that died every 74 s was
  restarted without end. This contradicted `engine.auto-respawn-bounded-backoff` [OK], named in the table of lines
  elsewhere. Step 1.3, #8043 (the UX gate #8044 is closed).
  Built: `EngineCrashLoopGuard` (`EngineCrashLoopGuard.swift`, 3 in 600 s) behind `shouldAutoRestartAfterCrash`; a restart the person, an update or the menu asked for clears the count in `EmbeddedBackendService.stopForRestart` (`Services/Engine/EngineProcessControl.swift`); so does `EngineLifecycleController.retry()`, which only a person's Retry or Restart Server calls; the supervised auto-restart's own stop does not. Tests: `fichero/Tests/Unit/general/App/BackendDropAutoRestartTests.swift` (`testAnEngineDyingEvery74SecondsTripsTheGuard`, `testOneCrashAnHourNeverTripsTheGuard`, `testACleanRestartResetsTheCount`, `testARestartAskedByThePersonAnUpdateOrTheMenuIsNotACrash`, `testTheSupervisedRestartStopKeepsTheCrashCount`, `testASupervisedAutoRestartAttemptKeepsTheCrashCount`, `testARetryThePersonAsksForResetsTheCrashCount`).

### Backup

- `data.backup.project-daily` [OK] — is `safety.snapshot.daily`, `safety.snapshot.holds-the-database` and
  `safety.snapshot.taken-while-open`. Tests: `fichero-server/tests/unit/db/test_storage_snapshots.py`,
  `fichero-server/tests/unit/db/test_snapshot_while_library_is_open.py`. The scheduler reads the known libraries through the registry's one open connection (`engine.idle-no-repeat-migrations`, #8468); a missing library is skipped without being opened (#8413). Built (#8291): the snapshot poll default is 300 s and reads the registry through the one open connection; test `fichero-server/tests/unit/db/test_storage_snapshots.py::test_scheduled_ticks_read_the_registry_through_the_managers_instance`.
- `data.backup.proved-by-reading-back` [PARTIAL] — a snapshot is refused unless its copy reads back to the row
  counts at the moment of the copy (`db/manager.py:577-714`, #5562). Held in part: an empty copy is refused
  (`test_an_unflushed_copy_is_refused_rather_than_recorded`) and a copy is openable and complete
  (`test_the_copy_it_makes_is_openable_and_complete`), both in
  `fichero-server/tests/unit/db/test_snapshot_while_library_is_open.py`; a copy that lost rows is refused by row
  count for the conversion's snapshot (`test_a_copy_that_lost_rows_is_still_refused` in
  `fichero-server/tests/unit/maintenance/test_conversion_snapshot_reads_back.py`). Not held: no test found gives
  a scheduled or asked-for snapshot a copy that lost some of its rows.
  Step 4.3, #8678.
- `data.backup.app-database` [PARTIAL] App half not built: the person sees no sign the app database was backed up, and no way to restore from it; Test (to write): <fichero/Tests/Unit/DatabaseBackupTests.swift>. — `app.duckdb` is copied at each start that opened it cleanly, the newest 3 are
  kept, and recovery names the newest (P4). The copy is written under a temporary name, mode 0600, and renamed.
  Tests: `fichero-server/tests/unit/db/test_app_db_backup.py` (`test_a_backup_exists_after_start_and_is_owner_only`,
  `test_backups_are_capped_to_the_newest`, `test_a_failed_copy_leaves_no_partial_backup`,
  `test_the_health_note_for_a_set_aside_wal_names_the_newest_backup`). Engine only; no Swift test is owed. #8052 (closed).
- `data.backup.before-a-migration` [PARTIAL] App half not built: the person sees no notice that a copy was made before a migration; Test (to write): <fichero/Tests/Unit/DatabaseBackupTests.swift>. — the first open by a new release copies the database before it migrates
  (`app.duckdb.before-<release>`), once, so a bad migration can be undone. Test:
  `test_the_first_open_by_a_release_copies_before_migrating_once` in
  `fichero-server/tests/unit/db/test_app_db_backup.py`. #8052 (closed).
- `data.backup.failure-is-said` [PARTIAL] — a scheduled snapshot that fails raises an Activity note. Today it is
  logged (`db/storage_snapshots.py:992`, `logger.exception`). Step 4.3, #8678.

### Security

- `data.security.values-are-parameters` [PARTIAL] — no value reaches SQL by string building; an interpolated name
  is a model's table, a checked identifier or a constant. True of the 265 sites the review scanned. Guard: an AST
  test with an allow-list built from that scan. Step 3.5, #8072.
- `data.security.no-secret-in-a-database` [OK] — no token, key or password is stored readable. Provider keys:
  held (`api/routes/ai/provider_keys.py:143-160`). #8070 and #8071 (closed).
  Built: engine half (#8070), the table keeps a reference per name and the values are held in memory, supplied by
  `PUT /api/mcp-servers/{server_id}/secrets`; `POST /api/mcp-servers/secrets/take-migrated` lists the values of older
  rows, which move out only when the app supplies them. App half (Keychain): #8071, test `fichero/Tests/Unit/general/Services/MCPSecretStoreTests.swift`. Built (#8569): the list is read under the app database's lock (`mcp_secrets.legacy_values_locked`), so a
  concurrent request cannot hand it another query's rows; test `fichero-server/tests/unit/api/test_mcp_secrets_are_not_stored.py`.
- `data.security.owner-only-files` [GAP] — `app.duckdb`, its WAL and its backups are `0600`, the state folder
  `0700`. Today DuckDB's default, `0644`. Step 3.5, #8072.
- `data.security.no-network-from-sql` [GAP] — DuckDB never installs or loads an extension by itself
  (`autoinstall_known_extensions`, `autoload_known_extensions` off in `connect_utc`). Step 3.5, #8072.
- `data.security.paths-are-the-engines` [PARTIAL] — a path in `COPY`, `read_parquet` or `read_json_auto` is built
  by the engine and escaped. `db/__init__.py:8661` does not escape and has no caller. Step 3.5, #8072.
- `data.security.a-received-project-is-rebuilt` [PARTIAL] — a project that arrives by transfer is rebuilt from its
  rows, never opened as a database file (`transfer/remote.py:373-395`). A package opened from disk is trusted; the
  manual says so. Step 3.5, #8072.

The database review's `data.security.no-untrusted-pickle` is superseded: its rule is
`data.models.pickle-only-when-hash-matches` together with `data.models.no-code-from-a-model-folder`, below.

### Memory

- `data.memory.one-budget` [OK] — all open DuckDB instances share one budget scaled to the Mac
  (`core/duckdb_session.py:158-441`). Test: `fichero-server/tests/unit/core/test_duckdb_memory_budget.py`. Built (#8291): `core/duckdb_session.py` remembers the newest connections of one file, so a file reopened more than four times keeps its cap; test `fichero-server/tests/unit/core/test_duckdb_memory_budget.py::test_a_file_reopened_more_times_than_the_remembered_connections_stays_capped`.
- `data.memory.budget-names-what-it-leaves-out` [GAP] — the budget's log line says LanceDB and models are not in
  it, and an open-project count beyond what the floors allow is refused or warned. Step 4.8, #8094.

### Model files

From the models review. Experiments ran on the pinned mlx-vlm, mlx-lm, torch and pykeen; the bundled app's own
packages were not inspected.

- `data.models.no-code-from-a-model-folder` [BROKEN] — nothing in a model's folder is executed: a config naming
  `model_file`, or a `.py` beside the weights, is refused in words before any loader sees it, and MLX downloads
  never fetch `*.py`. Today mlx-vlm and mlx-lm both execute the file `model_file` names, with no
  `trust_remote_code` gate, on a thread inside the engine (`llm/mlx_in_process.py:100-147`); reproduced. Such a
  folder arrives as a Hub repo kept at `main` (`recipes/discovery.py:1833`, `llm/mlx_model_store.py:253`, `:851`),
  as a trained model inside a project from another Mac (`training/project_models.py:83-89`), or as the merged model
  a training job returns (`training/mlx_landing.py:47-51`). Step 3.1, #8068.
- `data.models.pickle-only-when-hash-matches` [PARTIAL] — a pickled file is loaded only when its sha256 matches a
  pinned value or this Mac's own record, on every path that loads it. Held for YOLO detection
  (`llm/yolo_runtime.py:141-150`). [BROKEN] for YOLO training's base (`training/yolo_local.py:70`, no
  `_verify_pinned`) and its resume checkpoint; read from the code, no pickle was built or loaded. Step 3.2, #8069.
- `data.models.project-models-need-this-macs-record` [PARTIAL] — a model inside a project runs only if this Mac
  landed it or the person accepted it. Held for YOLO (`llm/yolo_runtime.py:120-150`); [GAP] for MLX and Kraken.
  Step 3.1, #8068.
- `data.models.hub-loads-are-pinned-and-safetensors` [PARTIAL] — every Hub load names a commit,
  `local_files_only` and safetensors. Held for TrOCR (`llm/trocr_runtime.py:70-135`); [BROKEN] for the
  Transformers NER provider (`workflows/ner/providers.py:345-349`); [GAP] for the embedding models
  (`llm/local_models.py:504-511`, no `revision`) and Hub repos kept at `main`. Step 3.3, #8073 (the embedder's pin:
  #8067).
- `data.models.installed-means-whole` [PARTIAL] — a model reads as installed only when a record written last says
  so. Held for Kraken and TrOCR; MLX checks weight files only; [BROKEN] for Whisper, where a download that stopped
  part-way counts as installed (`llm/whisper_runtime.py:179-180`, `:241-243`). Step 4.7, #8084.
- `data.models.delete-frees-what-it-says` [BROKEN] — delete removes the weights and reports the bytes actually
  freed; a project's model is never deleted from the global list. Today MLX and Whisper remove the snapshot folder
  of links and leave `blobs/` (`llm/mlx_model_store.py:534-545`, `llm/whisper_runtime.py:297-312`), Kraken removes
  the marker only (`llm/kraken_runtime.py:466-470`), and a TrOCR delete does nothing. Step 4.9, #8085.
- `data.models.landing-is-whole-or-absent` [PARTIAL] — a trained model is built beside its final place and renamed
  in; a second model of the same name never replaces the first silently. Markers are written last and atomically;
  the weights are copied in place (`training/landing.py:75`, `:83`), and `training/mlx_landing.py:45-46` removes
  the first model's folder before a conversion that takes minutes. Step 4.10, #8083.
- `data.models.every-download-in-the-store` [PARTIAL] — restates `runtime.models-in-the-store`, whose [OK] misses
  rembg: its first use downloads `u2net.onnx` (about 176 MB) into a `.u2net` folder in the person's home, outside
  the model store, as no download job, unknown to the store guard (`media/image_ops.py:248-252`). Step 2.11, #8067.
- `data.models.integrity-by-hash` [GAP] — a downloaded file's hash is recorded and checked where the source
  publishes one. Today Kraken readers are checked by size only, and by nothing when the record gives no size.
  Step 4.7, #8084.
- `data.models.saved-models-load-back` [BROKEN] — a model the engine saves loads again in the same build, tested
  end to end. Today a PyKEEN model is saved whole and loaded with `weights_only=True`
  (`knowledge/pykeen_predictor.py:187`), which refuses it; link prediction returns nothing. Reproduced. The repair
  must not switch to `weights_only=False`: the next line, `from_path_binary`, unpickles a folder that travels with
  the library. Step 3.4, #8074.
- `data.models.cards-survive-power-loss` [PARTIAL] — markers and cards are fsynced; an unreadable one reads as
  absent and is repaired by the next write. Today `core/atomic_json.py:25-32` renames with no `fsync`, and a
  truncated `trusted-trained.json` raises on every trained-model load (`llm/yolo_runtime.py:125-131`).
  Step 4.10, #8083.

### Native-library concurrency

Threads that reach native code: the `images` lane (2 threads), the `local-ml` lane (1), one `workflow-<id>` thread
per run, the background loop, the shared `asyncio.to_thread` pool, and the `thumb` pool (2).

The table is part of the contract: `native.concurrency.every-native-library-has-a-row` fails a native import with no
row here. "Owning seam" is the one place allowed to import the library. Rows were read at `f4232a82ab`; where a
measurement was made the row says so.

| Library | Thread-safe? | Lock today | Risk | Owning seam |
|---|---|---|---|---|
| PDFium (pypdfium2) | No (its README); the GIL is released during calls | `PDFIUM_LOCK` (`core/pdfium_lock.py`), built #8042 | Was a crash, reproduced: 25 of 25 fresh processes unlocked, 0 of 25 locked; two threads are enough | `media/pdf_render.py` (`PdfPages`); `loaders/kreuzberg_cache.py` for `pypdfium2_raw` (a file path only) |
| PyMuPDF | Documented as not supporting threads (from memory, not re-read) | None; the GIL is held for each call, measured (two threads took 1.90 times one) | Serialised by accident; stalls the event loop for the length of a call; each site that moves to PDFium loses the accident | Its remaining call sites, frozen: nine at `f4232a82ab`, six where this file was written (#4609 moved the chapter split and book structure) |
| Kreuzberg | Holds the GIL in sync FFI (the code's own note) | Process isolation for PDFs only | The PDF worker is forked from the running engine; other formats run in-process and can stall every thread | `loaders/kreuzberg_cache.py` (child), `loaders/document_loader.py` (in-process) |
| Quartz / PyObjC | Yes as used: each call opens its own `CGPDFDocument` and context | `_PDF_RENDER_LOCK` at 3 render sites; it dedupes work | Low. No autorelease pool on long-lived lane threads: memory, not a crash; not measured | `workflows/tools/vision_base.py`, `loaders/image_loader.py`, `media/page_split.py` |
| Apple Vision | Yes as used: a fresh thread per page behind a gate | `_APPLE_VISION_GATE` | None found | `workflows/tools/vision_base.py` |
| torch (Kraken) | Inference is; Kraken's reader objects are not | Page gate, `_LOAD_LOCK`, a reader copy per page | The line finder is one object for two pages at once; not verified either way | `llm/kraken_runtime.py` |
| torch (YOLO) | Not established | `_LOCK` round load and predict | None found for threads; pickle rules above | `llm/yolo_runtime.py`, `training/yolo_local.py` |
| torch (TrOCR) | `generate` on a shared model | None; the cache is check-then-load | Low: two first pages can load the model twice | `workflows/tools/economy_htr.py`, `llm/trocr_runtime.py` |
| torch (Transformers NER) | Not established | `_TRANSFORMERS_LOAD` for the load only | Low for threads; unpinned download, above | `workflows/ner/providers.py` |
| MLX | Not established | Nothing stops Whisper running beside a loaded server | Three threads ran clean 3 times on 0.32.3; a small test, unproven either way | `llm/mlx_in_process.py`, `llm/whisper_runtime.py`, `training/mlx_landing.py` |
| onnxruntime | `run` is; `Initialize` can hold the GIL for minutes | None | Freeze, not corruption: rembg builds a session per call in the engine; the embedder's trial load at download time runs in the engine | `db/embed_process.py` (child); rembg and the download-time load are outside it today |
| spaCy | No (the code's own note) | Two different locks on one shared pipeline | A worker parked for ever inside spaCy, recorded 2026-09-18; not reproduced in 3 runs | `llm/local_models.py` (the cache), `knowledge/spacy_ner.py`, `knowledge/spacy_svo.py` |
| OpenCV | Functions are re-entrant on separate arrays | None needed | None found sharing an array across threads | `media/` |
| Pillow, pillow-heif, rawpy, PyAV | Per-object use | Per-document thumbnail lock | None found; no image object cached across threads | `media/`, `db/storage.py` |
| coremltools | Not established | `_LOAD_LOCK`, through Kraken's loader only | None found | `llm/kraken_runtime.py` |

Tesseract and libvips are not used.

- `native.concurrency.pdfium-one-call-at-a-time` [OK] — every PDFium call holds one process-wide lock inside
  `media/pdf_render.py`: the constructor and every method of `PdfPages`, `render` through to the RGB image, and
  `close`, under `PDFIUM_LOCK` (`core/pdfium_lock.py`, a plain `threading.Lock`; the async path holds the same lock
  through `hold`). No other module imports pypdfium2. Tests:
  `fichero-server/tests/unit/media/test_pdfium_is_serialised.py` (the stress test in a child process, shown red
  with the lock removed, the import guard, the async guard; 5 passed 2026-12-27). #8042 (closed).
- `native.concurrency.kreuzberg-pdfium-one-extraction-at-a-time` [GAP] — one Kreuzberg PDF extraction at a time per
  child process. Kreuzberg loads its own `libpdfium.dylib` (`loaders/kreuzberg_cache.py:109` and the placement
  step), outside the lock above; two extractions at once in one child would be the same race in that copy. Not
  verified: no crash was reproduced, and whether the two copies are one loaded image was not checked.
  Step 2.9, #8064.
- `native.concurrency.pdf-sites-go-through-pdfpages` [GAP] — a PDF site, and each site that leaves PyMuPDF, goes
  through `PdfPages` as the context expression of a `with`, never a new `import pypdfium2`: a `PdfPages` left to the
  garbage collector closes its document on whatever thread drops it, outside the lock. Step 2.10, #8677.
- `native.concurrency.render-does-not-starve-the-pool` [GAP] — PDF renders asked by routes hold a permit or run on
  their own small pool, so serialised renders do not park the shared `asyncio.to_thread` pool. Today the display
  GET renders with no permit (`api/routes/system/storage.py:340-342`). Step 2.10, #8677.
- `native.concurrency.no-fork-of-the-running-engine` [PARTIAL] — a child that does not exec is forked by the seed,
  never by the running engine. Held for the embedder with a seed (`db/embed_process.py:325-338`, #6237). [BROKEN]
  for the Kreuzberg worker (`loaders/kreuzberg_cache.py:458-483`) and the embedder's fallback with no seed
  (`db/embed_process.py:499-506`). Off in the sandboxed app, live in unsandboxed builds; no crash was reproduced.
  Step 2.9, #8064.
- `native.concurrency.one-lock-per-shared-model-object` [BROKEN] — an object that is not thread-safe has exactly
  one lock, owned where the object is cached. Today one spaCy pipeline (`llm/local_models.py:197-209`) is parsed
  under `_spacy_lock` by NER and under `_spacy_svo_lock` by SVO. Step 2.8, #8065.
- `native.concurrency.gil-holding-work-leaves-the-engine` [PARTIAL] — a call known to hold the GIL for seconds runs
  in a child process. Held for the embedder and Kreuzberg PDFs. [BROKEN] for rembg and the download-time embedder
  load (`llm/local_models.py:687-689`); [GAP] for Kreuzberg's other formats. Step 2.11, #8067.
- `native.concurrency.two-pages-share-no-mutable-model` [PARTIAL] — two pages read at once share no model object
  that keeps page state. Held for Kraken's readers (a copy per page); not verified for the line finder, one object
  for both pages (`llm/kraken_runtime.py:1505-1528`). Step 2.8, #8065.
- `native.concurrency.environment-set-before-threads` [GAP] — the engine does not change `os.environ` after
  startup. Today `formats/validation.py:214-221`, `llm/mlx_in_process.py:91` and `llm/mlx_model_store.py:841` do.
  Step 2.12, #8066.
- `native.concurrency.every-native-library-has-a-row` [GAP] — every native library the engine imports has a row in
  the table above, held by the guard below. Step 2.12, #8066.

#### The guard

One AST test over `fichero-server/src`, to be written as `test_native_calls_go_through_their_seam.py` in a new
`fichero-server/tests/unit/arch/` folder. Five parts:

a. **Import allow-list.** A table maps each native module to the files that may import it. `pypdfium2`:
   `media/pdf_render.py` only. `pypdfium2_raw`: `loaders/kreuzberg_cache.py` only. `fitz` / `pymupdf`: the sites of
   the day the guard lands, frozen; a new one fails, removing one shrinks the list. `rembg`, `onnxruntime`,
   `fastembed`: the child-process modules only, once those calls move there. `mlx`, `mlx_vlm`, `mlx_lm`,
   `mlx_whisper`, `ultralytics`, `kraken`, `spacy`, `pykeen`, `transformers`: their runtime modules. A native module
   with no row fails the test, which keeps the table above current.
b. **Locked wrapper.** In `media/pdf_render.py`, every `FunctionDef` of `PdfPages` (properties included) is
   decorated `@_locked` or has a body that takes `PDFIUM_LOCK` (`core/pdfium_lock.py`, a plain `Lock`; `__exit__`
   calls `close` outside it). Every `PdfPages(` call elsewhere is the context expression of a `with`.
c. **Loader calls.** Fail on: `torch.load` without `weights_only=True`; any `from_pretrained` or
   `transformers.pipeline` without `revision=`; `YOLO(` outside a function that also calls `_verify_pinned`;
   `from_path_binary`; `pickle.load`, `joblib.load`, `np.load(..., allow_pickle=True)`; `snapshot_download` without
   `revision=` or without an ignore list holding `*.py` (remote-job scripts listed as exceptions, as the store
   guard does).
d. **Forks.** `os.fork` and `get_context("fork")` only in `db/embed_process.py`.
e. **Environment.** `os.environ[...] =`, `.update` and `.pop` only in the startup modules.

A static test cannot prove a lock is held at run time, so two runtime tests go with it:

- The `PdfPages` stress test of #8042: a fresh subprocess per try, 4 threads behind a barrier, a PDF whose page has
  text in a font (a PDF with no font crashed 1 time in 10 unlocked, measured, which is too rare to show red). It
  is shown red with the lock removed first; in the review that took one try.
- A folder whose `config.json` names `model_file` is refused by the store, and the marker file its code would
  write is never written.

## What the person sees

The data layer has no screen of its own. The person meets it where the lines above say something is shown; this
section gathers those places and adds no rule.

- **Where it is met.** At launch and when a project window opens; in the New Project panel
  (`data.durability.local-volume`); in Settings › Snapshots (`safety.snapshot.listed-and-restored-in-settings`); in
  the Activity pane (`data.migrations.failure-is-said`, `data.backup.failure-is-said`).
- **Empty.** A project whose `vectors/` folder is empty or was deleted still lists every document; search by
  meaning says it is rebuilding (`data.store.lance-is-derived`).
- **Loading.** While projects open the app names the one it is opening (`sharing.launch.opens-few-at-a-time`);
  while a re-embed runs search keeps answering from the old vectors (`data.lance.rebuild-keeps-search`).
- **Error.** Each of these is said in words that name the file and what was kept: a WAL set aside
  (`data.recovery.unreplayable-wal-is-set-aside`), a database that cannot open
  (`data.recovery.failure-is-not-swallowed`), a project that cannot open, with its newest snapshot offered
  (`data.recovery.project-says-what-to-do`), a newer format (`data.migrations.format-number`), a synced or network
  folder (`data.durability.local-volume`), an engine stopped after repeated deaths
  (`data.recovery.crash-loop-is-seen`). A notice that asks the person to act is an alert on the window, per the
  spec template; a set-aside WAL is an alert and an Activity note (owner 2026-12-27).
- **Acceptance.** No launch ends in a window that neither shows the person's projects nor says what is wrong and
  what was kept. The Click-around leg of the test matrix holds it once the Step 4.20 screen exists.

## Lines elsewhere this spec supersedes or must agree with

Each row is a note. The original line stays where it is, with its tag, until its owner changes it.

| Line | File | Note |
|---|---|---|
| `foundations.db.wal-replay` [OK] | `architecture/foundations.md:30` | Its [OK] is too wide: unique indexes are not repaired after a replay. `data.durability.committed-survives-a-kill` states the narrower truth |
| `foundations.db.tree-sound` [OK] | `architecture/foundations.md:29` | Kept as it is |
| `foundations.db.nightly` [PARTIAL] | `architecture/foundations.md:31` | The kill matrix (`data.durability.kill-matrix`) joins the same nightly; the `nightly` pytest marker exists (`pyproject.toml`), the job that runs it is not built |
| `source.store.saved-is-found-after-a-crash` [OK] | `source/source-model.md:1568` | Must agree; same test. Too wide in the same way: true for plain indexes, not for unique ones |
| `source.store.one-managed-database` [PARTIAL] | `source/source-model.md:1569` | Same rule; `data.store.one-managed-database` lists the remaining exceptions |
| `source.store.close-waits-then-closes-everything` [OK] | `source/source-model.md:1610` | Same line under a `data.` id |
| `engine.auto-respawn-bounded-backoff` [OK] | `harness/engine-startup-lifecycle.md:77` | Its [OK] is too wide: it says the engine "is restarted up to 5 times" and the alert shows "when the attempts are spent"; on 2026-12-17 an engine that died every 74 s was restarted without end. `data.recovery.crash-loop-is-seen` states the property #8043 asks for |
| `engine.launch.health-answers-before-the-rest` [OK] | `harness/engine-startup-lifecycle.md:88` | Must agree: health answers before the shared database is open, so it can name a failed open (`data.recovery.failure-is-not-swallowed`) |
| `engine.health.answers-fast-under-load` [OK] | `harness/engine-startup-lifecycle.md:92` | Must agree: health never waits on a database, also when the app database cannot open |
| `engine.app-database-made-once-at-start` [OK] | `harness/engine-startup-lifecycle.md:89` | Same; `data.recovery.failure-is-not-swallowed` belongs beside it: made once, and a failure to make it is said |
| `safety.snapshot.*`, `safety.net.restore-stops-the-workers-first` | `safety/undo-trash-rollback.md:145-153` | Kept there; `data.backup.*`, `data.recovery.restore-*`, `data.cross-store.snapshot-is-one-moment` and `data.cross-store.restore-is-atomic` add to them |
| `runtime.torch.exits-cleanly` [PARTIAL] | `ai/local-runtimes.md:363` | Must agree: the fast exit closes every database first (`core/fast_exit.py:19-29`) |
| `runtime.models-in-the-store` [OK] | `ai/local-runtimes.md:255` | Its [OK] misses rembg's download outside the store; see `data.models.every-download-in-the-store` |
| `sharing.launch.opens-few-at-a-time` [OK] | `source/sharing-two-macs.md:848` | Must agree with `data.memory.*` |
| (whole files) | `source/libraries-and-registry.md`, `transport/library-sharing.md` | To be read against `data.store.package-layout` and the open question on roles keyed by path |

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | the quit and restart waits | `fichero/Tests/Unit/general/Services/…` |
| Availability (Swift) | n | | |
| Backend (pytest) | y | every `data.*` and `native.concurrency.*` line above | `fichero-server/tests/unit/db/…`, `…/unit/arch/…`, `…/unit/llm/…` |
| MCP | n | | |
| CLI | n | | |
| Click-around (XCUITest, Mac) | y | a set-aside WAL and a broken project are shown as an alert | `fichero/Tests/UI/…` |
| iPhone / iPad | n | | |
| Load | y | the kill matrix on a 100k-page fixture; open time after recovery; a search at 200k vectors | `fichero-server/tests/perf/…` |

## Read, not run

The reviews changed nothing and ran no Fichero test. A claim above is measured only where its line says
"measured" or "reproduced"; the rest was read from the code. In particular:

- Database: which ALTER is in a damaged WAL in the field; whether any library has a hand-made table with a
  non-constant default; the transaction lines (`data.concurrency.transaction-is-all-or-nothing` read from the code,
  `transaction-always-ends` shown on a copy of the control flow); what an old connection left open across a
  restore does; that restore fails on an unreadable file; whether DuckDB uses `F_FULLFSYNC` on macOS; whether a
  caller revokes a deleted user's `clients` rows; whether roles are keyed by path in practice. DuckDB 2.0.1 was
  tested with the repro scripts only. The first ALTER table was measured on DuckDB 1.5.5, and the real-schema
  reproduction on 1.5.6, 1.5.5, 1.4.4 and 1.3.2; moving the WAL aside by hand re-arms the trap. DuckDB's
  documented guidance is cited from memory. The app's restart budget
  for an engine that dies after it was ready was read two ways by the reviews; the spec's reviewer read it at
  integration as more than 5 crashes in 60 s.
- LanceDB: the reproductions use raw lancedb with the code's call sequence, not `fichero_server`. Which call failed
  in the two-writer test; how often a write straddles a swap in a real model change; the `create_table` race
  between the swap's two renames; the stale embedded-ids cache; whether an interrupted page embed is queued again at
  the next start; whether a completed snapshot copy can be torn (none was in 45 good copies); anything on a
  cloud-synced folder; undo of entity and claim deletes; `vector_swap.recover` and its tests (read only).
- Models and native libraries: no crash or freeze was reproduced for the fork, spaCy, rembg, download-time load,
  environment or Kraken line-finder findings. The spaCy race and MLX from several threads ran clean 3 times each,
  which does not show either is safe. PyMuPDF's documented position on threads is from memory; its GIL measurement
  is real. The YOLO training base was not run end to end. Whether the sandboxed app can reach the Kreuzberg fork,
  and whether Kreuzberg's linked PDFium and pypdfium2's are one loaded image, were not checked
  (`native.concurrency.kreuzberg-pdfium-one-extraction-at-a-time` is the line for it). The review's venv
  had a different ultralytics patch version from the pin.
- This file: the tags follow the reviews at `f4232a82ab`. The [OK] lines cite tests that exist; this file's writer
  did not run them; the spec's reviewer ran them (99 passed). `data.cross-store.search-never-shows-a-ghost` and
  three measured LanceDB lines are [PARTIAL] here because no test holding them was found;
  `data.store.one-process` and `data.backup.proved-by-reading-back` are [PARTIAL] because the tests named on
  their lines hold only part of them.
- Pre-build check, 2026-12-27 (integration `371103e10b`): the manager read the code for the closed and the open steps and
  ran `test_kill_matrix.py`, `test_upgrade_launch_gate_8049.py`, `test_volume_kind.py`,
  `test_mcp_secrets_are_not_stored.py` (43 passed, 6 xfailed) and `test_pdfium_is_serialised.py` (5 passed). The Swift tests
  were found, not run. The open steps' defects were read from the code as the review had them, not re-measured.

## Decisions

Rulings on this spec, each beside the behaviour it rules on. The manager ruled the engineering ones on 2026-12-27 after
reading the code (`Decided (manager 2026-12-27)`); the owner's four product questions were ruled on 2026-12-27 and are under Open questions.

- Decided (manager 2026-12-27), P1 (`data.recovery.unreplayable-wal-is-set-aside`): a WAL that cannot be replayed is set
  aside, never deleted. Built and tested (`test_wal_poison_recovery.py`); deleting it would destroy the only copy of the
  writes since the last checkpoint. The loss that remains (those writes are not in the database) is the loss the engine
  already said it would take rather than not start.
- Decided (manager 2026-12-27), P2 (`data.migrations.format-number`): every database carries a format number and the
  writer's version, and an engine that meets a newer number refuses to open it and says which version is needed. Reason:
  an old engine writing into a newer layout is the one way to corrupt a file silently. Whether that refusal is acceptable
  to people with two Macs on different versions is the owner's question 1.
- Decided (manager 2026-12-27), P3 (`data.migrations.failure-is-said`): a failed migration marked required refuses the
  open, naming the migration; any other raises an Activity note and the open goes on. Reason: the engine cannot serve
  queries against a schema it needs and lacks, and a refused open touches no data.
- Decided (manager 2026-12-27), P4 (`data.backup.app-database`): `app.duckdb` is backed up at each clean start, the
  newest 3 kept. Built and tested (`test_app_db_backup.py`).
- Decided (manager 2026-12-27), P5 (`data.cross-store.write-order`): a save commits to DuckDB first and writes its vector
  after; a delete removes the vectors first and the rows after; a sweep reconciles what a kill leaves between. Reason: the
  code and the LanceDB review agree, and a row with no vector heals while a vector with no row is only an orphan.
- Decided (manager 2026-12-27), P6 (`data.durability.kill-matrix`): a release does not ship unless the kill matrix and
  the upgrade-launch gate are green on the bundled DuckDB. `release-all.sh` already runs the gate before Publish
  (`release.upgrade-launch`); the matrix joins the daily checks. Reason: it is the gate that would have caught both
  crashes of 2026-12-17.
- Decided (manager 2026-12-27), P7 (`data.migrations.new-files-open-in-the-last-release`): DuckDB 2.x is adopted only
  when Step 4.2 (a manager qualification) shows the matrix, the full suite, the perf ratchet and an old-app-opens-new-file test green on it, and it
  ships with the storage version pinned to the previous release's (Step 4.11). Reason: the pin lets last release open
  this release's files, which makes a rollback safe. The pin and the dependency bump land in one commit (Step 4.11), so no
  build between them creates a file on 2.x without it; Step 4.2 is a qualification in a scratch environment and changes no
  file in the tree.
- Decided (manager 2026-12-27), the app database stays on DuckDB. The open question "does it move to SQLite" is closed:
  no failure left on the list needs it that the fixes above do not cover, and the move is a rewrite of `db/app.py` plus a
  data migration of every person's accounts and devices. Revisit after Step 4.2 only if 2.x shows a new failure the matrix
  cannot hold.
- Decided (manager 2026-12-27), `data.migrations.only-at-open` is retired. A migration that reruns after a reconnect or
  at first use is harmless when it is idempotent (`data.migrations.idempotent`) and goes through `alter_table`
  (`data.durability.alter-through-one-door`, with its second guard, Step 1.6). Forcing every ALTER into the open would
  mean moving `sync_folder` and `jobs` columns into a schema pass that runs for every project at every open.
- Decided (manager 2026-12-27), `data.durability.quit-budget`: a quit gives the engine 5 s and any restart gives it the
  30 s `TerminationDeadlinePolicy.restart`. The engine's own quit bound is 3 s, so 2 s could not hold it; a quit returns the
  moment the engine exits, so the person sees 5 s only when a checkpoint is slow. #8054's wish (the menu restart on the
  30 s policy) is the restart half.
- Decided (manager 2026-12-27), `data.recovery.crash-loop-is-seen`: the guard stops the engine after more than 3
  restarts within 600 s (`crashLoopMaxRestarts` 3, `crashLoopWindow` 600), and a clean restart resets the count. An
  engine that dies every 74 s makes a fourth crash in 5 minutes and is stopped; one crash an hour never reaches 4 in
  10 minutes.
- Decided (manager 2026-12-27), `data.concurrency.app-database-steps-are-atomic`: `delete_user` stays children first and
  the user last, in separate commits, because DuckDB's foreign-key check refuses one transaction; a kill leaves fewer
  credentials, never lost rows, and the delete is repeated. Reason: stated in its docstring, tested for the rows that
  matter.
- Decided (manager 2026-12-27), Swift tests for `data.durability.app-database-wal-is-short`, `data.backup.app-database`
  and `data.backup.before-a-migration` are not owed: the behaviours are engine-only and held by pytest.
- Decided (manager 2026-12-27), Step 2.10 and Step 2.12 are two issues: #8066 keeps the guard (2.12), the new #8677 is
  2.10. Step 4.3 is split from #8080 as #8678.

## Open questions

None open. The owner ruled the four on 2026-12-27:

1. Decided (owner 2026-12-27): a newer format refuses an older app, in words, and the older app never writes to it (`data.migrations.format-number`, Steps 4.1, 4.21 and 4.23).
2. Decided (owner 2026-12-27): a set-aside WAL shows one alert on the window at launch, naming the file and the backup, and an Activity note too (`data.recovery.unreplayable-wal-is-set-aside`, Step 1.14).
3. Decided (owner 2026-12-27): a project in a cloud-synced folder is refused, not only warned about (`data.durability.local-volume`, now [PARTIAL]; #8696, Steps 4.13 and 4.15). A network volume keeps the warning.
4. Decided (owner 2026-12-27): people's roles are keyed by the library's UUID, with a migration copying the path rows across and the path kept as a hint (`data.roles.keyed-by-library-id`, #8697, Steps 4.12 and 4.14); a library whose rows are not yet copied keeps its path-keyed roles and never makes its next opener the owner.

## Plan steps

Steps 1.1, 1.2, 1.4, 1.5, 1.7, 1.11, 3.6 and 4.6 are built and their issues are closed; their tests are on their
behaviours above. The steps below are the open work. Wave N is the Step N.x entries; wave N+1 starts when wave N has
landed, and no step names a step of a later wave. Where two steps in a wave name the same file, the later one says
`After:`. All paths are under `fichero-server/src/fichero_server/` for `src:`, `fichero-server/tests/unit/` for `tests:`.

- **Size ratchet.** `scripts/check_python_file_size_ratchet.py` holds every module over 1,500 lines to its exact length
  (`db/__init__.py`, `db/app.py`, `db/embeddings.py`, `api/main.py`, `llm/kraken_runtime.py`): it may not grow, and a
  shorter file fails until its integer is lowered. So new code for a step goes in a new module beside the file
  (`vector_lock.py`, `format_number.py`, `reconcile_vectors.py` in `db/`), a baselined module only loses lines, and the
  step lowers its integer in `scripts/check_python_file_size_ratchet_baseline.json`.
- **Function names, not lines.** The line numbers in the behaviours above are from `f4232a82ab` and have drifted; a step
  names the function (`compact_vectors`, `delete_embedding`, `_cascade_delete_kg_rows`), and a worker finds it by name.
- **Order against `harness/code-organization.md` (milestone 02, #8680).** That milestone moves and splits files this one
  repairs, and its FicheroCore stages are built first. Its Stage 6 steps 6.5, 6.8, 6.10 and 6.13, and its Step 2.7 for
  `db/app.py`, `db/embeddings.py` and `llm/kraken_runtime.py`, start only when waves 1 to 3 here have landed. Its Step 4.1
  moves `TerminationDeadlinePolicy` into the core package after Step 1.10 here; its Step 0.6 lands before Step 1.3 here;
  its Step 2.2 moves `startup_warnings.py` and `sync_folder.py` only after Steps 1.14 and 4.13 here. A data-layer AST
  guard that named a split file by path is re-pointed in the same batch and shown red on a violation planted in a new module.

#### Step 1.3 — an engine that dies again and again is stopped and its reason shown (#8043)
- Behaviours: `data.recovery.crash-loop-is-seen`
- Files: `fichero/fichero-core/Sources/FicheroCore/EngineProcess/EngineCrashLoopGuard.swift` (the window, the limit and the decision), `fichero/fichero/Services/Engine/EngineProcessControl.swift` (the stopForRestart reset), `fichero/fichero/Services/EmbeddedBackendService.swift`, `fichero/fichero/Services/EngineLifecycleController.swift`, `fichero/Tests/Unit/general/App/BackendDropAutoRestartTests.swift`, `docs/contributor_manual/harness/engine-startup-lifecycle.md` (the restart paragraph)
- After: code-organization Step 0.6, #8548
- Done when: testAnEngineDyingEvery74SecondsTripsTheGuard, testOneCrashAnHourNeverTripsTheGuard, testACleanRestartResetsTheCount (limit 3 in 600 s), testARestartAskedByThePersonAnUpdateOrTheMenuIsNotACrash, testTheSupervisedRestartStopKeepsTheCrashCount (all in `BackendDropAutoRestartTests.swift`)

#### Step 1.6 — the second ALTER guard (#8673)
- Behaviours: `data.durability.alter-through-one-door`
- Files: `test_alter_through_one_door.py` (in `fichero-server/tests/unit/db/`), `src: core/duckdb_session.py`
- Done when: test_every_project_table_with_a_non_constant_default_is_altered_only_through_the_helper (red on an ALTER outside the door); the string-scan test `test_no_alter_table_string_sits_in_src_outside_the_helper` exists already and is not rewritten

#### Step 1.8 — transactions end whole (#8055)
- Behaviours: `data.concurrency.transaction-is-all-or-nothing`, `data.concurrency.transaction-always-ends`
- Files: `src: transaction.py` (in `db/`) (new), `src: db/__init__.py` (call sites only; integer lowered in `scripts/check_python_file_size_ratchet_baseline.json`), `test_transaction_ends_whole.py` (in `fichero-server/tests/unit/db/`)
- Done when: test_a_reconnect_after_the_second_of_four_writes_commits_none_of_them, test_a_keyboard_interrupt_in_the_body_rolls_back_and_releases_the_gate

#### Step 1.9 — the account audit row and its anchor survive a kill (#8674)
- Behaviours: `data.concurrency.app-database-steps-are-atomic`
- Files: `src: db/app.py` (lines removed only; integer lowered in `scripts/check_python_file_size_ratchet_baseline.json`), `src: actions/audit_chain.py`, `test_app_db_account_audit_survives_a_kill.py` (in `fichero-server/tests/unit/db/`)
- Done when: test_a_kill_between_the_audit_row_and_its_anchor_leaves_a_chain_that_verifies

#### Step 1.10 — quit checkpoints first, and the waits are long enough (#8054)
- Behaviours: `data.durability.quit-checkpoints-first`, `data.durability.quit-budget`
- Files: `src: api/main.py` (lines removed only), `src: db/manager.py`, `fichero/fichero/Services/TerminationDeadlinePolicy.swift`, `fichero/fichero/Services/Engine/EngineProcessControl.swift`, `fichero/fichero/Services/EmbeddedBackendService.swift`, `fichero/Tests/Unit/general/Services/TerminationDeadlineTests.swift`, `test_quit_checkpoints_first.py` (in `fichero-server/tests/unit/api/`)
- After: Step 1.3, #8043
- Done when: TerminationDeadlineTests: testQuitWaitsFiveSeconds, testMenuRestartUsesTheThirtySecondPolicy; test_quit_checkpoints_first.py::test_a_killed_engine_leaves_no_wal_after_a_slow_quit

#### Step 1.12 — the kill matrix runs its six xfail cases, and runs before every release (#8675)
- Behaviours: `data.durability.kill-matrix`
- Files: `test_kill_matrix.py` (in `fichero-server/tests/unit/db/`), `harness.toml` (`daily_tests`), `scripts/release-all.sh`, `test_release_all_runs_the_kill_matrix.py` (in `fichero-server/tests/unit/scripts/`)
- Done when: test_kill_matrix.py passes for sessions, mcp_servers and invites with no xfail left; test_release_all_runs_the_kill_matrix (the release script runs `pytest -m 'slow or nightly' test_kill_matrix.py` before Publish and stops on red; the matrix is named in `daily_tests`)

#### Step 1.13 — the built-engine gate adds a PDF backlog, concurrent requests and the same-pid check (#8676)
- Behaviours: `data.durability.release-gate-runs-the-built-engine`
- Files: `fichero-server/scripts/upgrade_launch_gate.py`, `test_upgrade_launch_gate_8049.py` (in `fichero-server/tests/unit/scripts/`), `fichero-server/tests/fixtures/upgrade_launch/`
- Done when: test_a_kill_under_a_pdf_backlog_with_concurrent_requests_keeps_the_same_pid_alive, test_a_new_crash_report_fails_the_gate

#### Step 1.14 — a set-aside WAL is shown (owner 2026-12-27)
- Behaviours: `data.recovery.unreplayable-wal-is-set-aside`
- Files: `src: startup_warnings.py` (one Activity note, written once per file), `SetAsideWalAlert.swift` (in `fichero/fichero/App/`) (new, the launch alert), `SetAsideWalAlertTests.swift` (in `fichero/Tests/Unit/general/App/`), `scripts/add-swift-file.rb` (run for the two new Swift files), `test_set_aside_wal_activity_note.py` (in `fichero-server/tests/unit/api/`)
- Done when: SetAsideWalAlertTests: testASetAsideWalShowsOneAlertNamingTheFileAndTheBackup, testTheAlertIsShownOncePerSetAsideFile; test_a_set_aside_wal_notes_activity_once (the engine side)

#### Step 2.1 — one vector lock per package, a retry on conflict (#8058)
- Behaviours: `data.lance.one-writer-lock-per-package`, `data.lance.retry-on-conflict`
- Files: `src: vector_lock.py` (in `db/`) (new; the lock at every write site: `delete_embedding`, `entity_vectors.remove`, `_delete_artifact_embedding_rows`, the migration sweep), `src: db/__init__.py` and `src: db/embeddings.py` (call sites only; integers lowered in `scripts/check_python_file_size_ratchet_baseline.json`), `src: knowledge/entity_vectors.py`, `test_one_vector_lock_per_package.py` (in `fichero-server/tests/unit/db/`)
- After: Step 1.8, #8055
- Done when: test_one_vector_lock_per_package.py (two Database objects, 835 writes, none fails), test_a_conflicted_compaction_is_retried (68 of 701 failed before)

#### Step 2.13 — a swap excludes writers, and index builds do not fail writes (#8058)
- Behaviours: `data.lance.swap-excludes-writers`, `data.lance.index-builds-do-not-fail-writes`
- Files: `src: db/vector_swap.py`, `src: db/embeddings.py` (the swap and the float16 retype; lines removed only, integer lowered in `scripts/check_python_file_size_ratchet_baseline.json`), `test_vector_swap_excludes_writers.py` (in `fichero-server/tests/unit/db/`)
- After: Step 2.1, #8058
- Done when: test_vector_swap_is_crash_safe_6122.py, test_an_append_on_a_handle_opened_before_the_swap_does_not_corrupt_the_new_table, test_the_float16_retype_does_not_fail_an_append_from_another_handle

#### Step 2.2 — a replace is one Lance commit, and no prune without a grace (#8057)
- Behaviours: `data.lance.replace-is-one-commit`, `data.lance.no-zero-grace-cleanup`
- Files: `src: vector_replace.py` (in `db/`) (new), `src: db/__init__.py` and `src: db/embeddings.py` (call sites; integers lowered), `src: knowledge/entity_vectors.py`, `test_vector_replace_is_one_commit.py` (in `fichero-server/tests/unit/db/`)
- After: Step 2.1, Step 2.13, #8058
- Done when: test_a_kill_during_a_replace_never_leaves_a_document_without_vectors, test_a_reader_holding_a_handle_survives_a_replace

#### Step 2.6 — a same-model rebuild keeps search (#8062)
- Behaviours: `data.lance.rebuild-keeps-search`, `data.lance.schema-evolves-in-place`
- Files: `src: db/embeddings.py` (the rebuild; lines removed or moved to `src: db/vector_swap.py`; integer lowered), `test_vector_rebuild.py` (in `fichero-server/tests/unit/db/`)
- After: Step 2.2, #8057
- Done when: test_a_same_model_rebuild_swaps_and_a_kill_during_it_keeps_search, test_a_dropped_schema_field_is_said_not_silent

#### Step 2.17 — compaction by fragments; no whole-column read per search (#8063)
- Behaviours: `data.lance.compaction-by-fragments`, `data.lance.no-full-scan-per-search`
- Files: `src: vector_maintenance.py` (in `db/`) (new; `compact_vectors` and the fragment-count trigger move here), `src: db/__init__.py` and `src: db/embeddings.py` (integers lowered), `test_vector_maintenance.py` (in `fichero-server/tests/unit/db/`)
- After: Step 2.6, #8062
- Done when: test_compaction_follows_the_fragment_count, test_a_search_reads_no_whole_column

#### Step 2.3 — orphan vectors are swept and missing vectors queued (#8059)
- Behaviours: `data.cross-store.orphan-vectors-are-swept`, `data.cross-store.missing-vectors-heal`
- Files: `src: reconcile_vectors.py` (in `db/`) (new), `src: workflows/task_workers.py` (the `vector_repair` task), `test_cross_store_reconcile.py` (in `fichero-server/tests/unit/db/`)
- After: Step 2.17, #8063
- Done when: test_cross_store_reconcile.py (orphans removed and counted, missing queued after a kill)

#### Step 2.14 — a delete removes vectors first, and a claim delete removes its embeddings (#8059)
- Behaviours: `data.cross-store.write-order`
- Files: `src: api/routes/document/documents.py` (`_cascade_delete_kg_rows` and the page-delete order), `test_cross_store_write_order.py` (in `fichero-server/tests/unit/db/`)
- After: Step 2.3, #8059
- Done when: test_a_rolled_back_transaction_leaves_no_vector, test_a_claim_delete_deletes_from_kg_claim_embeddings

#### Step 2.15 — undoing a delete makes the page searchable again (#8059)
- Behaviours: `data.cross-store.undo-restores-search`
- Files: `src: reconcile_vectors.py` (in `db/`), `src: api/routes/document/documents.py` (the undo path), `test_cross_store_undo.py` (in `fichero-server/tests/unit/db/`)
- After: Step 2.14, #8059
- Done when: test_undo_of_a_hard_delete_is_searchable_by_meaning

#### Step 2.16 — a search shows no ghost entity or claim (#8059)
- Behaviours: `data.cross-store.search-never-shows-a-ghost`
- Files: `src: workflows/tools/_entity_writer.py` (the nearest-entity proposal), `src: api/routes/entity/entities.py`, `test_cross_store_no_ghost_hit.py` (in `fichero-server/tests/unit/db/`)
- After: Step 2.15, #8059
- Done when: test_a_nearest_entity_proposal_never_names_a_deleted_entity, test_a_search_hit_is_shown_only_when_its_row_exists

#### Step 2.4 — a snapshot is one moment and holds `embedding.json` (#8060)
- Behaviours: `data.cross-store.snapshot-is-one-moment`
- Files: `src: db/storage_snapshots.py`, `src: db/manager.py`, `test_storage_snapshots.py` (in `fichero-server/tests/unit/db/`)
- After: Step 2.1, #8058
- Done when: test_storage_snapshots.py::test_a_snapshot_under_write_load_copies_vectors_under_the_package_lock, test_a_snapshot_holds_embedding_json

#### Step 2.5 — a restore cut short is finished or undone at the next open (#8061)
- Behaviours: `data.cross-store.restore-is-atomic`
- Files: `src: db/storage_snapshots.py`, `src: db/vector_swap.py`, `src: db/manager.py`, `test_restore_is_atomic.py` (in `fichero-server/tests/unit/db/`)
- After: Step 2.4, Step 2.6, #8060, #8062
- Done when: test_a_restore_killed_between_each_rename_is_finished_or_undone_at_the_next_open

#### Step 2.7 — tests for what is built and held by none (#8093)
- Behaviours: `data.store.duckdb-is-truth`, `data.store.lance-is-derived`, `data.lance.one-engine-process`, `data.lance.survives-kill`, `data.lance.filters-are-escaped`
- Files: `test_vectors_are_derived.py` (in `fichero-server/tests/unit/db/`), `test_lance_filters_are_escaped.py` (in `fichero-server/tests/unit/db/`)
- Done when: test_deleting_vectors_leaves_every_document_reading_and_statement_intact, test_a_kill_at_any_point_leaves_every_table_readable, test_six_hostile_values_match_and_delete_nothing (written first in wave 2, for behaviour that is built today, so Steps 2.1 and 2.2 are checked against it)

#### Step 2.8 — one lock for a shared model object (#8065)
- Behaviours: `native.concurrency.one-lock-per-shared-model-object`, `native.concurrency.two-pages-share-no-mutable-model`
- Files: `src: llm/local_models.py`, `src: knowledge/spacy_ner.py`, `src: knowledge/spacy_svo.py`, `src: llm/kraken_runtime.py` (lines removed only; integer lowered), `test_spacy_has_one_lock.py` (in `fichero-server/tests/unit/knowledge/`)
- Done when: test_spacy_has_one_lock.py (NER and SVO take the same lock); the line finder is first checked for state shared between pages (the behaviour is "not verified either way"): a lock is added if it shares, a copy per page only if a lock is not enough, test_the_line_finder_shares_no_mutable_state_between_pages

#### Step 2.9 — the running engine does not fork itself (#8064)
- Behaviours: `native.concurrency.no-fork-of-the-running-engine`, `native.concurrency.kreuzberg-pdfium-one-extraction-at-a-time`
- Files: `src: loaders/kreuzberg_cache.py`, `src: db/embed_process.py`, `test_kreuzberg_worker_is_forked_by_the_seed.py` (in `fichero-server/tests/unit/loaders/`)
- Done when: test_kreuzberg_worker_is_forked_by_the_seed.py, test_the_embedder_without_a_seed_does_not_fork_the_engine; the one-extraction-at-a-time behaviour is "not verified", so a test for it is added or it is marked verification-only here

#### Step 2.10 — PDF sites go through `PdfPages`, and renders do not starve the pool (#8677)
- Behaviours: `native.concurrency.pdf-sites-go-through-pdfpages`, `native.concurrency.render-does-not-starve-the-pool`
- Files: `src: media/pdf_render.py`, `src: api/routes/system/storage.py`, `test_native_calls_go_through_their_seam.py` (in `fichero-server/tests/unit/arch/`) (part b)
- Done when: test_every_pdfpages_call_is_the_context_expression_of_a_with, test_a_display_get_holds_a_render_permit

#### Step 2.11 — GIL-holding model work leaves the engine; rembg's model lives in the store (#8067)
- Behaviours: `native.concurrency.gil-holding-work-leaves-the-engine`, `data.models.every-download-in-the-store`
- Files: `src: media/image_ops.py`, `src: llm/local_models.py`, `src: db/embed_process.py`, `test_rembg_model_is_in_the_store.py` (in `fichero-server/tests/unit/media/`)
- After: Step 2.8, Step 2.9, #8065, #8064
- Done when: test_rembg_model_is_in_the_store.py, test_the_download_time_embedder_load_runs_in_the_child

#### Step 2.12 — the native-seam guard and the environment (#8066)
- Behaviours: `native.concurrency.every-native-library-has-a-row`, `native.concurrency.environment-set-before-threads`
- Files: `test_native_calls_go_through_their_seam.py` (in `fichero-server/tests/unit/arch/`) (parts a, d and e), `src: formats/validation.py`, `src: llm/mlx_in_process.py`, `src: llm/mlx_model_store.py`
- After: Step 2.9, Step 2.10, Step 2.11, #8064, #8677, #8067
- Done when: test_native_calls_go_through_their_seam.py (red on a synthetic violation for each rule; allow-lists only shrink)

#### Step 3.1 — nothing in a model folder is executed (#8068)
- Behaviours: `data.models.no-code-from-a-model-folder`, `data.models.project-models-need-this-macs-record`
- Files: `src: llm/mlx_in_process.py`, `src: llm/mlx_model_store.py`, `src: training/project_models.py`, `src: training/mlx_landing.py`, `src: recipes/discovery.py`, `test_model_file_folder_is_refused.py` (in `fichero-server/tests/unit/llm/`)
- After: Step 2.12, #8066
- Done when: test_model_file_folder_is_refused.py (the marker its code would write is never written), test_mlx_downloads_never_fetch_py_files

#### Step 3.2 — YOLO training checks its base and its resume file (#8069)
- Behaviours: `data.models.pickle-only-when-hash-matches`
- Files: `src: training/yolo_local.py`, `src: llm/yolo_runtime.py`, `test_yolo_training_base_is_verified.py` (in `fichero-server/tests/unit/training/`)
- Done when: test_yolo_training_base_is_verified.py (an unpinned base and a resume checkpoint are refused)

#### Step 3.3 — every Hub load is pinned and safetensors (#8073)
- Behaviours: `data.models.hub-loads-are-pinned-and-safetensors`
- Files: `src: workflows/ner/providers.py`, `src: llm/local_models.py`, `src: llm/mlx_model_store.py`, `src: recipes/discovery.py`, `test_native_calls_go_through_their_seam.py` (in `fichero-server/tests/unit/arch/`) (part c)
- After: Step 3.1, Step 3.2, Step 2.12, #8068, #8069, #8066
- Done when: test_native_calls_go_through_their_seam.py part c (red on a `from_pretrained` without `revision=` and on `YOLO(` outside a function that also calls `_verify_pinned`)

#### Step 3.4 — a PyKEEN model loads back without a pickle (#8074)
- Behaviours: `data.models.saved-models-load-back`
- Files: `src: knowledge/pykeen_predictor.py`, `test_pykeen_round_trip.py` (in `fichero-server/tests/unit/knowledge/`), `test_native_calls_go_through_their_seam.py` (in `fichero-server/tests/unit/arch/`) (allow-list entry removed)
- After: Step 3.3, #8073
- Done when: test_pykeen_round_trip.py (a saved model predicts after loading, no `from_path_binary`)

#### Step 3.5 — the files and the SQL (#8072)
- Behaviours: `data.security.owner-only-files`, `data.security.no-network-from-sql`, `data.security.values-are-parameters`, `data.security.paths-are-the-engines`, `data.security.a-received-project-is-rebuilt`
- Files: `src: db/__init__.py` (lines removed only), `src: db/app.py` (lines removed only), `src: core/duckdb_session.py`, `src: transfer/remote.py`, `test_data_layer_security.py` (in `fichero-server/tests/unit/db/`)
- After: Step 1.9, Step 2.2, #8674, #8057
- Done when: test_data_layer_security.py (0600 files, 0700 folder, extensions never autoload, an AST allow-list of interpolated SQL)

#### Step 4.1 — a newer format is refused and never written (#8075)
- Behaviours: `data.migrations.format-number`, `data.backup.project-before-a-format-change`
- Files: `src: format_number.py` (in `db/`) (new; the format row and the refusal), `src: core/duckdb_session.py` (the check runs before `connect_utc` opens read-write), `src: app_backup.py` (in `db/`) (the app database), `test_format_number.py` (in `fichero-server/tests/unit/db/`)
- After: Step 3.5, #8072
- Done when: test_format_number.py::test_a_newer_format_leaves_the_file_and_its_wal_byte_identical, test_a_newer_format_is_refused_in_words_naming_the_needed_version, test_a_format_raising_open_writes_a_snapshot_first

#### Step 4.21 — a failed required migration refuses the open (#8076)
- Behaviours: `data.migrations.failure-is-said`
- Files: `src: db/migrations/schema.py`, `test_failed_required_migration_refuses_the_open.py` (in `fichero-server/tests/unit/db/`)
- After: Step 4.1, #8075
- Done when: test_a_failed_required_migration_refuses_the_open (naming the migration), test_a_failed_optional_migration_raises_an_activity_note_and_the_open_goes_on

#### Step 4.22 — the app database's setup is atomic, and an open twice changes nothing
- Behaviours: `data.migrations.atomic`, `data.migrations.idempotent`
- Files: `src: app_setup.py` (in `db/`) (new; the setup of `db/app.py` moves here and runs in transactions), `src: db/app.py` (lines removed only; integer lowered in `scripts/check_python_file_size_ratchet_baseline.json`), `test_open_twice_changes_nothing.py` (in `fichero-server/tests/unit/db/`)
- After: Step 4.21, #8076
- Done when: test_open_twice_changes_nothing.py (every database kind: the schema and the statement log are equal after the second open), test_a_failure_in_the_app_database_setup_leaves_the_schema_as_it_was

#### Step 4.23 — the app says a newer format or a refused open (owner 2026-12-27)
- Behaviours: `data.migrations.format-number`
- Files: `DatabaseRefusalAlert.swift` (in `fichero/fichero/App/`) (new), `DatabaseRefusalAlertTests.swift` (in `fichero/Tests/Unit/general/App/`), `scripts/add-swift-file.rb` (run for the two new files)
- After: Step 4.21, #8076
- Done when: DatabaseRefusalAlertTests: testANewerFormatAlertNamesTheFileAndTheVersionNeeded, testARefusedOpenAlertSaysNothingWasWritten

#### Step 4.2 — qualify DuckDB 2.x (#8077)
- Behaviours: `data.migrations.new-files-open-in-the-last-release`
- Files: none in the tree: a scratch environment with DuckDB 2.x (the dependency pin in `fichero-server/pyproject.toml` is not changed), the results recorded on #8077
- Done when: manager-run: test_kill_matrix.py, the full suite, the perf ratchet and a soak run pass on DuckDB 2.x in the scratch environment, and an old-app-opens-new-file result is recorded on #8077; nothing lands

#### Step 4.5 — the connect-path and managed-database guards, with a frozen list (#8081)
- Behaviours: `data.store.one-connect-path`, `data.store.one-managed-database`
- Files: `test_one_connect_path.py` (in `fichero-server/tests/unit/db/`), `src: db/manager.py` (the frozen allow-list)
- Done when: test_one_connect_path.py (no `Database(` outside `db/manager.py` beyond the frozen list, no `from duckdb import connect`; a new site fails and removing one shrinks the list)

#### Step 4.16 — merge, snapshot and transfer go through `database_for_file` (#8056)
- Behaviours: `data.store.one-managed-database`
- Files: `src: api/routes/library/registry.py`, `src: importers/project_merge.py`, `src: transfer/remote.py`, `src: db/storage_snapshots.py`, `src: workflows/cache.py`, `src: workflows/workflow_store.py`, `src: db/embeddings.py` (lines removed only)
- After: Step 4.5, #8081
- Done when: test_one_connect_path.py with the frozen list shrunk to the embed worker and the workflow checkpointer

#### Step 4.17 — no `lance/` folder, and the layout is one line (#8081)
- Behaviours: `data.store.package-layout`
- Files: `src: api/routes/library/core.py`, `src: transfer/remote.py`, `src: recipes/samples.py`, `test_package_layout.py` (in `fichero-server/tests/unit/db/`)
- After: Step 4.16, #8056
- Done when: test_a_new_project_top_level_equals_the_layout_line, test_no_lance_folder_is_created

#### Step 4.18 — a second real process is refused (#8081)
- Behaviours: `data.store.one-process`, `data.migrations.open-is-bounded`
- Files: `test_two_real_processes_refuse_the_second.py` (in `fichero-server/tests/unit/db/`), `src: db/manager.py`
- After: Step 4.17, #8081
- Done when: test_two_real_processes_refuse_the_second (the second engine is refused in words naming the file), test_an_open_does_not_grow_with_the_project

#### Step 4.4 — restore works on a broken project (#8079)
- Behaviours: `data.recovery.restore-works-on-a-broken-project`, `data.recovery.restore-closes-every-connection`
- Files: `src: restore_broken.py` (in `db/`) (new), `src: db/storage_snapshots.py`, `src: db/manager.py`, `test_restore_a_broken_project.py` (in `fichero-server/tests/unit/db/`)
- After: Step 4.18, #8081
- Done when: test_restore_a_broken_project.py (an unreadable project restores and the broken file is kept as the "before"; a restore refuses while a connection is open and removes the old `.wal`)

#### Step 4.19 — a broken project says what to do; a second FATAL stops writes (#8080)
- Behaviours: `data.recovery.project-says-what-to-do`, `data.recovery.fatal-is-counted`
- Files: `src: db/manager.py`, `src: restore_broken.py` (in `db/`), `test_broken_project_says_what_to_do.py` (in `fichero-server/tests/unit/db/`)
- After: Step 4.4, #8079
- Done when: test_a_project_that_cannot_open_names_its_newest_snapshot, test_a_second_duckdb_fatal_in_a_session_stops_writes

#### Step 4.20 — the app offers the newest snapshot on a broken project (owner 2026-12-27)
- Behaviours: `data.recovery.project-says-what-to-do`
- Files: `BrokenProjectAlert.swift` (in `fichero/fichero/App/`) (new), `BrokenProjectAlertTests.swift` (in `fichero/Tests/Unit/general/App/`), `scripts/add-swift-file.rb` (run for the two new files)
- After: Step 4.19, #8080
- Done when: BrokenProjectAlertTests: testABrokenProjectAlertOffersItsNewestSnapshot, testRestoreFromTheAlertCallsTheEnginesRestore

#### Step 4.3 — backups: proved, and a failure is said (#8678)
- Behaviours: `data.backup.failure-is-said`, `data.backup.proved-by-reading-back`
- Files: `src: db/storage_snapshots.py`, `test_scheduled_snapshot_failure_is_said.py` (in `fichero-server/tests/unit/db/`), `test_storage_snapshots.py` (in `fichero-server/tests/unit/db/`)
- After: Step 4.19, Step 4.1, #8080, #8075
- Done when: test_scheduled_snapshot_failure_is_said.py, test_storage_snapshots.py::test_a_scheduled_snapshot_that_lost_rows_is_refused

#### Step 4.8 — the memory budget says what it leaves out (#8094)
- Behaviours: `data.memory.budget-names-what-it-leaves-out`
- Files: `src: core/duckdb_session.py`, `src: db/manager.py`, `test_duckdb_memory_budget.py` (in `fichero-server/tests/unit/core/`)
- After: Step 4.19, Step 4.1, #8080, #8075
- Done when: test_duckdb_memory_budget.py::test_the_budget_log_says_lancedb_and_models_are_not_in_it, test_an_open_project_count_beyond_the_floors_is_warned

#### Step 4.11 — ship DuckDB 2.x with the storage version pinned (#8078)
- Behaviours: `data.migrations.new-files-open-in-the-last-release`
- Files: `fichero-server/pyproject.toml`, `fichero-server/uv.lock`, `src: core/duckdb_session.py` (the pin at create in `connect_utc`, in the same commit as the dependency bump), `test_previous_release_opens_a_new_file.py` (in `fichero-server/tests/unit/db/`), `test_wal_poison_recovery.py` (in `fichero-server/tests/unit/db/`; the poison fixture is marked 1.x-only)
- After: Step 4.1, Step 4.2, Step 4.8, #8075, #8077, #8094
- Done when: test_previous_release_opens_a_new_file.py (a file created now opens with the previous release's DuckDB), test_a_set_aside_unreplayable_wal_is_replayed_by_duckdb_2 (the 1.x-only fixture is marked, the 2.x test shows the set-aside file replays)

#### Step 4.7 — a model reads as installed only when whole, and is verified by hash (#8084)
- Behaviours: `data.models.installed-means-whole`, `data.models.integrity-by-hash`
- Files: `src: llm/whisper_runtime.py`, `src: llm/mlx_model_store.py`, `src: llm/kraken_runtime.py` (lines removed only; integer lowered), `test_model_installed_means_whole.py` (in `fichero-server/tests/unit/llm/`)
- Done when: test_model_installed_means_whole.py (a Whisper download that stopped part-way is not installed; a published hash is checked)

#### Step 4.9 — deleting a model frees what it says (#8085)
- Behaviours: `data.models.delete-frees-what-it-says`
- Files: `src: llm/whisper_runtime.py`, `src: llm/mlx_model_store.py`, `src: llm/kraken_runtime.py`, `src: llm/trocr_runtime.py`, `test_model_delete_frees.py` (in `fichero-server/tests/unit/llm/`)
- After: Step 4.7, #8084
- Done when: test_model_delete_frees.py (blobs removed, bytes reported, a project's model never deleted from the global list)

#### Step 4.10 — a trained model lands whole and its cards survive power loss (#8083)
- Behaviours: `data.models.landing-is-whole-or-absent`, `data.models.cards-survive-power-loss`
- Files: `src: training/landing.py`, `src: training/mlx_landing.py`, `src: core/atomic_json.py`, `src: llm/yolo_runtime.py`, `test_model_landing_and_cards.py` (in `fichero-server/tests/unit/llm/`)
- After: Step 4.9, #8085
- Done when: test_model_landing_and_cards.py (built beside and renamed in, a second model of the same name never replaces the first, a truncated `trusted-trained.json` reads as absent and is repaired)

#### Step 4.13 — a project in a cloud-synced folder is refused (#8696, owner 2026-12-27)
- Behaviours: `data.durability.local-volume`
- Files: `src: db/volume_kind.py` (the file system's own mark, ubiquitous or a File Provider domain, as well as the two path fragments), `src: api/routes/library/registry.py`, `src: db/manager.py`, `test_volume_kind.py` (in `fichero-server/tests/unit/db/`)
- After: Step 4.19, Step 4.18, #8080, #8081
- Done when: test_volume_kind.py (a synced-folder project is refused at create and open with the reason; a network volume is still only warned about), test_documents_under_icloud_desktop_and_documents_is_synced, test_an_existing_project_in_a_synced_folder_is_refused_for_writing

#### Step 4.15 — the app says where to move a synced project (owner 2026-12-27)
- Behaviours: `data.durability.local-volume`
- Files: `fichero/fichero/App/OpenLocationWarning.swift`, `fichero/fichero/App/NewLibraryPanel.swift` (the New Project panel), `fichero/Tests/Unit/general/App/NewLibraryPanelTests.swift`
- After: Step 4.13, #8696
- Done when: NewLibraryPanelTests: testASyncedFolderIsRefusedWithWhereToMoveIt, testTheAlertOffersMoveToALocalFolderWithTheProjectClosed

#### Step 4.12 — roles keyed by the library's UUID: the column and the stamp (#8697, owner 2026-12-27)
- Behaviours: `data.roles.keyed-by-library-id`
- Files: `src: db/app.py` (a nullable `library_id` column on `library_roles` and `library_acl_overrides` through `alter_table`; code moved out, integer lowered), `src: db/manager.py` (the stamp at project open, both tables in one transaction), `test_library_roles_by_id.py` (in `fichero-server/tests/unit/db/`)
- After: Step 4.22, Step 4.13, #8697, #8696
- Done when: test_library_roles_by_id.py::test_a_library_whose_rows_are_not_yet_stamped_does_not_get_a_new_owner, test_stamping_deletes_no_path_row, test_a_duplicated_package_gets_a_new_id_and_no_roles

#### Step 4.14 — roles keyed by the library's UUID: the readers (#8697, owner 2026-12-27)
- Behaviours: `data.roles.keyed-by-library-id`
- Files: `src: authz.py` (in `security/`), `src: api/main.py` (lines removed only), `src: authz.py` (in `api/routes/auth/`), `src: __init__.py` (in `models/`) (`LibraryRole`; lines removed only), `src: id_map_classification.py` (in `transfer/`), `test_library_roles_by_id.py` (in `fichero-server/tests/unit/db/`)
- After: Step 4.12, #8697
- Done when: test_a_moved_package_keeps_its_roles, test_a_lookup_is_by_id_first_and_by_path_second, test_an_unmigrated_library_is_never_given_to_its_next_opener
