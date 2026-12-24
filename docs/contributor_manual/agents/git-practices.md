# Git Practices

Moved word for word from AGENTS.md (#8491).

**Full layout + process: `docs/contributor_manual/specs/harness/git-worktree-workflow.md`** — one repo
(`~/code/fichero/.git`), worktrees as ephemeral branch-views, everything pushed via `main`;
branch-off-`origin/main`, the integration gate, keep-updated-via-GitHub, and cleanup. The essentials:

Short-lived **lane branches** (one worker, one worktree under
`~/code/fichero-worktrees/<name>`, branched off `origin/main`) merge into an
**integration branch** when 2+ lanes must land together; the manager gates the
combined diff there (full suite, 0 failed) before fast-forwarding to `main`.
Delete a lane branch once its commits reach `main` — nothing is lost, commits
stay reachable by SHA / `git log --grep` / the closed issue.

**Commit, never stash.** Park interrupted work as a WIP commit on the lane
branch — a stash doesn't survive a worktree teardown. Baseline-diffing happens
in a **separate worktree**, never stash-and-checkout in the same one.

**Bring an agent up to speed with data, not a long-lived branch:**
the GitHub Project and its milestones (`scripts/choose_next.py`) for "what's next", `*_STATUS.md` /
fabel-review docs for "what's the current state", commit-scope grep (`git log
--grep '(#1234)'`) for "what happened and why" — not a branch several agents
keep rebasing onto.

**Verification runs in the foreground.** Any agent whose job is "verify then
commit" blocks on its own check and commits in the SAME turn it sees the
result — never a background test + a `Monitor` + pause, or the turn ends
before the result lands and the agent loops without ever committing.

**Path-keyed guardrails move with the file.** A commit that moves, renames, or
splits a file must update every `scripts/check_*.py` `TARGET_FILES`-style
constant and guardrail allowlist in the SAME commit (see "A `pytest -k` subset
skips the architecture guardrails" below) — the guardrail's own test files are
part of the gate, not optional.

### Manager loop — use the scripts, don't improvise

The manager drives work through these scripts. **Do not hand-pick issues, hand-edit the milestone order, or `gh issue create` by hand** — that is how duplicate/mis-placed milestones crept in.

1. **Pick next work** — `python3 scripts/choose_next.py [--json]`: walks the
   milestones in build order (`milestones.txt`, the snapshot of GitHub's order) and,
   in the first with ready work, the Project's issue order; returns the *ready,
   unclaimed* batch. With no network or token it names the first milestone.
2. **Size each issue** — `python3 scripts/dispatch_advisor.py <issue#>` → `mini |
   regular | frontier` worker class.
3. **Dispatch by lane label** — `backend` → codex · `client:swiftui` → claude ·
   `docs` → codex-docs. External worktree only, **commit-only, one build at a time**
   (serialize-builds rule). `needs-design` issues are NOT for free-model workers.
4. **File any new issue** — `scripts/file_issue.sh --title ... --type ... --lane ...
   [--milestone ...]` (`--dry-run` to preview). It validates the milestone is OPEN,
   enforces the 15 canonical labels, and auto-routes by keywords.
5. **On a red test** — `python3 scripts/tests_to_issues.py <junit.xml>` files one
   tracked issue per failing test so nothing is lost on a crash.
6. **Gate** from the **repo root** (contract tests read root-relative paths):
   `bash scripts/verify_all.sh --standard|--full`. Then merge via PR, close issues,
   re-run `choose_next.py`. Do NOT hand-edit ROADMAP order / milestone `due_on` —
   ask the board organizer to re-sort.

**Lane discipline:** two workers must never own the same file — overlap = an
unmergeable collision (see the disjoint-ownership rule). Before dispatching, check
the target paths don't overlap another live lane. When a collision slips through, the
worker that *wrote* the code reconciles it; the manager does not blind-`--theirs` a
test whose semantics it can't verify.

### Workers drain their issues one at a time

A worker is given one issue, or an ordered list of them. For each: smallest correct slice + a test
(red, then green) → commit-only (`Fixes #n`, authored as itself) → the next. It never stops-and-waits
between issues; the manager reviews each diff and gates. A design wall is recorded on the issue and the
worker moves on to the next. Completion is the commit and a comment on the issue, and a line in the run's
log under `agent-work/status/`; there is no inbox.

**Every worker uses jcodemunch + ponytail.** Navigate code via the jcodemunch MCP
(`search_symbols`/`get_file_outline`/`get_symbol_source`/`find_references`/
`get_blast_radius`), reading only the file about to be edited — never grep-dumps.
Write ponytail code: shortest working diff, stdlib/native/existing-dep before new
code, no speculative abstractions, delete over add, one runnable test per
non-trivial change, `ponytail:` comments for deliberate simplifications.

**Reusable prompts:** `agents/prompts/worker-loop.md` (the standing worker
contract) and `agents/prompts/manager-loop.md` (the manager cadence).
