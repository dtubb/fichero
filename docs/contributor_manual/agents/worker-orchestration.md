# Worker Orchestration

Moved word for word from AGENTS.md (#8491).

Fichero is built by AI coding agents, **one layer deep** (spec:
`docs/contributor_manual/specs/harness/dev-orchestration-harness.md`). The shape:

- **Manager = the interactive session (Fabel).** Fast, cheap, always-on. It coordinates,
  does the design/root-cause/review, owns the verify gate, and dispatches workers. It does
  not grind implementation itself when a worker can.
- **Workers = sonnet by default, opus on escalation.** sonnet writes the specced feature +
  its tests, bulk/mechanical edits, doc sweeps; opus is only for hard root-cause debugging,
  tricky design, or deep review. One layer — a worker does NOT spawn its own managers.
  Route DOWN for writing, escalate UP only for reasoning.

One dispatch mode (2026-10-16: the tmux worker launcher and its manager inbox were
removed; nothing had used them since early September):

- **Subagents (the `subagent` / `Agent` tool)** for any bounded task that reports back within the turn
  (context-isolated, no plumbing), on the model the maintainer names (sonnet by default). One worker at a time
  in a worktree, unless their files are disjoint. A long piece of work is a chain of subagent calls from the
  interactive session, logged to a file under `agent-work/status/` and stoppable by a `agent-work/STOP` file.
- A worktree for work that must not touch the integration checkout is made by hand under
  `~/code/fichero-worktrees/<name>`, **from the branch's HEAD sha** (`git worktree add <path> <sha>`), never
  from stale local `main` or `origin/main`, which would miss unpushed commits. Right after `worktree add`, set its
  author: `git -C <path> config --worktree user.name Claude && git -C <path> config --worktree user.email noreply@anthropic.com` (the repo default is the maintainer; without this, a commit that forgets `--author` is his). A repo that
  refuses `--worktree` ("cannot be used with multiple working trees") needs `git config extensions.worktreeConfig true` once.
- The manager **reviews** each worker's output (ponytail lens plus `/code-review`),
  **build-gates** it, runs `verify_all`, then **merges via PR**, closes the issues,
  and **re-dispatches** the next batch. It checks in on workers about every 15 minutes.
- **Then it CLEANS UP.** Lifecycle: issue → worktree → integrate + build-verify →
  **close the issue** → **remove the worktree AND delete its branch** (`git worktree
  remove`, never `rm -rf` a sibling worktree; then `git worktree prune`). Merged
  worktrees left lying around rot into stale-code and phantom-diff hazards. Keep only
  worktrees with an ACTIVE worker or genuinely unintegrated commits.

Workers never push to shared branches for the manager; the manager owns the merge.
This keeps one Xcode and one full-suite run as the gate while many workers grind in
parallel, isolated worktrees.

**Spec-lead development — the systematic loop, every surface, every time** (authority:
`docs/contributor_manual/TESTING-CONSTITUTION.md` + `TEST-TEMPLATE.md`; run the design half in **plan
mode** with a **ponytail lens**). One `<name>` binds four artifacts — spec, GitHub milestone,
tests (tagged), docs. The eight steps:
1. **Prior art first** — survey how the field solves this (DH standards, NLP/NLG, Hugging Face,
   libraries) and cite what we reuse. Don't invent what the field has solved.
2. **Spec** — DRAFT a one-line-per-behavior spec (`specs/<name>.md`, format per `_TEMPLATE.md`).
3. **Approve** — the design lead approves the intent; flip APPROVED + declare the milestone.
4. **Test-first, per surface it touches** — **server (pytest) · MCP · CLI · Swift unit · UI-Mac
   (XCUITest) · iPhone · iPad**. Cross-surface invariant + capability-availability tests HARD-GATE.
5. **Reuse, don't duplicate** — search for an existing code path first (we too often grow a SECOND
   implementation); extend it, never add a parallel one.
6. **Implement** to green.
7. **Verify** — the gate (`verify_all`).
8. **Document both audiences** — contributor docs AND the user manual (reuse the snapshot as the
   screenshot). A regression isn't fixed until a test that would have caught it exists.
