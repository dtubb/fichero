# Fichero Builder: a second client (Writing System)

Assessment only. Read from the live checkout `builder-live/` (at `origin/integration`). "Verified" means I read the line; "inferred" means I did not run it. Paths are relative to the repo root; `P/` = `fichero-builder/fichero_builder/`.

## Recommendation

- **Do not fork.** Make the engine config-driven in place (about eight small hooks, section 2), then extract it to its own repo (section 4). Most of the engine is already config: the ladder, jail, models, machines and land branch come from `harness.toml`.
- **First blocker is packaging, not config.** `fichero-builder/` has no `pyproject.toml`, and eight modules find `scripts/` through `Path(__file__).parents[2]`. A second repo cannot install the package as it stands.
- **Spec pipeline is the real rewrite.** Tag parsing is duplicated in four places and is bound to `gh` and to `dtubb/fichero`. A `who` field plus an OmniFocus sink needs a small sink interface (the `WorkStore` Protocol exists in `P/work_store.py` but nothing calls it yet).
- **Local models via Pi: the plumbing exists, the pipeline does not use it.** The queue always starts `kind="claude"` workers and the review runs on Claude. Do this after extraction, as a separate track.
- **Start the second client small:** its own state dir and root, `[check]` made of `guard` scripts, no build, no remote, no jail at first.

## 1. Fichero ties

| Tie | Files (line) | Config already? |
|---|---|---|
| Land branch `integration` | `P/console.py:613,679,755,822,851,867`; `P/order.py:48,95`; `P/queue.py:82,305,556,776,835,1779,1859,2195,2217,2250`; `P/issue_reconcile.py:41` | Partly. `[land].branch` is read at `console.py:613`, `console.py:679`, `queue.py:1779`, `order.py:95`. The rest is a literal fallback. |
| `main` as release base / "main is protected" | `P/console.py:584-596,855-857`; `P/nightly.py:253`; policy rule text in `harness.toml` | No. `origin/main` is hard-coded in release/console code. |
| Repo slug `dtubb/fichero` | `P/issue_reconcile.py:39`; `scripts/spec_pipeline.py:79` | No. `console.py:608` and `work_store.py:44` already use gh's `{owner}/{repo}` placeholder. |
| State dir | `P/journal.py:15-17`; `P/__main__.py:19-24`; `P/watcher.py:27` (`~/.config/fichero-builder/harness.local.toml`) | Yes. `--state`, `FICHERO_BUILDER_STATE` and XDG all work. The names are Fichero's, and the launchd label is `local.builder.<name>` (`queue.py:1098`). |
| `/Users/Shared/fichero-*` | `harness.toml` `[check]` python/path/build_tree/engine_repo, `[land].pinned_dir`, `[jail].workroot`; `P/measure.py:149` (default python `/Users/Shared/fichero-worker/venv/bin/python`) | Yes, except `measure.py:149`. |
| `fichero-worker` OS user | `[jail].user`; `P/jail.py` takes it as a parameter | Yes. Only `harness.toml` names it. |
| Spec tags `[OK]/[GAP]/[BROKEN]/[PARTIAL]`, ids like `dev-workflows.run.x` | `P/issue_reconcile.py:43-53`; `P/landed.py:149-150,226,245`; `P/check_tool.py:1894`; `scripts/spec_pipeline.py:112,166`; `scripts/check_spec_broken_has_issue.py:46-48` | No. Regexes are literals. |
| Spec/milestone layout (`> Milestone:`, `> **Status: APPROVED`, `## Build order`, `#### Step N.M`) | `P/steps.py:14-16,31-37`; `P/milestone.py:16-19`; `P/issue_reconcile.py:40,53,370`; `scripts/check_spec_build_order_shape.py` | No. `SPEC_ROOT="docs/contributor_manual/specs"` is a literal (`issue_reconcile.py:40`). |
| Scripts found next to the package | `P/work.py:24`; `P/run.py:21`; `P/start_tool.py:21`; `P/milestone.py:19`; `P/check_tool.py:923`; `P/perf_rung.py:21`; `P/profiles.py:13` | No. All `parents[2]/"scripts"`, so the package must sit inside a repo that has `scripts/harness_*.py`. |
| Check scripts by name | `scripts/lane_ready_check.sh` (`harness.toml [check].ready`, `P/work.py:564`); `scripts/check_*.py` via `guard_glob`; `check_xcode_warning_ratchet.py` (`check_tool.py:923-942`, `perf_warnings.py`); `check_swiftlint_warning_ratchet.py` (`__main__.py:215`) | Mostly yes (`ready`, `guard_glob`, `guard_skip`). The Xcode ratchet is code. |
| Xcode/Swift rungs | `P/check_tool.py:764,957,1117,1236`; `P/lint.py:40` (swiftlint); `P/build.py:35` (`fichero/Configs/Version.xcconfig`); `P/work.py:458-508` (paths `fichero/`, `fichero-server/src/`, generated contract files) | Partly. `[check].build/build_paths/daily_builds` are config. The `xcodebuild` name checks and the paths in `work.py` are code. |
| Python product assumptions | `P/check_tool.py` red-on-base/pytest (`_needs_red`, `test_globs`); `P/perf_profiles.py:22` (`fichero_server/`); `perf_*`, `measure.py` | Config-gated. Perf/security are off unless `[check.perf]`/`[check.security]` exist. |
| Release: DMG, TestFlight, Sparkle, Netlify, notarytool | `P/nightly.py:114,219`; `P/release_run.py`; `P/build.py` | Not config. They only run from `[nightly]` and the `release` verbs, so a client that never calls them is unaffected (inferred). |
| Trailer `Written-By: <MODEL> using <HARNESS> using Fichero Builder` | `P/policy_hook.py:64,71`; `P/profiles.py:23-27`; `P/order.py:71` | No. A literal in a regex. |
| Behaviour trailer `Behaviour: <id>` flips a spec line to [OK] | `P/landed.py:149,231` | No. |
| Labels `step:N.M`, `type:*`, `needs-spec`, milestone = spec stem | `P/steps.py:88-110`; `P/issue_reconcile.py:557`; `[triage.labels]` | Partly. Triage labels are config; the others are literals. |
| Tests live in the Fichero ladder | `harness.toml`: `red_paths`, `python_path`, `whole_tests` for `fichero-builder/`; some builder tests are under `fichero-server/tests/unit/workflows/` | n/a (see section 4) |

