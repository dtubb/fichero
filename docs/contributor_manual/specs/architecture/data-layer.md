# Data layer: DuckDB, LanceDB, model files and native libraries — Design Spec (milestone data-layer)

> Milestone: data-layer
> Manual: TBD — the user manual must say where a project's data lives, what a snapshot holds, what "set aside" means
> after a crash, and that a project must not live in a synced folder.

> **Status: DRAFT for the maintainer's approval.** Owner request 2026-12-17, after release 2026.12.17: a bug review of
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

## Ruled and proposed

Ruled (recorded here, each with its source):
- One engine process owns a project; nothing else opens its files (#2508, `source.store.one-managed-database`).
- One managed connection per project, every statement under its lock (#2508).
- A library opens after a kill with its saved rows found (#5644, `source.store.saved-is-found-after-a-crash`).
- Provider keys are never written to a database (maintainer, 2026-09-28).
- A snapshot is the database and its vectors, proved by reading it back (`safety.snapshot.holds-the-database`).
- No model is unpickled unless this Mac made it or its hash is pinned (#5981, #5983, #6697).

PROPOSED (for the owner to rule):
- P1. A WAL that cannot be replayed is set aside, never deleted, and the person is told.
- P2. Every database carries a format number and the version that last wrote it; a newer format is refused in words.
- P3. A migration that fails refuses the open when it is marked required.
- P4. `app.duckdb` is backed up at each good start.
- P5. DuckDB is truth and LanceDB is derived: a save commits to DuckDB first and writes its vector after; a delete
  removes the vectors first and the rows after; a sweep reconciles what a kill left between the two.
- P6. A release does not ship unless the kill matrix is green on the bundled DuckDB.
- P7. DuckDB 2.x is adopted when P6 is green on it; the app database's engine is chosen after.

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

- `data.store.duckdb-is-truth` [OK] — every fact a person made or accepted is a row in DuckDB; nothing is
  only in LanceDB or only in a derived file, and any vector can be rebuilt from its row. Alias:
  `data.cross-store.duckdb-is-truth`. Code: `db/__init__.py:6862-6872` (a vector row is written from a document
  row); the embedders read DuckDB rows only. Guard: a test that deletes `vectors/` and finds every document, reading
  and statement intact. Built: `fichero-server/tests/unit/db/test_vectors_are_derived.py::test_deleting_the_vectors_folder_loses_no_document_and_a_rebuild_restores_every_vector`
  deletes `vectors/`, finds every document and statement, and a rebuild restores a vector for each. Step 2.7, #8093.
- `data.store.lance-is-derived` [PARTIAL] — a project's `vectors/` folder can be deleted and rebuilt from its
  database, and the app says search is rebuilding meanwhile. Code: re-embed and `db/vector_swap.py`. Built: the
  delete-and-rebuild path is held by `fichero-server/tests/unit/db/test_vectors_are_derived.py`. Not yet: the app's
  "search is rebuilding" notice is not tested. Step 2.7, #8093.
- `data.store.one-process` [PARTIAL] — one engine process holds a project read-write; a second is refused in words
  naming the file (`db/__init__.py:1251-1262`). Behaviour measured on DuckDB 1.5.6 by the review. The wording is
  held with a mocked lock error by `test_connect_reports_actionable_library_lock_error` in
  `fichero-server/tests/unit/db/test_db.py`; what is missing is a test with two real processes.
  Step 4.5, #8081 and #8056.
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
  worker and the checkpointer. Step 4.5, #8056.
- `data.store.package-layout` [PARTIAL] — a project package holds `fichero.duckdb`, `vectors/`, `files/`,
  `storage/`, `models/`, `embedding.json`; this line is the only list. Vectors live in `<package>/vectors`
  (`db/__init__.py:1118`) and nowhere else. Alias: `data.lance.inside-package`. `lance/` is an empty folder still
  created at `api/routes/library/core.py:139`, `transfer/remote.py:380` and `recipes/samples.py:949`, named as the
  store in the `db/manager.py:168-170` docstring, read by nothing and copied by snapshots. Guard: a test that builds
  a project and compares its top level with this line. Step 4.5, #8081.
- `data.store.app-database-made-once` [OK] — (the same rule as the shared-database line at
  `harness/engine-startup-lifecycle.md:89`, named in the table of lines elsewhere) one `AppDatabase` per engine,
  whichever thread asks first. Test: `fichero-server/tests/unit/db/test_get_app_db_once_across_threads.py`.

### Durability

- `data.durability.committed-survives-a-kill` [PARTIAL] — a row whose statement returned is present after `kill -9`
  and reopen, in every table, and an indexed lookup finds it. (Narrows `foundations.db.wal-replay`; agrees with
  `source.store.saved-is-found-after-a-crash`.) Held for plain indexes by
  `fichero-server/tests/unit/db/test_saved_is_found_after_a_crash.py`. [BROKEN] for unique indexes:
  `idx_references_doi` and `idx_references_isbn` (`db/migrations/schema.py:841`, `:847`) are skipped by the rebuild
  (`core/duckdb_session.py:540`), measured. Guard: the same test with a unique index, an update and a delete.
  Step 1.4, #8046.
- `data.durability.every-schema-change-replays` [BROKEN] — no statement Fichero issues can leave a WAL that the
  bundled DuckDB cannot replay. Today `db/app.py:448` can (an ALTER on a table with `DEFAULT CURRENT_TIMESTAMP`,
  no checkpoint). Measured on DuckDB 1.5.6: any `ALTER` on a table that has a column with a non-constant default
  fails to replay. The condition is the table's defaults, not the new column's. The test's fixture is the real
  `clients` table without `key_algorithm`; the test first shows the reopen failing with no checkpoint. Guard: the
  kill matrix below. Step 1.5, #8048.
- `data.durability.kill-matrix` [PARTIAL] — for each database kind and each migration: build the database at the
  schema before it, run the migration in a child process, kill the child with `-9` at once, reopen; it opens and
  the rows are there. Run on the bundled DuckDB in the gate and before a release (P6). Test: `test_kill_matrix.py`.
  Step 1.5, #8048.
  Built: `fichero-server/tests/unit/db/test_kill_matrix.py`; the shapes and one app migration run in the normal gate,
  the rest carry the `slow` and `nightly` markers. Not built: the cases for `sessions`, `mcp_servers` and `invites` are
  `xfail(strict)` because the setup's DROP COLUMN fails with DuckDB's DependencyException (a new finding, no issue
  number yet).
- `data.durability.release-gate-runs-the-built-engine` [GAP] — before Publish and nightly, the built engine is
  started on an app database at the previous release's schema and a project with a backlog of PDFs; thumbnails and
  displays are asked for concurrently; it is killed with `-9` mid-work and restarted; the same pid is alive after
  the derivative queue empties and no new crash report exists. P6 and the kill matrix cover the bundled DuckDB
  only; this is the one gate that would have caught both crashes of 2026-12-17, and the crash review ranks it
  first because `/api/health` answered 74 s before the segfault. Step 1.5, #8049 (and #8044). Built: (#8041, #8049)
  `fichero-server/scripts/upgrade_launch_gate.py`, run by `scripts/release-all.sh` before Publish and by the
  daily checks, starts the staged engine on a fixture app-support folder with an older `app.duckdb`, answers
  `/api/health` within the budget, is killed with `-9` at three points of the migration and must reopen with the
  seeded row; the output names the database, the migration and the log's last error. A WAL that will not replay
  is set aside and the engine starts (the log and `/api/health` name it); a corrupt `app.duckdb` fails the gate.
  The packaged mode refuses with a message when the engine exits 133 within 2 s, because the sandbox-signed engine
  cannot run standalone. Tests: `fichero-server/tests/unit/scripts/test_upgrade_launch_gate_8041.py`,
  `fichero-server/tests/unit/scripts/test_upgrade_launch_gate_8049.py`,
  `fichero-server/tests/unit/scripts/test_release_all_runs_the_upgrade_launch_gate_8041.py`. Not built: the PDF
  backlog, concurrent thumbnail and display requests, and the same-pid check.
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
- `data.durability.alter-through-one-door` [PARTIAL] — every `ALTER TABLE` goes through one helper, which checkpoints
  when the target table has any column whose default is not a constant, read from `duckdb_columns()`. Sites
  today: `db/app.py:448-499`,
  `db/migrations/schema.py` (23), `db/__init__.py:8998`, `:9117`, `:9194`, `sync_folder.py:109-118`,
  `execution/jobs.py:193-219`. Guard: a test that fails on `ALTER TABLE` in a string in `src` outside the helper.
  Second guard: a test that lists the project tables with a non-constant default (`provider_refs`, `actions`,
  `node_cache` today) and fails when an ALTER targets one outside the helper. Step 1.6, #8050.
  Built: `alter_table` in `core/duckdb_session.py`, every site moved to it, the first guard
  (`fichero-server/tests/unit/db/test_alter_through_one_door.py`). Open-time migrations in `db/migrations/schema.py`
  run inside a transaction, so their checkpoint is the open-time `_checkpoint_after_migrations`. Not built: the
  second guard.
- `data.durability.checkpoint-after-migrations` [PARTIAL] — an open that changed the schema ends with one
  checkpoint before the connection is handed out. App database: seven of eight ALTERs (`db/app.py:464-501`).
  Project: only the jobs columns (`db/__init__.py:1453-1459`). Guard: a test that opens an old-schema file and
  finds no `.wal` holding DDL after the open returns; the jobs columns have a partial one today,
  `fichero-server/tests/unit/jobs/test_added_columns_survive_a_reconnect_5814.py`. Step 1.1, #8041.
- `data.durability.app-database-wal-is-short` [PARTIAL] — an account, device, role or setting change is in the main
  file after each such write, not at quit. Today the WAL lives all session (default 16 MiB threshold, never reached).
  Guard: a test that pairs a device, kills the engine, removes the `.wal`, and still finds the device.
  Step 1.11, #8052. Built: `checkpoint_threshold` is 256 KB on the app connection. Test: `fichero-server/tests/unit/db/test_app_db_backup.py`. Not built: no Swift test cites it.
- `data.durability.quit-checkpoints-first` [PARTIAL] — at quit the first thing the engine does to its databases is
  checkpoint them, before it stops runs or closes streams. Today four steps come first (`api/main.py:1308-1322`).
  Guard: a test that holds a run paused for longer than the app's wait and finds no `.wal` after the kill.
  Step 1.10, #8053. Built: `_teardown` signals the SSE streams, then checkpoints the libraries and the app database, then pauses runs, bounded at 3 s; `Database.close` waits at most 5 s for the gate. Test: `fichero-server/tests/unit/api/test_quit_checkpoints_first.py` (the order and the bound; it fakes the run and does not kill the process). Not built: no test kills the engine and looks for a `.wal`.
- `data.durability.quit-budget` [PARTIAL] — the app gives the engine the same wait at quit and at a restart the
  person asked for, long enough for a checkpoint. Today quit and the menu restart give 2 s
  (`TerminationDeadlinePolicy.swift:41`, `EngineProcessControl.swift:10`); the automatic restart gives 30 s.
  The length of the wait is an open question below. Step 1.10, #8054.
- `data.durability.close-waits-then-closes-everything` [OK] — (is `source.store.close-waits-then-closes-everything`)
  `db/__init__.py:9255-9268`. Test: `fichero-server/tests/unit/db/test_close_closes_the_embed_worker_6238.py`.
- `data.durability.local-volume` [GAP] — a project on a synced folder (iCloud, Dropbox, a File Provider) or a
  network volume is warned about when it is created and when it is opened; the engine names the volume kind in its
  log; the vector folder is never synced by a cloud provider, or two-Mac use of one package is refused. Alias:
  `data.lance.not-cloud-synced`. Today: warned at creation only (`NewLibraryPanel.swift:23-61`), and
  `api/main.py:1711-1738` treats Desktop, Documents, iCloud Drive and Dropbox as normal locations. Whether such a
  package is supported for more than one Mac is an open question below. Step 4.6, #8082.

### Migrations

- `data.migrations.format-number` [GAP] — every database holds its format number, the engine version that last
  wrote it and the DuckDB storage version. An engine that meets a newer format refuses to open it and says which
  version is needed; it never writes to it (P2). Guard: a test that raises the number and expects the refusal.
  Step 4.1, #8075 and #8076.
- `data.migrations.new-files-open-in-the-last-release` [GAP] — a database created by this release opens in the
  previous one (the storage version is pinned at create). Measured possible on DuckDB 2.0.1 with
  `storage_compatibility_version='v1.5.0'`. Guard: a release-gate test with the previous release's DuckDB.
  Step 4.2, #8077 and #8078.
- `data.migrations.atomic` [PARTIAL] — each migration is one transaction; a failure leaves the schema as it was.
  Held by `_run_atomic_migration` (`db/migrations/schema.py:53-117`). Not held by `migrate_workflow_table`
  (`:175-215`) or by the app database's setup (`db/app.py:231-597`, autocommit). Step 4.1, #8075 and #8076.
- `data.migrations.failure-is-said` [PARTIAL] — a failed migration is named on `/api/health` and in Activity;
  a failed required one refuses the open (P3). Today: health only, and the open goes on. Step 4.1, #8075 and #8076.
- `data.migrations.idempotent` [PARTIAL] — running the open twice changes nothing the second time. Held for one
  of the app database's eight ALTERs by `fichero-server/tests/unit/db/test_app_db_devices_expires_at_migration.py`;
  for none of the project's about 40 open steps. Guard: a test that opens every database kind twice and compares
  the schema and the statement log. Step 4.1, #8075 and #8076.
- `data.migrations.only-at-open` [BROKEN] — no schema statement runs after a database is handed out. Today
  `_materialize_schema` reruns after a reconnect (`db/__init__.py:1609-1619`), and `sync_folder._ensure` and
  `jobs._ensure` ALTER at first use. Whether this line stays is an open question below. Step 1.6, #8050.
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
  whatever fails inside it. Today a reconnect inside a transaction commits its tail without its head
  (`db/__init__.py:1969-1977`); read from the code, not reproduced. Guard: a test that invalidates the connection
  after the second of four writes and finds none of them. Step 1.8, #8055.
- `data.concurrency.transaction-always-ends` [BROKEN] — however a transaction's body ends, including a cancel or
  an interrupt, the transaction is rolled back and its gate released (`db/__init__.py:2339-2374` does neither on a
  `BaseException`; shown on a copy of the control flow). Guard: a test that raises `KeyboardInterrupt` in the body
  and then writes from another thread. Step 1.8, #8055.
- `data.concurrency.reads-do-not-wait-for-writers` [OK] — a committed read answers while a writer holds the gate
  (`db/__init__.py:3654-3727`, #4523, #6178). Tests:
  `fichero-server/tests/unit/api/test_health_answers_while_a_writer_holds_the_gate_6178.py`,
  `fichero-server/tests/unit/db/test_get_committed_read_path.py`.
- `data.concurrency.checkpoint-is-outside-every-transaction` [PARTIAL] — a checkpoint takes the gate, then the
  lock. Held by `copy_database_file` (`db/manager.py:654-714`); not by `quiesce_database` (`:562-570`),
  `checkpoint_all` (`:764-768`) or `Database.checkpoint` (`db/__init__.py:6330-6331`). Step 1.10, #8053. Built: `quiesce_database`, `checkpoint_all` and `Database.checkpoint` take the gate then the lock, bounded, through `gate_then_lock` (`core/duckdb_session.py`), and the manager lock is released before the checkpoint. Test: `fichero-server/tests/unit/api/test_quit_checkpoints_first.py`.
- `data.concurrency.app-database-steps-are-atomic` [PARTIAL] — an account change that touches several rows is one
  transaction. Today none is (`db/app.py` has no `BEGIN`), and `_update_user_fk_safe` (`:1342-1385`) deletes a
  person's sessions, devices and roles and puts them back from memory. Guard: a test that kills between the two
  and finds the rows. Step 1.9, #8051.
  Built: `idx_users_owner` is dropped at open, so `set_password`, `set_active`, `set_display_name` and `set_is_owner`
  are one plain UPDATE and `_update_user_fk_safe` is gone; `delete_user` also deletes the user's `clients` rows
  (`fichero-server/tests/unit/db/test_app_db_account_change_survives_a_kill.py`). Not built: `delete_user` is
  still separate commits, children first and the user last (DuckDB's foreign-key check does not see deletes made
  earlier in the same transaction), and `save_chained_account_audit` still writes its row and the anchor file apart.

The two vector-lock lines of the database review are kept under their LanceDB ids below:
`data.concurrency.lance-one-writer` is `data.lance.one-writer-lock-per-package`, and
`data.concurrency.lance-readers-keep-their-version` is `data.lance.no-zero-grace-cleanup`.

### LanceDB

Measured by the LanceDB review with raw lancedb 0.42.1 following the code's call pattern; `fichero_server` was not
imported and its tests were not run.

- `data.lance.one-engine-process` [OK] — only the engine process that holds the DuckDB file opens the vector
  folder. Built: `Database.__init__` opens DuckDB first, DuckDB holds the file exclusively, and the forked embed
  child never touches Lance (`db/embed_process.py:255-274`). Test: `fichero-server/tests/unit/db/test_one_engine_process.py::test_a_second_engine_process_is_refused_before_it_opens_the_vectors_folder`
  runs a second real process against a project held by a first; it is refused and records no LanceDB connect.
  Step 2.7, #8093.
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
  during delete, add and optimize left an unreadable table. Built: `fichero-server/tests/unit/db/test_lance_survives_kill.py::test_a_kill_during_writes_leaves_the_table_readable_and_searchable`
  kills a writer at five moments during adds, deletes and optimize. Was: No test in the repository holds it.
  Not built: the test covers five kill moments, not every point, and the 25-kill measurement is the review's,
  not a test. Step 2.7, #8093.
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
  its own. Step 2.6, #8063.
- `data.lance.swap-excludes-writers` [BROKEN] — no write can straddle the re-embed swap. Today the swap excludes
  the managed object only (`db/embeddings.py:1293-1303`); an append on a handle opened before the swap commits the
  old table's manifest into the new folder and the new table is unreadable. Reproduced by the review. Step 2.1, #8058.
- `data.lance.rebuild-keeps-search` [PARTIAL] — any full rebuild builds beside the live vectors and swaps. True
  for a model change; the same-model rebuild drops all three tables first (`db/embeddings.py:1137-1146`), and a
  kill during it leaves few or no vectors with nothing to resume it. Step 2.6, #8062.
- `data.lance.index-builds-do-not-fail-writes` [PARTIAL] — full-text and vector index builds never make an embed
  fail. Full-text builds: conflicts are caught. The float16 retype (`db/__init__.py:6737-6763`) makes an append
  from another handle fail "Append preempted by Merge", measured. Step 2.1, #8058.
- `data.lance.schema-evolves-in-place` [PARTIAL] — a new column is added to an existing table before the append.
  Built as `_coerce_vectors_to_existing_schema`; when it fails the field is dropped without a word, the model stamp
  included. Step 2.6, #8062 and #8063.
- `data.lance.filters-are-escaped` [PARTIAL] — no caller value reaches a Lance filter unescaped. Built: every
  `.where` and `.delete` string is made in `db/__init__.py`, `db/embeddings.py` or `knowledge/entity_vectors.py`
  with `'` doubled; six hostile values matched and deleted nothing, measured. Built: `fichero-server/tests/unit/db/test_lance_filters_are_escaped.py`
  holds the six hostile values through `delete_embedding`. Was: No test in the repository holds it.
  Not built: the other `.where` and `.delete` sites are not tested.
  Step 2.7, #8093.
- `data.lance.no-full-scan-per-search` [PARTIAL] — a search reads no whole column beyond the search itself. Today
  `assert_vector_table_model_compatible` (`db/embeddings.py:1508-1512`) reads every row's model id on every search
  (0.12 s and 49 MB at 200k rows, measured; a `count_rows` filter took 0.011 s). Step 2.6, #8063.

### DuckDB and LanceDB together

- `data.cross-store.write-order` [PARTIAL] — a save commits to DuckDB first and writes its vector after the
  commit, never inside the transaction; a delete removes the vectors first and then the rows, so a kill between
  leaves a row with no vector, which heals. Alias: `data.cross-store.delete-order`. (The database review's draft
  had deletes the other way round; the code and the LanceDB review agree on vectors first.) Held for saves by
  deferred embeds (`defer_embeddings` in `db/embeddings.py`) and for page and single-entity deletes
  (`api/routes/document/documents.py:3357`, then `:3369`; `api/routes/entity/entities.py:1006`, then `:1012`).
  Not held: `_cascade_delete_kg_rows` (`api/routes/document/documents.py:2166`) deletes claims and entities with
  no vector delete, and no code anywhere deletes from `kg_claim_embeddings`. Guard: a test that rolls back a
  transaction and finds no vector for its rows. Step 2.3, #8059.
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
  exists (`workflows/tools/_entity_writer.py:1975-2018`). Step 2.3, #8059.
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
  Today the undo of a hard delete restores rows, not vectors. Step 2.3, #8059.
- `data.cross-store.swap-survives-a-kill` [OK] — a re-embed's folder swap cut short by a death is finished or
  undone at the next open (`db/vector_swap.py`, `recover`). Alias: `data.lance.swap-recovers`. Test:
  `fichero-server/tests/unit/db/test_vector_swap_is_crash_safe_6122.py`; the review read it and did not run it.

### Recovery

- `data.recovery.always-starts` [BROKEN] — no state of any database stops the engine from saying what is wrong.
  A WAL that cannot replay is set aside and the engine starts (next line); an app database that still cannot open
  has the one behaviour of `data.recovery.failure-is-not-swallowed`. Today a WAL that cannot replay fails every
  open of `app.duckdb`. Step 1.1, #8041.
- `data.recovery.unreplayable-wal-is-set-aside` [GAP] — on the bundled DuckDB's replay error, once per file per
  process, the `.wal` is renamed `<file>.wal.unreplayable-<time>`, the database is opened and checkpointed, and the
  person is told what was set aside and where (P1). It is never deleted. The matcher is the bundled DuckDB's
  message (1.5.x: "GetDefaultDatabase with no default database set"), held as one constant and proved by the
  kill-matrix fixture, so a DuckDB bump that rewords it fails a test. The notice says that everything written
  since the last checkpoint (sign-ins, pairings, settings) is in the set-aside file and not in the database.
  Acceptance: after a set-aside, a second `kill -9` and a third start still open; recovery without the checkpoint
  of `data.durability.checkpoint-after-migrations` re-arms the trap, so one test holds both together.
  Step 1.1, #8041.
- `data.recovery.failure-is-not-swallowed` [BROKEN] — when `app.duckdb` cannot open, one thing happens: the
  engine says it on health and ends non-zero. `/api/health`, which answers without the database
  (`engine.launch.health-answers-before-the-rest`, `engine.health.answers-fast-under-load`), answers `unhealthy`
  naming `app-db` and the reason; every other route refuses with that reason; no request retries the open; the
  process then exits non-zero. Chosen by the manager 2026-12-17 over keeping the process up: the exit is what the
  crash-loop guard counts. Today `_seed_builtin_providers` swallows it (`api/main.py:345-350`, `:1063-1076`)
  and each request retries the open. Step 1.2, #8045.
- `data.recovery.project-says-what-to-do` [GAP] — a project that cannot open says why and offers its newest
  snapshot. Today: "Failed to initialize library database" (`db/manager.py:390-395`). Step 4.4, #8079 and #8080.
- `data.recovery.restore-works-on-a-broken-project` [GAP] — a restore does not need the present database to be
  readable; the broken file is kept aside as the "before". Today the restore first exports it
  (`db/storage_snapshots.py:546-553`); read, not run. Step 4.4, #8079 and #8080.
- `data.recovery.restore-closes-every-connection` [PARTIAL] — a restore refuses while any connection to the file is
  open, and removes a `.wal` left beside the file it replaces. Today only managed connections are closed.
  Step 4.4, #8079 and #8080.
- `data.recovery.fatal-is-counted` [GAP] — after a DuckDB FATAL the project reconnects once; a second in a session
  stops writes and tells the person to reopen it (`db/__init__.py:1576-1619` reconnects without limit).
  Step 4.4, #8079 and #8080.
- `data.recovery.indexes-rebuilt-after-replay` [PARTIAL] — after a replay every index but the primary key is
  rebuilt before anything checkpoints (#5644). Unique indexes are skipped today. Retire this line when
  `scripts/repro_duckdb_wal_index.py` prints "clean" on the bundled DuckDB. Step 1.4, #8046.
- `data.recovery.crash-loop-is-seen` [PARTIAL] — an engine that dies again and again is stopped and its reason
  shown: a crash every 74 s trips the guard, one crash an hour does not, and a clean restart resets the count. The
  window and the limit are named constants; their values are an open question below. Today
  `EmbeddedBackendService.swift:146-158` stops only above 5 crashes in 60 s (`crashLoopMaxRestarts`,
  `crashLoopWindow`), and on 2026-12-17 an engine that died every 74 s was restarted without end
  (`EngineLifecycleController.swift:115-185`). This contradicts `engine.auto-respawn-bounded-backoff` [OK], named
  in the table of lines elsewhere. Step 1.3, #8043; the gate that sees it is #8044.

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
  Step 4.3, #8080.
- `data.backup.app-database` [PARTIAL] — `app.duckdb` is copied at each start that opened it cleanly, a few are kept,
  and recovery offers the newest (P4). Step 1.11, #8052. Built: the copy is written under a temporary name, mode
  0600, renamed; the newest 3 are kept; the health note for a set-aside WAL names the newest. Test: `fichero-server/tests/unit/db/test_app_db_backup.py`. Not built: no Swift test cites it.
- `data.backup.before-a-migration` [PARTIAL] — the first open by a new release copies the database before it
  migrates, so a bad migration can be undone. Step 1.11, #8052. Built: the copy is `app.duckdb.before-<release>`.
  Test: `fichero-server/tests/unit/db/test_app_db_backup.py`. Not built: no Swift test cites it.
- `data.backup.failure-is-said` [PARTIAL] — a scheduled snapshot that fails raises an Activity note. Today it is
  logged (`db/storage_snapshots.py:992`, `logger.exception`). Step 4.3, #8080.

### Security

- `data.security.values-are-parameters` [PARTIAL] — no value reaches SQL by string building; an interpolated name
  is a model's table, a checked identifier or a constant. True of the 265 sites the review scanned. Guard: an AST
  test with an allow-list built from that scan. Step 3.5, #8072.
- `data.security.no-secret-in-a-database` [BROKEN] — no token, key or password is stored readable. Provider keys:
  held (`api/routes/ai/provider_keys.py:143-160`). MCP servers' `env` and `headers`: stored as given
  (`db/app.py:268-283`). Step 3.6, #8070 and #8071.
  Built: engine half (#8070), the table keeps a reference per name and the values are held in memory, supplied by
  `PUT /api/mcp-servers/{server_id}/secrets`; `POST /api/mcp-servers/secrets/take-migrated` lists the values of older
  rows, which move out only when the app supplies them. App half (Keychain): #8071. Built (#8569): the list is read under the app database's lock (`mcp_secrets.legacy_values_locked`), so a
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
- `data.memory.budget-names-what-it-leaves-out` [PARTIAL] — the budget's log line says LanceDB and models are not in
  it, and an open-project count beyond what the floors allow is refused or warned. Step 4.8, #8094. Built:
  the log line names LanceDB, the models and the app as not in the budget, and `_rebalance` warns when the library
  floors cannot all fit (`core/duckdb_session.py`). Tests:
  `fichero-server/tests/unit/core/test_duckdb_memory_budget.py::test_the_budget_line_names_what_it_leaves_out` and
  `::test_open_libraries_beyond_the_floors_are_warned`. Not yet: the app-evidence guard (`check_spec_app_evidence.py`)
  asks an engine-only done line for a Swift test, so the tag waits for a ruling (the same question as #5890).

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
  part-way counts as installed (`llm/whisper_runtime.py:179-180`, `:241-243`). Step 4.7, #8083, #8084 and #8085.
- `data.models.delete-frees-what-it-says` [BROKEN] — delete removes the weights and reports the bytes actually
  freed; a project's model is never deleted from the global list. Today MLX and Whisper remove the snapshot folder
  of links and leave `blobs/` (`llm/mlx_model_store.py:534-545`, `llm/whisper_runtime.py:297-312`), Kraken removes
  the marker only (`llm/kraken_runtime.py:466-470`), and a TrOCR delete does nothing. Step 4.7, #8083, #8084 and
  #8085.
- `data.models.landing-is-whole-or-absent` [PARTIAL] — a trained model is built beside its final place and renamed
  in; a second model of the same name never replaces the first silently. Markers are written last and atomically;
  the weights are copied in place (`training/landing.py:75`, `:83`), and `training/mlx_landing.py:45-46` removes
  the first model's folder before a conversion that takes minutes. Step 4.7, #8083, #8084 and #8085.
- `data.models.every-download-in-the-store` [PARTIAL] — restates `runtime.models-in-the-store`, whose [OK] misses
  rembg: its first use downloads `u2net.onnx` (about 176 MB) into a `.u2net` folder in the person's home, outside
  the model store, as no download job, unknown to the store guard (`media/image_ops.py:248-252`). Step 2.11, #8067.
- `data.models.integrity-by-hash` [GAP] — a downloaded file's hash is recorded and checked where the source
  publishes one. Today Kraken readers are checked by size only, and by nothing when the record gives no size.
  Step 4.7, #8083, #8084 and #8085.
- `data.models.saved-models-load-back` [BROKEN] — a model the engine saves loads again in the same build, tested
  end to end. Today a PyKEEN model is saved whole and loaded with `weights_only=True`
  (`knowledge/pykeen_predictor.py:187`), which refuses it; link prediction returns nothing. Reproduced. The repair
  must not switch to `weights_only=False`: the next line, `from_path_binary`, unpickles a folder that travels with
  the library. Step 3.4, #8074.
- `data.models.cards-survive-power-loss` [PARTIAL] — markers and cards are fsynced; an unreadable one reads as
  absent and is repaired by the next write. Today `core/atomic_json.py:25-32` renames with no `fsync`, and a
  truncated `trusted-trained.json` raises on every trained-model load (`llm/yolo_runtime.py:125-131`).
  Step 4.7, #8083, #8084 and #8085.

### Native-library concurrency

Threads that reach native code: the `images` lane (2 threads), the `local-ml` lane (1), one `workflow-<id>` thread
per run, the background loop, the shared `asyncio.to_thread` pool, and the `thumb` pool (2).

The table is part of the contract: `native.concurrency.every-native-library-has-a-row` fails a native import with no
row here. "Owning seam" is the one place allowed to import the library. Rows were read at `f4232a82ab`; where a
measurement was made the row says so.

| Library | Thread-safe? | Lock today | Risk | Owning seam |
|---|---|---|---|---|
| PDFium (pypdfium2) | No (its README); the GIL is released during calls | None at `f4232a82ab` | Crash, reproduced: 25 of 25 fresh processes unlocked, 0 of 25 locked; two threads are enough. #8042 | `media/pdf_render.py` (`PdfPages`); `loaders/kreuzberg_cache.py` for `pypdfium2_raw` (a file path only) |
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

- `native.concurrency.pdfium-one-call-at-a-time` [BROKEN] — every PDFium call holds one process-wide lock inside
  `media/pdf_render.py`: the constructor and every method of `PdfPages`, `render` through to the RGB image, and
  `close`. The lock is an `RLock`, because `__exit__` calls `close`. No other module imports pypdfium2.
  Step 1.7, #8042.
- `native.concurrency.kreuzberg-pdfium-one-extraction-at-a-time` [GAP] — one Kreuzberg PDF extraction at a time per
  child process. Kreuzberg loads its own `libpdfium.dylib` (`loaders/kreuzberg_cache.py:109` and the placement
  step), outside the lock above; two extractions at once in one child would be the same race in that copy. Not
  verified: no crash was reproduced, and whether the two copies are one loaded image was not checked.
  Step 2.9, #8064.
- `native.concurrency.pdf-sites-go-through-pdfpages` [GAP] — a PDF site, and each site that leaves PyMuPDF, goes
  through `PdfPages` as the context expression of a `with`, never a new `import pypdfium2`: a `PdfPages` left to the
  garbage collector closes its document on whatever thread drops it, outside the lock. Step 2.10, #8066.
- `native.concurrency.render-does-not-starve-the-pool` [GAP] — PDF renders asked by routes hold a permit or run on
  their own small pool, so serialised renders do not park the shared `asyncio.to_thread` pool. Today the display
  GET renders with no permit (`api/routes/system/storage.py:340-342`). Step 2.10, #8066.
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
b. **Locked wrapper.** In `media/pdf_render.py`, every `FunctionDef` of `PdfPages` (properties included) has a
   body whose first statement after the docstring is `with _PDFIUM_LOCK:`; `_PDFIUM_LOCK` is an `RLock`
   (`__exit__` calls `close`). Every `PdfPages(` call elsewhere is the context expression
   of a `with`.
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
  spec template; whether a set-aside WAL is an alert or an Activity note is an open question below.
- **Acceptance.** No launch ends in a window that neither shows the person's projects nor says what is wrong and
  what was kept. The Click-around leg of the test matrix holds it once the Stage 1 and Step 4.4 screens exist.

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

## Build order

The stages follow the issues filed from the three reviews (#8041 to #8085). A step's heading carries its issues;
a step added before its issue is filed is marked "issue owed" until then, and no step here is. A test named without
a folder is unwritten; its folder is `fichero-server/tests/unit/db/` unless the step says otherwise.

### Stage 1 — the app always starts and nothing is lost
#### Step 1.1 — set an unreplayable WAL aside, checkpoint after schema changes (#8041)
- Behaviours: `data.recovery.unreplayable-wal-is-set-aside`, `data.durability.checkpoint-after-migrations`, `data.recovery.always-starts`
- Tests: test_unreplayable_wal.py
- Size: M
#### Step 1.2 — a database that cannot open is said, not swallowed (#8045)
- Behaviours: `data.recovery.failure-is-not-swallowed`
- Tests: test_app_db_open_failure_is_said.py (in `fichero-server/tests/unit/api/`)
- Size: S
#### Step 1.3 — an engine that dies again and again is stopped and its reason shown (#8043)
- Behaviours: `data.recovery.crash-loop-is-seen`
- Tests: the app's crash-loop guard tests of #8043; the UX gate of #8044 runs them on the built engine
- Depends on: 1.2
- Size: M
#### Step 1.4 — unique indexes are rebuilt after a replay (#8046)
- Behaviours: `data.durability.committed-survives-a-kill`, `data.recovery.indexes-rebuilt-after-replay`
- Tests: fichero-server/tests/unit/db/test_saved_is_found_after_a_crash.py
- Size: S
#### Step 1.5 — the kill matrix, in the gate and before a release (#8048, #8049)
- Behaviours: `data.durability.kill-matrix`, `data.durability.every-schema-change-replays`, `data.durability.release-gate-runs-the-built-engine`
- Tests: test_kill_matrix.py; the built-engine release gate of #8049
- Depends on: 1.1
- Size: M
#### Step 1.6 — every ALTER through one door (#8050)
- Behaviours: `data.durability.alter-through-one-door`, `data.migrations.only-at-open`
- Tests: test_alter_through_one_door.py
- Depends on: 1.5
- Size: M
#### Step 1.7 — every PDFium call under one lock (#8042)
- Behaviours: `native.concurrency.pdfium-one-call-at-a-time`
- Tests: the `PdfPages` stress test of #8042 (in `fichero-server/tests/unit/media/`)
- Size: M
#### Step 1.8 — transactions end whole (#8055)
- Behaviours: `data.concurrency.transaction-is-all-or-nothing`, `data.concurrency.transaction-always-ends`
- Tests: test_transaction_ends_whole.py
- Size: M
#### Step 1.9 — account changes are atomic (#8051)
- Behaviours: `data.concurrency.app-database-steps-are-atomic`
- Tests: test_app_db_account_change_survives_a_kill.py
- Built: the UPDATE runs in place and `delete_user` removes `clients`; not built: one transaction for `delete_user` and the chained audit write
- Size: M
#### Step 1.10 — quit checkpoints first (#8053, #8054)
- Behaviours: `data.durability.quit-checkpoints-first`, `data.durability.quit-budget`, `data.concurrency.checkpoint-is-outside-every-transaction`
- Tests: test_quit_checkpoints_first.py (in `fichero-server/tests/unit/api/`), TerminationDeadlinePolicyTests.swift
- Size: M
#### Step 1.11 — the app database is backed up, also before a migration, and its WAL is short (#8052)
- Behaviours: `data.backup.app-database`, `data.backup.before-a-migration`, `data.durability.app-database-wal-is-short`
- Tests: test_app_db_backup.py, test_backup_before_a_migration.py
- Depends on: 1.1
- Size: M

### Stage 2 — races and the two stores
#### Step 2.1 — one vector lock per package, a retry on conflict (#8058)
- Behaviours: `data.lance.one-writer-lock-per-package`, `data.lance.retry-on-conflict`, `data.lance.swap-excludes-writers`, `data.lance.index-builds-do-not-fail-writes`
- Tests: test_one_vector_lock_per_package.py, fichero-server/tests/unit/db/test_vector_swap_is_crash_safe_6122.py
- Size: M
#### Step 2.2 — a replace is one Lance commit, and no prune without a grace (#8057)
- Behaviours: `data.lance.replace-is-one-commit`, `data.lance.no-zero-grace-cleanup`
- Tests: test_vector_replace_is_one_commit.py
- Depends on: 2.1
- Size: M
#### Step 2.3 — the two stores are reconciled: orphans swept, missing vectors queued (#8059)
- Behaviours: `data.cross-store.orphan-vectors-are-swept`, `data.cross-store.missing-vectors-heal`, `data.cross-store.write-order`, `data.cross-store.undo-restores-search`, `data.cross-store.search-never-shows-a-ghost`
- Tests: test_cross_store.py
- Depends on: 2.1
- Size: M
#### Step 2.4 — a snapshot is one moment and holds `embedding.json` (#8060)
- Behaviours: `data.cross-store.snapshot-is-one-moment`
- Tests: fichero-server/tests/unit/db/test_storage_snapshots.py
- Depends on: 2.1
- Size: M
#### Step 2.5 — a restore cut short is finished or undone at the next open (#8061)
- Behaviours: `data.cross-store.restore-is-atomic`
- Tests: test_restore_is_atomic.py
- Depends on: 2.4
- Size: M
#### Step 2.6 — rebuilds keep search; compaction by fragments; no whole-column read per search (#8062, #8063)
- Behaviours: `data.lance.rebuild-keeps-search`, `data.lance.compaction-by-fragments`, `data.lance.no-full-scan-per-search`, `data.lance.schema-evolves-in-place`
- Tests: test_vector_maintenance.py
- Depends on: 2.1
- Size: M
#### Step 2.7 — tests for what is built and held by none (#8093)
- Behaviours: `data.store.duckdb-is-truth`, `data.store.lance-is-derived`, `data.lance.one-engine-process`, `data.lance.survives-kill`, `data.lance.filters-are-escaped`
- Tests: test_vectors_are_derived.py, test_lance_filters_are_escaped.py
- Size: M
#### Step 2.8 — one lock for a shared model object (#8065)
- Behaviours: `native.concurrency.one-lock-per-shared-model-object`, `native.concurrency.two-pages-share-no-mutable-model`
- Tests: test_spacy_has_one_lock.py (in `fichero-server/tests/unit/knowledge/`)
- Size: M
#### Step 2.9 — the running engine does not fork itself (#8064)
- Behaviours: `native.concurrency.no-fork-of-the-running-engine`, `native.concurrency.kreuzberg-pdfium-one-extraction-at-a-time`
- Tests: test_kreuzberg_worker_is_forked_by_the_seed.py (in `fichero-server/tests/unit/loaders/`)
- Size: M
#### Step 2.10 — PDF sites go through `PdfPages`, and renders do not starve the pool (#8066)
- Behaviours: `native.concurrency.pdf-sites-go-through-pdfpages`, `native.concurrency.render-does-not-starve-the-pool`
- Tests: test_native_calls_go_through_their_seam.py (in `fichero-server/tests/unit/arch/`, part b)
- Depends on: 1.7
- Size: M
#### Step 2.11 — GIL-holding model work leaves the engine; rembg's model lives in the store (#8067)
- Behaviours: `native.concurrency.gil-holding-work-leaves-the-engine`, `data.models.every-download-in-the-store`
- Tests: test_rembg_model_is_in_the_store.py (in `fichero-server/tests/unit/media/`)
- Depends on: 2.9
- Size: M
#### Step 2.12 — the native-seam guard and the environment (#8066)
- Behaviours: `native.concurrency.every-native-library-has-a-row`, `native.concurrency.environment-set-before-threads`
- Tests: test_native_calls_go_through_their_seam.py (in `fichero-server/tests/unit/arch/`, parts a, d and e)
- Depends on: 2.9, 2.10, 2.11
- Size: M

### Stage 3 — security
#### Step 3.1 — nothing in a model folder is executed (#8068)
- Behaviours: `data.models.no-code-from-a-model-folder`, `data.models.project-models-need-this-macs-record`
- Tests: test_model_file_folder_is_refused.py (in `fichero-server/tests/unit/llm/`)
- Size: M
#### Step 3.2 — YOLO training checks its base and its resume file (#8069)
- Behaviours: `data.models.pickle-only-when-hash-matches`
- Tests: test_yolo_training_base_is_verified.py (in `fichero-server/tests/unit/training/`)
- Size: S
#### Step 3.3 — every Hub load is pinned and safetensors (#8073)
- Behaviours: `data.models.hub-loads-are-pinned-and-safetensors`
- Tests: test_native_calls_go_through_their_seam.py (in `fichero-server/tests/unit/arch/`, part c)
- Size: M
#### Step 3.4 — a PyKEEN model loads back without a pickle (#8074)
- Behaviours: `data.models.saved-models-load-back`
- Tests: test_pykeen_round_trip.py (in `fichero-server/tests/unit/knowledge/`)
- Size: M
#### Step 3.5 — the files and the SQL (#8072)
- Behaviours: `data.security.owner-only-files`, `data.security.no-network-from-sql`, `data.security.values-are-parameters`, `data.security.paths-are-the-engines`, `data.security.a-received-project-is-rebuilt`
- Tests: test_data_layer_security.py
- Size: M
#### Step 3.6 — MCP secrets leave the database (#8070, #8071)
- Behaviours: `data.security.no-secret-in-a-database`
- Tests: test_mcp_secrets_are_not_stored.py (in `fichero-server/tests/unit/api/`), MCPSecretStoreTests.swift
- Size: M

### Stage 4 — DuckDB 2.x, the format number, backups and restore, hygiene
#### Step 4.1 — the format number (#8075, #8076)
- Behaviours: `data.migrations.format-number`, `data.migrations.failure-is-said`, `data.migrations.atomic`, `data.migrations.idempotent`
- Tests: test_format_number.py, test_open_twice_changes_nothing.py
- Size: M
#### Step 4.2 — qualify DuckDB 2.x (#8077, #8078)
- Behaviours: `data.migrations.new-files-open-in-the-last-release`
- Tests: test_kill_matrix.py, test_previous_release_opens_a_new_file.py
- Depends on: 1.5, 4.1
- Size: L (split: measure; pin the storage version; ship)
#### Step 4.3 — backups: proved, and a failure is said (#8080)
- Behaviours: `data.backup.failure-is-said`, `data.backup.proved-by-reading-back`
- Tests: test_scheduled_snapshot_failure_is_said.py, fichero-server/tests/unit/db/test_storage_snapshots.py
- Depends on: 4.1
- Size: M
#### Step 4.4 — a broken project says what to do, and restore works on it (#8079, #8080)
- Behaviours: `data.recovery.project-says-what-to-do`, `data.recovery.restore-works-on-a-broken-project`, `data.recovery.restore-closes-every-connection`, `data.recovery.fatal-is-counted`
- Tests: test_restore_a_broken_project.py
- Size: M
#### Step 4.5 — one connect path, one managed database, one layout (#8081, #8056)
- Behaviours: `data.store.one-connect-path`, `data.store.one-managed-database`, `data.store.package-layout`, `data.store.one-process`, `data.migrations.open-is-bounded`
- Tests: test_one_connect_path.py
- Size: M
#### Step 4.6 — synced and network folders (#8082)
- Behaviours: `data.durability.local-volume`
- Tests: NewLibraryPanelTests.swift, test_volume_kind.py
- Size: S
#### Step 4.7 — model storage: whole, deletable, hashed (#8083, #8084, #8085)
- Related: the store's location, move and verify are `ai/ai-settings.md` §N, Settings › Storage (#8204); a move reuses the hash check of `data.models.integrity-by-hash`.
- Behaviours: `data.models.installed-means-whole`, `data.models.delete-frees-what-it-says`, `data.models.landing-is-whole-or-absent`, `data.models.integrity-by-hash`, `data.models.cards-survive-power-loss`
- Tests: test_model_storage.py (in `fichero-server/tests/unit/llm/`)
- Size: L (split: installed and delete; landing; hashes and cards)
#### Step 4.8 — the memory budget says what it leaves out (#8094)
- Behaviours: `data.memory.budget-names-what-it-leaves-out`
- Tests: fichero-server/tests/unit/core/test_duckdb_memory_budget.py
- Size: S

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | the quit and restart waits; the synced-folder rule | `fichero/Tests/Unit/general/Services/…` |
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

## Open questions for the creative director

- P1 to P7 above.
- Does the app database move to SQLite? Proposed: choose after DuckDB 2.x is measured.
- Is a format number that makes an old app refuse a project acceptable, given two Macs on different versions?
- What does the person see when a WAL was set aside: an alert at launch, or a note in Activity?
- May the quit wait grow from 2 s to 5 s?
- Is `data.migrations.only-at-open` made true, or dropped in favour of `data.durability.alter-through-one-door`?
- What are the crash-loop guard's window and limit (`data.recovery.crash-loop-is-seen`)? They must stop an engine
  that dies every 74 s and leave alone one that dies once an hour.
- Is a package in a cloud-synced folder (iCloud Drive, Dropbox) supported for more than one Mac? Lance commits by
  rename and compaction deletes files; two Macs on one package would write the same table, with no lock between
  them. Until it is ruled, the engine only names the volume (`volume_kind`, `volume_warning` on
  `GET /api/registry/open`: network volume or synced folder) and the app warns once per library at open; nothing
  refuses (#8082).
- Are roles keyed by the library's path or by its UUID? The database review suspects the path and did not verify
  it; a moved or renamed package would then lose its roles.
