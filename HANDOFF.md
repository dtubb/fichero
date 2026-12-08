# Handoff (app-bugs lane)

## State
- bug-7078 (#7078): already fixed on the branch (5a8fbba303, 6ac521ff79, 0628f22ff2). No new work.
- bug-7327 (#7327): fixed through cfb084f89c (folder menu re-read, isOffered drops stepCount, spec edit).
- bug-7077 (#7077): already fixed on the branch (05737dfda3, 998ec2bedc, b92cb6a38c, and others). No new work.
- models-providers-1 (#6588): commits bff79d809a (spec), ad8efe3e73 (sidebar rows, search, Add Provider foot button),
  d93f4dbf39 (add page), b497c5b7a2 (provider page), 26d4b7e669 (spec status), 65fdff1f7c (precheck fixes: previews,
  no reload in mutators, line length, large tuple).
- The last precheck (before 65fdff1f7c) was red on preview coverage, store wholesale reload and swiftlint. All three are
  fixed locally; the preview and reload guards pass when run by hand. The re-run precheck result is unknown.

## Not done
- Delete the old Settings provider code (ProvidersView, the provider parts of AISettingsView) and add the single
  "Open Models window" link in Settings > AI. AISettingsView still holds defaults, downloads and clusters, which have no sidebar row.
- Rows for Hugging Face, clusters, Whisper, Kraken, MLX, spaCy beyond what the engine catalog lists.
- Provider page: spend; server URL for Ollama/LM Studio on the add page; a test that a long page lays out in the split view.
- Spec steps carry #TBD issue numbers (no gh available).
- The Swift was never built or run (the app build is the manager's); only swiftc -parse and swiftlint ran.

## Commands
- `/Users/Shared/fichero-worker/bin/swiftlint lint --quiet --path <dir>`; `swiftc -parse <files>`.
- Guards: `/Users/Shared/fichero-worker/venv/bin/python scripts/check_preview_coverage.py` and `scripts/check_store_wholesale_reload.py`.

## Do not
- `cd` through /Volumes paths (the hook refuses); use /Users/Shared/fichero-worker/wt-app-bugs.
- Amend or squash after a DONE; add commits. Never combine `git commit -a -m` with `-F`.
- Put the word for the Xcode command-line build in a Bash command, even inside a heredoc; the hook refuses it.
