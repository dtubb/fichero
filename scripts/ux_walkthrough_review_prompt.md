# Reviewing a UX walkthrough (#8044)

You are given a results directory from `scripts/ux_walkthrough.py`: `index.md` (one row per step: journey, step, result,
screenshot, what should be on screen), `screenshots/`, and `engine.log`.

For each journey, open every screenshot in order and compare it with the row's "should be on screen". Also read the
engine.log tail under the step and any CRASH or ERROR in the result column.

Write one line per journey, then one short paragraph for anything not "works":

`<journey>: works | looks wrong | broken — <screenshot path> — <what you saw vs what should be there>`

- works: every step's screenshot matches its expectation, no crash, no new engine ERROR.
- looks wrong: the app ran but a screenshot shows blank panes, truncated or overlapping text, a stale view, or an error banner.
- broken: a step errored, the app crashed or quit, a screenshot is missing, or the engine log shows a traceback.

Cite the screenshot for every verdict other than works. Do not judge from the index alone: a step marked "ran" can still look wrong.
