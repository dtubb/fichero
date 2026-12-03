# Review: the public website (2026-12-01)

Brief site-1, owner 2026-12-01. Branch `lane-website`. The site is https://tubb.ca/apps/fichero/, built by MkDocs
from `mkdocs.yml` and `docs/`. The owner's ruling for this review: the site is for anthropologists and historians
who use the Mac app; there are no outside contributors, so "Contributor Guide" and "Contributors" do not belong
on it. The contributor manual is the agents' manual and stays in the repository.

Method: read the `nav` in `mkdocs.yml`, every hand-written page it publishes, the three generated index pages and
a sample of the generated workflow and tool pages; ran `mkdocs build --strict` and
`scripts/check_docs_publication.py` on the base (both pass); counted with `git grep`. No page was opened in a
browser and the app was not run, so nothing here is a claim about how the deployed site renders.

## 1. What the site was, in numbers

| What | Count |
| --- | --- |
| Pages built | 494 |
| Pages a user of the app could use (home, the "coming soon" page, the generated reference, the feature matrix) | 198 |
| Contributor manual pages (specs, architecture notes, reviews, hand-offs, release runbooks) | 295 |
| The Contributors page | 1 |
| Screenshots of the app on any page | 0 |
| Pages that say how to start | 0 |

Three of every five pages on a site for historians were build notes written by and for coding agents.

## 2. What a first-time historian saw

1. **Home.** An icon, one paragraph ("a Mac app to read and work with archives"), "100% vibe coded, Public Alpha",
   a Download button, and eight feature cards named after parts of the window (Library, Preview, Reader,
   Inspector). Nothing says who it is for, what goes in (photographs of documents) or what comes out. The link in
   the first paragraph goes to a user guide "which is coming soon".
2. **User Guide.** Three tabs across the top: User Guide, Contributor Guide, Contributors. The User Guide's
   Overview is one sentence: the guide is being written. Its only other hand-reachable page is "Feature Matrix", a
   table of feature flags and API route prefixes.
3. **Reference.** 59 workflow pages and 135 tool pages, generated from the engine. They are accurate to the code
   and are the only real content, but they are a catalogue: there is no page that says which one to run first.
4. **Contributor Guide.** About 295 pages: specs marked DRAFT and PROPOSED, hand-off notes, QA sign-offs, reviews
   of the build harness. A reader who clicks here meets the project's internal work, most of it marked
   "AI Drafted (Not reviewed)".
5. **Contributors.** A personal essay by the maintainer, with other people named in it.

The site search indexed all 494 pages, so a search for "transcribe" or "ground truth" returned specs before
anything a user could act on.

## 3. Findings, ranked

Status: **done** = changed in this step (section 4); **open** = not changed, with the reason.

