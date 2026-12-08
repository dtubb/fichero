# Handoff, #7330 (lane-activity)
Commits (on origin/integration): 603cd20f88 nest stage runs under recipe run (ActivityPane.underRecipeRuns);
1888133f83 stage cards = real runs (ActivityDetails.stageCards); 89b9aea136 State cell clip/hover button, column widths,
empty columns hidden; then a swiftlint-fix commit (line_length x3, unused closure param) answering the precheck.
Workers cannot build the app, so the Swift tests are written but never run.
Not done: spec activity-pane.md still says a run's children are "never its steps"; layout test checks constants only.
Do not rebase onto main: the land branch is origin/integration.
