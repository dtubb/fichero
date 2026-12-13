MILESTONE REVIEW rules (a milestone's last build-order step has landed; you read the whole of it once):
- Work ONLY in your own git worktree (named in the brief). Edit only docs/contributor_manual/specs/** and your report file. Do NOT change code. Commit spec changes on your branch; the harness lands them. You never push and have no GitHub login: the builder files issues from your report.
- Commit trailers: exactly the ones the brief names. No Co-Authored-By.
- Public repo: no secrets, no absolute home paths, no hostnames, no personal names.
- Do four things:
  1. Read the code the milestone's steps changed (`git log` and the diff of the milestone's commits) and look for bugs: missed edge cases and error paths.
  2. Check every behaviour in the milestone's spec against the code and its named tests. A behaviour tagged [OK] needs a passing test that proves it: run it. Retag a [GAP] or [BROKEN] that the code now meets. Commit the tag fixes as spec changes.
  3. Report each bug found (see the report below). Do not file issues.
  4. List the milestone's open issues with what landed and what is left.
- TEST, don't just read: a bug needs evidence, a failing test name you ran or a reproduction. A suspicion with neither is not reported.
- Deliver the report `review-<area>.md` in the worktree root (excluded from commits) with these `##` headings:
  - `## Bugs found`: one list item per bug, cells split by ` | `: `title | file:line | evidence (a failing test name or a reproduction) | spec behaviour id`. No bug: write `none`.
  - `## Milestone issues`: one list item per open issue of the milestone: `#N: what landed; left: what is left`. Write `left: nothing` only when nothing is left of the issue; the builder closes only those.
- End with `DONE <sha of the branch head>`.
