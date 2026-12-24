# Where Things Live

Moved word for word from AGENTS.md (#8491).

Nothing new lands at the repo root. Root holds only governance docs (`AGENTS.md`,
`CONSTITUTION.md`, `CLAUDE.md`, `CONTRIBUTING.md`, `README.md`, `USER.md`,
`CHANGELOG.md`, `RELEASE_NOTES.md`), repo-wide config (`mkdocs.yml`,
`features.yaml`, `coverage-baseline.json`, `.swiftlint.yml`), and the
product/tooling directories below. A new note, report, or plan at the root is
misplaced — no exceptions.

**Agent scratch → `agent-work/`.** Never the repo root, never `docs/`.

| What you are writing | Where |
|---|---|
| Status / handoff / session notes | `agent-work/status/` |
| Plans, sequencing, dispatch batches | `agent-work/plans/` |
| Specs and design explorations | `agent-work/specs/` |
| Reviews, audits, QA logs, validation reports | `agent-work/reviews/` |

A `FOO_STATUS.md` belongs in `agent-work/status/`; one at the root is wrong by
construction.

`agent-work/` is listed in `.gitignore`, so a note that is worth keeping must be
added deliberately: `git add -f agent-work/status/<file>.md`. Scratch you do not
add stays local, which is the point.

**Builder and manager files.** The worktrees folder holds worktrees only. Manager briefs, handoffs, reports and
build logs live in the builder's state dir, under `manager/{briefs,handoffs,reports,logs}`. Everything else the builder writes
(logs, land snapshots, scratch) goes under its state dir or its scratch dir (`[jail].workroot`), never in `$HOME` or
the worktrees folder. `builder queue add` copies the brief it is given into `manager/briefs`, so a lane never
depends on a loose file.

**Product code.** Four peer products, one docs tree, one fixtures tree — full paths in
Key Paths below. Pure crud or superseded material is `git rm`-ed, not parked at the root.