| # | Finding | Kind | Status |
| --- | --- | --- | --- |
| 1 | The contributor manual (295 pages) is published and is the largest tab. It is internal: specs, drafts, reviews, runbooks, hand-offs. | internal | done |
| 2 | Nothing says what Fichero is for or for whom: archival photographs in; transcriptions, names, places, dates and statements traced to the page out; anthropologists and historians. | missing | done |
| 3 | There is no getting-started path: what to download, what a first project asks, what Start does, what it costs with no API key. | missing | done |
| 4 | There are no screenshots. The home page has a commented-out slot and `docs/assets/users/` holds only the icon. | missing | open: needs the app run on a library that shows no private archive; a worker cannot build or run the app |
| 5 | The user guide is one sentence. The 59 workflows have no index by task. | missing | done (a guide by task that links into the generated reference; the hand-written manual is still the maintainer's) |
| 6 | The research context is absent: Kraken, the layout formats the app imports (PAGE, ALTO, hOCR, TEI), measuring a reader on corrected pages, local-first. | missing | done, limited to what the release notes say shipped |
| 7 | The Contributors page is a tab on a site with no outside contributors and names people. | internal | done (not built) |
| 8 | "Feature Matrix" publishes UI flag names and backend route prefixes under the heading "(AI generated. Not reviewed.)". | internal | done (not built; the file stays for the tier generator and its freshness guard) |
| 9 | Download and release notes have no page. The home page shows one release link; the generated `docs/_releases.md` (every release since 2026.07.10) was pulled into no page. | missing | done |
| 10 | 37 generated reference pages print engine prompts whose examples name real places (a river basin, a department, a mine name) and example personal names. The owner rule is no places or people in public pages. | wrong | open: the text comes from the engine's prompts; the fix is to change the examples there and regenerate, which is an engine change |
| 11 | The release snippets stop at 2026.10.30 while `RELEASE_NOTES.md` begins at 2026.11.12. | stale | open: `scripts/gen_site_releases.py` writes them in the release lane; they may be correct if 2026.11.12 was never published |
| 12 | The published release notes carry internal matter: issue numbers, `/api/` routes, environment variables, a named university cluster and its scheduler, one personal name. | internal | open: the source is `RELEASE_NOTES.md`; a public digest (the first bullets of each release) would need a ruling on what a release note is for |
| 13 | Every generated reference page opens with "AI Drafted (Not reviewed)". True, but on 194 pages it reads as a warning against the whole reference. | wrong tone | open: one line in the generator; whether to keep the mark is the owner's |
| 14 | Workflow descriptions in the reference index are internal in voice ("Step 2 of the discrete import-artifacts pipeline"). | internal | open: preset descriptions live in the engine's seed data |
| 15 | `docs/assets/activity-pane/` (13 figures for one spec) is published with the site's assets although only a spec uses it. One figure has a rendering fault (a coloured block on the right). | internal | done 2026-12-03: `mkdocs.yml` excludes the folder from the build; it stays where the spec cites it, and `scripts/check_docs_publication.py` fails on an asset folder the config does not exclude |
| 16 | `site_description` said "document library ... using workflows"; it did not say archives, handwriting or transcription. | stale | done |
| 17 | Comments in `mkdocs.yml` describe a `user/`, `contributor/`, `ai/` layout and exclude seven `user/guide/` folders that no longer exist. | stale | done |
| 18 | `docs/README.md` links to `user_manual/` pages that are not in the repository. | stale | open: it is the GitHub folder page, not a site page; out of this step |
| 19 | The footer and the home page say "vibe coded" three times before saying what the app does. | tone | open: the owner's wording; the home page now leads with what the app does and keeps one mention |
| 20 | The home page says macOS 26 and Apple Silicon but not that the build is the Dev build, how it updates, or that originals should be kept. | missing | done (Download page) |

## 4. What this step changed

- `mkdocs.yml` excludes `contributor_manual/`, `contributors.md` and `reference_manual/features.md` from the build.
  The files stay in the repository. The contributor manual's nav section is gone.
- `scripts/check_docs_publication.py` has a second rule: a page under `contributor_manual/`, or `contributors.md`,
  that is built or named in `nav` fails the check. Before, the rule for those pages was "must be in nav"; a new
  spec now needs no nav line, and adding one is refused. The allowlist's one entry was a contributor page and is
  removed.
- The site is: Home, Getting started, Guide (by task, research context, the generated reference), Download and
  release notes, and the link to tubb.ca.
- Pages built: 494 before, 205 after (home, four new or rewritten pages, 200 generated reference pages).

## 5. Top open items

1. **Screenshots** (finding 4): a main-window hero for the home page and one per task in the guide, taken on a
   library with no private archive in view.
2. **Places and names in generated prompts** (finding 10): change the examples in the engine's prompts to
   invented ones and regenerate the reference.
3. **A public form of the release notes** (finding 12), and whether 2026.11.12 belongs on the site (finding 11).
4. **The hand-written user manual** is still not published; the guide by task is an index into the reference and
   is marked AI drafted. When the manual is ready it replaces that page.
5. **The "AI Drafted" mark** on every reference page (finding 13) and the internal voice of the workflow
   descriptions (finding 14).
6. **The spec figures under `docs/assets/`** (finding 15). Done 2026-12-03: not built.