## 2. Pointing it at another repo

**Mostly yes by config. Not yet without touching code.**

Verified:

- `check_tool.load(root)` (`P/check_tool.py:94`) reads `<root>/harness.toml`. It fails closed on unknown `[check]` keys. It ignores unknown top-level tables, so extra keys are safe.
- `models.load`, `jail.load`, `mcp_servers` and `console` all read `<root>/harness.toml`. `--root`/`--state` are passed to every verb, and `queue.py:1073,2074` re-invokes itself with them.
- The rung list is fixed (`RUNGS`, `check_tool.py:2071`). Every rung that has no config is skipped (`ready` empty, no `guard_glob`, no `build_paths`, and so on). `guards` runs any `scripts/check_*.py`, which is where Tinderbox export, Pandoc citeproc, word-limit and link checks fit with no code change.
- `[loop].only`, `[queue].workers`, `[machines]` and `[check].build_remote` are plain config.

Gotchas for a prose repo:

1. **Empty `red_paths` means every diff owes a failing-on-base test** (`_needs_red`, `check_tool.py:2053-2055`). Set `red_paths` to a prefix nothing matches, such as `["scripts/"]`. This is config only.
2. **`min_guards`** makes fewer guards than that a non-green result. Set it to the real count.
3. The `Written-By ... using Fichero Builder` trailer is enforced by the commit-msg hook. A second client's workers get that trailer unless the code changes.
4. The package uses its own checkout's `scripts/harness_*.py` (`work.py:24`). Pointing `--root` at the other repo works only if those scripts are generic. They are thin wrappers, but I did not read them all (inferred).
5. `engine_repo` and `[land].pinned_dir` must be set. `work.py:387` indexes `rules["check"]["engine_repo"]` and `rules["land"]["pinned_dir"]` directly, so a missing key raises `KeyError` (verified).

