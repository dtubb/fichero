# KG Enrichment, RDF & Linked Data — Design Spec (#4641 · #4624)

> Milestone: kg-enrichment
> Spec: kg/kg-enrichment.md
> Manual: TBD — the user manual needs an "Enriching your knowledge graph" section: pulling matches
> from shared authorities (Wikidata/gazetteers), what a proposed match is before you accept it, looking up many
> names at once, and how to export your graph as standards RDF so other tools can read it.
>
> Design-led (Testing Constitution). The Fichero creative director owns this intent;
> tests enforce it; code makes them pass. **Status: DRAFT — awaiting approval before
> tests/code.** Tags: [OK] built today · [MISSING] not built · [PARTIAL] backend/service
> exists, not surfaced or not validated · [GAP] designed, not built.
>
> **Reviewed 2026-12-09** (owner's direction on predictions and kinds). One home each: this file keeps the
> authorities (Wikidata, the gazetteers, the name files), lookups one at a time and in bulk, and RDF and JSON-LD in
> and out. **Predictions moved** to `kg/kg-predictions.md` (ids `kg.predict.*`); **kinds of thing** are
> `kg/ontological-layer.md`'s; place reconciliation and the project's gazetteer are
> `source/maps-and-georeference.md`'s and `kg/project-gazetteer-and-names.md`'s; an agent that searches for a goal is
> the Research window's (`ui/research-operations.md`). The table "Retired ids" lists what left. A Build order was
> added; no acceptance text of a kept line changed except the two lines that lost their prediction half.
>
> **Umbrella (2026-12-15, #7819):** this spec is a child of `kg/entities-things-and-places.md`, which gives the one picture of entities,
> things and places, the Alpha build order across the child specs and the data model as RDF. This file keeps its
> lines, ids, tests and steps; the umbrella points here and restates none of them.

## Intent (the design)

Fichero's knowledge graph is **RDF under the hood and part of the Web of Data**: entities
and claims can be **enriched** from shared authorities (SPARQL/gazetteers/Wikidata), one name at a time or a whole
selection at once, and **exchanged** as validated JSON-LD — and every one of those capabilities exists across the
whole spine: **backend → UX → AI (MCP) + CLI → tests → export.** A capability that works in the
backend but isn't surfaced, or isn't tested at every layer, is not done. A match from outside is a proposal with
its evidence until a person confirms it, and what an authority says is kept apart from what the sources say.

## Prior art (what we adopt)

- **Reconciliation as OpenRefine does it** (the W3C Reconciliation Service API): a column of names is matched
  against an authority, each row gets ranked candidates with a score and the features that matched, and a person
  accepts in bulk above a line or one by one. Adopted for the bulk lookup; the score is shown in words.
- **Wikidata as a hub** with its links out to VIAF, GeoNames and the Getty vocabularies; the **Linked Places
  Format** and the World Historical Gazetteer for places; **JSON-LD 1.1**, **SHACL** for shapes.
- **The factoid model**: an authority's statement is the authority's, kept apart from a source's
  (`gazetteer.enrichment-kept-apart`).
- **Not adopted:** silent enrichment at import; a geocoder's first hit taken as identity
  (`source.geo.geocoder-is-not-identity`).

## What already exists (inventory — build ON this, don't replace)
- **SPARQL endpoints in Settings** [OK] — `KnowledgeSettingsView` manages the SPARQL
  endpoints the enrichment queries (Wikidata default, user-addable, no silent fallback).
  Pinned: fichero-server/tests/unit/kg/test_wikidata_enrich_routes.py::test_sparql_endpoints_default_when_unset,
  fichero-server/tests/unit/kg/test_wikidata_enrich_routes.py::test_sparql_endpoints_malformed_falls_back_to_default,
  fichero-server/tests/unit/kg/test_wikidata_enrich_routes.py::test_put_sparql_endpoints_keeps_default_and_persists,
  fichero-server/tests/unit/kg/test_wikidata_enrich_routes.py::test_put_sparql_endpoints_rejects_unknown_selection.
- **SPARQL / RDF graph** [OK] — rdflib-backed; `KGQueryConsoleView` runs live SPARQL
  (`kg_sparql`); the graph rebuilds to DuckDB for external tooling.
- **Wikidata enrichment** [OK backend/service] — `EntityService+Enrichment` preview →
  import selected statements as **authority-sourced claims** (gated by the external-
  enrichment switch; a 403 surfaces when disabled). CLI: import-wikidata-statements.
  Pinned: fichero-server/tests/unit/kg/test_wikidata_enrich_routes.py::test_preview_is_opt_in,
  fichero-server/tests/unit/kg/test_wikidata_enrich_routes.py::test_import_marks_claims_wikidata_sourced,
  fichero/Tests/Unit/general/Transport/EntityServiceTransportTests.swift::testEnrichPreviewRoutesThroughTransport,
  fichero/Tests/Unit/general/Transport/EntityServiceTransportTests.swift::testEnrichImportRoutesThroughTransport.
- **Link prediction** — moved: `kg/kg-predictions.md`, "What exists today".
- **Authority linking** [OK] — `EntityStore+Authority` (sameAs to authority ids).
- **Wikipedia search and undoable link** [OK] — `/authority/refresh` accepts "wikipedia"
  (each article becomes the Wikidata item it is attached to); `entity.link_authority`
  is taken back by `entity.unlink_authority`. Statement import is not undoable.
  Pinned: fichero-server/tests/unit/knowledge/test_kg_enrich_wikipedia_search.py,
  fichero-server/tests/unit/knowledge/test_kg_enrich_link_undo.py.
- **Gazetteer geo** [OK backend] — offline gazetteer + opt-in Nominatim (`media/geo.py`).
- **W3C Web Annotation export** [OK] — `/api/documents/{id}/annotations…` (JSON-LD for
  ANNOTATIONS via the IIIF route; anchors map to W3C `refinedBy`).
- **Structured export** [OK] — JSONL + Parquet + Markdown/DOCX/XLSX/Eleventy
  (`export_service.py`).

## What the person sees

**Where it lives.** (1) The entity card and the Inspector of a selected name: "Enrich from…" in the card's menu and
the context menu opens the enrichment sheet with the authority's statements to choose from
(`kg.render.enrichment-is-reachable-from-the-card`, `kg.render.card-shows-authority-fields`,
`kg.entity.authority-link-create`). (2) The Entities table: with rows selected, Knowledge › Look Up in
Authorities… starts a bulk lookup; the same command is in the table's context menu. (3) Activity: the lookup is a
row with its counts, Pause, Resume and Cancel. (4) The review list, group "Proposed matches": the candidates, with
what matched, decided one by one or with Accept All Strong…. (5) Settings › Knowledge: the sources and the
external-enrichment switch. (6) File › Export › Knowledge Graph…: RDF and JSON-LD.

**The link sheet (one entity).** From the card's authority link, the sheet searches Wikidata, VIAF, the Library of
Congress and Wikipedia for the entity's name. Each candidate shows its name, its source and id, and one evidence line
in words: "Same name", "Matches an alias" or "Different name: check it is the same one", with "; from the Wikipedia
article" added when the match came from an article. A Wikipedia article is offered as the Wikidata item it is about;
one item found by both sources is one candidate. A linked candidate shows Undo, which takes the link back and restores
a rejection the link had withdrawn. If Undo fails, the sheet says "Couldn't take the link back:" with the reason and
the link stays.

**Step by step (bulk).** Select people in the Entities table; choose Look Up in Authorities…; a sheet names the
sources that serve those kinds, how many names will be sent, what is sent (the name and its dates, never a page),
and the limits; Start. The row in Activity counts names done and matches found. When it ends, the review list
opens on "Proposed matches": each row is a name, its best candidate with what matched ("same name; born 1702 in
both; the place is 12 km away"), a strength word, and its other candidates under a disclosure. Accept, Reject, Not
Now on the row; Accept All Strong… says how many and is one undo.

**States.** Empty: "No proposed matches. Select names and choose Look Up in Authorities…". Switch off: the command
is disabled and says "Looking things up outside this Mac is off. Turn it on in Settings › Knowledge."
Loading: the Activity row's counts; rows arrive as they are found. Error: a source that fails or refuses is named
on the row and in the sheet ("Wikidata did not answer; 140 names wait"), with Try Again; nothing falls back to
another source silently. Offline: the offline gazetteer still answers for places, and the sheet says which sources
need the network.

**Acceptance.** On a fixture with a fake authority, a historian selects twenty people, starts a lookup, pauses and
resumes it in Activity, sees twenty rows of proposed matches each with what matched, accepts the strong ones in
one action, undoes it, accepts one by hand, and the entity card shows the authority's fields marked as the
authority's; exporting the graph as JSON-LD and reading it back gives the same graph.

## Behaviors

### A. JSON-LD for the KG (entities/claims) — export + import, VALIDATED
- `kg.jsonld.export` **[OK]** (31e1a2f61) — export entities + claims as **JSON-LD** with a
  real, named, selectable `@context`. Corrected history: #4753's premise was wrong — the
  route (`GET /api/kg/export/rdf?format=json-ld`) already existed and already produced
  JSON-LD before this fix; what was actually missing was a CURATED context (it used
  rdflib's auto-generated one, whatever prefixes happened to be bound) rather than a real,
  documented profile. That's what landed: a named `schema-org` context
  (`knowledge.jsonld_context.JSONLD_CONTEXTS`), selectable via `?context=`, an unknown
  profile rejected (422) rather than silently falling back. Linked Art / CIDOC-CRM profiles
  are deliberately NOT advertised yet — tracked separately (needs the maintainer's domain review before
  anyone implements them, not an engineering gap). Pinned:
  `test_jsonld_export.py::test_export_entities_claims_as_jsonld_with_context`,
  `::test_jsonld_context_is_selectable_and_named`,
  `::test_jsonld_export_empty_graph_is_valid`,
  `::test_export_round_trips_for_every_non_jsonld_format` (the other three formats —
  nt/turtle/xml — had near-zero coverage before this pass),
  `::test_jsonld_export_round_trips_to_isomorphic_graph`.
- `kg.rdf-export-visible` — **[GAP]** (#4827) the RDF/JSON-LD export exists and is now tested,
  but nothing in the app reaches it — no menu item, no Settings action, no button calls
  `GET /api/kg/export/rdf`. An engine capability with no client entry point.
- `kg.jsonld.export.validated` **[OK]** (31e1a2f61) — the export is validated before being
  handed over: it round-trips (serialize → reparse) cleanly, and a malformed export never
  ships — it raises (500, prefer-raise), never a silent half-file. Pinned:
  `test_jsonld_export.py::test_malformed_export_raises_never_ships`,
  `::test_validate_jsonld_export_raises_http_exception_directly`. **SHACL/ShEx remains
  unbuilt** — no shape is declared for the KG yet; this is its own honest gap, not folded
  into the [OK] above (no shape to validate against isn't the same claim as "the JSON-LD
  itself round-trips cleanly").
- `kg.jsonld.import` [MISSING] (#4755) — import JSON-LD back (round-trip), mapping external terms
  onto Fichero's entity/claim model; imported statements are **authority/provenance-
  tagged** (created_by = the source), never silently merged as first-party. Their provenance
  reads "imported from <file>", a layer separate from live Wikidata enrichment, and an import is
  expanded and compacted always and checked against SHACL where a shape is declared (ruled
  2026-10-04).
- `kg.jsonld.roundtrip` [MISSING] (#4756) — export → import → export is stable (the invariant
  test). Scope note: `test_jsonld_export_round_trips_to_isomorphic_graph` (cited above) proves
  only the SERIALIZE half of this invariant — reparsing Fichero's own JSON-LD reconstructs
  the same graph structurally. It does not cover the IMPORT half at all (no Fichero-side
  importer exists yet, `kg.jsonld.import` above), nor a real export→import→re-export cycle.

### B. Enrichment sources — unified in Settings, ALL selectable
- `kg.enrich.sources.settings` [PARTIAL] (#4757) — Settings has SPARQL endpoints; extend to a
  unified **Enrichment Sources** area where **every source below is individually
  togglable + configurable** (endpoint/API key where needed), under the external-
  enrichment master switch. Ruling (creative director, 2026-09-09): **all selectable.**

#### The authority-source catalogue (what each is, why it's here)

**The hub**
- **Wikidata** — free, universal, structured knowledge base (QIDs). Covers people, places,
  works, organizations, concepts, dates. It cross-links to almost every other authority
  below (a Wikidata item carries its VIAF/GeoNames/Getty ids), so it's the natural **default
  hub**: enrich from Wikidata, then follow its `sameAs` links out to the specialists.
  *Already built.* Best general default.

**People, organizations, works (name authorities)**
- **VIAF** (Virtual International Authority File) — aggregates the name-authority files of
  national libraries worldwide into one id per person/corporate-body/work. The standard for
  disambiguating a *named person* ("which Juan Pérez?"). Free.
- **LoC / LCNAF + LCSH** (Library of Congress Name & Subject Authorities) — US library
  standard for names and subject headings. Strong for published works and topical subjects.
- **GND** (Gemeinsame Normdatei, German National Library) — persons/works/subjects/places;
  the strongest authority for German-speaking and much European material.
- **ISNI** — International Standard Name Identifier for public identities (persons/orgs);
  bridges the publishing and library worlds.

**Places (gazetteers)**
- **GeoNames** — the go-to gazetteer for **modern** places worldwide: coordinates,
  administrative hierarchy, alternate names, population. Free (needs a username/key).
- **Pleiades** — the authoritative gazetteer of the **ancient** Greco-Roman world; essential
  for classics/ancient-history material where modern gazetteers have nothing.
- **Getty TGN** (Thesaurus of Geographic Names) — places both current and **historical**,
  with art-historical depth (former names, historical polities) — good for the gap between
  "ancient" and "modern".
- **Nominatim / OpenStreetMap** — free geocoding for coordinates; *already used* in
  `media/geo.py` as the online fallback behind the offline gazetteer.
- **World Historical Gazetteer** (WHG) — historical places across periods and regions, and the
  home of the Linked Places Format that place exports use.
- *Place reconciliation* (candidates kept, a chosen one, typed identifiers per authority) is
  specified in `source/maps-and-georeference.md` (#5123), not here.

**Concepts, materials, makers, periods (thesauri)**
- **Getty AAT** (Art & Architecture Thesaurus) — controlled vocabulary for object types,
  materials, techniques, styles — for describing *what a thing is*.
- **Getty ULAN** (Union List of Artist Names) — artists/makers/studios.
- **PeriodO** — a gazetteer of **historical periods** (named time-spans with definitions);
  a time authority to complement the place authorities.

**Domain-specific (opt-in, for specialist collections)**
- **Nomisma** — numismatics (coins/mints/denominations) — for numismatic archives.
- **WorldCat / OCLC** — works and editions (bibliographic).

**Recommended defaults for Fichero's historical-archive use** (all still selectable):
Wikidata (hub, on) · VIAF (persons) · GeoNames (modern places) · Pleiades (ancient places) ·
Getty TGN (historical places) · Getty AAT (concepts) · PeriodO (periods) · Nominatim (geo
fallback, already on). The rest ship off-by-default, one toggle away.

- `kg.enrich.reconciliation-external-authority-scope` — **[GAP]** (#3528, legacy milestone fold,
  2026-09-19) an "External" scope in the entity reconciliation picker — reconciling entities
  against Wikidata/Wikipedia/another configured authority, not only within/across libraries.
  Verified at HEAD: `EntityReconciliationScope` (`EntityReconciliationSheet.swift`) already
  reserves the `.external` case in its enum, with a globe icon and the description "External
  authority (Wikidata / Wikipedia) — coming soon (#3528)" — the UI slot is deliberately held
  open, not built. Distinct from this spec's own `kg.enrich.ux`/`kg.enrich.per-type` (Wikidata
  ENRICH-PREVIEW, filling in an existing entity's attributes) — this is a MERGE/DEDUP scope
  (finding that an entity IS the same real-world thing an authority already describes), a
  different capability sharing the same authority sources. Needs a product/design pass on
  authority source config + match confidence before building, per the issue's own account.
- `kg.enrich.per-type` [PARTIAL] (#4758) — a source is offered for the entity types it serves
  (places → GeoNames/Pleiades/TGN; persons/orgs → VIAF/LoC/GND/ISNI; concepts → Getty AAT;
  periods → PeriodO), so the UI never suggests a nonsensical lookup.
  Built: `authorities_for(entity_type)` (`knowledge/authorities.py`) lists the registered authorities that serve a type (places → Wikidata + the gazetteers; persons/organizations → Wikidata, VIAF, LoC; concepts → Wikidata, LoC). Not built: GND, ISNI, Getty AAT and PeriodO are not registered authorities yet, and no client calls `authorities_for`. Tests: `fichero-server/tests/unit/knowledge/test_authorities_per_type.py`.
- `kg.enrich.provenance` — **[GAP]** every enriched value is authority-sourced + provenance-tagged
  with WHICH source (rides #4636), never indistinguishable from hand/AI values; a value can
  carry several `sameAs` ids at once (Wikidata + VIAF + GeoNames).
- `kg.enrich.geocode-place-entities` — **[GAP]** (#4600) location entities carry no
  coordinates today (a diary test found 281 unresolved place entities in one year
  alone) — a typed geo attribute (lat/lon + precision + source, not a dict-of-`Any`) plus a
  geocoding pass that resolves a canonical place name against an offline gazetteer subset
  (GeoNames, bundled for the sandboxed engine, no network dependency for the common case) —
  `Nominatim`/online GeoNames above are the enrichment-source path; this is specifically the
  OFFLINE first-pass attribute + geocode that a Map view can render without live network
  access. Distinct from `kg.enrich.per-type`'s source-selection UI.
- `kg.enrich.imported-vs-extracted-layers` — **[GAP]** (#1674) imported entities (W3C/IIIF)
  and extracted entities (spaCy/local, Apple Vision, LLM) must not collapse into one
  indistinguishable set — each entity records which layer/pipeline produced it, so a user can
  see provenance and choose what to trust, the same spirit as `kg.enrich.provenance` above but
  for the entity's ORIGIN pipeline rather than an authority-enrichment source.
- `kg.enrich.graphrag-evaluation` — **[GAP, parked]** (#740) parked research question, not
  committed to a milestone build: whether a laptop-friendly community-summary GraphRAG
  (nano-graphrag pattern) adds enough value over hybrid retrieval + KG entity expansion to
  justify its added indexing cost, at Fichero's local-model/corpus-size constraints. Filed so
  it isn't forgotten, not because it's scheduled.

### C. Surface the enrichment UX everywhere
- `kg.enrich.ux` [PARTIAL] (#4759, → #4828) — Wikidata enrich preview/import has a service + a sheet; ensure it is
  reachable from the **entity inspector and the KG tables** (an "Enrich…" affordance). Confirmed unreachable
  (2026-09-18, → #4828, kg-tables milestone): `WikidataEnrichmentSheet` lost its only entry point with the KG
  browser, KEPT not deleted. **Coupled to `kg/kg-entity-inspector.md`'s `kg.entity.authority-link-create`:** the
  Wikidata enrichment sheet's own comment says it builds on the authority link, so the two should re-mount
  together, not independently of each other. (2026-12-09: the suggested-links half of this line is
  `kg.predict.inspector-suggested-section` in `kg/kg-predictions.md`.)
- `kg.enrich.mcp-cli` [PARTIAL] (#4760) — expose enrich-preview/import via MCP + CLI so
  an agent can enrich (some CLI exists: wikidata import). (2026-12-09: the predict half is `kg.predict.mcp-and-cli`.)

### E. Lookups in bulk (owner 2026-12-09)

- `kg.enrich.bulk-lookup-is-a-job` — **[GAP]** (#3528) server. A lookup for a selection, a kind or a whole project
  against the chosen sources is one queued job: a row in Activity with names done, matches found and names waiting,
  that pauses, resumes, cancels and survives a quit; every request goes through the one polite fetcher with its
  rate limit and its record of the wire (`research.polite.one-fetcher-every-request`,
  `research.searchlog.records-the-wire`); an answer is cached per name and source, so a second run asks only for
  what is new; it stops at the caps on requests and bytes (`research.caps.requests-and-bytes-too`) and says so;
  it runs only with the external-enrichment switch on and sends the name, its kind and its dates, never a page
  (`research.privacy.what-leaves-the-mac`). Built: one name at a time (`POST /api/kg/authority/link`,
  `/authority/refresh`, `/enrich/preview`, `/enrich/import`). The lookup is also a recipe step, look up in
  authorities, with its contract (`stepcontract.every-step-declares-six`): a recipe may run it on new names when
  the project allows looking outside the Mac, or a person runs it later on a selection; it runs from the Mac that
  holds the project or inside a whole recipe run elsewhere (`compute.run.where`), and its matches land as the same
  proposals either way. *Test wanted:* test_bulk_authority_lookup.py.
- `kg.enrich.bulk-matches-are-proposals` — **[GAP]** (#3528) server. Each candidate the lookup finds is a proposed
  link of its type (`kg.attr.links-proposed-per-type`, `gazetteer.links-proposed-confirmed`,
  `source.geo.gazetteer-candidates`), stored with what matched (the name form, the dates, the place, the kind) and
  a band from the project's fit (`kg.compare.linking-candidates-on-the-check-set`), `not measured` where there is
  none; several candidates for one name are all kept; nothing is written to the entity, and enrichment runs only
  for a link a person confirmed. *Test wanted:* test_bulk_authority_lookup.py.
- `kg.enrich.bulk-review` — **[GAP]** (#3528) app. Proposed matches are a group of the review list
  (`review.verbs-in-place`, `review.keyboard-flow`, `review.row-shows-its-evidence`): each row shows what matched
  in words and its other candidates; Accept All Strong… names the count, is one audited action and one undo; a
  rejected candidate is not proposed again (`kg.resolve.decision-remembered`); the states read as "What the person
  sees" says. *Test wanted:* BulkAuthorityReviewTests.swift.

An agent given a goal ("find this person's baptism", "match these 200 people", "which other archives mention this
house") is not this spec's: it is a lead in the Research window, worked under an approved brief, with staged
results a person accepts (`research.ops.step.nothing-runs-without-an-approved-brief`,
`research.ops.staged.read-and-extract-before-accept`, `research.chat.the-agent-proposes-the-person-accepts`,
`research.ops.caps.per-run-per-day-per-project`, `research.risk.spend-cannot-run-away`). Its tools include this
section's lookup (`research.sources.sparql-ead-and-keyed-apis`), and what it finds lands as the same proposed
matches.

## Retired ids (2026-12-09)

| Retired id | Now |
|---|---|
| `kg.enrich.ontology-layer` (#1678; superseded 2026-11-21) | `kg/ontological-layer.md`: `ontology.kinds.small-closed-set`, `ontology.relations.one-list-the-person-extends`, `ontology.sources.categories-in-their-own-words` |
| the prediction half of `kg.enrich.ux` | `kg.predict.inspector-suggested-section`, `kg.predict.tables-show-open-suggestions` |
| the prediction half of `kg.enrich.mcp-cli` | `kg.predict.mcp-and-cli` |
| the inventory line on link prediction and its test-matrix row | `kg/kg-predictions.md` |

## Build order

Server before app; routes that exist first; each step ships alone.

### Stage 1 — What is built, reachable

#### Step 1.1 — Enrich from MCP and the command line (#4760)
- Behaviours: `kg.enrich.mcp-cli`
- Tests: fichero-mcp/tests/test_mcp_generated.py, fichero-server/tests/unit/kg/test_wikidata_enrich_routes.py
- Size: S

Tools.

#### Step 1.2 — Enrich… on the card and in the tables; Export Knowledge Graph in the File menu (#4759, #4827)
- Behaviours: `kg.enrich.ux`, `kg.rdf-export-visible`
- Tests: fichero/Tests/Unit/general/Transport/EntityServiceTransportTests.swift, EnrichEntryPointTests.swift
- Depends on: 1.1
- Size: M

App.

### Stage 2 — Sources, and where a value came from

#### Step 2.1 — The sources as one list, offered by kind, each value saying its source (#4757, #4758)
- Behaviours: `kg.enrich.sources.settings`, `kg.enrich.per-type`, `kg.enrich.provenance`
- Tests: fichero-server/tests/unit/knowledge/test_authorities_per_type.py, test_enrichment_sources_settings.py
- Size: M

Server, then the Settings pane.

#### Step 2.2 — Imported and extracted names kept as layers (#1674)
- Behaviours: `kg.enrich.imported-vs-extracted-layers`
- Tests: test_entity_origin_layers.py
- Size: M

Server.

#### Step 2.3 — Place names get coordinates from the offline gazetteer (#4600)
- Behaviours: `kg.enrich.geocode-place-entities`
- Tests: test_geocode_place_entities.py
- Size: M

Server. Waits for `source/maps-and-georeference.md`'s gazetteer steps (`source.geo.gazetteer-offline`).

### Stage 3 — Many names at once

#### Step 3.1 — A bulk lookup as a job, its matches as proposals (#3528)
- Behaviours: `kg.enrich.bulk-lookup-is-a-job`, `kg.enrich.bulk-matches-are-proposals`, `kg.enrich.reconciliation-external-authority-scope`
- Tests: test_bulk_authority_lookup.py
- Depends on: 2.1
- Size: M

Server.

#### Step 3.2 — Proposed matches reviewed in bulk (#3528)
- Behaviours: `kg.enrich.bulk-review`
- Tests: BulkAuthorityReviewTests.swift
- Depends on: 3.1
- Size: M

App.

### Stage 4 — JSON-LD in, and the round trip

#### Step 4.1 — JSON-LD import with its own provenance; export, import, export is stable (#4755, #4756)
- Behaviours: `kg.jsonld.import`, `kg.jsonld.roundtrip`
- Tests: fichero-server/tests/unit/kg/test_jsonld_export.py, test_jsonld_import.py
- Size: M

Server.

#### Step 4.2 — Citation lists filter and sort in the database (#3256)
- Behaviours: `citations.list-endpoints-filter-in-the-database`
- Tests: test_reference_query_in_the_database.py
- Size: S

Server.

Not in a step: `kg.enrich.graphrag-evaluation` (#740, parked research).

## D. Testing matrix — Swift + UX + backend, per capability (creative-director mandate)

Every capability above is delivered with tests at **all three layers**, or it is not done:

| Capability | Backend (pytest) | Swift (unit) | UX (XCUITest / RenderPreview) |
|---|---|---|---|
| jsonld.export.validated | serialize + validate against @context/SHACL; malformed raises | service maps envelope; pure format assertions | export action reachable, shows result/error |
| jsonld.import.roundtrip | import maps terms + provenance-tags; round-trip stable | service decodes; pure mapping rules | import affordance + honest error |
| enrich (Wikidata/authority) | preview/import endpoints; gated by switch; 403 when off | EntityService enrich preview/import decode | Enrich… affordance + review + apply in inspector/table |
| enrichment sources settings | persist/read sources; validation | settings store round-trip | add/remove/toggle a source, no silent fallback |
| sparql console | query runs; truncation honest | store decode | console runs a query, shows rows/error |

Cross-surface invariant (HARD-GATE): the SAME enrichment reachable + consistent
from backend, MCP/CLI, and the app; and a validated JSON-LD export re-imports to the same
graph.

## Rulings + open questions

**Ruled (creative director, 2026-09-09):**
- **Sources: ALL selectable** — ship the full catalogue above, each individually
  togglable; the "recommended defaults" set is on out of the box, the rest one toggle away.
- **`@context`: selectable too** — offer schema.org / Linked Art / CIDOC-CRM as selectable
  export mappings (not a single hard-coded one), same spirit as the sources.

**Ruled (maintainer, 2026-10-04):**
- **JSON-LD import has its own provenance.** Imported statements carry an "imported from
  <file>" provenance, separate from live Wikidata enrichment (`kg.jsonld.import`).
- **Validation:** expand/compact always; SHACL where a shape is declared.

**Still open:** see "Open questions for the owner" at the foot.

Ties: #4641 (authority/Web of Data), #4640 (exporter — add JSON-LD beside JSONL), #4636
(provenance for enriched/imported values), #4624 (KG tables surface the affordances),
`source/archival-data-model-plan.md` P8 (authority/linked data).

## Open questions for the owner

1. **An agent that searches for a goal** is the Research window's, with its own rulings on what it may do alone
   and spend (`ui/research-agent.md`, `ui/research-operations.md`, `ui/research.md`); nothing is asked here. What it
   finds lands as section E's proposed matches, reviewed like any other.
2. **Accept All Strong.** Recommendation: offered only where the project has a measured fit for that source and
   kind; with no fit, matches are decided one by one.
3. **The default sources for a bulk lookup.** Recommendation: the recommended defaults of section B, by kind, with
   Wikidata first and its links followed out, as section B says.
4. **Linked Art and CIDOC-CRM export profiles** (#4826) still wait on the owner's domain review.

## Future (ideas, not scheduled)
- (#740) COVERED BY `kg.enrich.graphrag-evaluation` (parked research, already in the spec's Future).
- (#972) Core ML on-device personalization from curation decisions; no MLUpdateTask code exists; vision only (already routed there by kg-entity-inspector.md).
- (#4826) Linked Art and CIDOC-CRM JSON-LD profiles wait on the maintainer's domain review; deliberately not advertised.
- (#379) 0.1.0-era broad graph exploration/interpretation epic with unverifiable acceptance; hermeneutic-layer.md owns the model, the exploration UX is a Future idea

## Triaged from the backlog (2026-10-04)
- `citations.list-endpoints-filter-in-the-database` — **[PARTIAL]** (#3256) citation/reference/usage list endpoints push filters into the query and batch lookups (usages.py, references.py `query_in`); `_reference_query` still sorts and substring-searches in Python and has no query-count regression test.
