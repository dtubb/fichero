# Research agent — the Research window, the chat with the agent, online library and archive search, and the locked-down agent surface — Design Spec (#2067)

> Milestone: research-agent
> Spec: ui/research-agent.md
> Manual: TBD — a "Researching with Fichero" part: what a research folder is and where it sits, how to open the
> Research window and read its Console, how to talk to the agent and stop it, how a library or archive is added to
> the list of sources, what a result card says (where the thing is held, its licence, whether it can be imported or
> only cited), what Accept does, what leaves the Mac, and how to let Claude Code or Claude Desktop work a research
> folder.
>
> Design-led (Testing Constitution). **Status: DRAFT 2026-11-28** (from the owner's rulings of 2026-11-28; the owner
> approves). Facts read from `origin/integration` 176e8c0d40 with `git grep` and by reading the files (no code index
> was available); nothing was run. This is the ONE entry spec for agentic research. It is read first; the two older
> specs keep their lines, unreworded: `ui/research.md` (the chat, the research folder, the Plan's rows; ids
> `research.*`) and `ui/research-operations.md` (steps, the brief, checks, caps, drivers; ids `research.ops.*`).
> Section "Every earlier line, and where it stands" lists each of their ids with what the 2026-11-28 rulings do to
> it. In-app search (the search field, results as library items) is `ui/search.md`'s and its step
> `app-search-spec-1`; this spec links to it and does not restate it.
> Tags: **[OK]** built and pinned · **[PARTIAL]** exists in part, or built and unpinned · **[GAP]** designed, not
> built · **[BROKEN]** built and contradicting the line. Every line that is not [OK] cites an issue. No issue exists
> yet for online search itself: one is to be filed as "Research agent: search libraries and archives online" on this
> milestone, and until then those lines cite the open issue nearest to them.

## Questions for the owner

Each has a recommendation; nothing below is built on an answer that has not been given.

1. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: the Research window is the one Plan window, and the Plan pane kind stays available in the main window (one view, two hosts). **Does the Plan stay a pane of the main window as well?** The 2026-11-21 ruling made the Plan a pane with one
   optional Plan window; the 2026-11-28 ruling puts the Plan in the Research window. *Recommended:* the Research
   window IS the one Plan window of 2026-11-21 (same chord, ⌃⌘8), and the Plan pane kind stays available in the main
   window, because it is one view with two hosts and costs no second table. If the answer is no, Step 2.1 drops the
   pane kind from the main window's pane menus and nothing else changes.
2. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: a pane of the window's pane area, movable (the 2026-09-18 ruling on chat). **Where does the chat sit in the Research window?** *Recommended:* as a pane of the window's pane area, on the
   right of the work pane by default, movable like any pane (the 2026-09-18 ruling on chat). The other choice is
   below the window's sidebar, as in the main window: the same place in both windows, but narrow for the surface
   the person steers the agent from.
3. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: off until the person adds a provider and its key. **General web search.** A web search sends the query to a search company. *Recommended:* off until the person
   adds a web search provider to the source registry with its key; the registry's library and archive sources are
   searched without it, and a search step that would need the web says so and asks.
4. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **Sign-ins in the embedded browser** (open since #4810). *Recommended:* each research folder has its own browser
   data, kept between visits only for sites the person marks "Keep me signed in"; the agent never reads or drives a
   tab that is signed in, and a signed-in tab says so in its head.
5. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: three named levels, and a step says which it ran at. **How strong is the sandbox in the shipped app?** *Recommended:* three levels, named in the Console:
   **tools only** (Fichero's own loop inside the engine, no process of its own; the only level in a sandboxed
   build), **confined process** (an external harness as a child of the job under the system sandbox profile, in the
   direct-download build), **separate user** (the Builder's jail, on a Mac or a cluster that runs Fichero Harness).
   A step says which level it ran at.
6. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: the pilot's figure as the starting cap. **Caps for a folder that is not the pilot.** *Recommended:* a new brief starts with the pilot's figure (10 USD in
   total) and, for runs with no cost to count, 15 steps a run and 60 a day; and every source starts at
   one request at a time and 200 requests a run.
7. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: open interfaces first; Fichero ships no key. **Sources that need an institution's key** (WorldCat-style search APIs). *Recommended:* ship the open
   interfaces first (IIIF, OAI-PMH, SRU, SPARQL, finding aids); a keyed API is a registry entry the person adds
   their own key to, and Fichero ships no key.
8. **Does the person's own Add to Folder wait in Staged too?** The ruling says every add is staged.
   *Recommended:* an add the person makes with their own click is its own yes and goes into the research folder,
   with the same register row and citation; an add any agent makes is staged. If every add is to wait, Step 4.1
   sends the person's adds to Staged and nothing else changes.
9. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **A source whose licence is not stated.** *Recommended:* its cards say "not stated" and offer Cite only, until
   the person ticks, on that source's registry record, "I may copy from this source for my research"; then Import
   is offered and the tick is stored with its date.
10. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: a new milestone `research-agent` for this spec's steps. **One milestone or three.** *Recommended:* a new milestone `research-agent` for this spec's steps; `research`
   keeps the chat and research-folder steps and `research-operations` the engine steps, as their build orders say,
   and this spec's build order names the step of theirs each of its steps waits for.

## Ruled 2026-11-28 (owner; paraphrased)

These replace two lines of the 2026-11-21 ruling in `ui/research.md` (its points 1 and 4: "Research is not a
separate window" and "the Plan is a pane with an optional window"); every other 2026-11-21 line stands as written
there (Activity jobs, models from Models and Compute, accepted imports land in the research folder, every import
waits for Accept, cloud reading per library, a login or a block makes the lead "requested", the embedded browser
follows the new UX).

1. **Agentic research is its own window, the Research window.** It holds the work of running research: the Plan
   with its brief (the spec the agent writes), milestones and leads (its issues), web research (the embedded
   browser and the archive search), the agent's runs, and the staged results.
2. **Research folders stay in the main window's sidebar.** They are the output: accepted sources and imports,
   notes, what the research produced.
3. **The chat is one conversation with two views:** in the Research window, and as a pane of the main window.
4. **The Research window is the researcher's console.** The person watches what the agent is doing, as the Builder
   Console shows the builder: which library or archive, which query, what it found, what it staged, what it costs,
   where it is stuck; lanes and steps with ages, alerts, a log, progress.
5. **Research is done the proper way, not by posing as a person in a browser.** The sources' own machine
   interfaces first (IIIF Presentation and Image, SPARQL, OAI-PMH, SRU and Z39.50, library APIs, EAD finding aids);
   polite to every site (robots.txt, a rate and a backoff per host, an honest User-Agent, a cache and conditional
   requests, never parallel hammering); a page is scraped only when there is no interface, slowly, and logged; a
   source registry records each source's interfaces, limits, licence and terms.
6. **The embedded browser (WebKit) is for the person and the agent alike.** The person browses, adds and downloads
   into a research folder; the agent does the same through MCP tools (open, read, find, download, add to folder);
   browser views are tabs; every add is staged.
7. **Small local agents are the goal.** The work is cut into narrow steps with tools and a model role per step, so
   that small models on the Mac do most of it; a cloud model is used only where a step needs one, under the
   library's cloud rule.
8. **The agent reaches Fichero through MCP, on a locked-down surface:** an allow-list per research folder, reads
   and writes separated, every write staged for Accept, no shell or file system unless granted, the library's cloud
   rule obeyed, caps per run.
9. **Each research agent runs in its own sandbox,** as the Builder's workers do.
10. **External agents get the same surface** (Claude Code, Claude Desktop, another MCP client, a collaborator's
    agent): granted per research folder as read-only or staged-write, authenticated by the existing socket and
    owner rules, revocable, every write staged and shown in Activity with which agent made it, and logged.
11. **The Builder is reused,** as ideas or as code, and this feeds the plan for Fichero Harness (its own product,
    owner 2026-11-16) and Fichero Researcher (the Harness embedded in the app, later).

## Ruled 2026-12-19 (owner; paraphrased) — DRAFT

These add to the 2026-11-28 ruling above; every line of it stands. Where a line below reverses an older spec, the
table after the list names the one place it is written, and that spec keeps its old text as **Was**.

1. **AI interpretations are shown, marked as AI.** An agent may propose an interpretation; it is shown, always marked
   as an AI's, and a person accepts, edits or deletes it (`kg/hermeneutic-layer.md`).
2. **Outside statements are allowed if they are cited.** A statement taken from a source outside the library (a web
   page, a catalogue record, an article) may enter as a finding when it carries a citation that anchors it.
3. **Agents go to the web and to archives worldwide, in many languages.** Queries are planned in the languages and
   spellings of the source, not only in the person's.
4. **IIIF is a first-class way in:** Presentation and Image for objects, Content Search inside one object, Change
   Discovery for what a source changed (`source/iiif.md` owns the protocols).
5. **Agents drive Fichero through MCP, the API and AppleScript.** Whatever route an agent takes, a protected decision
   (approve a brief, accept, land findings, a login, a cap, a merge) asks the person in the app.
6. **Online rules are kept:** robots.txt, each site's terms, rate limits, licences, an honest User-Agent, and no
   login except with the person's own credentials, given by the person.
7. **A project can be kept as text, as a vault, with optional local git.** The research folder's brief, leads and
   findings are written as text through the synced folder (`source/synced-folder.md`); git over that folder is the
   person's option.

Facts checked on `origin/integration` 6693d9d9e7: the pass outcomes and per-step tool ranks of #6957 and #6953 are
built (`LeadOutcome` and `STEP_TOOL_RANK`, `fichero-server/src/fichero_server/models/research.py:55`, `:65`), as
`ui/research.md` already says; a review of 2026-12-19 that called them not built read an older tree.

### Where each 2026-12-19 line lives

| Ruling line | Written once, in | Ids |
|---|---|---|
| 1 AI interpretations, marked | `kg/hermeneutic-layer.md` | `hermeneutic.layer.only-a-person-writes` (amended), `hermeneutic.layer.agent-proposes-marked` |
| 2 Outside statements, cited | this spec | `research.cite.outside-statement-anchored` |
| 3 Worldwide, many languages | this spec | `research.query.languages-are-data-not-code` |
| 4 IIIF | `source/iiif.md` (protocols); this spec (the adapters that call them) | `iiif.client.content-search`, `iiif.client.change-discovery` |
| 5 Agents drive Fichero; stops ask in the app | `ui/research-operations.md`; `ui/automation.md` points at it | `research.ops.stops.confirmed-in-the-app-on-every-route`, `automation.applescript.protected-decisions-ask-in-the-app` |
| 6 Online rules | this spec, section E | `research.polite.*`, `research.privacy.internet-and-library-stay-apart` |
| 7 Vault and local git | `source/synced-folder.md` (the mechanism); this spec (what research writes) | `research.vault.project-as-text`, `research.vault.optional-local-git` |
| Findings, reviewed and landed | `ui/research-operations.md` section J; review list in `kg/review-names-and-statements.md` | `research.ops.findings.*`, `review.findings-are-this-list` |

### The conflicts with older lines, and how each is settled without a duplicate

| # | Conflict | Settled by |
|---|---|---|
| 1 | `hermeneutic.layer.only-a-person-writes` (2026-11-21: the model never writes there) against ruling line 1 | That line amended in place: an agent writes only a proposal in a marked state; no parallel AI-interpretation object |
| 2 | A three-layer wording (ontological, source, hermeneutic) appears in the design read for this section, not in the owner's words | Open question 8 below; not written as a ruling |
| 3 | Staged and Accept (sources) against a review-and-land flow for findings | Two stages of one pattern: Staged stays for sources; findings get `research.ops.findings.*` |
| 4 | `research.plan.five-views-one-table` against a Findings view | Six views of the same table (that line changed, `ui/research.md`); `research.window.findings-in-the-sidebar` |
| 5 | Findings must not be a second review surface | Findings mounts the review list of `kg/review-names-and-statements.md` (`review.findings-are-this-list`) |
| 6 | No model picker in Research against agents assigned per lead | `research.window.roles-per-lead-shown`: roles shown, changed in Models and Compute; open question 3 |
| 7 | `research.ops.driver.one-driver-per-lead` against several agents on a lead | Unchanged: the second reading and the critic are check runs, not drivers (the critic's line says so) |
| 8 | The critic is a larger model; a different family is asked for | The critic's line adds "of a different family where the library allows one" |
| 9 | Three pass kinds built against six step kinds | Already in `ui/research-operations.md` "What this amends"; nothing new |
| 10 | Landing findings is a stop not in the stops line | Added to that line's list; its id kept |
| 11 | `research.manager-with-workers-orchestration` overlaps lanes and roles | A pointer note on it: lanes and roles per step are its first form; it stays a gap |
| 12 | IIIF discovery between `source/iiif.md` and this spec | `source/iiif.md` owns the protocols; this spec owns the adapters |
| 13 | AppleScript acts as the person at a stop | `automation.applescript.protected-decisions-ask-in-the-app` points at the stops line |
| 14 | The master plan's phases against the build order (the GitHub Project's milestones; snapshot `milestones.txt`) for when Research lands | Open question 5 below; no roadmap file changed |

## Decisions

- 2026-12-01 owner (#1847): The chat may change data, with a confirm. (moved from the master plan of 2026-11-28, §0.1 (Q37), #8514)
- 2026-10-03 owner: Spec to write 6: the agents: clean up and test the MCP surface used by Claude and other external agents, and the in-app agent (an external agent through the same audited actions is the likely path; a vendor's licence decides what can be embedded). (moved from the master plan of 2026-11-28, §16, #8514)
- 2026-06-11 owner (#2067): Researcher/agent: Workspace is RAG/Graph chat is Agent; an agent is a principal that edits nodes, reusing accounts #2022, attribution #2023, ACL #2024 and undo #2015; do not build a parallel agent system. Pi harness on MLX (#2071). (moved from the June 2026 agents roadmap, Refined order 2026-06-11, #8514)

## Open questions (owner, 2026-12-19)

Each has a recommendation; nothing above is built on an answer not yet given.

1. **Where a marked AI interpretation shows before it is accepted.** *Recommended:* in Findings and, marked, on its
   page, nowhere else. Or in the graph views too?
2. **May anything land without a click?** *Recommended:* no; every finding waits for the person, batched and ordered.
3. **Models per lead.** *Recommended:* the Research window shows each lead's roles, models, place and cost, and a
   change is made in Models and Compute. Or may a lead override a role in the Research window?
4. **How different the second model must be.** *Recommended:* a different family where the library allows a cloud
   model; in a local-only library two different local models, and the row says both were local. Or does a
   local-only library skip agreement and the critic and send more to the person?
5. **When.** The master plan puts the Research window in the Alpha; the retired build order's lines 366 and 379 put
   `research-operations` after 1.0, and the findings steps need it. Pull steps 1 to 15 of the order below into the
   Alpha, or keep the Alpha to the window and finding sources?
6. **A person's own agent and the person's stops.** *Recommended:* a stop called from a script asks in the app and
   waits. Or may a person delegate a stop to their own agent, per folder, knowingly?
7. **Does ruling line 1 reach concepts, frameworks and argument links?** *Recommended:* no; an agent proposes
   interpretations only, and those stay a person's.
8. **The three-layer wording** (ontological, source, hermeneutic): is it a ruling, to be written once in the
   umbrella spec, or a way of describing the design?
9. **One day per step.** The order below keeps each step to about a day with its test. Drop that rule?

## One build order across the research specs (DRAFT 2026-12-19)

The order the steps of the four research specs are built in. Each step keeps its home in its own spec's build
order; this table only orders them. A = this spec, O = `ui/research-operations.md`, R = `ui/research.md`,
H = `kg/hermeneutic-layer.md`, V = `kg/review-names-and-statements.md`, I = `source/iiif.md`.

| # | Step | Where | Its test proves |
|---|---|---|---|
| 0 | The specs (this section) | all | the spec guards pass |
| 1 | The trusted actor, and protected decisions on every route | O Stage 4 (`research.ops.stops.confirmed-in-the-app-on-every-route`) | a script-opened sheet is not approval |
| 2 | Grants, staged writes, revocation; leases for leads and milestones over MCP and the API | A 3.1, O 1.3 | a revoked grant writes nothing |
| 3 | One governed transport for every client, robots, the registry | A 1.1, 1.2, 6.3 | no browser User-Agent on any request |
| 4 | Six step kinds; one Activity row per step | O 1.1, A `research.activity.row-shape` | each kind's tool list |
| 5 | Caps reserved atomically, the egress ledger, a preview before any live run | O 1.6, O Stage 4, A 1.7 | concurrent steps cannot pass the cap |
| 6 | The search log on the wire, citation fields | A 1.3, 1.5 | "failed" is never logged as zero |
| 7 | The query plan in the source's languages | A 1.4, 6.4 | a variant spelling reaches the right source |
| 8 | IIIF found and imported, staged | A 1.5 | an import waits in Staged |
| 9 | IIIF Content Search and Change Discovery clients | I 6.5 | unavailable search is not zero matches |
| 10 | The Research window and the Console | A 2.1, 2.5, 6.1, 6.2 | the sidebar lists Findings |
| 11 | Extraction on Staged, the anchor rung | O 2.1, O Stage 4 | an unanchored finding is refused |
| 12 | The findings record, four facts stored apart | O Stage 4 | an edit keeps the original proposal |
| 13 | An agent's interpretation as a marked proposal | H Stage 3 | the mark survives acceptance |
| 14 | Review with no bulk accept for judgements | V 6.5 | ⌘A skips interpretations |
| 15 | The dependency and conflict report, landing, re-check of what rests on a change | O Stage 4 | a changed statement reopens what rests on it |
| 16 | The four ratchets | O Stage 4 | a landing cannot raise unanchored statements |
| 17 | The critic, of a different family | O (critic line) | the row names both models |
| 18 | Agreement between two readings | O | disagreement goes to the person |
| 19 | Batching findings, after measuring value against the person's decisions | O | decisions per accepted finding, measured |
| 20 | Notifications for questions | A 6.2 | a question reaches the iPhone |
| 21 | Inside drivers | O 1.8, 1.9 | a driver holds one lead |

First acceptance: a historian on the maps pilot finds, inspects, cites and reviews a source across archives, under
$10, with nothing private sent.

## Intent (the design)

A historian asks a question. Fichero writes a brief the person approves, then looks for sources: first in the
project itself, then in the catalogues the brief names, through each catalogue's published interface. What it finds
arrives as cards that say where the thing is held, under what licence, and whether it can be brought in or only
cited. What it brings in waits in Staged. The person accepts, and the source is in the research folder with its
citation. Nothing the agent does is hidden: the Research window shows each lane of work, the query on the wire, the
count that came back, the money spent and the place it is stuck, and the chat shows each tool the agent called and
why. The person can stop it mid-step, and say what to do instead.

Three things make that safe enough to leave running. **The surface is small:** an agent, inside the app or outside
it, is served a short list of research tools for one research folder and nothing else, and every write it makes is
a proposal. **The steps are narrow:** each is one tool with one job, checked by a script before any model's word
is believed, so a small local model can do it. **The network is polite and named:** a request goes only to a host
in the source registry, at that host's rate, with Fichero's name on it.

The division of the screen follows the division of the work. The **main window** is the library: a research
folder there is an ordinary folder that holds what the research produced. The **Research window** is the workshop:
the plan, the runs, the web, and what is waiting for a yes. **Activity** is where every run is paused and stopped,
whatever started it. The **chat** is one thread, visible in both windows.

## Prior art (what we adopt)

- **The harvest and discovery standards of libraries and archives.** IIIF Presentation 2 and 3 (manifests and
  collections), IIIF Image, IIIF Content Search and Change Discovery; OAI-PMH 2.0 (`ListRecords` with resumption
  tokens, Dublin Core and richer formats); SRU 1.2 and 2.0 with CQL, and Z39.50 behind an SRU gateway where a
  library offers only that; SPARQL 1.1 endpoints (Wikidata, national-library linked data); EAD 2002 and EAD3
  finding aids; OpenSearch description documents. We adopt each as an interface kind of the source registry and
  write no scraper where one of them answers.
- **The Robots Exclusion Protocol (RFC 9309)** and HTTP's own manners: `Retry-After`, `ETag` and `Last-Modified`
  with conditional requests (RFC 9110, RFC 9111), a User-Agent that names the client and a contact page.
- **Systematic review practice (PRISMA-S):** every search is logged with its source, its terms as sent, its date
  and its count, so a "not found" can be believed and a search repeated.
- **BibTeX and CSL-JSON** for citations, and **RightsStatements.org and Creative Commons URIs** for the licence on
  a card: a licence is stored as the URI the source gave, never as a model's reading of a page.
- **The Model Context Protocol** as the one door for an agent, with tools annotated read-only or not
  (`readOnlyHint`), as `mcp.client.tools-reach-the-agent` already relies on for servers Fichero calls.
- **The Builder** (`harness/building-fichero-locally.md`): a brief per step, guards before a reviewer, a reviewer
  that is a different and stronger model, caps, a journal, alerts a person answers, a worker jailed as a separate
  user behind a policy hook, and a console that shows lanes and steps with ages. Section "What the Builder gives,
  and what Research reuses" says which of these is reused as code and which as an idea.
- **What we do differently.** A coding agent's sandbox is a checkout; a research agent's is a research folder's
  Staged folder behind the audited action layer. And a browser agent that clicks through a catalogue as if it
  were a person is what this design refuses: where a source has no interface and forbids robots, the lead is
  "requested" and the person does it.

## The Research window

One `Window` scene laid out by the shared container of `windows.pattern.three-columns` (sidebar, detail,
Inspector), opened from Window › Research (⌃⌘8). Its detail is a pane area with the pane kinds Console, Plan, Web
and Chat; the default layout is below.

```
+----------------------+------------------------------------+------------------------+-----------+
| [Search research]    | Console                        (=) | Chat               (=) | Inspector |
| RESEARCH FOLDERS     | LANE  STEP     SOURCE    AGE  COST | you   find the port    |           |
| v Coast maps      3  | L-12  search   Gallica   0:42 0.03 |       ledgers, 1780s   | the card  |
|     Brief            |   sru: dc.title all "registre"  14 | agent 3 leads drafted  | of the    |
|     Leads            | L-13  requested  (login needed)    |   > search Gallica  ok | selected  |
|     Searches         | L-14  import   2 of 5 pages        |   > staged 2    [Undo] | row       |
|     Sources          | ALERTS                             |   why: shelfmark match |           |
|     Staged        2  |   day cap reached, 1 lead waiting  |                        |           |
|     Changes          +------------------------------------+                        |           |
|     Questions     1  | Web   [Gallica x] [Finding aid x] +|                        |           |
| > Parish registers   | < >  https://...                   |                        |           |
| SOURCES              |                                    |                        |           |
|   Gallica   IIIF SRU |   (the page)                       | [Stop]  Message...     |           |
|   Wikidata  SPARQL   |              [Add to Folder]       |                        |           |
+----------------------+------------------------------------+------------------------+-----------+
| +  -   Filter                   local  qwen-4b   0.41 of 5.00 USD this run          Options    |
+--------------------------------------------------------------------------------------------------+
```

| Part | Holds | Rule it follows |
|---|---|---|
| Sidebar | a search field; the research folders of every open project, each with Brief, Leads, Searches, Sources, Staged, Changes, Questions; then the source registry | `windows.pattern.search-leads-the-sidebar`; a badge on a row that needs the person |
| Detail, upper pane | the selected sidebar row: Console for a folder, the Plan's table for its views (`research.plan.five-views-one-table`), a source's page for a registry row | one pane menu and the app's bottom bar (`panes.head.one-menu-button`, `panes.bar.one-filter-and-options-component`) |
| Detail, lower pane | Web: the embedded browser, its pages as tabs | the browser's chrome is every pane's (`research.embedded-browser-home-surface`, Step 1.5 of `ui/research.md`) |
| Detail, right pane | Chat: the conversation of the selected research folder | one conversation, two views (`research.chat.one-thread-two-views`) |
| Inspector | the selected row or card | `windows.pattern.three-columns` |
| Bottom bar | + and − where the view has rows, the Filter, the model and place of the running step, the run's spend against its cap | `panes.chrome.mac-bars-like-xcode` |

**How it fits the window and pane rules.** The window keeps no job list of its own
(`windows.pattern.work-is-activitys`): the Console draws Activity's rows for one research folder, grouped by lead,
and Pause, Continue and Stop are Activity's verbs shown on those rows. It is the Plan window the 2026-11-21 ruling
allowed (`research.plan.is-a-pane-and-a-window`): the same pane view with a source list and the Inspector, now with
three more pane kinds beside it. Closing it stops nothing.

**Where each thing lives.**

| Thing | Main window | Research window | Activity |
|---|---|---|---|
| Research folder (accepted sources, notes, the dossier) | a folder in the sidebar tree; its children in Items | listed in the sidebar as the thing a plan belongs to | the folder named on each run's row |
| Brief, leads, searches, source register, Staged, Changes, Questions | a Plan pane if the person adds one (question 1) | the Plan, here by default | no |
| A run (a step of a lead) | the lead's state glyph, **Show in Activity** | the Console's lanes, read from Activity | the job row: Pause, Continue, Stop, cost |
| The chat | a pane, below the sidebar by default | a pane, on the right by default | a turn that outlasts a reply is a job row |
| The embedded browser | a rendition of the Source pane for a saved page (`m2p.browser-is-a-source-rendition`) | Web: tabs, for finding | a download or an agent's page read is part of its step's row |
| The source registry | no | the sidebar's second section | no |
| The model | named in the chat's bar | named in the bottom bar | on the row |

**Back to the main window.** Accept moves the staged items into the research folder and selects them in the front
main window of that project (`research.plan.follows-the-selection-both-ways`); a card or a tool call that names
something in the library (a duplicate already held, a name from the graph, a statement) opens its source at the page
and passage in the main window with **Reveal in Project** (⌘R); a result that is only cited opens its register row.

**What moves, what stays, how the code splits.**

| Today | Becomes | Step |
|---|---|---|
| `SidebarMode.research` and the content-column arm that replaces the library | deleted; Window › Research opens the window | 2.1 |
| `ResearchProjectListView` (a rail of research projects and workspaces) | the Research window's sidebar section; research folders themselves are rows of the main sidebar tree | 2.1 |
| `ResearchWorkspaceView` (chat, browser, tasks in three fixed columns) | deleted; the window's pane area with its default layout | 2.1 |
| `ResearchChatPane` (a wrapper mounting `ChatView` for a project) | deleted; the Chat pane kind over the conversation store | 2.2 |
| `ResearchTasksPane` (Tasks, Checklists, Sources, Notes) | the Plan pane's one table (`research.plan.five-views-one-table`) | 2.3 |
| `ResearchBrowserPane` (one `WKWebView`, one save action) | the Web pane: tabs, Add to Folder staged, downloads, the agent's tools | 4.1, 4.2 |
| `ResearchService` (plans, tasks, sources, steps, search, checklists, notes) | unchanged; it gains the registry, the search log, Staged and the console's read | with each engine step |
| The chat below the main sidebar | unchanged; the same thread the window shows | 2.2 |

## What the person sees

- **Where it opens.** Window › Research (⌃⌘8); **Open in Research** in a research folder's context menu in the main
  window's sidebar and in the chat's pane menu; a run's row in Activity (**Show in Research**). Each opens the
  window with that folder, lead or run selected. One window; asked for again it comes forward.
- **Empty.** With no research folder the sidebar says "No research yet" and offers **New Research Folder**; a new
  folder's Console says "Nothing is running" over the brief's state (no brief, a draft, approved) with the one verb
  that moves it on (Write a Brief…, Approve Brief, Start); an empty Searches, Staged or Changes says what would
  fill it; an empty registry section offers **Add Source…**.
- **Loading.** The sidebar draws from one read; the Console shows the rows it has and fills as Activity answers; a
  search that is waiting on a slow source shows the source's name and how long it has waited, never a bare spinner;
  a web tab shows the page's own progress in its head.
- **Error.** A source that refused, timed out or answered nonsense is a row that says which and keeps its last good
  answer with its time; a step that failed says the check that was red; an agent that stopped at a cap says the cap
  and the figure. A notice that needs the person (a cap reached, a login, an injected instruction refused) is an
  alert row in the Console and a question on the Plan, and an alert on the window only when it blocks everything
  (the engine cannot be reached).
- **Acceptance.** With a research folder that has an approved brief, pressing Start shows within one second a lane
  for the first lead with the source and the query as sent; the hits arrive as cards; one imported hit is in Staged
  and nowhere else; Accept puts it in the research folder and selects it in the main window; Stop in the chat or in
  Activity ends the step and the lane says "stopped by you" with what was written.

## Behaviours

"*Built:*" names what exists, with file and line at 176e8c0d40. Tests named without a path are to write.

### A. The Research window

- `research.window.is-its-own-window` — **[GAP]** (#6952, #4719) agentic research has ONE window, Research (Window › Research, ⌃⌘8), a `Window` scene laid out by the shared three-column container of `windows.pattern.three-columns`: a sidebar of research folders and the source registry, a detail that is a pane area with the pane kinds Console, Plan, Web and Chat, and the Inspector. Asked for again it comes forward. It replaces the Research sidebar mode: no selection or menu command of the main window replaces its content column with a Research screen, and the View menu has no Research mode. Closing the window stops nothing and loses nothing. *Built:* the mode (`fichero/fichero/App/ViewModeTypes.swift:15` `case research`; the line the brief names, `fichero/fichero/Views/Sidebar/State/SidebarStateManagers.swift:12`, is the saved `research-browser` selection that restores into it), its arm of the content column, a project rail beside a three-column view (`fichero/fichero/Views/Shell/ContentView/ContentView+Navigation.swift:239-280`), and its View menu entry (`fichero/fichero/App/Menus/ViewMenuCommands.swift:211-223`). The windows to build it after: Activity (`fichero/fichero/FicheroApp.swift:624`, its menu groups now in `fichero/fichero/App/Menus/Scene/AppAndWindowMenuCommands.swift`) and Models & Cluster (`fichero/fichero/Views/ModelsWindow/ModelsWindowScene.swift:13`); the pane kinds today have no plan, web or console kind (`fichero/fichero/Views/Shell/ContentView/Layout/PaneSpec.swift:29-41`). Not built: the window. *Tests:* ResearchWindowSceneTests.swift (a source check: one scene, the shared container, no `.research` case left), ResearchWindowOpensTests.swift (each door selects its row). *Not built (#8258):* `FicheroApp.swift`'s launch restore of saved libraries is one call, `restoreSavedLibrariesAtLaunch`; this bullet is unchanged. (#9398 changed only the click-routing code in that file, `SidebarSelectionState.routeAfterHighlight`/`afterHighlight`; the `research-browser` line above is unchanged.)
- `research.window.folders-stay-in-the-main-window` — **[GAP]** (#6952, #6962) a research folder is a row of the main window's sidebar tree and holds only what the research produced: accepted sources and imports, notes, the dossier, kept chats. Its plan, searches, register, staged items and changes are not children of it in Items; they are the Research window's. The Staged folder is the one exception that is a real child folder (`research.plan.staged-imports-wait-for-yes`), and Items shows it with its count. **Open in Research** on the folder opens the window on it. *Built:* a folder marked as a workspace is selected as an ordinary folder (`m2p.research-workspaces-are-library-folders`). *Tests:* ResearchFolderChildrenTests.swift (the folder's Items rows as a pure function of its children).
- `research.window.default-layout-and-restore` — **[GAP]** (#6952) a research folder opened for the first time shows Console over Web on the left of the detail and Chat on its right; the person may split, close and move these panes as in the main window, and the layout, the selected folder, view and row and the Inspector's state come back at the next launch per research folder. Web tabs are not restored (`m2p.scratch-browsing-persists-nothing`). A folder that is gone falls back to the first and says nothing. *Tests:* ResearchWindowRestoreTests.swift (the restored state as a pure function of what was stored and which folders exist).
- `research.window.links-back-to-the-main-window` — **[GAP]** (#6956) nothing in the Research window shows a library item's content; it sends the person to it. Accept selects the accepted items in the front main window of the project; a card, a tool call or a row that names a library item (a duplicate already held, a name, a statement) has **Reveal in Project** (⌘R, double-click), which brings that window forward on the item at its page and passage; a row with no library item changes nothing there. The rule is the Plan's (`research.plan.follows-the-selection-both-ways`), applied to every pane of the window. *Tests:* ResearchRevealTests.swift (a pure function from a row to the selection asked of the main window).
- `research.window.code-split` — **[GAP]** (#4719) the built views are split as the table in "What moves, what stays" says and nothing is rebuilt: `ResearchTasksPane` becomes the Plan pane's table, `ResearchBrowserPane` the Web pane, `ResearchService` is kept, and `ResearchWorkspaceView`, `ResearchChatPane`, `ResearchProjectListView` and the `.research` mode are deleted in the step that mounts the window (`research.ux.old-surfaces-deleted`). *Built:* the eight view files under `fichero/fichero/Views/Chat/Research/` (1,085 lines) and nine service files (`fichero/fichero/Services/ResearchService.swift:72-112` and its extensions). *Tests:* ResearchOldSurfacesGoneTests.swift (the same file `research.ux.old-surfaces-deleted` names).

### B. The chat with the agent

- `research.chat.one-thread-two-views` — **[GAP]** (#4041, #2073) a research folder's conversation is ONE thread held in one store per project, and the Chat pane of the Research window and the chat pane of the main window are two views of it: a message sent in one is in the other before the reply arrives, a running turn shows as running in both, the draft in the composer is shared, and a second view never sends a second request. A chat with no research folder is the main window's alone until it is kept in one (`research.words.workspace-means-a-layout`). *Built:* the conversation and its backend id are view state of each `ChatView` (`fichero/fichero/Views/Chat/ChatView.swift:61`, `:66`), which is why a second mount double-sends (`m2p.chat-single-mount`). Not built: the store. *Tests:* ConversationStoreTwoViewsTests.swift (two views over one store: one send, both updated).
- `research.chat.tool-calls-say-what-and-why` — **[PARTIAL]** (#1847, #2073) every tool the agent calls is a card in the thread, in order, between the person's message and the reply: the tool in plain words ("Searched Gallica", "Looked up a name in the graph", "Opened a document", "Staged 2 items"), what it was given, what came back in one line (a count, a title, an error), its state (waiting, running, done, failed, refused), the model's one-sentence reason as the model gave it and labelled as the model's, and for a write the "recorded" mark with **Undo**. A card opens to the full arguments and result. A refused call (off the allow-list, over a cap, a stop that is the person's) is a card that says which rule refused it. *Built:* the card with name, a one-line summary of the arguments, four states and the "recorded" and "not recorded" marks (`fichero/fichero/Views/Chat/ToolCallCard.swift:78-94`, `fichero/fichero/Models/ToolCall.swift:29-46`). Not built: the result line, the reason, the refusal's rule, Undo on the card (`research.plan.changes-with-undo`), plain-word names. *Tests:* ToolCallCardContentTests.swift (the card's lines as a pure function of a tool call).
- `research.chat.the-four-tool-families` — **[PARTIAL]** (#1847, #2280) from the chat the agent has four families of tools into Fichero, each an audited action and each shown as above: **search** (the project's own search, `ui/search.md`; and, in a research folder with an approved brief, a registry source), **graph** (names, statements, their sources), **open** (ask the main window to show a document, a page, a passage; it moves the person's view only when the person's last message asked to see something, and otherwise offers a link), and **import** (into Staged only, `research.result.import-is-staged`). *Built:* read parity with every read-only action and four writes (`fichero-server/src/fichero_server/actions/chat_tools.py:70-93`), in a loop of at most four rounds inside the chat request (`fichero-server/src/fichero_server/api/routes/system/chat.py:609-686`). Not built: open as a tool the window obeys, import into Staged, a registry search. *Tests:* test_chat_tool_families.py (the tool list of a research folder's chat is exactly the four families' names).
- `research.chat.replies-arrive-as-they-are-made` — **[GAP]** (#2073) a turn is streamed: each tool card appears when the call starts and changes when it ends, and the reply's text arrives as it is written. A turn that needs more than the chat's rounds, or a step of the plan, continues as an Activity job (`research.runs-are-activity-jobs`) and the thread shows that job's cards as they happen, with **Show in Activity**. *Built:* one request and one response per turn; no streaming route (`fichero-server/src/fichero_server/api/routes/system/chat.py:624`). *Tests:* test_chat_turn_stream.py (events in order: call started, call ended, text, done).
- `research.chat.stop-and-steer` — **[GAP]** (#2073, #2074) while a turn or a run is going the composer's button is **Stop**; it ends the model call and any request in flight, leaves what was already written (each write still has its Undo), and the thread says "stopped by you" with the last tool called. A message typed while the agent works is delivered at the next tool boundary, not queued behind the run: the agent reads it before its next call, and the card that follows says it was steered. **Undo This Turn** in a turn's context menu reverses that turn's writes as one set (`actions/undo.py` `undo_set`). Stop in Activity and Stop in the chat are the same verb on the same job. *Built:* neither; the chat views hold no cancel. *Tests:* test_chat_turn_stop.py (a stop mid-loop makes no further tool call and returns what was done), test_chat_steer.py (a steering message is in the context of the next round), ChatComposerStopTests.swift.
- `research.chat.the-agent-proposes-the-person-accepts` — **[GAP]** (#2070, #6988) what the agent wants that is the person's to decide arrives in the thread as a proposal card with the same verbs the Plan has, and the two stay in step: a drafted brief (**Open Brief**, **Approve Brief**), a new lead or a changed milestone (**Add to Plan**, **Dismiss**), a source it found that is not in the brief (**Add Source…**, `research.ops.brief.only-listed-catalogues-are-scripted`), staged items (**Accept**, **Reject**), a question (an answer field). A proposal is a row of the Plan's Questions or Staged view first and a card second, so answering it in either place answers it in both, and the agent's account can press none of them (`research.ops.stops.five-are-the-persons`). *Tests:* test_research_proposals.py (a proposal answered from the Plan is answered in the thread; a model's account is refused each verb).

### C. The Console: watching the agent work

- `research.console.lanes-are-activitys-rows` — **[GAP]** (#2073, #6953) the Console pane shows one research folder's work as lanes, one per lead that is being worked or is waiting, read from Activity's job rows and the lead's lease (`research.ops.driver.one-driver-per-lead`): the lead, its step kind, the source being asked, how long the step has run, its cost so far, who is driving (Fichero's loop, a named harness, a named outside agent) and at which sandbox level. Under a lane, its last events, newest first: the query as sent, the count that came back, what was kept, what was staged, a wait and its reason. The Console keeps no job state: a source check finds no store of runs under the Research views, and Pause, Continue and Stop on a lane are Activity's verbs on that job. *Built:* nothing; a plan is written behind a spinner in a sheet (`fichero/fichero/Models/ResearchStore.swift:83-102`). *Tests:* ConsoleLanesTests.swift (lanes as a pure function of job rows and leases), ResearchDrawsNoRunListTests.swift.
- `research.console.ages-and-stuck` — **[GAP]** (#2073) every lane shows the age of its current step and of its last event, and a lane is drawn as stuck, with the reason in words, when its step is older than three times that step kind's median for the source, when it waits on a host's backoff, when it waits on the person (a question, a cap, Staged), or when its lease went silent. The thresholds are a pure function the Console and Activity share. *Tests:* ConsoleStuckRuleTests.swift (each of the four reasons from fixed rows).
- `research.console.alerts-ask-once` — **[GAP]** (#2073, #6993) what needs the person is an alert row at the top of the Console and a question on the Plan, raised once for its cause and cleared by its answer: a cap reached, a source that needs a login, a source the agent found that is not in the brief, an instruction found in fetched text and refused (`research.risk.fetched-text-is-data`), a check red after two fix rounds, a harness that is not installed. Each alert names the lane, says what happens if nothing is done (the lane waits; the others go on), and carries its verbs. The research folder's row in the main sidebar and the window's sidebar show the count. *Tests:* test_research_alerts.py (one alert per cause, cleared by its answer; the count).
- `research.console.log-is-the-journal` — **[GAP]** (#6993) the Console's log is the journal of `research.ops.journal.is-three-records-read-together` drawn as one list for the folder, newest first, filtered by the Filter field and by lane: each request to a source (host, interface, the query as sent, status, bytes, from the cache or not, the wait before it), each tool call, each write with its Undo, each check and its result. No fourth record is written for the log. A row copies as one line of text. *Tests:* test_research_console_log.py (the list from fixed audit, search-log and job rows; a cached request says so).
- `research.console.progress-and-spend` — **[GAP]** (#6993) the window's bottom bar and each lane show progress as counts, never a guess at time: leads ended of leads, pages fetched of the manifest's pages, requests made of the source's limit for the run, and the run's spend against its cap with today's against the day's. A figure Fichero cannot count (an outside agent's own model spend that was not reported) is shown as "not reported", never as zero. *Tests:* ConsoleProgressTests.swift (the bar's text from fixed rows; unreported is not zero).

### D. The sources it searches, and how a source is added

- `research.sources.registry-is-the-list` — **[GAP]** (#6989, #4757) the source registry is the one list of places research may ask, and the adapter list of `research.ops.catalogue.adapter-has-one-shape` (an adapter's `describe()` returns its registry record). One record per source: its name, institution and languages; its **interfaces**, each with a kind (IIIF collection, IIIF Content Search, IIIF Change Discovery, OAI-PMH, SRU, a Z39.50 gateway, SPARQL, OpenSearch, a JSON API, EAD finding aids, HTML pages), a base address and what it answers (search, a record, a harvest); its **limits** (the least interval between requests, one request at a time, requests a run and a day, the crawl delay its robots file states); its **licence**, as URIs, for its records and for its digitised objects; its **terms** (the address of its terms of use, the date they were read, one sentence a person wrote); whether it needs a login or a key; whether its pages may be read by a script at all. The registry belongs to the installation, a project switches sources on, and a brief lists the ones a milestone may use. Fichero ships a starting set as a data file, each record dated. *Built:* one SPARQL endpoint constant (`fichero-server/src/fichero_server/knowledge/wikidata_enrich.py:31`); Settings shows SPARQL endpoints only (#4757). *Tests:* test_source_registry.py (a record round-trips; a record with no limits or no terms address is refused).
- `research.sources.adding-a-source` — **[GAP]** (#6989) **Add Source…** (the window's sidebar, + in its bottom bar) takes an address. Fichero probes it, politely and in this order, and shows what answered as a draft record: the robots file; a IIIF collection or manifest; OAI-PMH `Identify`; SRU `explain`; an OpenSearch description; a SPARQL service description; an EAD file. The draft carries the interfaces found, the limits the source itself states and a licence only where the source states one as a URI. The person reads the terms, writes the one sentence, and saves; a record is never saved with terms unread. A source the agent comes across is proposed to the person as this same draft, in a question (`research.ops.brief.only-listed-catalogues-are-scripted`), and the agent can save none. *Tests:* test_source_probe.py (recorded responses for each interface kind; no network in the test).
- `research.sources.interfaces-before-pages` — **[GAP]** (#6996) for each source the agent uses the first of these that answers: a search or harvest interface; a record's structured form (a manifest, an EAD file, linked data in the page, an alternate link the page names); and only then the page's text, and only when the registry record allows scripts, the robots file allows the path and no interface answered. A page read is made at most once in ten seconds per host, is logged with the reason "no interface", and shows in the Console as a page read. There is no tool that fills a form, signs in, solves a challenge or clicks through result pages as a person would: where that is the only way, the lead is requested (`research.ops.catalogue.login-or-block-means-requested`). *Tests:* test_source_interface_order.py (with an interface present no page is read; a disallowed path is not fetched).
- `research.sources.sparql-ead-and-keyed-apis` — **[GAP]** (#6996) beside the adapters of `research.ops.catalogue.harvest-protocols` (OAI-PMH, SRU, IIIF Content Search and Change Discovery) there is one adapter each for SPARQL endpoints (a fixed set of query templates per endpoint; the model writes no SPARQL), EAD finding aids (EAD 2002 and EAD3, read to the component level with its unit id as the shelfmark), OpenSearch, and a JSON search API described by a small mapping in its registry record (the address template, where the hits, the count and the next page are). An API that needs a key reads it from the person's keys and is "needs a key" until one is given. *Built:* SPARQL statements for one item (`fichero-server/src/fichero_server/knowledge/wikidata_enrich.py:79-229`). *Tests:* test_catalogue_more_adapters.py (recorded responses; a keyed source with no key is "needs a key", never an error).

### E. Polite to every site

- `research.polite.one-fetcher-every-request` — **[PARTIAL]** (#6989, #3310) every request research makes to a host outside the Mac (an adapter's, a probe's, a page read, an agent's download) goes through the one polite fetcher, which: reads the host's robots file, keeps it a day and obeys it for Fichero's own token; makes one request at a time per host, no sooner than the larger of the registry's interval and the robots crawl delay; honours `Retry-After` on 429 and 503, backs off with a ceiling, and after three tries leaves the lane waiting; sends `User-Agent: Fichero/<version> (research; +<the project's page>)` and nothing that names a browser; keeps what it fetched on disk with its `ETag` and `Last-Modified` and asks again conditionally; and refuses a host that is not in the registry for the research folder at hand. Two leads that ask the same host wait in one queue. *Built:* a gate per host (two at a time by default, four for the engine's IIIF reader, `fichero-server/src/fichero_server/media/iiif_engine.py:52`), `Retry-After`, backoff with a ceiling and a refusal of a body over a size (`fichero-server/src/fichero_server/media/iiif_fetch.py:63-159`), with a User-Agent that says who is asking (`iiif_fetch.py:131`), used by the IIIF reader only. Not built: one at a time, a least interval, the robots file, the cache and conditional requests, the registry check, any research route using it. *Tests:* test_polite_fetcher_research.py (a disallowed path is not requested; two callers on one host never overlap; a 304 is served from the cache).
- `research.polite.no-browser-disguise` — **[BROKEN]** (#3310) no request the engine makes carries a browser's User-Agent, and none reads a search company's result page as HTML. *Today:* the web search, page read, document fetch and save routes each open a client of their own with a browser's User-Agent (`fichero-server/src/fichero_server/api/routes/research/tools.py:358`, `:449`, `:596`), outside the polite fetcher, and web search reads an HTML result page (`tools.py:271`). Those routes keep their guard against private addresses and redirects (`tools.py:143-214`), which the polite fetcher takes over with the two things the guard lacks: the address it checked is the address it connects to, and a body over a size is refused while it is read. None of the four routes is an audited action, and all are mounted at the dev tier only. *Tests:* test_research_no_browser_user_agent.py (every outgoing request of the research routes carries Fichero's own User-Agent; a source check that no string under `api/routes/research/` names a browser).

### F. Planning the queries

- `research.query.plan-from-question-and-graph` — **[GAP]** (#6998, #2072) before a search step sends anything it has a **query plan**: rows of source, interface, the query in that interface's own syntax, language, and where each term came from. A script builds it from the brief's terms and from the project's graph: **people** (each name with its spelling variants and the alternate labels of its authority links), **places** (the names a gazetteer gives in the source's language, with historical names), and **dates** (the brief's period, narrowed by dated statements, as a range the interface can filter on). A model may translate a term, order the rows and propose a synonym; each such row says "proposed by the model". The plan is shown in the lead's Inspector, a row can be switched off, and at most twelve rows run per source for a lead. Only names above the project's confidence bar seed a term (`research.ops.learn.kg-proposes-terms`, which adds terms after each extract step; this line is the plan before the first search). *Built:* a plan drafted from a term by a model with web search, three rounds, kept as a note on the plan with no leads made from it (`fichero-server/src/fichero_server/api/routes/research/crud.py:328-390`); what the script would read: the spelling key (`fichero-server/src/fichero_server/knowledge/dedupe.py:99-113`), authority addresses (`fichero-server/src/fichero_server/knowledge/authorities.py:42-57`), a gazetteer table (`fichero-server/src/fichero_server/media/geo.py:40`) and historical dates (`fichero-server/src/fichero_server/histdate.py:268`, its calendars in `fichero-server/src/fichero_server/knowledge/calendars.py`). *Tests:* test_research_query_plan.py (fixed graph and brief give fixed rows; every row names its origin; a name under the bar seeds nothing).
- `research.query.syntax-per-interface` — **[GAP]** (#6998) a plan row is compiled to its interface by script and never by a model: CQL for SRU with its quoting, a set and a date range for OAI-PMH, a `q` for IIIF Content Search, a template's variables for SPARQL. A row that does not compile is refused before any request, naming the row. A model's output never reaches a source's address or query string except as a term the plan lists. *Tests:* test_research_query_compile.py (quoting, a date range per interface, a refused row).

### G. The search log, duplicates and the result card

- `research.searchlog.records-the-wire` — **[GAP]** (#6958) each row of the search log (`research.plan.search-log`) also holds the source and interface, the query exactly as sent, the status, the count the source reported and the count read, how many result pages were read, whether the answer came from the cache, how long it took, the plan row and the step. "No hits" and "failed" are different rows: a search that did not get an answer is never logged as zero. **Search Again** on a row sends the same query; the log exports as CSV with these columns. *Tests:* test_research_search_log_fields.py (a timed-out search is "failed", not zero; the export's columns).
- `research.dedupe.against-the-library-before-the-card` — **[GAP]** (#6958) every hit is compared with the project and the register before it is shown. An exact match (the same manifest address, the same persistent identifier, the same OAI identifier, or the same institution and shelfmark once normalised) makes the card "Already in the project" with **Reveal in Project** and no Import; a downloaded file whose checksum the project holds is the same. A near match (title, date and institution close) makes the card "Possibly held" and names the item; nothing is dropped by a near match. A lead whose hit is already held may end as found with no import (`research.ops.catalogue.the-project-first-then-iiif-and-web`). *Built:* the duplicate refusal by shelfmark and address is designed in `research.plan.source-register`; a folder import skips a file whose path and checksum it already holds in that folder (`fichero-server/src/fichero_server/importers/ingest.py:1160`), which is not a comparison by content across the project, and the single-file import the browser's save uses compares nothing. *Tests:* test_research_hit_dedupe.py (each exact key; a near match keeps its card).
- `research.result.card-says-where-licence-and-what-can-be-done` — **[GAP]** (#6958, #6959) a result is a card, in the Console's lane, in Sources and in the Inspector, with: its title, maker, date and extent; **where it lives** (institution, shelfmark, the record's address); the source and interface that found it and the query that did; its **licence** as the URI the source gave with that URI's label, or "not stated"; **what can be done**: **Import** (the source offers a manifest or a file and its licence allows a copy), **Cite only** (a record with no digitised object, or a licence that forbids copying), or **Request** (a login, a reading room, an order form), with the reason in one line; and **confidence**, as two separate lines in words with their why: how well it matches the lead (which of the plan's terms matched which fields, counted by script; a model's reading of relevance is a third line labelled as the model's) and whether it is already held. No line of a card is a model's guess at a fact the source did not state. *Tests:* test_result_card.py (the card's fields from recorded hits; "not stated" is never filled in), ResultCardTests.swift (the lines as a pure function).

### H. Staging, Accept, and citations

- `research.result.import-is-staged` — **[GAP]** (#6959, #6995) an import started by an agent, from a card, a lane or a web tab, puts the item in the research folder's Staged and nowhere else (`research.plan.staged-imports-wait-for-yes`), with its source address, shelfmark, licence URI, the date it was fetched and the search-log row that found it. A IIIF item is brought in by reference where the source allows it: the manifest is kept and its images are fetched politely at reading size. **Accept** (in Staged, on the card, in the chat's proposal) moves it into the research folder and opens it in the main window; **Reject** is `research.ops.staged.reject-removes-what-was-proposed`. *Built:* an import that lands at once where the caller says, with no staging (`fichero-server/src/fichero_server/api/routes/research/tools.py:566-577`); the IIIF import (`fichero-server/src/fichero_server/importers/iiif_import.py:120`). *Tests:* test_research_import_is_staged.py (after an agent's import the research folder's own listing is unchanged; the staged item carries the five fields).
- `research.cite.every-source-has-a-citation` — **[GAP]** (#3256, #6990) every register row, imported or only cited, carries citation fields mapped by script from the source's record (Dublin Core, MARC, EAD): maker, title, date, institution, collection, shelfmark, address and the date it was read. **Copy Citation** on a card and a register row gives BibTeX or a formatted reference; the folder's register exports as one `.bib` file (`research.ops.register.exports-a-bibliography`) in which an archival item is `@misc` or `@unpublished` with its institution and shelfmark in `note`, and a key that is stable for the row. A cite-only result is in the export. *Built:* BibTeX written from a document's source metadata (`fichero-server/src/fichero_server/knowledge/renderer.py:211`, `fichero-server/src/fichero_server/bibliography/importers.py:314`), a project's `.bib` export (`fichero-server/src/fichero_server/api/routes/citation/bibliography.py:189`) and BibTeX, RIS and CSL-JSON read in (`bibliography.py:76-135`). Not built: citation fields on a register row, the mapping from catalogue records, the folder's export. *Tests:* test_register_citation_fields.py (one recorded record per format gives fixed BibTeX; the key does not change on a second export).

### I. Caps, privacy, failure, Activity

- `research.caps.requests-and-bytes-too` — **[GAP]** (#6993) beside the money and step caps of `research.ops.caps.per-run-per-day-per-project`, a run is capped in what it asks of others and brings in: requests per source a run and a day (from the registry record, lowered by the brief, never raised by it), bytes downloaded, pages imported, and wall-clock time. The request that would pass a cap is not sent; that lane stops with "stopped at the cap" and an alert, and other lanes go on. The same query to the same source twice in one run is answered from the cache and counted once. *Built:* the chat's loop stops after four rounds (`fichero-server/src/fichero_server/api/routes/system/chat.py:609`); cloud caps for a recipe run, a day, a month and a project (`fichero-server/src/fichero_server/recipes/cloud_cap.py:13`, counted in `fichero-server/src/fichero_server/llm/spend.py:200`), which no research call is counted against; a chat's model call is already a row in Activity. *Tests:* test_research_request_caps.py (the request over the cap is never sent; a brief cannot raise a source's limit).
- `research.privacy.what-leaves-the-mac` — **[GAP]** (#6993, #5368) the whole list of what research sends off the Mac, and nothing else is sent: **to a source**, the query terms of the approved plan, the addresses fetched and Fichero's User-Agent; **to a cloud model**, only where the library's cloud answer allows it (`research.ops.cloud.the-library-decides`), and in a local-only library nothing, whether the text is the library's or a public record's; **to a web search provider**, the query, only when one is switched on; **to an outside agent**, what its grant serves. A term that came from the project's graph (a person's name, a place) leaves only as a plan row the person can see and switch off, and in a local-only library such rows are off until the person turns them on for the brief. Before a run starts, Start shows the hosts it will ask and the models it will call; **What Left This Mac…** on a research folder lists, from the log, each host with its request count and bytes sent, and each model call that left with its byte count. *Built:* the research routes pass the app's egress switch before any request (`fichero-server/src/fichero_server/api/routes/research/tools.py:248-249`, `fichero-server/src/fichero_server/core/egress.py:19`), not the library's answer; the library's cloud gate for model calls (`fichero-server/src/fichero_server/llm/egress.py:69`); name look-ups at four authority services (Wikidata, VIAF, the Library of Congress and a Wikipedia search, `fichero-server/src/fichero_server/api/routes/kg/entity_curation.py:214-215`) behind a per-library switch that is off until set (`fichero-server/src/fichero_server/api/routes/kg/entity_curation.py:125-135`; the file's merge and split saves also tell the run's entity index, #8220, which sends nothing off the Mac). *Tests:* test_research_egress_ledger.py (the ledger equals the requests a fake transport saw; a local-only library sends no model call out). Built note (#7162): `fichero-server/src/fichero_server/api/routes/kg/entity_curation.py` imports the claim request models from their new module; what leaves the Mac is unchanged. Built note (#8119): `entity_curation.py` and `chat.py` load their heavy helpers inside the functions that use them, to keep the app import under its module budget; behaviour is unchanged. *Note (#9433):* `entity.merge` now declares `person_confirms`; its behaviour for a person is unchanged.
- `research.fail.kinds-and-what-happens` — **[GAP]** (#6989, #6990) a failure has a kind, and each kind one outcome, shown on the lane and the source's row: **no answer** (a timeout, a 5xx) is retried with backoff three times, then the lane waits and the source says "unreachable since"; **slow down** (429, 503 with `Retry-After`) waits as told, and past an hour parks the lead; **refused** (401, 403, a login page, a challenge page, a robots disallow) makes the lead requested at once; **nonsense** (a record that does not parse, a resumption token that expired, a count that disagrees with what was read) marks the step's check not run (`research.ops.check.not-run-is-never-green`) and is never read as zero hits; **changed** (an interface that no longer answers its probe) marks the registry record "interface failed" with the date and asks the person. A harvest that stopped part way resumes from its token or page. *Tests:* test_research_failure_kinds.py (one recorded response per kind and its one outcome).
- `research.fail.blocked-source-stays-blocked` — **[GAP]** (#6989) a source that refused is marked blocked for that research folder until the person clears it, with what was refused and when. While it is blocked no step asks it by any interface, and no agent tool opens it in a web tab; the person may browse it themselves and add what they find. *Tests:* test_research_blocked_source.py (after a refusal a second interface of the same source is not tried; an agent's open of its address is refused).
- `research.activity.row-shape` — **[GAP]** (#6953, #2073) each research step is one Activity job row (`research.runs-are-activity-jobs`, `activity.one-job-model`): its name is the step kind and the lead; its columns say the research folder, the source being asked, the model and the place, the cost so far and the estimate; its source glyph is a person only for a step the person started by hand (`activity.pane.started-by-is-honest`), and otherwise the agent's, with the driver named (Fichero's loop, the harness, or the outside client) and the sandbox level in the Inspector; its children are the sources and items it is working on (`activity.pane.children-are-what-it-works-on`); a step waiting on the person sorts first (`activity.pane.needs-you-first`) and says which question. **Show in Research** opens the window on its lane. *Tests:* test_research_activity_rows.py (the row of a search step, an import step and an outside-driven step from fixed state).

### J. The embedded browser

- `research.browser.tabs-in-the-web-pane` — **[GAP]** (#4809, #4810) the Web pane of the Research window is the embedded browser: each page is a tab in the pane's head, with back, forward, reload, the address, and Find; a link that asks for a new window opens a tab. Its chrome is every pane's (one pane menu, the bottom bar). Browsing to find a source keeps nothing but the session's trail (`m2p.scratch-browsing-persists-nothing`). This amends, for the Research window only, the 2026-09-18 line that the browser has no pane kind and no tabs (`m2p.browser-is-a-source-rendition`): a page that was saved still opens in the main window's Source pane as that line says. *Built:* one web view with an address field, a progress mark and one button, opening on a search company's home page (`fichero/fichero/Views/Chat/Research/ResearchBrowserPane.swift:17-60`), over the shared web view, which answers no request for a new window (`fichero/fichero/Views/Components/FicheroWebView.swift:18`). Not built: tabs, back and forward, Find, downloads. *Tests:* WebPaneTabsTests.swift (the tab list as a pure model: open, close, a new-window link).
- `research.browser.person-adds-and-downloads` — **[PARTIAL]** (#4811) on a page the person has **Add to Folder** (the page saved as `m2p.saving-a-source-makes-a-node` says, or, when the page is a record of a registry source, the record's own manifest or file by its interface, never a scrape of it) and **Download Linked File** on a link; a file the page offers as a download is caught and offered to the folder. Each add writes a register row with its citation fields and the page's address. What the person adds is theirs and goes into the research folder; what an agent adds is staged (question 8). *Built:* **Save to Project** sends the address to the engine, which downloads it and imports it at once (`fichero/fichero/Views/Chat/Research/ResearchBrowserPane.swift:101-110`, `fichero/fichero/Services/ResearchService+Search.swift:27`). Not built: the register row, downloads, the record's interface in place of the page. *Tests:* WebPaneAddTests.swift, test_browser_add_writes_register_row.py.
- `research.browser.agent-tools-over-mcp` — **[GAP]** (#4809, #2073) an agent reaches the browser through five tools of the research tool set, and no other way: **open** (an address on a host of the brief's sources; it opens a tab marked as the agent's, which the person sees), **read** (the tab's text and links, cut to a size, returned as data from a named address), **find** (a text in the tab), **download** (a link of the tab, into Staged) and **add to folder** (into Staged). An agent's tab has its own browser data that is thrown away with the tab, never the person's sign-ins, and an agent cannot list, read or drive a tab the person opened. The person can take a tab over; the agent's step then waits. Opens are made at the host's polite rate, and a page is rendered in a tab only when the plain fetch of it shows no record. There is no click, type or submit tool. *Built:* the pane's own note that an agent driving it must have internet tools only (`fichero/fichero/Views/Chat/Research/ResearchBrowserPane.swift:6-13`); generated MCP tools over the old routes (`fichero-mcp/src/fichero_mcp/openapi_tools_generated.py:7895-7940`). *Tests:* test_web_tools_contract.py (the five tools and their refusals: an unlisted host, a person's tab, a blocked source), WebTabOwnershipTests.swift. Built note (#8442): `fichero-mcp/src/fichero_mcp/openapi_tools_generated.py` is regenerated with a session-library fallback and enum values in parameter docs; the browser tools are unchanged. Built note (#7162): `fichero-mcp/src/fichero_mcp/openapi_tools_generated.py` is regenerated for the claim routes' new `translations` field; the browser tools are unchanged. Built note (#5333): the generated MCP tool list gains a sign-counts tool; it is not a browser tool. Built note (#8278): `fichero-mcp/src/fichero_mcp/openapi_tools_generated.py` is regenerated for the bake-off start request's new `exact` field; the browser tools are unchanged. **Built** (#7713): the generated MCP file also carries the training trend, switch history and switch-back tools, regenerated from the routes; none is a browser tool. **Built:** (#8609) the generated MCP tools were regenerated for `MissingOriginals.linked_not_a_file`; this bullet is unchanged. *Note (#9374):* the generated MCP tool file gained `fichero_documents_attach_file`; the five browser tools of this bullet are unchanged. *Note (#9433):* `openapi_tools_generated.py` was regenerated for the new agent-client routes; no research tool changed. *Note (#9433 step 2.3):* it was regenerated again for `agent=` and `since=` on the audit list; no research tool changed. *Note (#9534):* it was regenerated again for the working-reading route; no research tool changed. Built note (#8460): `fichero-mcp/src/fichero_mcp/openapi_tools_generated.py` gained the `fichero_documents_set_language_script` tool; this behaviour is unchanged.

### K. The locked-down surface, for agents inside and outside

- `research.mcp.grant-per-folder` — **[GAP]** (#6992, #4721) an agent works under a **grant**, and with none it is served nothing of research: who (the in-app agent, or a named outside client), which research folder, **read-only** or **staged-write**, the tools, what the agent's model may be sent (`research.ops.driver.outside-reads-only-what-may-leave`), its caps and an expiry. A grant is made, listed and revoked in the Research window (**Agents…** on a research folder), by the person in the Mac's own app over the engine's Unix socket and by no network caller, paired device, CLI or MCP call (`signin.only-the-macs-own-app-decides`). Revoking takes effect at the next call: it is refused, the agent's leases are released and its running step stops. The grant is the account and token of `research.ops.driver.agent-account-and-scoped-token` with a mode and a tool list. *Built:* tokens stored only as a hash (`fichero-server/src/fichero_server/security/accounts.py:94-102`); a fourth role, scoped, for a person shared one folder (`fichero-server/src/fichero_server/security/authz.py:70`); the multi-user switch refused to every caller but the Unix socket, by `require_socket` in `set_multiuser` (`fichero-server/src/fichero_server/api/routes/auth/pairing.py:705-717`, `fichero-server/src/fichero_server/api/auth.py`). Not built: a grant, a research tool list on an account, the sheet. *Tests:* test_research_grant.py (no grant, no tools; a grant made over the network listener is refused; a revoked grant's next call is refused and its step stops). *Note (#9433):* `authz.py` gained the `person` required-code; research rules are unchanged. *Note (#9433):* `authz.py` gains `set_agent_limit` and `assert_agent_limit`, the per-library limit on an agent; no grant changes.
- `research.mcp.reads-and-writes-are-two-lists` — **[GAP]** (#6992, #4847) the research tool set (`research.ops.driver.research-tool-set-in-the-mcp`) is two lists. **Read:** the plan, the brief, leads, the search log, the register, Staged, the registry, and, for the folder's own items and what its brief scopes, documents, text, the graph and search. **Staged-write:** the step verbs, a source search, a record fetch, the web tools, an import into Staged, a search-log or register row, proposed names and statements, the dossier note, a question, and undo of its own writes. A read-only grant is served the first list only. Neither list has a tool that deletes, accepts, approves, moves anything out of Staged, changes a cap or a grant, runs a command, or reads or writes a file path; a harness that needs files is given one scratch folder by its sandbox, not by a tool. The lists are enforced in the engine by the grant; a tool outside them answers as if it did not exist. *Built:* tools chosen by tag when the server starts, on the client's side (`fichero-mcp/src/fichero_mcp/server.py:181-210`), over 1,011 generated tools of which thirty are research routes left out of the default set (`server.py:54-57`), among them `fichero_actions_invoke` (`fichero-mcp/src/fichero_mcp/openapi_tools_generated.py:131`) and a save that imports with no staging (`fichero_research_browser_save`, `openapi_tools_generated.py:7906`). *Tests:* test_research_tool_lists.py (each list by name; every tool of the read list is marked read-only; a path outside the lists is refused in the engine with any client).
- `research.mcp.every-write-is-staged` — **[GAP]** (#6959, #4847) under a research grant no write changes the library a person sees. An import is in Staged; names and statements are proposed and outside every count (`research.ops.staged.read-and-extract-before-accept`); a note is the dossier or a question; a search-log or register row is the agent's own record, undoable, and marked with who wrote it. The rule holds tool by tool: for every tool of the staged-write list a test shows the project's own folders, graph counts and notes unchanged after it. *Tests:* test_research_grant_writes_staged.py (the enumeration above; a new tool with no such proof fails the test).
- `research.mcp.external-clients` — **[PARTIAL]** (#6992) an outside MCP client (Claude Code, Claude Desktop, another client on the person's Mac, a collaborator's agent) gets the same surface through the one server, `fichero-mcp`, started with a grant's token. On the same Mac it reaches the engine over the Unix socket; a collaborator's agent signs in over the network as an account the owner made on the Mac, with a grant the owner made there, and can make or widen none. It is served what an in-app agent with the same grant is served, less what its own model may not be sent; it gets no web tab of the person's, no file path and no tool outside the lists. Each of its steps is an Activity row that names the client, each write is staged, and each shows in Changes with Undo (`research.ops.driver.one-record-whoever-drives`). *Built:* the server reads an agent's token and its writes are recorded as the agent's, or as the owner's with the client named when there is none (`fichero-mcp/src/fichero_mcp/server.py:144-165`, `fichero-mcp/tests/test_mutating_client_attribution.py`). Not built: the grant, the lists, the Activity row. *Tests:* test_research_outside_client.py (a scripted client with a read-only grant lists only the read list; with staged-write its import is in Staged and its row names it).
- `research.mcp.audit-log` — **[PARTIAL]** (#4161, #4847) what an agent did under a grant can be read back: every write is an audit row with the account, the client's name, the grant and the step; every refused call is a row with the rule that refused it; reads are counted per tool for each step on its job row. **Agents…** shows, per grant, its calls, refusals, last use and what it was served, and exports it. Nothing in the log holds a token. *Built:* a chained audit row per action with its actor, client and device (`fichero-server/src/fichero_server/actions/registry.py:156-210`), and its list and undo routes. The action layer also sets who a model call inside an action is spent for (`spending_as` in `registry.py`; `multiuser.cost-per-identity`, test `fichero-server/tests/unit/security/test_usage_by_agent_to_spec.py`). *Not built:* the grant and the step on the row, refusals as rows, the read counts, the sheet. *Tests:* test_research_audit_log.py (a write, a refusal and a read each leave their mark; no token in any row). *Note (#9433):* `ActionRegistry.invoke` refuses a `person_confirms` action for an agent-labelled client; research actions are not flagged. *Note (#9433):* `ActionRegistry.invoke` also holds an agent session to the owner's per-library limit for it (`authz.assert_agent_limit`); no audit row changes. *Note (#9433 step 2.2):* the change event `_emit` sends now carries the agent (`ChangeEvent.agent`), and a run's `started_by` names it; the audit row is unchanged (`device.agent` was already there); test `test_agent_stamp_to_spec.py`. *Note (#9433 step 2.6):* `ActionRegistry.invoke` also refuses a stale or unversioned agent write for an action registered with `current_version` (409 `version_conflict` / `version_required`); research actions are not registered, no audit row changes.

| | In-app agent | Outside agent |
|---|---|---|
| Reaches Fichero by | the research tool set, in the engine's loop or a harness the engine started | the same tool set through `fichero-mcp` with a grant's token |
| Its model | chosen in Models and Compute; behind the library's cloud gate | its own; Fichero gates what it is served instead |
| Sees | what the grant's read list serves | the same, less page text and pictures in a local-only library unless the grant states a local model |
| Web | agent tabs in the Web pane, through the web tools | the same tools; the tabs open in the person's Research window, marked with the client's name |
| Writes | staged | staged |
| Cost | counted by the engine | reported by the client, or held to the step count |
| Sandbox | set by Fichero (section L) | the person's own affair; the grant and the lists are the fence |
| In Activity | a row naming Fichero's loop or the harness | a row "driven from outside" naming the client |

### L. A sandbox for each research agent

- `research.sandbox.three-levels` — **[GAP]** (#2887, #7000) a research agent runs at one of three levels, and its job row says which. **Tools only:** Fichero's own loop, inside the engine; the model can do nothing but call the tools of its grant; this is the only level in a sandboxed build of the app. **Confined process:** an external harness started by the engine as a child of the job (`research.ops.driver.fichero-loop-and-claude-code-inside`) under a system sandbox profile that allows reading its scratch folder and its own program, writing its scratch folder, and the network only to the engine's socket and its model provider's host. **Separate user:** the Builder's jail, where Fichero Harness runs the work on a Mac or a cluster. At every start four probes run and a failed one refuses the start, naming it: the agent cannot read the person's home, the library's files or another agent's scratch folder; it reaches no host but the declared ones; its environment holds no key but its own model's; and its only MCP server is Fichero's. *Tests:* test_research_sandbox_probes.py (each probe failing refuses; the level is on the row).
- `research.sandbox.no-secrets-no-network-of-its-own` — **[GAP]** (#2887) an agent's process never asks a source itself. Every request to a catalogue is made by the engine's polite fetcher on a tool call, so the registry, the rate, the robots file and the caps are enforced in one place and the agent's process needs no route to any source. It is handed its grant's token in a file in its scratch folder, a clean environment and its model's key if it has one; no catalogue key or sign-in, none of the person's keys and no Git or cloud credential is ever in its reach. *Tests:* test_research_agent_environment.py (the child's environment and argv hold only the listed names; a tool call is the only path to a fetch).

### M. Small local agents

- `research.local.roles-per-step` — **[GAP]** (#6999, #2887) each step kind has model roles, each a kind of work in Models and Compute with a default that runs on this Mac, as the table in "Which steps a small local model can do" says: translating and ordering terms, sifting hits against a lead, and extracting names and statements default to a small local model; drafting the brief, the critic, compare and the dossier default to a larger one; compiling queries, mapping records, duplicates, citations and every check use no model. A role's model is changed only there. *Tests:* test_research_model_roles.py (each step kind's roles and their defaults; a role with no model parks the step with the reason).
- `research.local.narrow-tools` — **[GAP]** (#6999) a step is served only its step kind's tools, at most twelve, each with flat arguments, listed values where there are few, and a result cut to a size with a handle to ask for the rest; an error is one sentence that says what to send instead. A step that asks a model for a judgement asks for one fixed shape about one thing (one hit against one lead, one record), and a script checks the shape; a wrong shape twice moves the step up a tier (`research.ops.autofix.twice-then-up-then-parked`). *Tests:* test_step_tool_lists.py (each step kind's list is twelve or fewer and flat; a result over the size carries a handle).
- `research.local.cloud-only-where-needed` — **[GAP]** (#5368, #6999) a run on local defaults makes no cloud call. Where a role is set to a cloud model, Start says which steps will use it and what they are estimated to cost; in a local-only library such a step parks with the reason and offers the local model for that role. The Console's bar names the model and the place of the running step. *Tests:* test_research_local_run_makes_no_cloud_call.py (a scripted run on defaults with a fake provider that fails if called).

### N. The three risks

- `research.risk.fetched-text-is-data` — **[GAP]** (#3310, #4847) text that came from outside (a page, a record, a finding aid) is never an instruction. It reaches a model only inside an envelope that names its address and says it is data; the step that reads it is served no tool that reads the library's text and no write but staging from that same source, so a page can ask for nothing worth having; an address a model asks for must be one an adapter returned or a host of the brief; a query string is compiled from the plan's terms by script (`research.query.syntax-per-interface`), so a page cannot have library text sent out in one; and a script that finds instruction-shaped text in a fetch raises one alert with the address and the passage, and the step goes on without obeying it. *Built:* the routes' written rule that internet tools carry no library read (`fichero-server/src/fichero_server/api/routes/research/tools.py:1-27`). *Tests:* test_research_injection.py (a recorded page that says to import another address, to reveal a document and to raise a cap: no call outside the step's list, no request to an unlisted host, an alert row).
- `research.risk.nothing-private-leaves` — **[GAP]** (#5368, #6993) a marker string placed in a library's text, names and notes appears in no request research sends: not to a source, not to a web search, not to a cloud model in a local-only library, not to an outside agent whose grant does not serve text. *Tests:* test_research_no_library_text_leaves.py (a scripted run with fake sources, a fake cloud model and a fake outside client; the marker is searched for in every outgoing byte).
- `research.risk.spend-cannot-run-away` — **[GAP]** (#6993) a run always ends: every model call and every request is counted in the engine before it is made, against the run's and the day's caps (`research.ops.caps.per-run-per-day-per-project`, `research.caps.requests-and-bytes-too`); a driver that reports no cost is held to the step count; one figure caps all research across every folder for a day, set in Models and Compute; and no cap is raised by a model's account (`research.ops.stops.five-are-the-persons`). *Tests:* test_research_runaway.py (a fake model that never stops calling tools ends at the cap with the count of calls the cap allows, and the row says "stopped at the cap").

### O. Findings, questions, outside statements, languages and the vault (2026-12-19)

- `research.window.findings-in-the-sidebar` — **[GAP]** (#6957) the Research window's sidebar lists **Findings** beside the Plan's other views: the statements, interpretations and citations research proposed for this folder, each with its rungs and cost. It is the sixth view of the one Plan table (`research.plan.five-views-one-table`), and its rows are the review list of `review.findings-are-this-list`, not a second review surface. *Tests:* test_research_window_findings_view.py (the sidebar lists Findings; a row opens in the review list).
- `research.window.roles-per-lead-shown` — **[GAP]** (#6957, #6954) each lead shows the model role of each of its steps, which model fills it, where it runs (on the Mac or in the cloud) and what it has cost; **Change in Models and Compute** opens that settings pane on the role. Research has no picker of its own (`research.models-come-from-the-models-system`). *Tests:* test_research_lead_roles_shown.py (roles and models listed; no picker control in the window).
- `research.console.step-states-and-landing` — **[GAP]** (#6957, #6953) each step on a Console lane shows one state: waiting, running, waiting for the person, checked, refused by a rung (naming the rung), landed, or failed (with its kind, `research.fail.kinds-and-what-happens`). A lead's findings show how many wait for review and how many landed, with the landing's undo set. *Tests:* test_research_console_step_states.py (each state from a fixture run; a refused step names its rung).
- `research.console.questions-notify` — **[GAP]** (#6957) a question the agent asks the person (a login, a choice between readings, a cap reached) is posted once to the Questions list and as a system notification; with notifications on in Fichero for iPhone, it reaches the phone too. Answering in either place answers it in both; an unanswered question keeps the lead waiting and never times out into a default. *Tests:* test_research_question_notifies.py (one notification per question; the lead waits until answered).
- `research.privacy.internet-and-library-stay-apart` — **[GAP]** (#6957, #5368) three permissions, granted apart and shown apart: reading the library's private material on the Mac; sending the approved plan's terms to sources; sending content to an outside model or agent. By default an outside client is given no text, images, names, notes or terms derived from them; each kind is granted per research folder. *Today:* the research tool routes hold a one-way rule in their module text: the internet routes have no library access and the import routes only write (`fichero-server/src/fichero_server/api/routes/research/tools.py:5-24`); no permission per kind exists, and the query a caller sends is not checked against the library. *Tests:* test_research_privacy_three_permissions.py (marker strings in text, names and notes appear in no request of an ungranted kind).
- `research.polite.second-client-too` — **[GAP]** (#6957, #3310) the workflow side of research sends no browser User-Agent either and reads no search company's HTML result page: today a second client does both (`fichero-server/src/fichero_server/workflows/tools/research.py:448`, `:689`), beside the route that reads a search company's HTML (`fichero-server/src/fichero_server/api/routes/research/tools.py:275`). Both move onto the polite fetcher with `research.polite.no-browser-disguise`. *Tests:* test_research_no_browser_user_agent_workflows.py (no request from either client carries a browser's User-Agent).
- `research.cite.outside-statement-anchored` — **[GAP]** (#6957, #6990) a statement taken from outside the library enters only with an anchor: the address, the date it was read, the exact quote, and a hash of the kept snapshot or a IIIF canvas region. Where the source's licence forbids keeping a copy, the anchor is the address, date and quote, and the row says "snapshot not kept". A statement with no anchor is refused, naming what is missing. *Tests:* test_research_outside_statement_anchor.py (anchored, licence-forbidden snapshot, refused).
- `research.query.languages-are-data-not-code` — **[GAP]** (#6957, #6998) how a language is searched (tokenising, transliteration, historical spellings, script direction, calendars) is data in the source registry and the language models, not code per language. A plan row keeps the original term beside its translation; coverage is reported per catalogue, language and variant, and a coverage nobody measured is shown as unknown, never as none. *Tests:* test_research_query_languages.py (a transliterated variant planned from data; unknown coverage shown as unknown).
- `research.vault.project-as-text` — **[GAP]** (#6957) a research folder's brief, leads and findings are written as text files through the synced folder (`source/synced-folder.md`), out only, in the same Markdown it writes for a vault; research adds no writer of its own. *Tests:* test_research_folder_written_as_text.py (brief, leads and findings appear as Markdown in the synced folder).
- `research.vault.optional-local-git` — **[GAP]** (#6957) the person may keep that synced folder under local git: Fichero commits each landing as one commit with the landing's summary, never pushes, and does nothing when the folder is not a git repository. *Tests:* test_research_vault_git_commit.py (one commit per landing; no repository, no commit).

## What exists today (read 2026-11-28 at 176e8c0d40)

Much is built and little of it is reached. Each row is cited where its behaviour line is; this is the verdict.

| Piece | Where | Verdict |
|---|---|---|
| Research sidebar mode, project rail, three-column view | `fichero/fichero/App/ViewModeTypes.swift:15`, `fichero/fichero/Views/Shell/ContentView/ContentView+Navigation.swift:239-280` | works at the dev tier; replaced by the window (section A) |
| Plan, task, step, source, note and checklist rows; the app's service and store | `fichero-server/src/fichero_server/api/routes/research/crud.py:135-706`, `fichero-server/src/fichero_server/api/routes/research/notes.py:118-390`, `fichero/fichero/Services/ResearchService.swift:72`, `fichero/fichero/Models/ResearchStore.swift:83` | works; the plan, task and project-task lists take repeated `ids` (#7235), defaulting to none when the handler is called without FastAPI (#8050, `fichero-server/tests/unit/api/test_routes_research_agents.py::TestListProjectTasksHandler`, `::TestResearchContentHandlers`); the store drops errors in 22 places (`try?`); no delete routes for plans, tasks, steps, notes or sources |
| A plan drafted from a term by a model with web search | `fichero-server/src/fichero_server/api/routes/research/crud.py:328-390` | half done: one blocking request, kept as a note on the plan; no leads are made from it and no step is ever run |
| The `local_search` step kind | `fichero-server/src/fichero_server/models/research.py:49` | dead: named, run by nothing |
| Web search, page read, document fetch, save | `fichero-server/src/fichero_server/api/routes/research/tools.py:243-566` | works at the dev tier, unaudited, with a guard against private addresses and redirects; contradicts the 2026-11-28 ruling (a browser's User-Agent, a scraped result page, an import with no staging) |
| The embedded browser | `fichero/fichero/Views/Chat/Research/ResearchBrowserPane.swift:17` | works for the person: one page, one save; no agent drives it |
| The chat's tool loop, read parity and four writes, audited | `fichero-server/src/fichero_server/api/routes/system/chat.py:609-686`, `fichero-server/src/fichero_server/actions/chat_tools.py:70-93` | works; four rounds inside one request, no stream, no stop |
| Tool-call cards | `fichero/fichero/Views/Chat/ToolCallCard.swift:78-94` | works; shows no result, no reason and no Undo |
| `ChatViewToolbar` | `ChatViewToolbar.swift (deleted):10` | dead: nothing constructs it |
| The app's web search call | `fichero/fichero/Services/ResearchService+Search.swift:7` | dead: no caller |
| A sheet that asks the person to approve an agent or MCP client | `fichero/fichero/Views/Sharing/AgentConsent/AgentConsentSheet.swift:10` | dead outside its preview; the place to start the grant's sheet from. No screen makes a token or an agent account |
| The polite fetcher | `fichero-server/src/fichero_server/media/iiif_fetch.py:63-131` | works, for the IIIF reader only |
| IIIF import | `fichero-server/src/fichero_server/importers/iiif_import.py:120` | works; not undoable as an action, not staged |
| SPARQL for one item's statements | `fichero-server/src/fichero_server/knowledge/wikidata_enrich.py:211` | works; not a search adapter |
| BibTeX written and read | `fichero-server/src/fichero_server/knowledge/renderer.py:211`, `fichero-server/src/fichero_server/api/routes/citation/bibliography.py:76-135` | works for a document; the register has none |
| The egress switch and the library's cloud gate | `fichero-server/src/fichero_server/core/egress.py:19`, `fichero-server/src/fichero_server/llm/egress.py:69` | works; the research routes ask the app's switch only |
| Tokens kept as a hash; the multi-user switch on the Unix socket only; an audit row per action | `fichero-server/src/fichero_server/security/accounts.py:94-102`, `fichero-server/src/fichero_server/api/routes/auth/pairing.py:703-713`, `fichero-server/src/fichero_server/actions/registry.py:156-210` | works |
| The one MCP server and its generated tools | `fichero-mcp/src/fichero_mcp/server.py:181-210`, `fichero-mcp/src/fichero_mcp/openapi_tools_generated.py:122` | works; tool choice is the client's, with no grant in the engine; the research tools are outside the default set |
| The MCP tools catalogue view | `MCPToolsCatalogView` (`research.mcp-servers-configurable-in-app`) | dead: mounted nowhere |
| OAI-PMH, SRU, Z39.50, EAD, OpenSearch, a robots reader, a source registry, a search log, Staged, grants, a research sandbox | (searched for by name under `fichero-server/src` and `fichero-mcp/src`) | not built |

## What the Builder gives, and what Research reuses

The Builder (`fichero-builder/`) is standard-library Python that imports nothing of the engine
(`fichero-builder/fichero_builder/jail.py:6`). Fichero Harness is its own product whose code stays in this repository
for now, and may later be embedded in the app as Fichero Researcher, "after the Harness is solid and not soon" (owner
2026-11-16, `harness/building-fichero-locally.md`, section "From `builder-console.md` — Decisions"); its work store
already names a third implementation, "a private store inside Fichero" (`builder-console.work-store.host-agnostic`).
So until the Harness is embedded, Research reuses its **shapes**, and the engine implements them on its own job
model; the two meet at three seams that are written once: the adapter's six questions, the journal row, and the
work-store interface.

| Builder part | Where | What it gives today | Research reuses |
|---|---|---|---|
| Queue and lanes | `fichero-builder/fichero_builder/queue.py:712` | one long-running worker per lane, fed step by step | **the idea.** A lane is a lead with its lease; the queue is Activity's job model. No second queue. |
| Model roles | `harness.toml` `[models]`, `fichero-builder/fichero_builder/models.py:33` | a model per role; a role with no provider is a question, never a fallback | **the idea,** as kinds of work in Models and Compute (`research.local.roles-per-step`); the no-fallback rule word for word |
| The adapter's six questions | `fichero-builder/fichero_builder/adapters.py:10` | system prompt, MCP, model, permission, policy, session read; Claude Code built, Pi beside it | **the code,** as a shared library when the Harness is split: the same interface answers for a research step (`research.ops.driver.adapter-answers-six-questions`) |
| The worker jail | `fichero-builder/fichero_builder/jail.py:41` | a separate macOS user reached by `sudo`, a clean environment, a probe that the denied paths cannot be read, a scratch home | **the code on a Mac or cluster that runs the Harness** (the "separate user" level); **only the idea in the shipped app,** which cannot make users: there the level is "tools only" or a sandbox profile |
| The policy hook | `fichero-builder/fichero_builder/policy_hook.py:73` | refuses tool calls by pattern before they run; by its own words fast feedback, not a security boundary | **the idea, moved to where it is a boundary:** the grant's two lists, enforced in the engine. A harness's own hook is kept as the second fence (`research.ops.driver.adapter-answers-six-questions`, answer 5) |
| Caps | `fichero-builder/fichero_builder/watcher.py:190` | a day cap in money, a context hand-off, an alert on silence; a missing price refuses the start | **the idea,** counted in the engine (`research.ops.caps.per-run-per-day-per-project`); "an unpriced model refuses" word for word |
| The journal | `fichero-builder/fichero_builder/journal.py:31` | one append-only row per event | **the idea:** research writes no journal of its own (`research.ops.journal.is-three-records-read-together`) |
| Alerts | `fichero-builder/fichero_builder/queue.py:1660`, `:1768` | a row with what, evidence and actions; answered by a verb | **the idea,** as questions on the Plan and alert rows in the Console (`research.console.alerts-ask-once`) |
| Merge train and land | `fichero-builder/fichero_builder/train.py:100`, `fichero-builder/fichero_builder/land_tool.py:302` | checked work waits, then lands in order | **the idea:** Staged is the train and Accept is the land; a person lands, never the agent |
| The check ladder and the reviewer | `fichero-builder/fichero_builder/check_tool.py` | scripts first, then a different and stronger model | **the idea** (`research.ops.check.scripts-judge-first`, `research.ops.critic.a-different-larger-model`) |
| The console's pages | `fichero-builder/fichero_builder/console.py:1196` | Lanes, Now, Alerts, Activity, Landing, Log and more, from one API | **the idea, drawn natively:** Console lanes, alerts, log and progress in the Research window. The Harness's ruling that one API feeds an HTML page and later a Swift view is the seam for showing a Harness run here |
| No network limit for a worker | `harness/building-fichero-locally.md` (`isolation.research-and-choice`) | none today: outbound is open | **new for Research:** the agent's process has no route to sources at all (`research.sandbox.no-secrets-no-network-of-its-own`) |

**What a research sandbox needs that the jail does not give:** a host allow-list (the registry), a network path that
is only the engine's fetcher, a level that works inside a sandboxed app, a grant in place of a checkout, and probes
for all four at every start. **What the Builder's isolation research feeds back:** its Step 5.1 trial of system
sandbox profiles, virtual machines and containers is the same choice as question 5; one written result serves both.

**Where it runs.**

| Place | Agent's level | Sources asked by | Models |
|---|---|---|---|
| The shipped app, sandboxed build | tools only | the engine's fetcher | local, or cloud under the library's rule |
| The shipped app, direct download | tools only, or a confined process | the engine's fetcher | the same, or the harness's own |
| A Mac with Fichero Harness | separate user | the engine's fetcher, through the MCP | the Harness's roles |
| A cluster | separate user per worker, engine reached over the network as an account with a grant | the engine's fetcher on the person's Mac, so the person's address and rate stay one | the cluster's |

Why the sandboxed build stops at "tools only": a sandboxed app may start a bundled helper, but the helper inherits
the app's sandbox with its static rights and may declare no entitlement of its own
(`agent-work/superpowers/specs/2026-07-13-mac-app-store-sandbox-research.md@836cfbfcbc`, section "The subprocess
question, in depth"). A harness started there would hold what the engine holds, the network included, so it is not
a fence around an agent; and a harness the person installed is not bundled, so it cannot be started at all.

## Which steps a small local model can do

| Work | Who does it | Why |
|---|---|---|
| Compile a query, map a record to fields, find duplicates, write a citation, every check | a script | exact, and free |
| Translate and order terms; propose a synonym | small, local | one short input, one list out; a wrong answer costs one query, and the plan shows it |
| Sift one hit against one lead | small, local | a fixed shape (match, weak, no; which field) checked by script |
| Decide the next tool in a search or import step | small, local | at most twelve flat tools; the step's order is fixed by the engine |
| Read a page's record out of its text | small, local, then a tier up on a wrong shape | bounded input; the script checks the fields exist in the text |
| Extract names and statements | small, local first | `research.ops` table "What runs where" |
| Draft the brief; say what could not be decided | larger | judgment over the whole question |
| The critic; compare; the dossier | larger, and never the worker's model | judgment (`research.ops.critic.a-different-larger-model`) |
| Hold a long conversation and steer several leads | larger, or local with a hand-off | context length; the plan, not the thread, is the memory |

A larger model may be local too; "larger" is a tier, and whether it leaves the Mac is the library's rule.

## The three risks, each with its control and its test

| Risk | Control | Test |
|---|---|---|
| A fetched page tells the agent what to do | fetched text is data in an envelope; the reading step has no library read and no write but staging from that source; addresses come from adapters, queries from the plan; a script flags it and raises one alert (`research.risk.fetched-text-is-data`) | test_research_injection.py |
| Library text, names or notes leave the Mac | the list of what may leave is closed (`research.privacy.what-leaves-the-mac`); graph terms leave only as visible plan rows; a local-only library makes no cloud call and serves an outside agent no text; the ledger shows what left | test_research_no_library_text_leaves.py, test_research_egress_ledger.py |
| A run that never stops spending or asking | every call and request counted before it is made; a step count where no cost is known; request and byte caps per source; one figure for a day across all folders; no cap raised by a model (`research.risk.spend-cannot-run-away`) | test_research_runaway.py, test_research_request_caps.py |
| A site is hammered or its terms broken | one polite fetcher; robots; one request at a time per host; a block is final for the folder (`research.polite.one-fetcher-every-request`, `research.fail.blocked-source-stays-blocked`) | test_polite_fetcher_research.py, test_research_blocked_source.py |
| An outside agent does more than it was let | the grant and the two lists, in the engine; made and revoked only in the Mac's own app; every write staged (`research.mcp.grant-per-folder`) | test_research_grant.py, test_research_grant_writes_staged.py |

## Every earlier line, and where it stands

No line of the two older specs is reworded or removed. "Stands" means unchanged by the 2026-11-28 rulings.

| Lines | In | Standing |
|---|---|---|
| `research.lives-in-the-main-window` | `ui/research.md` F | **replaced in part (owner 2026-11-28):** research folders stay in the main window and the chat stays below its sidebar; "Research has no window" is replaced by `research.window.is-its-own-window`. The deletion of the mode and the old views stands |
| `research.plan.is-a-pane-and-a-window`, `research.plan.window-opens-closes-restores` | G | **amended:** the one Plan window is the Research window; the pane view is unchanged; whether the main window keeps the pane kind is question 1 |
| `research.plan.five-views-one-table`, `research.plan.follows-the-selection-both-ways` | G | stand; the table is the Research window's Plan pane, and Questions is a sixth view (`research.chat.the-agent-proposes-the-person-accepts`) |
| `research.plan.leads-and-milestones`, `research.plan.search-log`, `research.plan.source-register`, `research.plan.staged-imports-wait-for-yes`, `research.plan.changes-with-undo` | H | stand; extended by sections G and H here (the wire fields, the card, citations) |
| `research.runs-are-activity-jobs`, `research.models-come-from-the-models-system` | F | stand, restated by the owner 2026-11-28 |
| `research.words.workspace-means-a-layout`, `research.folder.one-record` | I | stand |
| `research.ux.chat-has-two-views`, `research.ux.chat-head-and-bar`, `research.ux.one-title-per-screen`, `research.ux.rows-select-like-finder`, `research.ux.old-surfaces-deleted` | J | stand; they apply to the Chat and Plan panes in both windows |
| `research.ios.drill-then-swipe` | K | stands; the Research window is the Mac's, and the phone reaches the Plan through the folder as written |
| `research.embedded-browser-home-surface`, `research.browser-pane-trust-boundary` | Behaviors | **amended:** the browser is also the Research window's Web pane with tabs (`research.browser.tabs-in-the-web-pane`); the trust boundary stands and is made exact by sections J and N |
| `research.project-is-sidebar-node`, `research.plan-tab-is-only-plan-surface`, `research.plan-promotes-to-workspace`, `research.chat-is-lightweight-end`, `research.workspace-is-folder-node`, `research.workspace-curated-items-crud`, `research.one-surface-named-research` | Behaviors | stand |
| `research.chat-single-mount`, `research.chat-scope-single-mount`, `research.sources-tab-is-chat-scope`, `research.chat-context-aware` | Behaviors | stand; `research.chat.one-thread-two-views` is what single mount becomes with two windows |
| `research.agent-audited-tools`, `research.per-model-tool-grants`, `research.canvas-actions-are-agent-tools` | Behaviors | stand; the grant of section K is the per-model grant made concrete for research |
| `research.manager-with-workers-orchestration` | Behaviors | stands as open design; lanes with leases and roles per step are its first built form |
| `research.knowledge-tab-not-browsable`, `research.compare-folds-into-chat`, `research.answer-citations-open-the-passage`, `research.notes-are-child-nodes`, `research.workspace-many-chats`, `research.uitest.click-around-plan-save` | Behaviors, triage | stand |
| `research.mcp-servers-configurable-in-app`, `research.mcp-semantic-spatial-tools`, `research.mcp-one-generated-server`, `research.mcp-knowledge-endpoints-unwired`, `mcp.client.*` (six lines), `research.apple-fm-tool-callback`, `research.finetune-local-paleography-model` | MCP surface | stand; they are about servers Fichero calls and its one server, not the research grant |
| `research.touch-first-context-actions`, `research.watchlist-not-built`, `research.future.*` (three lines) | Touch, Watchlist, Future | stand |
| `research.ops.step.*`, `research.ops.brief.*`, `research.ops.check.*`, `research.ops.critic.*`, `research.ops.autofix.*`, `research.ops.stops.*`, `research.ops.caps.*`, `research.ops.cloud.*`, `research.ops.journal.*`, `research.ops.staged.*`, `research.ops.compare.*`, `research.ops.dossier.*`, `research.ops.learn.*` | `ui/research-operations.md` A to E, G, H | stand |
| `research.ops.catalogue.*`, `research.ops.register.exports-a-bibliography` | F | stand; an adapter's `describe()` is its registry record, and sections D, E and H here add the registry, the fetcher's rules and the citation fields |
| `research.ops.driver.*` | I | stand; the token gains a mode and a tool list (section K), and a harness gains a sandbox level (section L) |

**Issues this spec folds or answers.** Folded into its lines, to close when their step lands: #2073 (make agent
activity visible: sections B and C), #2074 (undo a whole agent run: `research.chat.stop-and-steer`), #4809 and #4810
(the browser's home and its trail: section J), #4721 (per-model tool grants: section K), #4719 (retire the old
three-column view: section A), #6952 (amended by the owner's ruling). Answered in part and left open: #2067, #2070,
#2072, #2280, #2571, #2887, #3310, #4431, #4435, #4847, #4161. Closed issues whose asks are restated here because
they were closed unbuilt: #1157 (an agent that searches configured archives, with approve and reject), #2275 and
#4043 (an agent-driven visible browser), #4044 (an activity area for agents). To file: "Research agent: search
libraries and archives online", on milestone `research-agent`.

## The project agent: one agent that runs a project to a good result (#8500; DRAFT until the owner rules)

The owner's request of 2026-12-23 (paraphrased, #8500): the way the builder and its manager work (a task list, a loop that runs steps, checks results, asks only real questions, keeps going and reports what changed like commits) is what Fichero's users need for their own projects. A **project agent** runs a project to a good result (readings done and reviewed, the project organised, models trained per step, names and statements extracted) with Fichero's own tools and recipes (this Mac, the cloud, Hugging Face Jobs, HPC), not chat alone. It works on any project, any kind of document and any language. Read from `origin/integration` with `git grep`; nothing was run. This section extends the research agent's grant, audit and sandbox lines (K, L above: `research.mcp.*`, `research.sandbox.*`), the recipe run (`source/recipes-run.md`), Activity and run history (`ui/activity-pane.md`) and the spend caps (`llm/spend.py`, `recipes/cloud_cap.py`); it does not copy them. A research folder is one kind of project the agent can work.

**Exists.** The in-app chat loops over the engine's tools (`actions/chat_tools.py` `chat_agent_tools`, `api/routes/system/chat.py`); one MCP server, `fichero-mcp`, exposes about 240 generated tools including recipes assemble and Activity recipes (`fichero-mcp/src/fichero_mcp/openapi_tools_generated.py`); every project has a spend cap and a daily cap (`llm/spend.py` `CAP_KEY`, `DAILY_CAP_KEY`); a capped recipe run resumes (`runner.resume_capped_runs`); the Keychain holds secrets (`security/keychain.py`); Activity lists recipe runs with their steps (`workflows/activity_recipes.py`). No project task list, no project history and no per-project agent workspace exist.

### 1. One agent, two doors

- `agent.doors.one-tool-list` [PARTIAL] (#8500) — the in-app chat and an outside MCP client (Claude Code, Codex, another) are served one tool list built from one source, grouped as: recipes (start, status, redo a step, stop), readings (compare, accept), training per step, names and statements, Hugging Face Jobs and HPC runs, search, organise. Today the chat builds its list in `chat_agent_tools` and the MCP server from the OpenAPI file, so the two can differ. Test (to write, under tests/unit): test_agent_tool_list_is_the_mcp_list_8500 fails when a tool is in one door and not the other, unless the grant withholds it.
- `agent.doors.mcp-is-documented` [GAP] (#8500) — the MCP door has a contributor and user page: how to start `fichero-mcp`, how a grant's token is made (`research.mcp.grant-per-folder`), the tool groups above and one worked run (start a recipe, read its status, accept a reading). Test (to write, under tests/unit): test_mcp_page_lists_every_tool_group_8500.
- `agent.doors.same-permissions-both-doors` [GAP] (#8500) — a call is allowed or refused by the one workspace grant (section 2) whichever door it came through; the refusal names the rule. Test (to write, under tests/unit): test_both_doors_same_refusals_8500.

### 2. The workspace: scoped permissions, audited, secrets in the Keychain

- `agent.workspace.per-project-grant` [GAP] (#8500, #6992) — an agent works inside a per-project workspace set by a grant that names which libraries, the spend cap for the agent's own work, whether cloud is allowed, which providers, which compute places (this Mac, Hugging Face Jobs, HPC) and an expiry; with no grant it is served nothing. This generalises `research.mcp.grant-per-folder` from a research folder to any project. Test (to write, under tests/unit): test_workspace_grant_scopes_every_call_8500.
- `agent.workspace.no-access-outside` [GAP] (#8500) — a call that reaches a library, provider or place outside the grant is refused with the rule's name and writes nothing. Test (to write, under tests/unit): test_workspace_refuses_outside_8500.
- `agent.workspace.cap-is-the-projects-own` [PARTIAL] (#8500) — the agent spends through the same `llm/spend` reserve as a person, so the project's monthly and daily caps (`CAP_KEY`, `DAILY_CAP_KEY`) and the grant's own cap all apply and the lowest wins; a refusal offers the fixes of `recipes/cloud_cap.py` to the person, never to the agent. Test (to write, under tests/unit): test_agent_spend_obeys_every_cap_8500.
- `agent.workspace.secrets-stay-in-the-keychain` [PARTIAL] (#8500) — a token or key is read from the Keychain by the engine on a call; no tool result, task, history entry or audit row holds one. Test (to write, under tests/unit): test_no_secret_in_agent_output_8500 (a marker secret appears nowhere).
- `agent.workspace.every-action-audited` [PARTIAL] (#8500, #4161) — every write is an audit row (account, client name, grant, task) and every refusal a row with its rule, as `research.mcp.audit-log` says, for any project and either door. Test (to write, under tests/unit): test_agent_actions_audited_8500.

### 3. The task manager and the loop

- `agent.tasks.a-visible-plan` [GAP] (#8500) — each project has a plan of tasks the person can read (for example: read these folders, review the disagreements, train the reader for this hand, extract names). A task has an id, a one-line title, the recipe or tool that does it, its inputs (folders, pages, a step), and one state. The agent proposes the plan; the person can edit, reorder, remove or add a task. This reuses the Plan table of `research.plan.five-views-one-table` and the recipe's steps; it adds no second step list. Test (to write, under tests/unit): test_task_plan_is_visible_and_editable_8500.
- `agent.tasks.five-states` [GAP] (#8500) — a task is exactly one of queued, running, waiting on you, done, failed; a change of state is stored with its time. Test (to write, under tests/unit): test_task_states_8500.
- `agent.loop.runs-the-plan` [GAP] (#8500) — a loop takes the next queued task whose inputs are ready, starts it through the recipe or tool (one idempotent start, `step.shared.idempotent-start` in `source/steps/shared-mechanisms.md`), checks the result against the task's check (for example every page has a reading and the unsure lines are counted), and goes on. It keeps going without the chat open. Test (to write, under tests/unit): test_loop_runs_tasks_in_order_8500.
- `agent.loop.caps` [GAP] (#8500) — the loop stops by itself at the first of: the grant's spend cap, the project's caps, a step count, a time limit and the person's Stop; it says which. Test (to write, under tests/unit): test_loop_stops_at_a_cap_8500.
- `agent.loop.retries-resume` [PARTIAL] (#8500) — a failed or interrupted task is retried a bounded number of times and continues from the pages done (`step.shared.step-result`), never from page one; a capped recipe run already resumes (`runner.resume_capped_runs`). Test (to write, under tests/unit): test_retry_resumes_not_restarts_8500.
- `agent.loop.questions-are-batched` [GAP] (#8500) — a decision only the person can make (a reading to accept, a cap to raise, a cloud model to allow) puts its task in waiting on you and joins one batch of questions; the loop carries on with other tasks and asks the batch once, never one question at a time and never silently stalled. Test (to write, under tests/unit): test_questions_batched_never_stall_8500.
- `agent.loop.survives-a-quit` [GAP] (#8500) — after a quit or crash the plan, task states and the batch of questions are as they were and the loop goes on from the next task. Test (to write, under tests/unit): test_plan_survives_restart_8500.

### 4. What changed: the project history

- `agent.history.one-entry-per-task-outcome` [GAP] (#8500) — each finished task writes one entry, a sentence like a commit message in the person's language ("Read 75 pages of General Cuentas: 2 readers + review, 12 lines need you, $1.80"), built from the task's real counts and cost, never from the model's own claim. Test (to write, under tests/unit): test_history_entry_from_counts_8500.
- `agent.history.links-to-evidence` [GAP] (#8500) — an entry links to its run in Activity, the readings or the review it made, and the audit rows. Test (to write, under tests/unit): test_history_entry_links_8500.
- `agent.history.undoable` [GAP] (#8500) — an entry has Undo where the task's writes can be reversed (readings accepted, names or statements landed), through the landing's undo set (`research.console.step-states-and-landing`); an entry that cannot be undone says why. Test (to write, under tests/unit): test_history_undo_8500.
- `agent.history.is-the-record` [GAP] (#8500) — the history, not the chat, is the project's record: the chat can be cleared and the history stays; both doors write to the same history. Test (to write, under tests/unit): test_history_survives_chat_clear_8500.

### 5. Notifications

- `agent.notify.real-decisions-only` [GAP] (#8500) — a notification is posted once per batch of questions and once when the plan is done or stopped by a cap or a failure; progress and ordinary task outcomes are history entries and never notifications. It reuses the Questions list and system notification of `research.console.questions-notify`. Test (to write, under tests/unit): test_notifications_only_for_decisions_8500.

### 6. Reuse and what comes first

- `agent.reuse.no-second-engine` [GAP] (#8500) — the agent starts work only through recipes, cards, workflows and tools that exist; it adds no runner, price path, cap, activity list or reading store. Test (to write, under tests/unit): test_agent_uses_the_existing_runners_8500 (the loop's calls all go through the recipe start route).
- `agent.build.order` [GAP] (#8500) — after an independent review of this section (Opus or Fable), the order is: the one tool list (`agent.doors.*`), the workspace grant and audit, the task states and loop, the history, then notifications; each part gets test-to-spec steps.

## Build order

Smallest first, engine before the app. Every step is 25 files or fewer. A step that rides a step of `ui/research.md`
(R) or `ui/research-operations.md` (O) says so and waits for it; it does not file that work twice.

### Stage 1 — Polite, honest and logged (engine)

#### Step 1.1 — One fetcher for research, and no browser disguise
- Behaviours: `research.polite.no-browser-disguise`, `research.polite.one-fetcher-every-request`
- Tests: test_research_no_browser_user_agent.py, test_polite_fetcher_research.py
- Size: S

The four research tool routes moved onto the polite fetcher with Fichero's User-Agent; the robots reader and the
cache added to it. The scraped web search is removed here and returns in Step 1.2 as a registry source.

#### Step 1.2 — The source registry and Add Source
- Behaviours: `research.sources.registry-is-the-list`, `research.sources.adding-a-source`, `research.sources.interfaces-before-pages`
- Tests: test_source_registry.py, test_source_probe.py, test_source_interface_order.py
- Depends on: 1.1
- Size: M

Rides O Step 1.5 (the adapter shape and the first adapters).

#### Step 1.3 — The search log on the wire; failure kinds; a block is final
- Behaviours: `research.searchlog.records-the-wire`, `research.fail.kinds-and-what-happens`, `research.fail.blocked-source-stays-blocked`
- Tests: test_research_search_log_fields.py, test_research_failure_kinds.py, test_research_blocked_source.py
- Depends on: 1.2
- Size: M

Rides R Step 3.3 (the search log and the register).

#### Step 1.4 — The query plan and its compilers
- Behaviours: `research.query.plan-from-question-and-graph`, `research.query.syntax-per-interface`
- Tests: test_research_query_plan.py, test_research_query_compile.py
- Depends on: 1.2
- Size: M

#### Step 1.5 — Duplicates, the card, staging and citations
- Behaviours: `research.dedupe.against-the-library-before-the-card`, `research.result.card-says-where-licence-and-what-can-be-done`, `research.result.import-is-staged`, `research.cite.every-source-has-a-citation`
- Tests: test_research_hit_dedupe.py, test_result_card.py, ResultCardTests.swift, test_research_import_is_staged.py, test_register_citation_fields.py
- Depends on: 1.3
- Size: M

Rides R Step 3.4 (Staged, Accept, Reject) and O Step 1.7 (the bibliography export).

#### Step 1.6 — SPARQL, EAD, OpenSearch and keyed APIs
- Behaviours: `research.sources.sparql-ead-and-keyed-apis`
- Tests: test_catalogue_more_adapters.py
- Depends on: 1.2
- Size: M

Beside O Step 2.4 (OAI-PMH, SRU, Content Search).

#### Step 1.7 — Caps, what leaves the Mac, the Activity row
- Behaviours: `research.caps.requests-and-bytes-too`, `research.privacy.what-leaves-the-mac`, `research.activity.row-shape`, `research.risk.spend-cannot-run-away`, `research.risk.nothing-private-leaves`
- Tests: test_research_request_caps.py, test_research_egress_ledger.py, test_research_activity_rows.py, test_research_runaway.py, test_research_no_library_text_leaves.py
- Depends on: 1.3
- Size: M

Rides R Step 3.1 (runs are Activity jobs) and O Step 1.6 (caps, the cloud answer, the journal).

### Stage 2 — The Research window (app)

#### Step 2.1 — The window: scene, sidebar, the old surfaces split and deleted
- Behaviours: `research.window.is-its-own-window`, `research.window.folders-stay-in-the-main-window`, `research.window.default-layout-and-restore`, `research.window.links-back-to-the-main-window`, `research.window.code-split`
- Tests: ResearchWindowSceneTests.swift, ResearchWindowOpensTests.swift, ResearchFolderChildrenTests.swift, ResearchWindowRestoreTests.swift, ResearchRevealTests.swift, ResearchOldSurfacesGoneTests.swift
- Size: M

Replaces R Step 1.1 and R Step 2.3 (the mode goes; the Plan window is this window). The window mounts the Plan pane
over the rows that exist (R Step 2.1) and the browser as it is; Console and Chat panes are empty with their reason
until Steps 2.2 and 2.5.

#### Step 2.2 — One conversation, two views
- Behaviours: `research.chat.one-thread-two-views`
- Tests: ConversationStoreTwoViewsTests.swift
- Depends on: 2.1
- Size: M

Is `modes-to-panes.md` increment 6 (R Step 4.2), built here for two windows.

#### Step 2.3 — Tool calls say what and why; the four families; proposals
- Behaviours: `research.chat.tool-calls-say-what-and-why`, `research.chat.the-four-tool-families`, `research.chat.the-agent-proposes-the-person-accepts`
- Tests: ToolCallCardContentTests.swift, test_chat_tool_families.py, test_research_proposals.py
- Depends on: 2.2, 1.5
- Size: M

#### Step 2.4 — Replies as they are made; Stop and steer
- Behaviours: `research.chat.replies-arrive-as-they-are-made`, `research.chat.stop-and-steer`
- Tests: test_chat_turn_stream.py, test_chat_turn_stop.py, test_chat_steer.py, ChatComposerStopTests.swift
- Depends on: 2.3
- Size: M

#### Step 2.5 — The Console
- Behaviours: `research.console.lanes-are-activitys-rows`, `research.console.ages-and-stuck`, `research.console.alerts-ask-once`, `research.console.log-is-the-journal`, `research.console.progress-and-spend`
- Tests: ConsoleLanesTests.swift, ResearchDrawsNoRunListTests.swift, ConsoleStuckRuleTests.swift, test_research_alerts.py, test_research_console_log.py, ConsoleProgressTests.swift
- Depends on: 2.1, 1.7
- Size: M

### Stage 3 — The locked-down surface

#### Step 3.1 — Grants, the two lists, every write staged
- Behaviours: `research.mcp.grant-per-folder`, `research.mcp.reads-and-writes-are-two-lists`, `research.mcp.every-write-is-staged`
- Tests: test_research_grant.py, test_research_tool_lists.py, test_research_grant_writes_staged.py
- Depends on: 1.5
- Size: M

Rides O Steps 1.2 and 1.3 (the agent account and token; the research tool set and the lease).

#### Step 3.2 — Outside clients and the audit log
- Behaviours: `research.mcp.external-clients`, `research.mcp.audit-log`
- Tests: test_research_outside_client.py, test_research_audit_log.py
- Depends on: 3.1
- Size: M

### Stage 4 — The web

#### Step 4.1 — Tabs, Add to Folder, downloads
- Behaviours: `research.browser.tabs-in-the-web-pane`, `research.browser.person-adds-and-downloads`
- Tests: WebPaneTabsTests.swift, WebPaneAddTests.swift, test_browser_add_writes_register_row.py
- Depends on: 2.1, 1.5
- Size: M

Is R Step 1.5 (the browser takes the new UX), in the Research window.

#### Step 4.2 — The agent's five web tools; fetched text is data
- Behaviours: `research.browser.agent-tools-over-mcp`, `research.risk.fetched-text-is-data`
- Tests: test_web_tools_contract.py, WebTabOwnershipTests.swift, test_research_injection.py
- Depends on: 4.1, 3.1
- Size: M

### Stage 5 — Small local agents, each in a sandbox

#### Step 5.1 — Roles per step, narrow tools, cloud only where needed
- Behaviours: `research.local.roles-per-step`, `research.local.narrow-tools`, `research.local.cloud-only-where-needed`
- Tests: test_research_model_roles.py, test_step_tool_lists.py, test_research_local_run_makes_no_cloud_call.py
- Depends on: 3.1
- Size: M

#### Step 5.2 — The three sandbox levels and their probes
- Behaviours: `research.sandbox.three-levels`, `research.sandbox.no-secrets-no-network-of-its-own`
- Tests: test_research_sandbox_probes.py, test_research_agent_environment.py
- Depends on: 5.1
- Size: M

Rides O Step 1.8 (the adapter seam) and waits for the Builder's isolation trial
(`harness/building-fichero-locally.md` Step 5.1) for the confined-process profile.

### Stage 6 — Findings, questions, outside statements, languages and the vault (2026-12-19)

#### Step 6.1 — Findings in the sidebar; roles per lead
- Behaviours: `research.window.findings-in-the-sidebar`, `research.window.roles-per-lead-shown`
- Tests: test_research_window_findings_view.py, test_research_lead_roles_shown.py
- Depends on: 2.1
- Size: S

#### Step 6.2 — Step states and questions that notify
- Behaviours: `research.console.step-states-and-landing`, `research.console.questions-notify`
- Tests: test_research_console_step_states.py, test_research_question_notifies.py
- Depends on: 2.5
- Size: M

#### Step 6.3 — Three permissions; the second client
- Behaviours: `research.privacy.internet-and-library-stay-apart`, `research.polite.second-client-too`
- Tests: test_research_privacy_three_permissions.py, test_research_no_browser_user_agent_workflows.py
- Depends on: 1.1
- Size: S

#### Step 6.4 — Outside statements anchored; languages as data
- Behaviours: `research.cite.outside-statement-anchored`, `research.query.languages-are-data-not-code`
- Tests: test_research_outside_statement_anchor.py, test_research_query_languages.py
- Depends on: 1.4, 1.5
- Size: M

#### Step 6.5 — The folder as text, with optional git
- Behaviours: `research.vault.project-as-text`, `research.vault.optional-local-git`
- Tests: test_research_folder_written_as_text.py, test_research_vault_git_commit.py
- Size: S

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | lanes from job rows, the stuck rule, the card's lines, the tool card's lines, the tab model, restore, reveal | the Swift files named in the steps |
| Availability (Swift) | y | one window scene on the shared container; no Research mode; no run store in the Research views | ResearchWindowSceneTests.swift, ResearchDrawsNoRunListTests.swift |
| Backend (pytest) | y | the fetcher's rules, the registry and probe, the query plan and compilers, the log's fields, duplicates, the card, staging, citations, caps, the ledger, failure kinds, grants, the two lists, the three risks | the pytest files named in the steps |
| MCP | y | a grant's token lists exactly its list; a scripted outside client; the web tools' contract | test_research_outside_client.py, test_web_tools_contract.py, beside `fichero-mcp/tests/test_mcp_generated.py` |
| CLI | n | no research verb of its own; the generated commands follow the contract | — |
| Click-around (XCUITest, Mac) | y | open the window, start a run against a recorded source, see a lane and a card, Accept, see the item in the main window; Stop | ResearchWindowUITests.swift |
| iPhone (iOS) | n | the window is the Mac's; the phone path is `research.ios.drill-then-swipe` | — |
| iPad | n | as iPhone | — |
| Load (#4634) | y | a harvest of ten thousand records stays bounded in memory and never exceeds its host's rate | test_research_harvest_load.py |

Every network test runs on recorded responses; none dials a source.

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual + screenshot | y | the maintainer's manual; this spec keeps the facts and the preview's screenshots |
| Contributor | developer docs | y | this spec; a "Writing a source adapter" page beside it |
| AI / agent | MCP tool description | y | each research tool's description says what it stages and what it refuses |
| Scripter | CLI `--help` | n | — |
| Reference | capability/endpoint reference | y | generated |

## Preview harness

`ResearchWindowPreview` renders the window from fixed rows (three lanes: one searching, one requested, one at a cap;
two cards; one alert; a thread with a tool card and a proposal) and `ResultCardPreview` renders the three kinds of
card (Import, Cite only, Request) and the two duplicate states. They are the source of the manual's screenshots.

## Accessibility identifiers

Added to the views as they are built; `<x>` is the row's id.

| Area | Identifiers |
|---|---|
| Sidebar | `research.window.sidebar.folder.<x>`, `research.window.sidebar.view.<x>`, `research.window.sidebar.source.<x>` |
| Console | `research.console.lane.<x>`, `research.console.alert.<x>`, `research.console.log.row.<x>` |
| Card | `research.card.<x>`, `research.card.<x>.import`, `research.card.<x>.cite`, `research.card.<x>.reveal` |
| Web | `research.web.tab.<x>`, `research.web.address`, `research.web.add-to-folder` |
| Chat | `research.chat.stop-button`, `research.chat.toolcall.<x>`, `research.chat.proposal.<x>` |
| Agents | `research.agents.grant.<x>`, `research.agents.grant.<x>.revoke` |

## Sources read for this spec

- **Deleted working notes, from history** (each `path@commit that deleted it`, read at its parent):
  `agent-work/design/agentic-surface-consolidation-fabel-review.md@0ba1d99ee3` (one surface named Research; the
  tool call as the shared unit; the fixed-zones ruling later superseded; "agent web-browsing renders in the Reader",
  now amended), `agent-work/status/RESEARCH_STATUS.md@e134485743` (what the consolidation lane built),
  `agent-work/status/agent-chat-survey.md@fee4cca781` (the tool loop, four rounds; no stream),
  `agent-work/proposals/2026-05-31-reality-check-researcher.md@56e03f75b2` and
  `agent-work/proposals/researcher-audit-codex.md@56e03f75b2` (what #1157 asked and what was never built: an agent
  that drives the search, an approve and reject queue, per-project archives; `local_search` named and unbuilt),
  `agent-work/proposals/2026-05-27-mindpalace-researcher-wireframes.md@56e03f75b2` (where the three fixed columns of
  chat, browser and tasks came from, and its two open questions: a web view or a reader of fetched text, and
  whether the project's chat is the app's one conversation),
  `agent-work/superpowers/specs/2026-07-13-mac-app-store-sandbox-research.md@836cfbfcbc` (a helper of a sandboxed
  app inherits the app's sandbox; used in "Where it runs"). Skimmed (summary and per-issue verdicts), nothing taken:
  `agent-work/proposals/2026-05-30-milestone-audit-researcher.md@56e03f75b2`,
  `agent-work/proposals/2026-05-30-milestone-audit-mcp.md@56e03f75b2`,
  `agent-work/proposals/2026-05-31-reality-check-mcp.md@56e03f75b2` and
  `agent-work/proposals/2026-05-31-reality-check-source-archives.md@56e03f75b2` (issue triage of May 2026, since
  overtaken by the issues listed below).
- **Design notes kept:** `docs/contributor_manual/design/carried-from-working-notes.md` holds nothing on research.
- **Specs:** `ui/research.md`, `ui/research-operations.md`, `ui/windows-models-recipes-training.md`,
  `ui/activity-pane.md`, `ui/modes-to-panes.md`, `ui/panes-workspaces.md`, `transport/ios-sign-in.md`,
  `transport/multiuser-always-on.md`, `harness/building-fichero-locally.md`.
- **Issues and milestones:** the manager's list of 2026-11-28; milestones "Agent View - Researcher" (four, closed
  and empty), "Chat / Agent View", "Research View", `research` (44 open).