**Smallest code hooks, each with its file:**

| # | Hook | Change |
|---|---|---|
| 1 | `[land].repo` (gh slug), default `{owner}/{repo}` | `P/issue_reconcile.py:39`; `scripts/spec_pipeline.py:79` |
| 2 | One `land_branch(root)` helper used everywhere; `[land].release_branch` (empty disables the main/PR logic) | `P/queue.py:82,556,1859,2195,2217`; `P/console.py:584-596,855`; `P/nightly.py:253`; `P/issue_reconcile.py:41` |
| 3 | `[policy].product = "Fichero Builder"` for the trailer | `P/policy_hook.py:64,71`; `P/profiles.py:27`; `P/order.py:71` |
| 4 | `[harness].scripts_dir` (default `parents[2]/scripts`), or ship `harness_*.py` inside the package | `P/work.py:24`; `P/run.py:21`; `P/start_tool.py:21`; `P/milestone.py:19`; `P/check_tool.py:923`; `P/perf_rung.py:21`; `P/profiles.py:13` |
| 5 | `[check].rungs = [...]` to pick or reorder from `RUNGS`, plus `[[check.rung]]` for a custom argv rung | `P/check_tool.py:2071,2116-2126` |
| 6 | State/label names (`FICHERO_BUILDER_STATE`, `local.builder.*`) from `[harness].name` | `P/journal.py:15`; `P/__main__.py:19`; `P/queue.py:1098` |
| 7 | Pinned-copy path `fichero-builder/fichero_builder` becomes a config value | `P/work.py:87` |
| 8 | `measure.py` default python from `[check].python` | `P/measure.py:149` |

These are about 60 lines. No hook needs a new subsystem.

## 3. Spec pipeline and a `who` tag

`spec_pipeline.py` is not in the builder package. It is `scripts/spec_pipeline.py` (1391 lines). It loads `scripts/check_spec_broken_has_issue.py` by file path (line ~118) for the behaviour-line parser. It is documented as superseded by `building-fichero-locally.md` (`specs/harness/spec-pipeline.md` header), and it is network-bound to `gh` and `dtubb/fichero`.

**What parses tags, and where (verified):**

| Parser | Format |
|---|---|
| `scripts/check_spec_broken_has_issue.py:46-48` | id regex plus a BROKEN-family tag; `_iter_behavior_blocks` is the shared block reader |
| `scripts/spec_pipeline.py:166` | `TAG_RE_ALL`, adds OK, PROPOSED, CONVENTION; `BROKEN_LIKE_TAGS` at `:112` |
| `P/issue_reconcile.py:46-48` | `**[TAG]**` bold-only, with an `OWNER_AFTER_TAG_RE` parenthesis; `DONE_TAGS={OK,BUILT}` |
| `P/landed.py:149-150,226,245` | retag on a `Behaviour:` trailer; `OPEN_TAGS` |
| `P/check_tool.py:1894` | strips tags when it compares acceptance |
| `P/steps.py:14-16`; `P/milestone.py:16-19` | build-order grammar |

These regexes are not shared. Each module has its own copy, so a new field needs the same edit in four or five places.

