# Performance sweep — find the slow and heavy parts, then keep them fast — Design Spec (#6600, #6610, #6589)

> Milestone: Builder
> Spec: building-fichero-locally.md (the one harness spec)

> **Status: SUPERSEDED 2026-11-18 (Phase 0 of `building-fichero-locally.md`).** Its behaviours were moved into that spec under their existing ids and tags (B (rung.not-run-is-visible, ratchet.*, output.row/table, warnings.*)); nothing was deleted and no id was renamed. This file stays so that old links resolve; read `building-fichero-locally.md`. The current specs for app and engine speed, which cite those ids, are `perf/app-speed.md` and `perf/engine-and-runner-speed.md` (#8272).

Moved ids (20; find each in `building-fichero-locally.md` by name): perf-sweep.source.app-log-phases, perf-sweep.source.engine-perf-lines, perf-sweep.source.engine-profiles, perf-sweep.source.app-profiles, perf-sweep.source.runtime-checkers, perf-sweep.source.xctest-metrics, perf-sweep.source.metrickit-and-field, perf-sweep.source.machines, perf-sweep.workload.set, perf-sweep.workload.corpus, perf-sweep.output.row, perf-sweep.output.table, perf-sweep.output.filing-rule, perf-sweep.ratchet.budgets, perf-sweep.ratchet.baseline-from-n-runs, perf-sweep.ratchet.noise-band, perf-sweep.warnings.from-the-result-bundle, perf-sweep.warnings.ratchet, perf-sweep.warnings.ranked-list-and-issues, perf-sweep.rung.not-run-is-visible

**Companion (2026-11-21):** what the product itself must meet, surface by surface (the scenarios at 5,000 and 50,000
items, the budget figures, where to profile and the test that pins each), is in `app-engine-performance.md`. This file
and `building-fichero-locally.md` say how a figure is measured and held; that one says which figures.
