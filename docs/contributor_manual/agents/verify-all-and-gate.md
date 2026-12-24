# Verification (verify_all) and gate part

Moved word for word from AGENTS.md (#8491).

One gate, tiered. Run from the repo root:

- `bash scripts/verify_all.sh --fast` — swiftlint + ruff + `scripts/check_*.py` guardrails + version-date + OpenAPI model sync. Cheap; workers can run it.
- `--standard` — fast + backend pytest unit tests.
- `--full` — standard + platform legs (macOS Xcode build/test + the generic, device-less iOS Simulator compile gate; `--macos` / `--ios` to select). The manager owns `--full`.

Backend pytest needs `PYTHONPATH=fichero-server/src`; write-suites need their `FICHERO_RUN_*` flag. Parse the summary — merge only on **0 failed**. The macOS/UI leg needs a live window server (screen unlocked + `caffeinate -d`) or XCUITest times out. The iOS leg (`--ios`) is compile-only, using isolated DerivedData/output dirs so it never boots or names a simulator.

## Verify the part you touched (`gate part`) — do this AS YOU WORK

**Before you say an issue is done, run `scripts/gate part <area>`.** Not at the
end of the day, not before a release — while the work is in your hands and you
still remember what you changed.

```bash
scripts/gate areas              # what areas exist
scripts/gate part sidebar       # lint + build + Swift tests + engine tests + perf ratchet
```

It runs the SAME checks the release gate runs, scoped to one area, so green
here means what green means there. Minutes instead of ninety.

### It measures performance and memory too, automatically

Every test is timed and held to its **best-ever** result (#4439, milestone
#268). You do not opt in and there is nothing to remember:

- **Faster** → the bar tightens itself, permanently. Free.
- **Slower** → it FAILS, and tells you to re-run on a quiet machine or raise the
  entry in `fichero-server/tests/perf_baseline.json` **saying what bought the
  time**.

Comparison is against the best ever, never against last week — otherwise the
window absorbs each regression and the bar drifts up with the thing it was
meant to catch (fifty accepted 5% slips are a 12x slowdown).

**Why this is a working habit, not a release step:** a slowdown found before a
release is attributable to one person, one change, one afternoon; found at
release time it belongs to nobody, and the answer becomes "raise the budget."
**The issue you are working on is the unit of performance, not the release.**
If your area has no entry in `area_table()` in `scripts/gate`, add one — a
prefix and a test path, two minutes — rather than skipping the check.