The template (`docs/contributor_manual/specs/_TEMPLATE.md`, the one spec template since #8514) is prose with Fichero content (milestone = spec stem, Manual path, three anchors, `gh api repos/dtubb/fichero`). It is plain Markdown, so a second client can ship its own copy. Nothing in the engine reads the template.

**Pluggability: low for tags, medium for sinks.**

- `WorkStore` (`P/work_store.py:16-23`, seven methods, only a `GithubStore` exists) is the right seam. Its docstring says no verb calls it yet; `console.py`, `milestone.py` and `landed.py` still run `gh`. `steps.py` and `issue_reconcile.py` call `gh` directly.
- The `gh` argument is injectable (`GH`, `--gh`, a `run` callable), which the tests rely on. This is how a fake sink would plug in.

**Minimal change for `who` plus OmniFocus:**

1. Define the tag once. A new module (for example `P/spec_tags.py`) would hold the id, status-tag and `who` regexes, with `who` as `(who: human|script|model)` after the tag, or a `who:` token. The five parsers import it. It must stay backward compatible: no `who` means `model`.
2. Route by `who` where an issue would be filed. `model` goes to `WorkStore.create` (GitHub). `human` goes to a new `OmniFocusStore` implementing `WorkStore`. `script` files nothing; it must name a script, and the check ladder runs it as a guard.
3. OmniFocus through its MCP server is only available from an agent session. The builder is plain Python, so `osascript` (a JXA call) is the stdlib route. The MCP route needs an agent in the loop, and an agent writing the task does not fit the deterministic conductor. Prefer `osascript`, behind the same Protocol.
4. `Store` needs a notion of "done". An OmniFocus task completes when a person ticks it, so a `closed(id)` read is needed. Reconcile (`issue_reconcile.py`) would then flip a human behaviour to `[OK]` when its task completes.

Cost estimate (inferred): about 200-300 lines plus tests. The risky part is the reconcile step, which today assumes issue numbers `#N` and `Fixes #N` (`issue_reconcile.py:49-50`). Human tasks need another id scheme.

## 4. Extraction route

**Recommend: extract to its own repo (for example `dtubb/builder`) with Fichero as one client.** The reasons for staying are all real (below), but they are costs of the current layout, not arguments for keeping it.

Why stay: the builder is judged by Fichero's own ladder; the live loop runs from `builder-live` (a checkout of the Fichero repo, at `origin/integration`); workers' jail root is a Fichero clone; pins come from `[check].engine_repo`. Changing the engine under a running loop is exactly what the pinned-copy design protects.

Why leave: scripts and tests are mixed into the product repo (`parents[2]/scripts`; builder tests in `fichero-server/tests/unit/workflows/`); the builder is tied to one release cadence; a second client would otherwise have to vendor a Fichero repo.

**Ordered steps (the running loop is never touched until step 7):**

1. **Make it installable in place.** Add `fichero-builder/pyproject.toml` (stdlib only, console script `builder`). Verify `pip install -e` works in a scratch venv, and that `python -m fichero_builder` still runs from the old path. Nothing else changes.
2. **Land the config hooks** (section 2), each default equal to today's literal. Verify with the existing 70 `fichero-builder/tests/` files, plus the ladder and the pinned copy. The loop picks the change up through the normal pinned-copy path.
3. **Move `scripts/harness_*.py` and `lane_ready_check.sh` next to the package**, or point `[harness].scripts_dir` at them. Keep thin wrappers under `scripts/` so Fichero's `harness.toml` paths are unchanged. Verify that `check_tool.RATCHET_SCRIPT` and `perf_rung` still resolve.
4. **Split the tests.** Move builder tests out of `fichero-server/tests/unit/workflows/`, so the package tests run with no product imports. Verify with a venv that has no `fichero_server`.
5. **Create the mirror repo** with `git subtree split` or `git filter-repo --subdirectory-filter fichero-builder` (plus the scripts). Keep history. For a time, `integration` stays the source and a job pushes the mirror. Verify that the mirror's CI (stdlib venv) is green and its history is complete.
6. **Run a second loop for the Writing System from the mirror**, with its own `--root`, `--state` (a new dir), `harness.toml`, no jail first, one lane, guards only. Verify: one step goes brief, worker, check, review, land on a scratch branch. Fichero's loop is untouched.
7. **Switch Fichero's loop last.** `builder-live` installs the package from the new repo at a pinned tag. Keep the old copy until one full night (the 00:00 freeze, the nightly build) passes. Verify: journal rows, `queue.json` unchanged, a landing and a re-pin. Then delete the in-tree copy and make the mirror the source of truth.

The self-judging problem (the builder's ladder checks the builder) goes away only at step 7. Until then both sides have to stay green.

## 5. Local models via Pi

Context: an earlier open-model trial (2026-10-18) did not match the Haiku/Sonnet results, and a Qwen lane trial exists (`lane-qwen`, `lane-qwen2` in `harness.toml`). That is context, not a verdict. The owner's target is Qwen3-Coder-Next; `[spend].prices` already has a `qwen3-coder-next` row.

**Done (verified):**

- `P/pi_rpc.py`: `pi --mode rpc`, `prompt`/`steer`/`abort`/`get_session_stats`, a `Procs` set for `run` (`pi_procs`, line 175), a refusal when the model has no price (`priced`, line 163).
- `agents/adapters/pi/policy.ts`: a `tool_call` extension that sends each call to `pi_rpc policy`, which reuses `policy_hook.check`. It fails closed on a crash, a timeout or any answer except `ALLOW`. Pi's tool names map to the policy's; unknown names are refused.
- `P/session.py:parse_session` reads Pi and Claude JSONL, including Pi's per-turn `cost`.
- `P/budget.py:refusals` exempts Pi from the price table, because Pi sessions carry their own price.
- `pipeline/pi-agent/models.json` declares an `omlx` provider (`qwen3.5-9b`, a local OpenAI-compatible endpoint, context 65536, cost 0).
- `[models]` has a `providers = ["claude-code","anthropic","omlx"]` list and `models.for_role` refuses a role whose provider is unknown.

**Missing:**

1. **The queue never starts a Pi worker.** `queue.py:1978` hard-codes `kind="claude"`. Only the standalone `builder run --kind pi` path (`__main__.py:668-686`) uses Pi. The `provider` in `[models]` is not consulted when a lane starts.
2. **Adapters.** `adapters.py:get` knows only `ClaudeCode`. The spec marks `agent-profiles.adapter.pi` `[PARTIAL]` (#6631): no system-prompt mechanism, no `mcp.json` for Pi, and no agent dir under `fichero-builder/agents/adapters/` (only `claude-code` exists).
3. **MCP.** Claude workers get `jcodemunch`/`jdocmunch` through `--strict-mcp-config` (`start_tool.py:119`). `pi_rpc.start` runs `--no-extensions` and loads only the policy extension, so a Pi worker has no code index. The spec says a Pi worker with the servers missing must refuse; I did not find that refusal in code.
4. **Review runs on Claude.** `[models].reviewer`/`reviewer_fast` are `claude-code`, and `work.py:do_review` runs `scripts/harness_review.py` (a Claude session, inferred from `scratch.py:16`). `review_lenses.py` and `prompts/review-common.md` are written for a strong reviewer. A small local reviewer is the weakest link (inferred).
5. **Claude-only features in the worker path:** a `PreToolUse` hook and a `commit-msg` hook (`start_tool.py:88-113`), a handoff hook (`run.py:125`, `scripts/harness_handoff_hook.py`), `--dangerously-skip-permissions`, and `~/.claude/projects/<slug>` session files (`run.py:25-30`). For Pi, the policy extension replaces the first; the commit-msg hook still applies (it is a git hook). The handoff-at-85%-context mechanism has no Pi equivalent: `[spend].handoff_tokens=175000` assumes a 200k window, and a 64k local model needs a different value.
6. **Protocol lines.** `run.py:118-119` (`DONE <sha>` and `WAITING: <q>`) are matched in the last assistant text, so they work for any model that follows the brief. A weaker model may not end its turn on the exact line (inferred). The `Behaviour:` trailer and the exact `Written-By` shape are other places a small model can slip.
7. **Cost and budget.** `session_usd`, `day_usd` and `watcher.price_for` assume priced models. Local models cost 0, so the caps never bite. `budget.machine()` and `[loop].disk_floor_gb` do not know that a 30B-plus model uses most of the RAM. The "N x model RSS < free RAM" rule is in memory notes, not in code.
8. **Tool calling.** Whether Qwen3-Coder-Next calls tools reliably through Pi's `openai-completions` is not tested here. Context length and prompt size (brief plus rules plus MCP output) are the likeliest failure.

**Order of work:** (a) route `kind` from `[models]` in `queue.py:1978` and the work path; (b) give Pi the index MCP and the refusal; (c) start with a mechanical lane (guards and lint-style steps), review still on Claude; (d) only then try a local reviewer, measured against Sonnet on the same diffs.

## Owner decision and next steps

**Decision (2026-11-24):**
- No fork. The engine is made config-driven in place, then extracted.
- Steps 1 to 3 of section 4 go ahead now. Steps 4 to 7 wait until the Writing System has run one step through a loop.
- Nothing is done on `integration` on the writing client's behalf.
- The running Fichero loop is not changed for it.

**Queued (Fichero builder lane, as the next three steps after the one in flight):**

| Step | What | Done when |
|---|---|---|
| `client-1` | `fichero-builder/pyproject.toml` (stdlib only, console script `builder`, package data for `console.html`; `agents/adapters/pi/policy.ts` is read from the folder) | `pip install -e` works in a scratch venv, and `PYTHONPATH=. python -m fichero_builder` still runs from the old path (the live loop runs that way). |
| `client-2` | The eight hooks in section 2's table, each defaulting to today's literal. `work.py`'s direct `engine_repo`/`pinned_dir` reads refuse with a message instead of `KeyError`. | Per hook, one test that the default reproduces today's value and one that a set value is used. The existing tests are unchanged and green. |
| `client-3` | `harness_*.py`, `lane_ready_check.sh` and the other `parents[2]/scripts` lookups move into the package, found through `[harness].scripts_dir` (default: the package's copy). Thin wrappers stay at the old `scripts/` paths. | Guards and the ready check are green. A test finds the scripts from an install outside a Fichero checkout. |

Each step lands through the normal ladder and review, so Fichero's own checks judge it. The live loop picks the steps up the usual way.

**Answers:**

1. **Which spec pipeline is current?** Both, at different levels.
   - `scripts/spec_pipeline.py` is the live tool: `status`, and the rules that a `[BROKEN]` needs an open issue and the milestone must match. Its tests are in `fichero-server/tests/unit/scripts/test_spec_pipeline.py`.
   - `building-fichero-locally.md` is the live spec that governs it, under the `pipeline.*` behaviours. The older `spec-pipeline.md` is marked SUPERSEDED (2026-11-18) and only keeps old links working.
   - Copy the tool's patterns and the spec's behaviours. The newer verbs, `builder steps` and `builder milestone`, are the current way a spec's build order becomes issues and briefs.
2. **The `who:` tag with no engine change:** no objection. Make human steps GitHub issues labelled `who:human`, and mirror them into OmniFocus with a script on the writing side. That needs nothing from the engine.
   - **Keep `spec_tags.py` out of step 2.** Step 2 must be defaults-only, so that Fichero's behaviour provably doesn't change.
   - A shared tag parser means rewriting the tag regexes copied across four or five modules (`issue_reconcile.py`, `steps.py`, `milestone.py`, `spec_pipeline.py`, the spec guards). That carries behaviour risk on Fichero's side.
   - Propose it as its own step, after the Writing System's first loop run shows which tags it really needs.
3. **The commit to pin:** reported here, and to the owner, when `client-3` lands. Pin that SHA. Run the package from it with your own `--root`, `--state` and `harness.toml`.
   - A prose repo needs `[check].red_paths` set to a prefix that matches nothing (see section 2, gotcha 1).
   - Set `min_guards` to your real guard count.

**Commit to pin:** `f23dd7ab17e258559f90feeecd57354cd28295a1` on `integration` (2026-11-25 10:35: the client unblock — `[jail].enabled = false`, empty rung lists, root-relative scripts, `[land].boundary`, `[brief].template` — and the Step 1.5 spend cap; earlier, 03:06: steps 1–3 landed: pyproject `be1c6bf`, config hooks `618e999`, scripts beside the package `0944369`). Install with `pip install -e fichero-builder` from a checkout at that commit; the eight hooks default to today's Fichero values, so set them in the client's own `harness.toml`.
