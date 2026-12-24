# Overview: roles and the original AGENTS.md introduction

Moved word for word from AGENTS.md (#8491).

The single canonical agent/operational doc for Fichero. Every coding agent —
Codex, Claude Code, Claude-in-Xcode — reads this file (`CLAUDE.md` is a thin
pointer here). Product north-star: `CONSTITUTION.md`. Session-start / manager
skills under `agents/skills/` tell each lane its job.

Two roles, one layer (spec: `docs/contributor_manual/specs/harness/dev-orchestration-harness.md`):
the **manager** (the interactive session — coordinates, reviews, owns the verify
gate, AND integrates/merges) and the **worker** (implements + tests its own diff).
Start with `/session-start-manager` or `/session-start-worker`. Work happens on
the milestone branch this worktree is on — commit directly, no per-task branches.
