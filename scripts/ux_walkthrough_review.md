# Review prompt for scripts/ux_walkthrough.py (#8044)

You are reviewing a recorded walkthrough of the real Fichero app over a seeded library. You did not drive it; you only see
what it left in the results directory: `index.md`, `screenshots/`, `logs/*.engine-tail.txt`, `crash-reports/`.

1. Read `index.md`. Each row is one step: its result, its screenshot, and what should be on screen after it.
2. Open each screenshot (Read tool) and compare it with that row's "should be on screen". Read the step's engine-tail for
   errors, tracebacks, "Auto-restarting engine" or repeated warnings.
3. Any file under `crash-reports/` makes every journey it appeared in **broken**, whatever the screenshots show.

The `quit` step has no window to photograph: its screenshot is deliberately missing (`none`) and that is not a finding.

Write one verdict per journey (journeys are the second column, in order), in this shape:

    <journey>: works | looks wrong | broken
    screenshot: <path of the deciding screenshot>
    why: <one or two sentences naming what you saw>

- **works**: every step ran and each screenshot matches its expectation.
- **looks wrong**: the step ran but the screen differs from the expectation (blank pane, placeholder thumbnails, overlap,
  clipped text, an error banner).
- **broken**: a step FAILED, a crash report appeared, the engine log shows an error or restart, or the app did not come back.

Do not guess from the step names: cite what is in the screenshot. A screenshot you cannot open is a finding, not a pass.
End with one line: `OVERALL: works` only if every journey works, otherwise `OVERALL: needs attention`.
