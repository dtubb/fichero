# Where the order of work lives

The plan is the GitHub Project: the public Project "Fichero 1.0"
(https://github.com/users/dtubb/projects/16), one milestone per spec, in build order (owner 2026-12-23,
#8513/#8514). See its milestones: each milestone's description starts "Build order: N of M", and inside a
milestone the order of work is the issue order in the Project.

- `docs/contributor_manual/specs/milestones.txt` is a snapshot of that order, generated from GitHub so the
  guards run offline. Never hand-edit it.
- The owner's rulings are in each spec's `## Decisions` section; open questions in its `## Open questions`.
- There is no other plan file here, and `scripts/check_spec_milestones.py` refuses a new one.

The plan files that were here and beside the specs (the master plan of 2026-11-28, the questions list, the
build order, the roadmap data, the June 2026 agents roadmap and the Alpha order of entities part 4) were
folded into the specs and deleted on 2026-12-23 (#8514); the commit that deleted them maps each old section
to its new home. The research pipeline map moved to `../architecture/research-pipeline.md`.
