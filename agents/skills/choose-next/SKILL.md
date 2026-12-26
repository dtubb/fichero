---
name: choose-next
description: Manager picks the next work batch to delegate — reads the one plan (the GitHub Project's milestones in build order and its issue order), finds the first milestone with ready work, and returns 1 big issue OR 3–10 small same-milestone issues sized for a worker's context.
---

# /choose-next

Deterministic front of the manager loop: decide WHAT to delegate next, in the
right order. Do not implement — just select and hand off.

## Steps

1. **Read the plan (source of truth for order):** the GitHub Project "Fichero 1.0",
   one milestone per spec in build order (owner 2026-12-23, #8514):
   ```bash
   python3 scripts/choose_next.py --json   # milestones.txt order + the Project's issue order; offline: the first milestone
   ```
   **Pick the first milestone in build order that still has incomplete, ready work.**

2. **Find ready issues in that milestone:**
   ```bash
   gh issue list --milestone "<milestone>" --state open --limit 40 \
     --json number,title,labels --jq '.[] | "\(.number)\t\(.title)"'
   ```
   Skip anything with `status:in-progress` or an assignee (already claimed).
   Prefer issues whose guardrail/KNOWN_VIOLATIONS count is non-zero (real work).

3. **Size the batch** (worker-context economy):
   - **1 big issue** (a keystone / cross-cutting EPIC slice), OR
   - **3–10 small issues in the SAME milestone** (so the worker reuses context).
   Never mix milestones in one worker.

4. **Tag the batch** with the model + lane it needs:
   - cheap default: **Sonnet** (frontend Swift) / **codex 5.4-mini** (backend/tooling)
   - escalate to **Opus / codex 5.5** only for keystones (new stores, action layer,
     high-blast-radius).

5. **Output** (for the manager to hand to a subagent):
   - tier + milestone, the issue numbers, big-vs-batch, model, a one-line objective.

## Notes
- If the highest-incomplete tier is Tier 0 (gates), prefer building the missing
  guardrail/verify piece — gates first protect everything else.
- A verify run that auto-filed issues (see the gardener / verify_report.py) has
  already put fresh errors in the right milestone; this skill just picks them up.
