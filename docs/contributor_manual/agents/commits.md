# Commit Format and Attribution

Moved word for word from AGENTS.md (#8491).

Conventional commits — `feat:`, `fix:`, `chore:`, `refactor:`, `test:`, `docs:`, `style:`
— always referencing a GitHub issue: `feat: add tasks router (#420)`. GitHub Issues +
Milestones is the source of truth for the backlog. **File issues with the templates** in `.github/ISSUE_TEMPLATE/` (Bug: the spec behaviour it breaks; Spec task: the behaviours it delivers, UX and server), and name milestones after their spec, as in `docs/contributor_manual/specs/_TEMPLATE.md`. GitHub matches milestone names case-insensitively, so move issues by milestone NUMBER. Keeping GitHub tidy (legacy milestones folded, stale labels retired, fixed issues closed) is ongoing work in the `github-hygiene` milestone. **A commit that finishes an issue says `Fixes #N` in its body** (GitHub only auto-closes on main; `scripts/close_fixed_issues.py --apply`, run after each push to integration, closes them with a comment; then `scripts/issue_triage.py --check` must pass: every open issue older than 14 days is cited by a spec behaviour, or waits on the maintainer). Part still owed → label the issue `residue` and file the rest. Done but needing the maintainer's eyes on screen → label `needs-your-test`, saying what to try and which build has it. When the maintainer asks "what's the update?" or "what should I test?", answer by running `scripts/maintainer_queue.py` (deterministic, from GitHub): DECIDE (`needs-your-decision`: blocked on him: a ruling, token, credit or account), TEST (`needs-your-test`), OWED (`residue`) and CLOSED. Anything blocked on him gets `needs-your-decision` the moment it is found. Keep the tree clean as you go: every worktree's work merged into integration (or set aside with a reason on its issue), merged branches deleted locally and on GitHub, and no stray worktrees. **Before filing a bug or feature, search
existing issues** (`gh issue list --search "<terms>"` / `--state all`) and comment on the match
instead of opening a duplicate — the same reuse-don't-duplicate discipline we apply to code.

**Each agent is the AUTHOR of its own commits — NOT a `Co-Authored-By` trailer on a
human-authored commit.** The agent doing the work is the git *author* (Claude →
`Claude <noreply@anthropic.com>`, whatever model wrote it: the authorship checks accept no other, and the model is named in the trailer); the human who directed it is
not credited in the commit at all. The commit carries ONE trailer, `Written-By: <MODEL> using <HARNESS> using Fichero Builder`, naming the model that wrote the code (its display name) and the harness it ran in (owner 2026-11-16); no `Co-Authored-By`, no `Directed-By`; older commits keep theirs. This is what makes
`git log --author=Claude` and GitHub's contributor view cleanly separate agent work from the
maintainer's own edits — a `Co-Authored-By` line does not (it leaves the human as author). Every agent worktree
carries `user.name Claude` / `user.email noreply@anthropic.com` in its `--worktree` config, set at creation (the
repo default is the maintainer, kept for his checkout, `owner` and `integration`); the `-c` form below covers a
commit made anywhere else:

```bash
git -c user.name="Claude" -c user.email="noreply@anthropic.com" \
  commit -m "docs: fix faq models (#1234)

Written-By: Claude Opus 5.5"
```
