# The master order

Moved word for word from AGENTS.md (#8491).

**The one plan (owner, 2026-12-23, #8513/#8514).** The plan is the public GitHub Project "Fichero 1.0"
(https://github.com/users/dtubb/projects/16): one milestone per spec, in build order (each milestone's description
starts "Build order: N of M"); inside a milestone the order of work is the issue order in the Project, and the builder
tells each worker its step's place. `docs/contributor_manual/specs/milestones.txt` is a snapshot of that order,
generated from GitHub so the guards run offline; never hand-edit it, and read it only through
`fichero_builder.target_milestones`. The owner's rulings live in each spec's `## Decisions` section, dated; open
questions in its `## Open questions`. Specs hold no build order, and there is no other plan file
(`scripts/check_spec_milestones.py` refuses one). The vocabulary stands: a Recipe has Steps; a Step is a graph of Tools;
each Tool has its own instructions and typed inputs.
