# Builder Projects guide

One convention for every GitHub Project that Builder runs. Builder, its workers and the manager follow it, and Builder's project sync (#9352, #9319) enforces it. Owner ruling 2026-12-31: all Builder-run Projects are consistent (#9435).

This guide is generic. It names no private repository and quotes no private content.

## 1. Milestones are the Build order

- One milestone per Build order value.
- The Build order field is single-select, with options named `NN Name` (two digits, a space, a name). `00 Unranked` is the first option.
- A step's milestone and its Build order value are the same `NN Name`. A mismatch is a finding (section 7).

## 2. Fields every Project has

Same names, same types, in every Project.

| Field | Type | Values |
|---|---|---|
| Status | single-select | Todo, In flight, Blocked on owner, Result in, Adopted, Dropped |
| Build order | single-select | `NN Name`, `00 Unranked` first |
| Order | text | `NN.Wn.SSS`: build order, wave, sequence (e.g. `12.W2.004`) |
| Wave | number | the wave inside the milestone |
| Step | text | the step number in its spec, e.g. `1.4` |
| Kind | single-select | Spec, Step, Experiment, Source, Bug, Review, Writing |
| Stage | single-select | the project's own pipeline stages |
| Public issue | text (link) | a dtubb/fichero issue, when the item has one |

Project-specific fields are allowed. Each one is listed here so a reader knows it is deliberate: Collection, Script, Hand, Track. A field that is neither above nor in this list is a finding.

## 3. Hierarchy

- One spec parent issue per spec.
- Each step is a GitHub sub-issue of its spec's parent issue.
- Ordering between steps is a blocked-by link (a step's `After:` line becomes a blocked-by link). Do not encode it only in Order.
- A wave is a parallel batch inside a milestone: steps of one wave have no blocked-by link between them.

## 4. Views

Every Project has these three views, with these names.

- **By build order**: grouped by Build order, sorted by Order.
- **Batches**: grouped by Build order, then Wave, sorted by Order.
- **Now**: a board with one column per Status.

## 5. Who sets what

- Builder sets Status as a step moves: In flight when a worker takes it, Result in when the worker reports, Adopted or Dropped when the item closes, with the evidence in the closing comment. Blocked on owner is set when a question waits for the owner.
- Builder's project sync writes Build order, Order, Wave and Step from the spec. A person does not hand-edit them.
- A new item goes through the one intake (#9351), which places it (milestone, Build order, Wave) and deduplicates it. Nothing is added to a Project by hand.
- A Fichero bug found in a research Project goes to dtubb/fichero in generic words (no private text), and the Project item links back through Public issue.

## 6. Order format migration

Fichero 1.0 today holds a numeric Order that the sync writes. Decision: it moves to `NN.Wn.SSS`; it does not stay numeric, because a numeric Order cannot be grouped by wave and drifts from the Build order and Wave fields.

1. The sync reads both formats. A numeric Order is read as the sequence `SSS` of its item, with `NN` and `Wn` taken from the item's Build order and Wave fields.
2. The sync writes only `NN.Wn.SSS`. Its first run after the change rewrites every numeric Order, keeping the relative order of items.
3. Once the check (section 7) reports no numeric Order in any Project, the numeric reader is deleted.

`SSS` is zero-padded to three digits so a text sort equals the intended order. `NN` is the Build order number and `Wn` is the wave (`W1`, `W2`, ...).

## 7. Checks

`scripts/check_builder_projects.py` (spec: `docs/contributor_manual/specs/harness/building-fichero-locally.md`, section P) lists every Project item that:

- has no milestone, no Build order, no Order, no Wave or no Status;
- has a Status, Kind or Build order option that is not in section 2;
- has a milestone that differs from its Build order;
- has an Order that is not `NN.Wn.SSS` (a numeric Order is listed as `legacy`, until section 6 step 3);
- has a Project field not in section 2 or in the list of project-specific fields.

It reports; it never fails the build (exit 0 whether or not it lists anything). It exits non-zero only when it cannot read a Project, so an unreadable Project is never mistaken for a clean one.
