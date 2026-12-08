# Recipes run: speed baseline (owner, 2026-12-08)

> Manual: TBD (the baseline table for `recipes-run.md` section 15).

The numbers behind `recipes-run.md` section 15 and `runner-reliability.md` D (`runner.speed.*`). Every figure here
was measured by the owner on their Mac (M1 Pro, 8 cores, plugged in) and reported in the issues named; a cell marked
"not measured" is owed from `scripts/soak_run.py --limit 30` and `scripts/runtime_matrix.py` on the iMac over the 30
public fixture pages (never the owner's library). The commit that builds a behaviour replaces its row with the
iMac's figures. No cell below is an estimate.

| Slow spot | Step | Pages a minute | CPU of the engine tree | Idle gap between stages | Model loads | Load vs work | Peak RSS | Cloud: in flight, tokens a page, cached | Source |
|---|---|---|---|---|---|---|---|---|---|
| Kraken one page at a time | find regions | about 1 (29 of 108 pages) | 110% (one core of 8) | not measured | not measured | not measured | not measured | n/a | #7329, #7335 |
| The stage barrier | find lines after find regions | not measured | not measured | step-major per batch: waits for every page | not measured | n/a | n/a | n/a | `recipes-run.md` 3 |
| Model load per step or folder | one step | not measured | not measured | not measured | one a step or folder | 65 s wall time for 8.7 s of work | not measured | n/a | #7329 |
| Cloud pages one at a time | review | about 3 (19.7 s a page; 92 pages in about 30 min) | n/a | n/a | n/a | n/a | n/a | 1 in flight, about 12.8k tokens, 0 cached | #7336 |
| Four outputs, four steps | normalise and translate | each step reads all 92 pages | n/a | n/a | n/a | n/a | n/a | 4 reads of each page | #7336 |
| Tie Text to Lines re-runs every page; embedding waits on Kraken | tie text, make a vector | not measured | not measured | not measured | not measured | not measured | not measured | n/a | to file |
| Activity window | the app, not the engine | n/a | the app at 68% of one core while Activity shows | n/a | n/a | n/a | n/a | n/a | #7329 |
| Progress and failures | every step | shows 0 of N while pages are done | n/a | n/a | n/a | n/a | n/a | n/a | #7334 |

## Owed

- The iMac run: `python scripts/soak_run.py <fixture folder> --limit 30` and `python scripts/runtime_matrix.py`, per step the columns above.
- An issue for the Tie Text to Lines and embed-wait row, filed by `fichero-builder-imac[bot]` with the label `filed-by-claude`
  (a worker has no GitHub token, so none is filed here).
