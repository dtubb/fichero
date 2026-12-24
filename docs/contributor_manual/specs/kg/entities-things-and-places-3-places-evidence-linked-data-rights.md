# Entities, things and places, part 3: places, new kinds of evidence, linked data, search, rights, screens, problems, consolidation — Design Spec (#7819)

> Milestone: entities-things-and-places
> Spec: kg/entities-things-and-places-3-places-evidence-linked-data-rights.md
> Manual: TBD — the same part of the manual as the index names (`kg/entities-things-and-places.md`).
>
> Design-led (Testing Constitution). **Status: DRAFT 2026-12-15.** This is **part 3 of 4** of the umbrella spec for
> entities, whose index is `kg/entities-things-and-places.md`: the index has the header, the tags, the owner's
> direction, the list of parts, the acceptance and the matrices. The parts are one spec in four files, split on
> 2026-12-15 so that no file is longer than a step may change; "here" and "this spec" in any part mean the whole
> umbrella, a section named in quotation marks is found through the index's list, and "Step N.M here" is a step
> of part 4 (`kg/entities-things-and-places-4-stages-and-steps.md`). Tags as in the index: **[OK]** · **[PARTIAL]** ·
> **[GAP]** · **[PROPOSED]**; every line that is not [OK] cites an issue.

## What the person sees (part 3)

**Where it lives.** As part 1's "What the person sees" says for the whole spec: the Entities row in the sidebar
opens the table (filtered to places, it is the gazetteer); the Inspector shows an entity's authority links and
its Rights; the Reader opens a life with its track on a map, a 3D model, and a trench's matrix; the search field
in the toolbar opens any of it and Show Query opens the SPARQL console; File › Import and File › Export bring
evidence in and take the graph out; Settings › Knowledge lists the outside sources.

**States.** Empty, loading, error and restricted are as part 1 states them, and each screen's own are on its
line under "Screens for everything" below.

**Acceptance.** The index's "Acceptance" (`kg/entities-things-and-places.md`).

## Places

Places are entities of kind place, and everything about them is owned by three child specs:
`../source/maps-and-georeference.md` (control points, the transformation, a segment's place in the world,
gazetteer links, names and geometries over time, formats), `../explore/place.md` (the maps a historian reads: a
place has a shape, as-of, journeys, flows, a historical map as ground) and `kg/kg-rendering.md` (when and where on
a card). The project's gazetteer and name list, which had a short spec of their own, are **folded in here** with
their ids unchanged ("Consolidation").

**An entry** (from the folded spec). For a place: its forms as written (each with language, period and the
passages it occurs in), a preferred form, types (town, river, hacienda, parish), geometries over time with their
sources, and links. For a person or a body: forms as written, a preferred form, roles and dates as attested,
relations, and links. Every fact names its source. **The preferred form** is chosen by a person, or by a stated
rule where none has: the form the project's confirmed authority link gives, else the most frequent form in the
sources; the rule is shown beside the form. **Links are proposed, then confirmed**: candidates from Wikidata, the
World Historical Gazetteer, Pleiades, the Getty TGN and GeoNames (and, for people and bodies, the authority
files) are ranked by name, type, place and period, each with its evidence; a confirmed link can be undone; links
are proposed as a recipe step, throttled, so the worklist fills by itself (ruled by the manager 2026-11-30, kept
by R18; other sources are added per project). **What an authority adds** (coordinates, types, other names, dates of existence, a parent region) is kept
as statements whose source is the authority and the date fetched, in their own layer; they never overwrite what
the pages say, and where they disagree both stand, marked. **Merges and splits are proposals.** **How good it is,
shown:** how many mentions are linked to an entry, how many are unresolved (a worklist), entries with conflicting
coordinates or dates, likely duplicates, entries with no authority link. **Export:** Linked Places Format for the
gazetteer, CSV and Excel for both lists, RDF with authority addresses, and the published site's place and name
pages (`../export/public-site.md`), with the living and the recently dead withheld there by default
(`site.living-withheld`; R18).

**Practice carried from the folded spec.** The Linked Places Format (a place as a GeoJSON feature with dated
names, dated geometries, types and links) is what the World Historical Gazetteer reads and writes. Prosopography's
rule is never to merge two people without evidence, and record-linkage practice scores candidate pairs and keeps a
merge reversible with both originals; both are `names.merge-is-a-proposal`. The merge itself is
`kg/kg-tables.md`'s, the resolution that avoids bad merges is `kg/kg-readable-representation.md`'s, a place a
source only implies is `EvidentialPlace` (`../source/maps-and-georeference.md`), and the plan's reason for one
gazetteer per project is the master plan's section 16, item 4. **Fixtures** (from the folded spec's test matrix):
places and people from the archive and the 1740 sale records, with known variant spellings and their Wikidata and
World Historical Gazetteer matches; Steps 5.1 to 5.3 use them.

**Things and events on both maps.** A thing is where its statements put it: the place of a mention, the place of a
move, the find spot of a find. The line that links items and entities to locations on the contemporary map and on
a georeferenced historical map is `source.geo.items-and-entities-link-to-locations-on-either-map`; a place put on
a historical map by hand is `explore.place.placed-by-hand-on-a-historical-map`; a map that is not georeferenced
is a ground of its own (`explore.place.unreferenced-map-is-a-ground-of-its-own`). What this spec adds is the
thing's own track: its places in date order, from its move events and attestations, drawn as a journey.

### Behaviours: places (the gazetteer and the name list, folded in; ids unchanged)

- `gazetteer.one-per-project` — **[GAP]** (#5380) a project has one gazetteer of its places, each entry with every
  form as written (language, period, passages), types, geometries over time and links. It is a view of the
  entities of kind place in the Entities table that exists (grouped and filtered), never a second list. Built in
  part: names and geometries over time are stored and read (`source.geo.names-over-time`,
  `source.geo.geometry-over-time`). *RDF:* each place is a `crm:E53_Place`; in the bundle's reference lists
  (`profile.reference.skos-lists`) it has a `skos:Concept` of its own in the gazetteer's `skos:ConceptScheme`,
  whose `foaf:focus` is the place. *Test:* test_project_gazetteer.py.
- `names.one-per-project` — **[GAP]** (#5380) a project has one canonical name list of its people and bodies, each
  with every attested form and its passages, roles and dates as attested; the same table, filtered to people and
  organisations. *Use:* families searching a published archive find their people through this list. *RDF:* each
  form a `crm:E41_Appellation` (`crm:P1_is_identified_by`) with its language and its source. *Test:*
  test_project_name_list.py.
- `names.preferred-form-rule` — **[GAP]** (#5380) each entry's preferred form is chosen by a person or by the
  stated rule (the confirmed authority's label, else the most frequent form), shown beside it. *RDF:*
  `skos:prefLabel` for the preferred form, `skos:altLabel` for the others. *Test:* test_preferred_form_rule.py.
- `gazetteer.links-proposed-confirmed` — **[GAP]** (#5380) authority links are proposed with their evidence and
  confirmed by a person; a confirmed link can be undone. Candidates and the typed link are built on the engine
  side for places (`source.geo.gazetteer-candidates`, `source.geo.gazetteer-typed-record`, both [PARTIAL]); this
  line is met when the same holds for people and bodies and a person can do it in the app
  (`kg.entity.authority-link-create`). *RDF:* a confirmed link is `la:equivalent` the authority's address (R32;
  the row "Authority link" of the mapping); a proposed one is never exported. *Test:*
  test_authority_links_are_confirmed.py.
- `gazetteer.enrichment-kept-apart` — **[GAP]** (#5380) facts fetched from Wikidata or a gazetteer are statements
  sourced to it and the fetch date, in their own layer, never overwriting what the pages say; disagreements stand
  side by side, marked. The layer is `kg.enrich.imported-vs-extracted-layers` (#1674); this line adds that the
  gazetteer and the name list show which layer a value is from. *RDF:* `prov:wasDerivedFrom` the authority's
  address, `prov:generatedAtTime` the fetch. *Test:* test_enrichment_is_kept_apart.py.
- `names.merge-is-a-proposal` — **[GAP]** (#5107, #5380) likely duplicates are offered with evidence for and
  against; nothing merges by itself; a merge keeps every form and passage and can be split again. The machinery is
  `people.record.link-is-a-proposal-with-reasons` and `people.record.split-and-merge-are-undoable`; this line is
  met when the two lists offer it. *Test:* test_name_list_merge_proposals.py.
- `gazetteer.quality-shown` — **[GAP]** (#5380) the lists show linked and unresolved mentions, conflicts, likely
  duplicates and unlinked entries, with the unresolved ones as a worklist. *Use:* "as good as possible" is these
  numbers going down, and the worklist says what to do next. *Test:* test_gazetteer_quality_counts.py.
- `gazetteer.export` — **[GAP]** (#5380) the gazetteer exports as Linked Places Format, both lists as CSV and
  Excel, both as RDF with authority addresses, and both as the published site's place and name pages
  (`../export/public-site.md`); every one passes the gate for what leaves. Linked Places out is built on the
  engine side (`source.geo.linked-places-out` [PARTIAL];
  fichero-server/tests/unit/api/test_places_export_as_linked_places.py); not built: the name list, CSV and Excel,
  the RDF, the site's pages, and any command in the app. *Test:* test_gazetteer_export.py.

### Behaviours: places (new)

- `etp.place.track-of-an-entity` — **[GAP]** (#7819) one read returns, for an entity of any kind, its places in
  date order: each stop with its place, its date as the source bounds it, the statement and page it rests on, and
  whether the stop is a move the source records or only an attestation there; stops with no place the project can
  locate are returned and counted, never dropped. *Use:* where was the image between 1702 and 1740, and which
  page says so. *RDF:* each stop is a `crm:E9_Move` (recorded) or an attestation with `crm:P7_took_place_at`.
  *Test:* test_entity_track.py.
- `etp.place.track-drawn-on-either-map` — **[GAP]** (#7819) the entity's page and the map views draw that track on
  the contemporary map and, where the project has one, on a georeferenced historical map, by the journey drawing
  `explore.place.journeys` owns (a stop opens its entry: `explore.place.journey-stops-open-the-entry`); a recorded
  move is a solid line, a passage with no record a broken one. a11y: `kg.entity.track`, `kg.entity.track.stop.<n>`.
  *Test:* EntityTrackMapTests.swift.
- `etp.place.as-of-and-linked-places-have-a-door` — **[GAP]** (#7819) the two built reads with no screen get one:
  the place's card has an "as of" date field that shows its name and boundary at that date
  (`GET /api/entities/{id}/place`), and File › Export has Linked Places for a selection of places
  (`GET /api/entities/{id}/linked-places`). *Test:* PlaceAsOfTests.swift.

## New kinds of evidence

Five kinds of material join pages, maps and recordings as evidence for entities: 3D models, point clouds,
reflectance images, an excavation's records and a library's records. Each is kept small: it reuses
the source model (a source is a node with segments; a mention is a segment that names an entity), and adds only
what the material needs.

### 3D models, point clouds and reflectance images

**Prior art.** USD and USDZ (what Apple's platforms draw natively, in Quick Look and RealityKit) and glTF 2.0 (the
open interchange format for 3D; binary `.glb`), which museums publish with a Linked Art record of the object.
Apple's Object Capture makes a USDZ model from photographs (`PhotogrammetrySession` on the Mac; a guided capture
on an iPhone or iPad with LiDAR since iOS 17). **Point clouds** come from laser scanning and photogrammetry as PLY,
LAS and its compressed form LAZ (the survey standard), and E57; they are read in viewers such as CloudCompare and
Potree, which tile a large cloud so only what is looked at is loaded. **Reflectance transformation imaging (RTI)**
photographs a surface under many lights and fits, for every pixel, how it answers to light, so a reader can move
the light afterwards: polynomial texture maps (`.ptm`) and the hemispherical-harmonics `.rti` files of the
RTIBuilder and RTIViewer tools; epigraphers, numismatists and papyrologists use it to read worn inscriptions.
IIIF Presentation 4, in draft when this was written, adds 3D scenes and a point selector; it has no agreed form
for RTI. W3C Web Annotation already lets an annotation target a part of a resource through a selector. We adopt:
the files as they come, each a source, an annotated point or area as a segment, and no format of our own.

**The design.** A 3D model, a point cloud and a reflectance image are three **source kinds**, as a recording or a
map is (`../source/source-model.md`): a node with a file, a thumbnail, attributes and segments. A **segment on a
model or a cloud** is a point or an area on it (a point, or a closed line of points, in the file's own
coordinates, with the camera that showed it); a **segment on a reflectance image** is a region in image
coordinates, exactly as on a photograph, with the light it was marked under. So a mention, a note, a reading of
an inscription or a rights record rests on any of them as on a region of a page. Each has a **viewer** in the
Preview, and the Inspector shows the selected segment. **Object Capture** is a recipe tool: a folder of
photographs in, a model out, the photographs kept as the model's own sources, the run recorded like any step.
Each is evidence of a thing, linked to it by `etp.life.a-source-can-be-the-thing`.
`../source/undeciphered-scripts.md` asked for 3D scans and RTI sets first (`decipher.source.3d-and-rti`, #5366);
that line keeps its own renditions for reading signs and stands on the source kinds defined here (R15).

**What the platform draws, and what it does not.** RealityKit and Quick Look load USD-family files. They do not
load glTF, a point cloud or an RTI file. A glTF or GLB file is therefore kept as the original, exported unchanged,
and drawn from a USDZ made from it on import. A point cloud and a reflectance image are drawn by Fichero's own
renderers on the platform's graphics framework (Metal).

**The dependencies, approved by the owner (R34, R35), and why each** (licences and dates read on 2026-12-15):

| Job | Library | Licence | Why this one |
|---|---|---|---|
| glTF and GLB to USDZ, in the app | **GLTFKit2** | MIT | a Swift and Objective-C loader that gives a SceneKit scene, which the platform's own writer saves as USDZ; no second runtime. Its notes say it does not yet conform to all of glTF 2.0, so a file that does not convert is kept and says so. The alternative read, Adobe's file-format plug-ins for OpenUSD, needs a whole OpenUSD build |
| LAS and LAZ, on Fichero Server | **laspy** with its **lazrs** backend | BSD-2-Clause; MIT | laspy 2.7 is pure Python and current (January 2026); lazrs ships ready-built for Apple silicon, so nothing is compiled on the person's Mac. LASzip itself (Apache-2.0) and PDAL (BSD) were read and are heavier native builds |
| E57, on Fichero Server | **pye57** | MIT, over libE57Format (BSL-1.0) | it wraps the library CloudCompare, MeshLab and FreeCAD read E57 with, and installs on Apple silicon; the pure-Rust `e57` package (MIT) is newer and marked alpha |
| PLY; `.ptm` and `.rti` | none: Fichero's own readers | | PLY is simple; the two programs that read RTI files (Relight, OpenLIME) are under the GPL and are not used or copied. The readers are written from the formats' published descriptions, which this review did not fetch: the step confirms them first |

Each is named in `NOTICE` and the licence list by the step that adds it.

- `etp.model3d.is-a-source-kind` — **[GAP]** (#7819, #5366) a USDZ, glTF or GLB file imports as a source of kind
  3D model: stored by content hash like any original, with a rendered thumbnail, its size, its units where the
  file states them, and its attributes through the one resolver; it appears in the Library, in search and in
  exports like any source. A glTF or GLB file is stored and exported as it came, and is drawn from a USDZ that
  GLTFKit2 and the platform's writer make from it on import (R34); a file that does not convert is still a
  source, and its Preview says in words that it cannot be drawn. No 3D file is a source today (the 3D canvas
  is a view of cards, not a source). *Use:* the object itself, not only its photograph, sits beside the pages
  that mention it. *RDF:* the row "3D model" of the mapping. *Test:* test_3d_model_is_a_source.py.
- `etp.model3d.viewer` — **[GAP]** (#7819) the Preview shows a 3D model in a viewer on the Mac, iPad and iPhone
  (RealityKit, the platform's own, for USD-family files): turn, zoom, reset, a light that can be moved for raking
  light, and the model's segments as marks; empty, loading, a file that cannot be read and a file that cannot be
  drawn yet each say so in words. a11y: `preview.model3d`, `preview.model3d.reset`, `preview.model3d.mark.<id>`.
  *Test:* Model3DViewerTests.swift.
- `etp.model3d.point-and-area-are-segments` — **[GAP]** (#7819) a person marks a point or an area on a model and it
  is a segment: it has an id, it can be named, read, noted, linked to an entity and given a rights record, and a
  citation of it opens the viewer turned to it. It is stored in the model's own coordinates with the units, so it
  survives a re-export of the file at another size only if the file's coordinates are unchanged, and says so when
  they are not. *Use:* the maker's mark under the foot of a chalice is cited as exactly as a line of a will.
  *RDF:* an `oa:Annotation` whose target is the model with a point or area selector (IIIF Presentation 4's where
  it is published; until then a selector declared in the bundle). *Test:* test_3d_segment.py.
- `etp.model3d.object-capture-is-a-recipe-tool` — **[GAP]** (#7819) a recipe tool on the Mac makes a model from a
  folder of photographs with Apple's Object Capture, as a job in Activity that can be stopped; the photographs
  stay as sources and the model records which photographs and which settings made it; on a Mac that cannot run
  it, the tool is dimmed and says why. The Mac is a choice, not a limit of the platform: the guided capture on an
  iPhone or iPad is not built here. *RDF:* the run is a `prov:Activity`, the photographs `prov:used`, the model
  `prov:wasGeneratedBy` it. *Test:* test_object_capture_tool.py (the tool's contract, with a stub in place of
  the session), ObjectCaptureToolTests.swift.
- `etp.model3d.exports-with-its-marks` — **[GAP]** (#7819) a model, a point cloud and a reflectance image each
  export as the file they came in as, with their segments as annotations and their record of the thing, in the
  bundle of `../export/open-standards-profile.md`; rights are applied as for an image (a restricted one is left
  out and counted). *Test:* test_3d_model_export.py.
- `etp.model3d.point-cloud-is-a-source-kind` — **[GAP]** (#7819, #5366; ruled R15, R35) a PLY, LAS, LAZ or E57 file imports as a
  source of kind point cloud: stored by content hash, with its number of points, its bounds, its units, its
  coordinate reference system where the file states one (`source.geo.crs-explicit`), whether it has colour and
  intensity, and a rendered thumbnail. A cloud too large to hold is tiled once into a derived store that says its
  age, so opening it reads only what is looked at and memory stays bounded on an 8 GB Mac. LAS and LAZ are read
  with laspy and lazrs, E57 with pye57, PLY by Fichero's own reader; an E57 file with several scans imports as
  one source with the scans as its parts. *Use:* the scan of a church interior or of a trench is evidence beside
  the plan and the register. *RDF:* the row "Point cloud; reflectance image" of the mapping, with
  `dcterms:extent` (the number of points); a georeferenced cloud has `geo:hasBoundingBox`. *Test:*
  test_point_cloud_is_a_source.py (one small file of each of the four formats).
- `etp.model3d.point-cloud-viewer` — **[GAP]** (#7819) the Preview draws a point cloud on the Mac and iPad (and
  reads it on iPhone): turn, zoom, reset; point size; colour by the file's colour, by height or by intensity; a
  section plane that cuts the cloud; and the distance between two picked points in the file's units. It draws
  within a budget of points and says in a line how many of how many are drawn. Empty, loading and a file that
  cannot be read say so in words. a11y: `preview.pointcloud`, `preview.pointcloud.reset`,
  `preview.pointcloud.colour`, `preview.pointcloud.section`, `preview.pointcloud.measure`. *Test:*
  PointCloudViewerTests.swift, test_point_cloud_tiles.py.
- `etp.model3d.rti-is-a-source-kind` — **[GAP]** (#7819, #5366; ruled R15) a `.ptm` or `.rti` file imports as a
  source of kind reflectance image: stored by content hash, with its size, the kind of fit and the number of
  lights where the file states them, and a thumbnail under the default light. It is also a page: regions and
  lines can be found and read on any rendering of it, and a reading records the light it was made under. *Use:* a
  worn inscription or a seal is read under the light that shows it, and the reading says which light. *RDF:* the
  row "Point cloud; reflectance image" of the mapping; in IIIF it is a canvas with its default rendering, the
  original file carried in the bundle. *Test:* test_rti_is_a_source.py.
- `etp.model3d.rti-relight-viewer` — **[GAP]** (#7819) the Preview of a reflectance image has a light a person
  drags over a half-sphere, with the renderings the field uses (default, specular enhancement, the surface
  normals), zoom and reset; Save Rendering keeps the image under the present light as a derived image that cites
  the file and the light. Empty, loading and a file that cannot be read say so in words. a11y: `preview.rti`,
  `preview.rti.light`, `preview.rti.rendering`, `preview.rti.save-rendering`. *Test:* RTIViewerTests.swift,
  test_rti_render.py (one pixel's value under a named light, against a fixture).
- `etp.model3d.marks-on-clouds-and-reflectance-images` — **[GAP]** (#7819) a point or an area on a point cloud is
  a segment as on a model, stored in the cloud's own coordinates and coordinate reference system; a region on a
  reflectance image is a segment in image coordinates that also records the light and the rendering it was marked
  under; a citation of either opens the viewer turned, or lit, as it was. *RDF:* an `oa:Annotation` with the
  selector of `etp.model3d.point-and-area-are-segments`, or an image region selector with `fichero:lightDirection`.
  *Test:* test_cloud_and_rti_segments.py.
- `etp.model3d.vision-pro-later` — **[GAP]** (#7819; ruled R15: later) a model opens at true size in a headset
  (visionOS) with its marks. Not scheduled and built by no step of this spec; kept so the viewer is built on the
  platform's 3D framework and not on a web view that would not carry over.

### Archaeological data

**Prior art.** CIDOC-CRM with its extensions CRMarchaeo (the excavation: a stratigraphic unit, an excavation
process unit, the physical and stratigraphic relations between units) and CRMsci (an encounter event: a thing was
found, at a place, by someone). The single-context recording system and the Harris matrix (every layer, cut and
fill is a numbered context; the relations above, below, cuts, fills and equal to make the matrix, drawn with the
earliest at the bottom and only the direct relations as lines). Matrix editors exist as separate programs (Harris
Matrix Composer, Stratify) and inside site recording systems; they keep the matrix apart from the written
record. In practice the data arrives as tables: a context register, a finds register, a small-finds list with
coordinates, and photographs and drawings. We adopt: the context as the unit, five relations, the find with its
context and its find spot, the excavation as an event, and the matrix as a drawing of the relations that can be
edited where it is drawn (R14). We do not build a site recording system or a GIS.

**The design.** Three things, each already something Fichero has, and one drawing of them:

| Archaeology | In Fichero | Adds |
|---|---|---|
| a **find** (an artefact, a sample, a bone) | an entity of kind object or nature, in the project's categories (pottery › glazed wares) | its find number, its context, its find spot |
| a **context** (a layer, a cut, a fill, a structure; a trench; a site) | an entity of kind place, part of its trench and site (`kg.card.parts-are-links`) | its number, its type, its relations to other contexts |
| an **excavation**, and the finding of one find | an event with roles (excavator, the thing found, the place) | the date, the method where stated |
| the **matrix** of a trench or a site | a view of the relations between its contexts, in the Reader | boxes, lines, phases, checks |

A **find spot** is a place with coordinates in a stated coordinate reference system, converted and stored as
every coordinate is (`source.geo.crs-explicit`, `source.geo.crs-stored-as-wgs84`); a local site grid is a
coordinate system the project declares, kept as given when it cannot be tied to the earth. A **stratigraphic
relation** is a typed relation between two contexts from a short fixed list (above, below, cuts, fills, equal to),
each resting on the register line that states it or, when drawn by hand, on the person who drew it. The registers
are **sources**: a context sheet or a row of the finds register is the evidence, cited like a line of an
inventory, and the tables import through structured data (`../source/structured-data.md`: rows from lines, rows
that make statements). **Human remains** are sensitive by default (R8): a burial's find and its find spot ask
before they leave.

**The matrix editor** (R14). The matrix is not a second record: every box is a context and every line is one of
the relations above. Editing the drawing edits those relations, as audited, undoable actions; a relation drawn by
hand is the person's statement and says so. The vertical order is the stratigraphy's and is computed, so the same
relations always draw the same matrix; a person moves a box sideways and groups boxes, never up or down against
the relations. A contradiction (a loop) is drawn and listed, never resolved by Fichero, because an excavator may
be recording a real problem in the record.

- `etp.arch.find-context-spot` — **[GAP]** (#7819) a find, a context and a find spot are recorded with the fields
  above, as cards of seeded categories a project may rename or extend (find; context with its type; trench; site),
  on the entity model that exists; a find has at most one context and one find spot per source that states them,
  and where two registers disagree both stand. *Use:* a historical archaeologist sets the sherds of a house
  beside its inventories. *RDF:* the rows "Find", "Context" and "The finding of a find" of the mapping. *Test:*
  test_arch_find_context_spot.py.
- `etp.arch.stratigraphy-is-relations` — **[GAP]** (#7819) the relations above, below, cuts, fills and equal to
  are types of relation between two contexts, seeded once, each with its inverse, each resting on its source; a
  read returns a context's relations and, for a trench, the order they imply, and says where the stated relations
  contradict each other (a loop) without resolving it. *RDF:* the row "Stratigraphic relation" of the mapping.
  *Test:* test_arch_stratigraphic_relations.py.
- `etp.arch.registers-import-as-tables` — **[GAP]** (#7819) a context register and a finds register in CSV or
  Excel import through the structured-data path with a column mapping the person confirms, a dry run that says
  what would be made, and one undo; every find, context and relation made cites its row. *Test:*
  test_arch_registers_import.py.
- `etp.arch.seen-in-the-app` — **[GAP]** (#7819) a find's page shows its context, its find spot on the map (and on
  a georeferenced site plan), its photographs, drawings, models and scans, and its life; a context's page lists
  its finds and its relations as a table (above, below, cuts, fills), each opening the context it names, and
  opens its trench's matrix at its box; the Entities table filters by context and by trench. a11y:
  `kg.arch.context`, `kg.arch.relations`, `kg.arch.finds`. *Test:* ArchContextPageTests.swift.
- `etp.arch.matrix-is-drawn-from-the-relations` — **[GAP]** (#7819; ruled R14) one read returns the matrix of a
  trench or a site: a box per context with its number, type and level, the earliest lowest; a line for each
  direct relation only (a relation that others already imply is kept in the record and drawn faint when asked
  for); contexts stated equal side by side, joined; a cut and a fill told apart by the box's shape and its label,
  never by colour alone; every loop listed. The Reader draws it, with zoom, fit, and a box that opens its
  context. The same relations always give the same drawing. Empty says "No relations between contexts yet."
  a11y: `kg.arch.matrix`, `kg.arch.matrix.box.<number>`. *Use:* the excavator's argument about the order of
  events is read at a glance, and every line of it opens the sheet that states it. *RDF:* the relations
  themselves; the drawing is derived and not exported as data. *Test:* test_arch_matrix_layout.py,
  ArchMatrixViewTests.swift.
- `etp.arch.matrix-is-edited-where-it-is-drawn` — **[GAP]** (#7819; ruled R14) in the matrix a person adds a
  context (a new box, numbered), draws a relation by dragging from one box to another and choosing above, cuts,
  fills or equal to, changes or deletes a relation, moves a box sideways, and does each from the keyboard and the
  menu as well (Knowledge › Matrix). Every edit is one audited, undoable action on the relations of
  `etp.arch.stratigraphy-is-relations`; a relation made by hand is recorded as the person's, may cite a register
  line or a drawing, and one that cites nothing is shown as "no source" and counted. An edit that makes a loop is
  kept and flagged at once. No model draws, proposes or changes a relation. A viewer reads the matrix and cannot
  edit it; iPad edits as the Mac does; iPhone reads. a11y: `kg.arch.matrix.add-context`,
  `kg.arch.matrix.relation.<id>`, `kg.arch.matrix.relation-type`. *Test:* test_arch_matrix_edits.py,
  ArchMatrixEditTests.swift.
- `etp.arch.matrix-phases-and-checks` — **[GAP]** (#7819; ruled R14) contexts are grouped into named phases and
  features (a group is a category of the project; a group collapses to one box and opens again), and the matrix
  has a list of checks beside it: loops, contexts with no relation, the same pair related two ways by two
  sources, relations another already implies. A date on a context (from a dated find or a documented event)
  bounds the contexts above and below it as "no earlier than" and "no later than"; each bound is shown as
  derived, with the contexts and the find it comes from, and is never written as a statement. *Use:* the phasing
  of a site is the archaeologist's interpretation, kept apart from the recorded relations and changed without
  touching them. *RDF:* a phase is a `skos:Concept` and membership `crm:P2_has_type`; a derived bound is not
  exported. *Test:* test_arch_matrix_phases_and_checks.py.
- `etp.arch.matrix-exports` — **[GAP]** (#7819; ruled R14) the matrix exports as a drawing (PDF and SVG), as a
  graph file (GraphML) and as a table of relations (CSV), each relation with its source, through the gate for
  what leaves. *Test:* test_arch_matrix_export.py.
- `etp.arch.matrix-imports` — **[GAP]** (#7819; ruled R36) a matrix made elsewhere is read from a table of
  relations (CSV: one row a relation, with the two context numbers, the relation, and optionally its source),
  and from a Graphviz DOT file (nodes are contexts, edges are relations; R42), which matrix programs widely
  export; another program's file when a user brings one. Each import is a
  dry run first that says what contexts and relations would be made and which already exist, then one audited
  batch with one undo; every relation made says it came from that file, and a relation the file states and the
  project's registers contradict is kept and flagged, as any loop is. The table of relations is built first.
  *Use:* an excavation's matrix, drawn years ago in another program, is not redrawn by hand. *Test:*
  test_arch_matrix_import.py.
- `etp.arch.exports` — **[GAP]** (#7819) finds, contexts, relations and find spots export in RDF by the mapping,
  as tables (one per register, with the row each record came from), and find spots as GeoJSON with their
  coordinate reference system said; a find spot marked sensitive is exported as its mark says (left out, or
  blurred to a region). *Test:* test_arch_export.py.

### Library entries

**Prior art.** MARC 21 (what library catalogues serve, as binary records and as MARCXML), BIBFRAME 2 (the Library
of Congress's linked-data model: a work, its instances, and items), Dublin Core (fifteen flat fields, the lowest
common denominator), and LRMoo (the CIDOC-CRM form of the library reference model). Book historians and
provenance researchers work at the level of the **copy**: its bindings, inscriptions, bookplates, shelfmarks and
sale records. We adopt: BIBFRAME's three levels as the shape, MARC, MARCXML, BIBFRAME and Dublin Core as what is
read, and the copy as a thing with a life.

**The design.** Three levels, two of which exist in the design already:

| Level | In Fichero | Owner |
|---|---|---|
| the **work** (a text, whoever printed it) | a reference, as a cited work is; never a kind of entity | `kg.card.kinds-reach-things-and-works`, `export/citations-and-bibliography.md` |
| the **edition** (one printing: place, printer, year, format) | a reference of its own, linked to its work | this spec |
| the **copy** (this one book: this library, this shelfmark) | an entity of kind object in the category "books", with a life | `kg.card.book-copy-and-work`, this spec |

A bibliographic record imports as a work and an edition (references) and, when the record describes a holding, a
copy (a thing). The imported record is kept as a source with its origin, so every field can say where it came
from. A copy named in an inventory ("un libro de horas") and a copy on a shelf today are joined, when the
historian decides they are one, by the same proposals as any thing (`things.record.same-thing-reasons`).

- `etp.lib.marc-records-import` — **[GAP]** (#7819) MARC 21 records, binary and MARCXML, import through the one
  bibliography reader (`bibliography/importers.py`, which reads BibTeX, RIS and CSL JSON today), as a dry run
  first with a report, in one audited batch with one undo; a field the reader does not map is kept on the record
  and listed, never dropped. *Use:* a historian brings in a library's catalogue of a collection instead of
  retyping it. *Test:* test_marc_records_import.py.
- `etp.lib.bibframe-and-dublin-core-import` — **[GAP]** (#7819) BIBFRAME (RDF) and Dublin Core (XML or RDF)
  records import by the same reader, the same dry run and the same undo, and an imported BIBFRAME record that is
  exported again keeps its addresses. *Test:* test_bibframe_and_dublin_core_import.py.
- `etp.lib.work-edition-copy` — **[GAP]** (#7819) an imported or typed record is held at three levels: work and
  edition as linked references, the copy as an entity with its holding institution, shelfmark and the record it
  came from; `kg.card.book-copy-and-work` (the copy and the work; `../source/structured-data.md` Step 2.5) is the
  base and this line adds the edition and the holding. *RDF:* `bf:Work`, `bf:Instance`, `bf:Item`
  (`bf:instanceOf`, `bf:itemOf`), the copy also `crm:E22_Human-Made_Object` with `bf:shelfMark` and `bf:heldBy`;
  flat fields as `dcterms:`. *Test:*
  test_work_edition_copy.py.
- `etp.lib.copy-has-a-life` — **[GAP]** (#7819) a copy's page is a thing's page: its marks of ownership
  (inscriptions, bookplates, stamps, bindings) are mentions on the pages or the model that show them, its sales
  and bequests are transactions, its chain runs to the library's accession; a library's own provenance note
  imports as statements whose source is the catalogue record. *Use:* reconstructing a dispersed library from
  inventories on one side and surviving copies on the other. *Test:* test_copy_has_a_life.py.
- `etp.lib.seen-in-the-app` — **[GAP]** (#7819) File › Import has Library Records…, with the dry-run report; the
  Entities table shows copies under the category "books" with columns for author, title, place, year and
  shelfmark; a copy's page shows its work and edition (each opening the reference) above its life. a11y:
  `kg.lib.import`, `kg.lib.copy.work`, `kg.lib.copy.edition`. *Test:* LibraryRecordsImportTests.swift.
- `etp.lib.exports` — **[GAP]** (#7819) works, editions and copies export as BIBFRAME (RDF), as Dublin Core, and
  through the citation formats that exist (CSL JSON, BibTeX); a copy's life exports as any thing's
  (`things.chain.exported-with-citations`). MARC is read and not written (ruled R16). *Test:*
  test_library_export.py.

## Linked data

**Prior art.** RDF and SPARQL 1.1 (with federated query: one query may ask another endpoint); CIDOC-CRM (ISO
21127) and its profile Linked Art; PROV-O for who made what from what; W3C Web Annotation for what is said about a
part of a source; SKOS for lists and trees of terms; the reconciliation service protocol that OpenRefine and
Wikidata use, for matching names in bulk. We adopt all of them as published. The open bundle, its layers and its
round trip are `../export/open-standards-profile.md`'s; this section owns what the graph says and how it is
asked.

**What exists.** Fichero Server answers a read-only SPARQL query over names and statements, serves example
queries, and exports the graph as N-Triples, Turtle, JSON-LD or RDF/XML (`kg.jsonld.export`,
`kg.jsonld.export.validated`; partly, `kg.sparql.read-only-capped-and-timed`, where a query that times out goes
on running, and `kg.sparql.examples-teach-the-shape`, whose two examples are untested). The graph a query runs
on is cached per project by the key the network graph uses and rebuilt whole after any write (#992). The app has
the SPARQL console. **A hole:** the request check refuses updates and does not refuse `SERVICE`, and the query
library follows one, so a query can today send a project's names to any address it names
(`etp.ld.service-is-refused-until-asked-for`, built first). The graph today types a name with a schema.org or FOAF class and writes a statement as an
`rdf:Statement` with Fichero's own predicates for its page, its words, its confidence and who made it. It does not
yet say kinds as a set, categories, card fields, events with roles, places with geometry, mentions, rights or
standard provenance, so most of the picture above cannot be asked.

### Data model as RDF

One table maps every record to RDF. It is **data in the engine** (`etp.ld.mapping-is-one-table`), read by the
SPARQL graph, by every RDF export and by the documentation, so the three cannot drift. CIDOC-CRM with Linked Art
is the main model and the schema.org classes that ship stay beside it (R4). Prefixes: `crm:` CIDOC-CRM
(`http://www.cidoc-crm.org/cidoc-crm/`), `la:` Linked Art (`https://linked.art/ns/terms/`), `crmarchaeo:`
(`http://www.cidoc-crm.org/extensions/crmarchaeo/`), `crmsci:` (`http://www.cidoc-crm.org/extensions/crmsci/`),
`crmdig:` (`http://www.cidoc-crm.org/extensions/crmdig/`), `bf:` BIBFRAME, `prov:` PROV-O, `oa:` Web Annotation,
`skos:`, `foaf:`, `dcterms:`, `void:`, `schema:`, `geo:` GeoSPARQL, `rico:` Records in Contexts (RiC-O), `xsd:`, `fichero:`
(`https://fichero.app/ns#`, which exists) for what no vocabulary has. The data file pins **one published version
of each vocabulary**: CIDOC-CRM 7.1.3 (the latest official one; 7.2 and later are drafts), CRMarchaeo 2.1.1,
CRMsci 3.2, CRMdig 5.0, and the Linked Art context of version 1; a test checks every class and property in the
table against that version's own schema file, and fails for a name it does not find.

**Reviewed 2026-12-15 (R33).** The spec's author checked this table against the published CIDOC-CRM 7.1.3
declarations and property-class file, the CRMarchaeo 2.1.1, CRMsci 3.2 and CRMdig 5.0 schema files, and the Linked
Art model pages (base, provenance, acquisition, custody, movement, assertion, digital, actors, places, concepts,
rights) and its context. **What the review changed:**

- An authority link is `la:equivalent`, which Linked Art uses for people, places, objects and types alike; its
  context has no `exact_match`. SKOS matching stays only between concepts in the SKOS reference lists.
- A name is Linked Art's `crm:E33_E41_Linguistic_Appellation` (a name that has a language), not a bare `E41`.
- Who asserted a statement is `crm:P14_carried_out_by` on the act of stating, and its source is
  `crm:P16_used_specific_object`; `P14`'s range is an actor, so software is named only in PROV-O. The time-span
  of that act "is the moment when the assignment took place" (Linked Art's words), which is why the date of the
  thing stated is never put there.
- `crm:P138_represents` starts from a visual item, not from a file. A photograph, a model or a scan is a
  `crmdig:D1_Digital_Object`; what it shows is a `crm:E36_Visual_Item` that represents the thing and is
  `la:digitally_shown_by` the file.
- Copyright status is Linked Art's `crm:P104_is_subject_to` a `crm:E30_Right` typed with the rights statement's
  or licence's address, on the work or its visual item and not on the physical thing; `dcterms:rights` and
  `dcterms:license` are written beside it for plain readers.
- A loss is a transfer of custody with no receiver, as Linked Art writes it.
- Membership of a group is `crm:P107i_is_current_or_former_member_of`; where a thing is now is
  `crm:P55_has_current_location`.
- CRMarchaeo's physical relation is spelled `AP11_has_physical_relation_to`, between stratigraphic units; its
  stratigraphic relation `AP13_has_stratigraphic_relation_to` joins genesis events, not units. A deposit is an
  `A2_Stratigraphic_Volume_Unit` and a cut an `A3_Stratigraphic_Interface` (both are `A8`), and a find lies in a
  deposit by `AP21_contains`. CRMarchaeo has no "equal to" between units. The finding's properties are
  `O19_encountered_object` and `O21_encountered_at`, as first written.
- The buildings extension CRMba is not used: its only release is from 2016 and written against a CIDOC-CRM two
  major versions old. A building is an object typed with the Getty AAT concept "building" (aat:300004792), with
  its place, which is what Linked Art does.
- Linked Art has no pattern for a role, an ordered part, a gap in provenance, a name's period, a 3D model or a
  community label. Each of those rows is Fichero's own or CIDOC-CRM's, and says so; the Linked Art profile
  leaves out what it cannot say and the CIDOC-CRM graph keeps it.

**What the review could not check, for the expert to start with:** the exact identifiers of `P82a` and `P82b`
and of the inverse `P46i_forms_part_of` in the 7.1.3 schema file (read only in part; the pinned test will tell);
the domains and ranges marked from a summary and not read word for word (`P9`, `P24`, `P26`, `P27`, `P30`,
`P45`, `P89`, `P130`, `P183`, and CRMarchaeo's `AP11` to `AP21`); that CRMarchaeo 2.1.1 is written against CRMsci
2.0 while this table pins CRMsci 3.2; BIBFRAME, GeoSPARQL and Web Annotation, which were not re-read; and
whether Linked Art readers accept the Fichero-own rows beside theirs.

**Two independent reviews and machine validation before 1.0** (R41, which corrects R33: no human expert is
available; this stands in for the "domain review" of #4826). Two separate AI review sessions, neither shown the
other's findings, each read the mapping against the published standards and record what they found; and the
tests validate every exported fixture against Linked Art's published JSON-LD shapes and the CIDOC-CRM RDFS.
Until both reviews and the validation are recorded in the data file, every export says "mapping reviewed
2026-12-15, awaiting its second review" with its version, and the CIDOC-CRM and Linked Art exports are offered
below the Release tier only (`etp.ld.mapping-is-expert-reviewed-before-1-0`). The same holds for the rows on
community labels. A human expert's reading is still welcome whenever one is found, and is recorded the same way.

**What does not change.** The classes and predicates that ship today stay beside the new ones, so a query that
works now keeps working. The stored type values keep their spelling (`location`, `organization`); what changes
is the label a person reads (place, organisation) and the added CIDOC-CRM class, and Step 4.2's test asks for an
entity by today's class and by the new one.

| Record | RDF | Notes |
|---|---|---|
| Entity | an address under the project's base address (`etp.ld.base-address-is-the-projects`; one id in every part, `profile.ids.one-id-everywhere`, `profile.links.one-link-two-forms`); `rdfs:label` the preferred form; every form `crm:P1_is_identified_by` a `crm:E33_E41_Linguistic_Appellation` (Linked Art's name class, an `E41`) with `crm:P72_has_language` | today: `https://fichero.app/entity/<id>`, `rdfs:label` and a schema.org class |
| Kind: person | `crm:E21_Person` (and `foaf:Person`, `schema:Person`, as today) | |
| Kind: place | `crm:E53_Place` (and `schema:Place`) | |
| Kind: organisation | `crm:E74_Group` (and `schema:Organization`); a member by `crm:P107i_is_current_or_former_member_of` | a lineage or a household is a group with a category |
| Kind: event | `crm:E5_Event`, or the narrower class its kind of event maps to (below) | |
| Kind: document | `crm:E31_Document` | a writing the sources speak of, not a page of the project |
| Kind: object | `crm:E22_Human-Made_Object` | |
| Kind: building | `crm:E22_Human-Made_Object` with `crm:P2_has_type` the Getty AAT concept "building" (aat:300004792) or a narrower one, and `crm:P55_has_current_location` its place | as Linked Art does; the extension CRMba is not used (reviewed 2026-12-15) |
| Kind: land | `crm:E27_Site`, with a `crm:E53_Place` for where it is | |
| Kind: image | `crm:E22_Human-Made_Object` that `crm:P65_shows_visual_item` a `crm:E36_Visual_Item` | |
| Kind: nature | `crm:E20_Biological_Object` (an animal, a plant), `crm:E26_Physical_Feature` (a river, a hill), `crm:E5_Event` (a storm, a flood); chosen by category | |
| Kind: spiritual being | `fichero:SpiritualBeing`, a subclass of `crm:E77_Persistent_Item` | CIDOC-CRM has no class for a saint or a spirit; "Problems", 9 |
| A saint who was a person; a person and their relic | two records and a link (ruled 2026-12-09): `fichero:veneratedAs` from the person to the spiritual being; `fichero:remainsOf` from the relic (an object) to the person | never one record with both lives |
| No kind | `crm:E1_CRM_Entity`, typed by the sources' word | |
| Hybrid | one address with one `rdf:type` per kind | |
| Whose a kind is | the act of typing, a `crm:E17_Type_Assignment` (`crm:P41_classified` the entity, `crm:P42_assigned` the kind), with `crm:P14_carried_out_by` the person, or `prov:wasAssociatedWith` the named method | a proposed kind is not exported |
| Category tree | a `skos:ConceptScheme` per tree; a category a `skos:Concept` (in CIDOC-CRM terms a `crm:E55_Type`); nesting `skos:broader`; a match to the Getty AAT `la:equivalent`, and in the SKOS reference lists also `skos:exactMatch` or `skos:closeMatch` | in the Linked Art profile a scheme is a set and a category its member, as Linked Art writes concept schemes |
| Membership in a category | `crm:P2_has_type` the category; for a category about a person, the statement says whose it is (`prov:wasAttributedTo` the source or the researcher) | only accepted memberships |
| The sources' own word | a `skos:Concept` in the scheme "the sources' words", `skos:prefLabel` as written with its language; tied to the entity inside the statement that uses it (`fichero:sourcesWord` on the statement) | never merged with the historian's category |
| Card field (attribute) | a property under the project's base address (`<base>/field/<name>`), declared with `rdfs:label` and, where one fits, `rdfs:subPropertyOf` a standard one: a measure `crm:P43_has_dimension` (`crm:E54_Dimension`, value and unit), a material `crm:P45_consists_of`, a title `dcterms:title` | a value's source is its statement |
| Mention | an `oa:Annotation`, motivation `oa:identifying`: target the segment (the IIIF canvas and its region, a stretch of a recording, a point on a model), body the entity | |
| Statement (what is said) | as today an `rdf:Statement` (`rdf:subject`, `rdf:predicate`, `rdf:object`) with `fichero:sourceDocument`, `fichero:sourcePageLabel`, `fichero:sourceExcerpt`; added: `prov:wasDerivedFrom` the segment and `prov:wasGeneratedBy` the act below. It is a `prov:Entity` and nothing else | |
| The act of stating it (who says so) | a separate node, a `crm:E13_Attribute_Assignment` that is also a `prov:Activity`: `crm:P140_assigned_attribute_to` the subject, `crm:P141_assigned` the object, `crm:P177_assigned_property_of_type` the predicate; `crm:P16_used_specific_object` the source it was read from; `crm:P14_carried_out_by` the person who made it, and `prov:wasAssociatedWith` the person or the software (provider, model, prompt version; software is not an actor in CIDOC-CRM, so it is named only here); `prov:endedAtTime` when it was made | the date and place of *this* node are when and where the assertion was made, never when the thing happened |
| When and where the thing stated happened | on the **event** the statement states: `crm:P4_has_time-span` a `crm:E52_Time-Span` and `crm:P7_took_place_at`. For a statement that states no event (an attribute, a relation): `fichero:statedDate` a `crm:E52_Time-Span` and `fichero:statedPlace`, on the `rdf:Statement` | qualifiers, never nodes of the graph view (`kg.qualifier.qualifiers-are-not-edges`) |
| A time-span | `crm:P82a_begin_of_the_begin` and `crm:P82b_end_of_the_end`, both `xsd:dateTime` (as Linked Art writes them; a time with no zone is read as UTC); the date as the source writes it, as a name of the time-span (`crm:P1_is_identified_by`, Linked Art's way to give a date for display); the date in EDTF as `fichero:edtf` | a bound the source does not give is absent, never guessed |
| How sure, and its state | `fichero:confidence`, `fichero:curationState`, `fichero:epistemicStatus` (as today) | no standard vocabulary carries these |
| Role in an event | the predicate for that role in the event's class (below). The role's own name where the class has no predicate for it: the property-class pattern of the CIDOC-CRM 7.1.3 PC file (`crm:PC14_carried_out_by` with `crm:P01_has_domain`, `crm:P02_has_range`, `crm:P14.1_in_the_role_of` a type). The source's own word for the role: `fichero:roleAsWritten` on the statement | Linked Art has no role pattern; its profile carries the actor and leaves the role to the statement |
| Agent that is not a person | exported as the source's proposition (the statement), never as `crm:P14_carried_out_by` | R11; "Problems", 9 |
| Relation between entities | a statement whose predicate is the project's relation type, a property under the project's base address (`<base>/relation/<name>`) with `owl:inverseOf` its inverse; kinship also as the matching `schema:` property | |
| An event and the statement that states it | the event `fichero:statedBy` each statement it rests on, so every event opens its page | |
| An earlier version of a statement | each version a `prov:Entity`; `prov:wasRevisionOf` to the one before; `prov:wasGeneratedBy` the act (a model's review, a person's edit, a re-anchoring) with its reason code; the current version alone is the `rdf:Statement`; earlier versions are exported only when asked (#7972) | `etp.statement.every-change-is-a-revision` |
| The words a statement rests on | each span an `oa:Annotation` (motivation `oa:identifying`) whose target has `oa:hasSource` the reading (the transcription and its level, a version that does not change) and two selectors: an `oa:TextPositionSelector` (`oa:start`, `oa:end`, in characters) and an `oa:TextQuoteSelector` (`oa:exact`, `oa:prefix`, `oa:suffix`); the statement `fichero:restsOn` each, with `fichero:spanPart` saying which part it is (subject, role, date, speaker, status, amount) | the text is never altered; `fichero:matchedBy` says exact or by spelling tolerance |
| A voice inside the document (who says so) | the voice's own act of saying: a `crm:E13_Attribute_Assignment` `crm:P14_carried_out_by` the speaker (a person or a group), with `fichero:attributionRole` (asserter, reporter, recorder, editor, translator) and `fichero:order` in the chain; the statement `fichero:saidBy` the speaker as a short path for queries | apart from the row "The act of stating it", which is Fichero's or the historian's act; an unnamed voice ("they say") is an unnamed group |
| How it is said; whether it is denied | `fichero:modality` one of `fichero:stated`, `fichero:reported`, `fichero:hearsay`, `fichero:conditional`, `fichero:intended`, `fichero:obliged`; `fichero:polarity` `fichero:affirmed` or `fichero:denied` | an event is written as a CIDOC-CRM event only for a stated, affirmed statement; any other stays the source's proposition, as R11 does for agency |
| Calendar and precision of a date | on the time-span: `fichero:calendar` a `skos:Concept` (Gregorian, Julian, Hijri, French Republican, regnal, feast), `fichero:datePrecision` (day, month, year, decade, century, range); the original in its own calendar as a second name of the time-span; the document's own date `fichero:recordedDate` on the statement | the bounds stay Gregorian `xsd:dateTime` so one query orders every date |
| An amount or a measure as written | a `crm:E97_Monetary_Amount` (`crm:P90_has_value`, `crm:P180_has_currency` the unit as a concept of the project's unit system) or a `crm:E54_Dimension` (`crm:P90_has_value`, `crm:P91_has_unit`); a compound amount is one such node for the total in the system's smallest unit with `fichero:amountPart` one node per part (value and unit), so 3,051 pesos, 1 real and 25½ maravedís is asked as one sum or by its parts; the words `fichero:amountAsWritten`; `fichero:perUnit` true for a price for each; `fichero:quantity`; a thing's condition in the source's words `fichero:conditionAsWritten`; a failed check `fichero:crossCheck` a node with the check's name and its two values | never converted between systems; a person's price is in no sum |
| What a document says of itself | the source is also a `rico:Record` (a folio or an entry a `rico:RecordPart`): `rico:hasDocumentaryFormType` its genre (a `skos:Concept` of the project's scheme of genres), `rico:hasCreator` who drew it up, its date and `rico:identifier`; a certified or later copy a second `rico:Instantiation` with `rico:isDerivedFromInstantiation` the first and its certifier; beside these, `dcterms:type`, `dcterms:date`, `dcterms:spatial` | RiC-O 1.0, pinned and checked with the other vocabularies (Step 4.1) |
| Proposed, reviewed, confirmed | three `prov:Activity` nodes on the statement's act of stating: extraction, review, a person's decision, each `prov:wasAssociatedWith` its agent; the review's `fichero:reviewVerdict` (keep, fix, reject) and `fichero:reviewReason`; a fixed statement `prov:wasRevisionOf` the proposal | a model's review is never written as a person's |
| A translation of a statement | `fichero:translation` a language-tagged literal on the statement with `prov:wasGeneratedBy` its step | written only when the project asks; never a second statement (`kg.lang.translation-is-a-field-on-the-statement`) |
| The kind of any event | **every event** carries `crm:P2_has_type` its kind, a `skos:Concept` in the project's scheme of event kinds (gift, bequest, sale, pawn), matched to the Getty AAT where it has one | without it a sale and a bequest are the same class and cannot be told apart |
| Event: birth, death | `crm:E67_Birth`, `crm:E69_Death` | |
| Event: sale, gift, bequest (owner changes) | `crm:E8_Acquisition`: `crm:P24_transferred_title_of` the thing, `crm:P23_transferred_title_from`, `crm:P22_transferred_title_to`; a price as `la:Payment` with a `crm:E97_Monetary_Amount` | Linked Art's shape |
| Event: pawn, loan, deposit, return (keeper changes) | `crm:E10_Transfer_of_Custody`: `crm:P30_transferred_custody_of`, `crm:P28_custody_surrendered_by`, `crm:P29_custody_received_by` | |
| Event: move (place changes) | `crm:E9_Move`: `crm:P25_moved`, `crm:P27_moved_from`, `crm:P26_moved_to` | |
| Event: theft, confiscation, loss, finding | `crm:E8_Acquisition` or `crm:E10_Transfer_of_Custody`, told apart by the kind; a loss is a transfer of custody with no receiver (as Linked Art writes it), and `crm:E6_Destruction` only when the source says destroyed | |
| Attestation: valuation, inventory line | a `crm:E13_Attribute_Assignment` assigning a `crm:E97_Monetary_Amount`; it names the holder and changes nothing | never a transaction (R24) |
| Event: made, altered, destroyed; founded, dissolved | `crm:E12_Production`, `crm:E11_Modification`, `crm:E6_Destruction`; `crm:E66_Formation`, `crm:E68_Dissolution` | |
| The provenance chain | a Linked Art provenance activity (`crm:E7_Activity` typed with the AAT concept for provenance) per passage, its parts the events above (`crm:P9_consists_of`), each with `fichero:order` (a whole number) and, between one and the next, `crm:P183_ends_before_the_start_of`; a **gap** is `fichero:ProvenanceGap` (`fichero:gapInChainOf` the thing, `fichero:afterHolder`, `fichero:beforeHolder`, either of which may be absent at an end of the chain) with the time-span between; a **fork** is both events, each with its source | no vocabulary names a gap, and CIDOC-CRM gives parts no order |
| A strand of a life (a line of enquiry) | a `skos:Concept` in the project's scheme of strands; the chain's activity carries `crm:P2_has_type` its strand. Seeded: ownership (its events `crm:E8_Acquisition`), custody (`crm:E10_Transfer_of_Custody`), location (`crm:E9_Move`), use (`crm:E7_Activity` with `crm:P16_used_specific_object` the thing). A strand a project adds: its events are `crm:E7_Activity`, or the class its kinds of event already map to, with `crm:P2_has_type` the kind and `crm:P16_used_specific_object` or `crm:P12_occurred_in_the_presence_of` the thing | R31; an added strand needs no new vocabulary, only its concept |
| The holder and the place now | `crm:P52_has_current_owner`, `crm:P50_has_current_keeper` and `crm:P55_has_current_location`, written **only** from the last link of the strand, and only when that link is a recorded passage | every earlier holder is in the chain, not here |
| Place: geometry over time | `geo:hasGeometry` a geometry with `geo:asWKT`, each with its time-span and its source; `crm:P89_falls_within` a parent | also Linked Places Format, as built |
| Place: names over time | each name a `crm:E33_E41_Linguistic_Appellation`; its period `fichero:usedDuring` a `crm:E52_Time-Span` (neither CIDOC-CRM nor Linked Art gives a name a period; Linked Places calls it `when`) | |
| Authority link | **as ruled (R32):** confirmed, `la:equivalent` the authority's canonical address (the table in `knowledge/authorities.py`), on an entity of any kind and on a category; proposed, never exported. In the SKOS reference lists the place's or person's `skos:Concept` also carries `skos:exactMatch`, where both ends are concepts | no RDF export writes an authority link today, so there is no `owl:sameAs` to keep, and none is written |
| A value from an authority | a statement with `prov:wasDerivedFrom` the authority's address, `prov:generatedAtTime` the fetch, in the imported layer | |
| Track, journey | a `crm:E7_Activity` typed journey whose parts (`crm:P9_consists_of`) are the moves and stops, each with `fichero:order` | |
| Georeferenced map | the IIIF georeference annotation (`source.geo.iiif-georef-out`); a place drawn on it, an `oa:Annotation` on the canvas region | |
| Source (a page, a recording, a map, a model) | as `../export/open-standards-profile.md` writes it: a IIIF canvas, `dcterms:` catalogue fields | |
| A picture, a model or a scan of a thing | the file is a `crmdig:D1_Digital_Object` with `dcterms:format` and `la:access_point`; what it shows is a `crm:E36_Visual_Item` that `crm:P138_represents` the thing and is `la:digitally_shown_by` the file | `P138` starts from a visual item, never from the file |
| 3D model | the row above, and `schema:3DModel` with `schema:encodingFormat` (`model/vnd.usdz+zip`, `model/gltf-binary`) | Linked Art says nothing of 3D |
| Point cloud; reflectance image | the same row, with `dcterms:format`; a mark on a reflectance image adds `fichero:lightDirection` | |
| Find | `crm:E22_Human-Made_Object` or `crm:E20_Biological_Object`; its find number `crm:P1_is_identified_by` a `crm:E42_Identifier`; its context: from a deposit, `crmarchaeo:AP21_contains` (the deposit contains the find); from any context, also `fichero:foundInContext` | `AP21` starts only from a volume unit, so a find recorded against a cut needs Fichero's own property |
| Context; trench; site | a deposit (a layer, a fill) `crmarchaeo:A2_Stratigraphic_Volume_Unit`, a cut or a surface `crmarchaeo:A3_Stratigraphic_Interface`, one of unknown type `crmarchaeo:A8_Stratigraphic_Unit` (the class of both); its number a `crm:E42_Identifier`, its type `crm:P2_has_type`; part of its trench and site by `crm:P46i_forms_part_of`; the excavation a `crmarchaeo:A9_Archaeological_Excavation` that `crmarchaeo:AP3_investigated` the site | |
| The finding of a find | `crmsci:S19_Encounter_Event` with `crmsci:O19_encountered_object` and `crmsci:O21_encountered_at` (CRMsci 3.2) | |
| Stratigraphic relation | properties of Fichero's own: `fichero:above`, `fichero:below`, `fichero:cuts` and `fichero:fills`, each `rdfs:subPropertyOf crmarchaeo:AP11_has_physical_relation_to`; and `fichero:equalTo`, which has no parent | CRMarchaeo types a physical relation only in its logic, which plain RDF cannot say; its `AP13` joins the events that made the units, not the units; it has no "equal to" |
| Work, edition, copy | `bf:Work`, `bf:Instance`, `bf:Item` (`bf:instanceOf`, `bf:itemOf`); the copy also `crm:E22_Human-Made_Object`, with `bf:shelfMark` and `bf:heldBy` | |
| Copyright status (a source or a digital object) | `crm:P104_is_subject_to` a `crm:E30_Right` whose `crm:P2_has_type` is **one** of: one of the twelve RightsStatements.org addresses, or a Creative Commons licence or public-domain mark (Linked Art's pattern); written beside it for plain readers, `dcterms:rights` or `dcterms:license` the same address. A credit line is a text `crm:P67i_is_referred_to_by`, typed aat:300026687 | never both; on the work or its visual item, never on a person, a saint or a chalice |
| The licence of the exported data itself | `dcterms:license` on the export (below), chosen by the person at export | repositories ask for it; usually CC0 |
| Rights holder, custodian, community | `dcterms:rightsHolder`; `fichero:custodian`; `fichero:community` | the holder *now* is the row above |
| Community label or notice | `fichero:communityLabel` (or `fichero:communityNotice`) a node with: the Hub project it belongs to, by that project's identifier at the Hub (`dcterms:isPartOf`); the label's name, its group (provenance, protocol or permission) and the community's own text unchanged; every translation as a language-tagged literal; the addresses of its icon and of its recording; the community (`prov:wasAttributedTo`), or for a notice who placed it; and when it was last read from the Hub (`prov:generatedAtTime`). The same text is also written in `dcterms:rights`, because Local Contexts asks that labels sit in a rights field | Local Contexts publishes no RDF vocabulary and no identifier for one label of one project (read 2026-12-15); these are Fichero's own |
| Sensitivity | `fichero:sensitivity` a `skos:Concept` from the project's scheme of reasons; who decided `prov:wasAttributedTo`; what to show in its place `fichero:showInstead` | carried only in an export that includes the item |
| Restriction, consent | `dcterms:accessRights` (open, or restricted); consent as a `prov:Activity` with who, when and what for; neither says who the named readers are | the names of people who may see are never exported |
| Who or what made anything | `prov:wasAttributedTo` (on a thing made) or `prov:wasAssociatedWith` (on an act) a `prov:Person` or a `prov:SoftwareAgent` (provider, model, prompt version); `prov:wasGeneratedBy` a run | `profile.provenance.prov-o-on-everything` |
| Two statements that disagree | `fichero:contradicts` between the two statements (a link a person or a stated rule made), and the fork of a chain | |
| The export itself | a `void:Dataset`: its base address, the mapping's version and "draft" while unchecked, `dcterms:license`, `dcterms:created`, the project's confidence target (`fichero:confidenceTarget`; a project may lower it, never below 80 in 100: R24), and how many items were withheld under each reason | counts only, no names |
| Matching by letters or by meaning; distance; what may leave | `fichero:textMatch`, `fichero:distanceKm` and `fichero:mayLeave`, answered by Fichero Server's endpoint only, and named as Fichero's own in any query that uses them | not RDF data: query functions |
| What the historian thinks | an interpretation as an `oa:Annotation` with motivation `oa:commenting` on the statement | `kg/hermeneutic-layer.md` |

**Three queries a historian would run** (each ships as an example in the console,
`etp.ld.examples-a-historian-would-run`; each was run with the engine's own query library against a small graph
built from this table). The labels are the fixture's own, in Spanish; a category can also be chosen by its address.

Every object given or left to a confraternity, or to any kind of confraternity beneath it, between 1700 and 1750,
with the page that says so:

```sparql
PREFIX crm: <http://www.cidoc-crm.org/cidoc-crm/>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
PREFIX fichero: <https://fichero.app/ns#>
SELECT ?thing ?thingLabel ?how ?receiverLabel ?begin ?page ?words WHERE {
  ?event a crm:E8_Acquisition ;
         crm:P2_has_type ?kind ;
         crm:P24_transferred_title_of ?thing ;
         crm:P22_transferred_title_to ?receiver ;
         crm:P4_has_time-span ?span ;
         fichero:statedBy ?statement .
  ?kind skos:prefLabel ?how .
  FILTER (?how IN ("donación"@es, "legado"@es))
  ?span crm:P82a_begin_of_the_begin ?begin .
  ?receiver crm:P2_has_type/skos:broader* ?category .
  ?category skos:prefLabel "cofradía"@es .
  ?thing rdfs:label ?thingLabel .
  ?receiver rdfs:label ?receiverLabel .
  ?statement fichero:sourcePageLabel ?page ; fichero:sourceExcerpt ?words .
  FILTER (?begin >= "1700-01-01T00:00:00"^^xsd:dateTime
       && ?begin <  "1751-01-01T00:00:00"^^xsd:dateTime)
} ORDER BY ?begin
```

Every thing in "altar furniture" or any category beneath it, with the word each source uses for it:

```sparql
PREFIX crm: <http://www.cidoc-crm.org/cidoc-crm/>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX fichero: <https://fichero.app/ns#>
SELECT ?thing ?label ?categoryLabel ?sourceWord ?page WHERE {
  ?top skos:prefLabel "ajuar de altar"@es .
  ?category skos:broader* ?top ; skos:prefLabel ?categoryLabel .
  ?thing crm:P2_has_type ?category ; rdfs:label ?label .
  OPTIONAL {
    ?statement rdf:subject ?thing ; fichero:sourcesWord ?word ; fichero:sourcePageLabel ?page .
    ?word skos:prefLabel ?sourceWord .
  }
} ORDER BY ?categoryLabel ?label
```

Where the record is silent: every gap in a chain of holders longer than twenty years, longest first, including a
gap before the first holder the sources name:

```sparql
PREFIX crm: <http://www.cidoc-crm.org/cidoc-crm/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX fichero: <https://fichero.app/ns#>
SELECT ?thing ?label ?lastHolderLabel ?nextHolderLabel ?from ?to ((YEAR(?to) - YEAR(?from)) AS ?years) WHERE {
  ?gap a fichero:ProvenanceGap ;
       fichero:gapInChainOf ?thing ;
       crm:P4_has_time-span ?span .
  ?span crm:P82a_begin_of_the_begin ?from ; crm:P82b_end_of_the_end ?to .
  ?thing rdfs:label ?label .
  OPTIONAL { ?gap fichero:afterHolder ?lastHolder . ?lastHolder rdfs:label ?lastHolderLabel }
  OPTIONAL { ?gap fichero:beforeHolder ?nextHolder . ?nextHolder rdfs:label ?nextHolderLabel }
  FILTER ((YEAR(?to) - YEAR(?from)) > 20)
} ORDER BY DESC(?years)
```

A fourth, federated, is asked only when the person turns the outside source on (`etp.ld.federated-query-is-asked-for`):
the places of the project that Wikidata knows, with Wikidata's coordinates beside the project's own.

### One interface for outside sources

Every outside source is reached through **one authority-source interface** with five operations: *search* (a name,
a kind, a place and a period in; candidates out, ranked by name, type, place and period, each with its evidence), *fetch* (one record by its identifier, as
statements), *reconcile* (many names at once, as a job), *endpoint* (its SPARQL address, if it has one, for a
federated query) and *describe* (its name, licence, the kinds it serves, its rate limit, whether it can be kept
offline). The table of authorities that exists (`knowledge/authorities.py`: seven, with canonical addresses and
the entity types each serves) becomes the registry of that interface; the Wikidata service that exists becomes
its first adapter. Everything a source returns is a proposal or a sourced statement in the imported layer; nothing
from outside overwrites what a page says.

**What goes out is asked for** (R30). A search or a reconcile sends a name, a kind, a place and a period to
someone else's server. A living person, and an item that is restricted or sensitive, is never sent
automatically: a bulk job leaves them out and counts them, and a person may send one by hand from a sheet that
shows exactly what will be sent and to which address.

The order the owner set, with what each is for and what exists:

| Order | Source | Serves | Today |
|---|---|---|---|
| 1 | Wikidata | every kind | identifier and address in the table; look-up, preview and import built; a sheet in the app |
| 2 | FactGrid | people, organisations, places, events of historical projects (a Wikibase, with SPARQL) | nothing |
| 3 | Getty ULAN, TGN, AAT | artists and makers; places; **categories** (the thesaurus of object types, materials and techniques) | TGN's identifier and address only |
| 4 | World Historical Gazetteer | places, with Linked Places in and out | identifier and address; Linked Places written |
| 5 | BNE, BnF, GND | people, organisations, works (the Spanish, French and German national authority files) | nothing |
| 6 | PeriodO | named periods, each with its dates as a source defines them | nothing |
| 7 | Europeana | objects in European collections, with their rights statements | nothing |
| 8 | Nomisma | coins: mints, denominations, rulers | nothing |
| kept | VIAF, Library of Congress, Pleiades, GeoNames | people and works; ancient places; modern places | identifiers and addresses in the table (built); kept, after the owner's eight (R13) |

### Behaviours: linked data

- `etp.ld.mapping-is-expert-reviewed-before-1-0` — **[GAP]** (#7819, #4640; ruled R33; #4826 was closed asking
  for this review) the mapping's data file records who reviewed it and when: the author's review of 2026-12-15
  against the published standards, and then, for the CIDOC-CRM and Linked Art rows and again for the Local
  Contexts rows, two independent AI reviews (two sessions, neither shown the other's findings; R41, no human
  expert being available), each with its findings and what was changed; and the tests validate the exported
  fixtures by machine against Linked Art's JSON-LD shapes and the CIDOC-CRM RDFS. Until the two reviews of each
  and the validation are recorded, every export says "mapping reviewed 2026-12-15, awaiting its second
  review", and the CIDOC-CRM and Linked Art exports and the Hub connection are offered in the Dev, Alpha and
  Beta tiers and not in Release; a test fails a Release build whose data file lacks them. A human expert's
  review, if one is ever had, is recorded beside them. *Use:* a museum that loads the export is not handed a
  mapping nobody has checked twice against its standard.
  *Test:* test_mapping_review_gate.py.
- `etp.ld.mapping-is-one-table` — **[GAP]** (#7819, #4640) the table "Data model as RDF" is one data file in the
  engine, with a row per record type and per field (class or property, vocabulary, whether it is exported); the
  SPARQL graph, every RDF export and the generated reference page read it, and a record type with no row fails a
  test. The classes and predicates that ship today stay. *Use:* a query written against the documented model
  works, and keeps working. *Test:* test_rdf_mapping_table.py.
- `etp.ld.kinds-categories-and-cards-in-the-graph` — **[GAP]** (#7819) the graph says an entity's kinds (one type
  per kind), its accepted categories and their tree, the sources' words, and its card's values, by the mapping;
  a proposed kind or membership is absent. *Test:* test_rdf_kinds_categories_cards.py.
- `etp.ld.statements-carry-their-provenance` — **[PARTIAL]** (#7819, #4640) every statement in the graph carries
  its page, its words, who or what made it and its state. Built: page label, excerpt, document, provider, model,
  the person, confidence and curation state as Fichero's own predicates
  (fichero-server/tests/unit/kg/test_jsonld_export.py). Not built: the segment as an address, PROV-O beside the
  own predicates, the mention as an annotation, the date and place as a time-span and a place. *Test:*
  test_rdf_statement_provenance.py.
- `etp.ld.lives-in-the-graph` — **[GAP]** (#7819) events with their roles, transactions, the chain with its gaps
  and forks, and an entity's track are in the graph by the mapping, each event tied to the statement that states
  it. Waits for `things.chain.computed-from-accepted-transactions`. *Test:* test_rdf_lives.py.
- `etp.ld.everything-is-queryable` — **[GAP]** (#7819) a conformance test loads the worked-example fixtures and
  asks, in SPARQL, for one of every record type in the mapping table (an entity of each kind, a hybrid, a
  category and its parent, a card value, a mention, a statement with its page, an event of each class, a gap, a
  place with a geometry, an authority link, a rights statement, a community label, who made a statement), and
  each is found. A new record type with no query fails it. *Test:* test_everything_is_queryable.py.
- `etp.ld.sparql-graph-is-kept-not-rebuilt` — **[PARTIAL]** (#7819, #6760; ruled R5) the graph a query runs on is
  kept between queries, says its age (`kg.graph.derived-stores-say-their-age`), is brought up to date when names
  and statements change without being rebuilt whole, and on a project of 500,000 statements, on the 8 GB M1 of
  ruling P4, a query starts within the time the ratchet holds (`kg.scale.ratchet-at-project-size`) and the graph
  fits a stated memory budget. Built: the graph is cached per project by the key the network graph uses
  (`_cached_rdf_graph`, `api/routes/kg/sparql.py`, #992). Not built: the age said; an update in place (any write
  rebuilds the whole graph); the measurement and the ratchet case (the network graph built the same way took 20
  seconds and 8.5 GB at that size, #6760, and the mapped graph holds several times more triples); a memory
  budget. The store stays the query library that ships; an embedded store (Oxigraph) is added only if the
  measurement fails, as a dependency the owner approves then (R5). *Test:* test_sparql_graph_is_cached.py,
  a ratchet case in the performance tests.
- `etp.ld.service-is-refused-until-asked-for` — **[GAP]** (#7819; ruled R6) the request check of the SPARQL
  endpoint refuses a query that contains a `SERVICE` clause, in any letter case, with `SILENT`, and inside a
  subquery, before the query reaches the query library, and the refusal says in words that asking another server
  is off. Both doors refuse: the query route and its older twin (`POST /api/kg/sparql`). Today nothing refuses it and the library dials the address named (read 2026-12-15: a `SERVICE` to a
  closed local port raised a connection error, so it had dialled). This is a hole in what ships, not design: it
  is filed as a bug and built first, ahead of every other step. *Test:* test_sparql_service_is_refused.py.
- `etp.ld.base-address-is-the-projects` — **[GAP]** (#7819; ruled R28) every address in exported and published
  data stands under one base address the project sets (its own site, an institution's domain). Where it sets
  none, the default is a stable address scoped to the project under Fichero's own name, never changed once the
  project has exported. The export says which base it used (`void:uriSpace` on the row "The export itself"), and
  changing the base afterwards is an audited action that warns that data already given out points at the old
  one. The address that ships today (`https://fichero.app/entity/<id>`, which is not scoped to a project) stays
  on each entity as `dcterms:identifier`, so earlier exports can be matched. *Use:* another scholar can cite an
  entity of the project, and the citation still resolves on the project's own site. *Test:*
  test_rdf_base_address.py.
- `etp.ld.endpoint-is-not-public` — **[GAP]** (#7819; ruled R27) the SPARQL endpoint answers this Mac, and the
  paired devices and collaborators of the project, each as their role, through the gate for what leaves; a caller
  that is none of these is refused, and no setting serves the endpoint to a published site. *Test:*
  test_sparql_endpoint_callers.py.
- `etp.ld.public-site-gets-a-static-export` — **[GAP]** (#7819; ruled R27) a published site carries the project's
  RDF as files (Turtle and JSON-LD, with the description of "The export itself"), written at publish time through
  the stricter publishing gate, linked from every entity's page; the site has no endpoint and says how the files
  can be loaded into one. *Use:* a reader of the site can take the data and ask their own questions of it.
  *Test:* test_site_static_rdf.py.
- `etp.ld.the-acceptance-walk-is-a-test` — **[GAP]** (#7819) the walk under "Acceptance" (Alpha's paragraph) is one
  click-around test in the app on the four Alpha fixtures, sentence by sentence, and a sentence whose screen is
  not built yet is skipped by name and counted, never passed. *Test:* EntitiesWorkedExamplesUITests.swift.
- `etp.ld.examples-a-historian-would-run` — **[GAP]** (#7819, #7549) the example queries Fichero Server serves
  include the three above and one per worked example, each with a sentence saying what it answers, each run in a
  test against the fixtures; they join the two examples that exist (`kg.sparql.examples-teach-the-shape`).
  *Test:* test_sparql_examples_run.py.
- `etp.ld.export-profiles` — **[GAP]** (#7819, #4640; ruled R4, R24) Export Knowledge Graph offers, for the
  project or a selection: the graph by the mapping (Turtle, JSON-LD, N-Triples, RDF/XML: the four that exist) and
  **tables** (CSV and a workbook: entities with their card columns, statements, events with their roles, chains
  by strand, places), every row with its citation. Every export passes the gate for what leaves, shows first what
  will be withheld and what waits for a decision, writes its audit row, and carries the description of "The
  export itself": the base address, the mapping's version, the licence of the data, the project's confidence
  target and the counts withheld. The schema.org context that ships stays, beside the CIDOC-CRM one. The command
  in the app is `kg.rdf-export-visible` (#4827). *Test:* test_export_profiles.py.
- `etp.ld.linked-art-profile` — **[GAP]** (#7819, #4640; #4826 was closed with "needs the maintainer's domain
  review before anyone implements") **Linked Art** JSON-LD per thing: its record, its events, its chain
  (`things.chain.exported-with-citations`), with what Linked Art cannot say left out and counted (roles, the
  order of parts, gaps, a name's period, labels). Offered below the Release tier until the expert review of
  `etp.ld.mapping-is-expert-reviewed-before-1-0` (R33). *Test:* test_linked_art_profile.py (against Linked Art's
  published schema).
- `etp.ld.import-says-where-it-came-from` — **[GAP]** (#7819, #4755) every fact that comes in from outside (an
  authority, an RDF or JSON-LD file, a library record, a register) is a statement in the imported layer with its
  source's address, the date fetched and the adapter or file it came through, shown wherever the value is shown
  and exported as PROV-O; it is never merged into what the pages say. The layer is
  `kg.enrich.imported-vs-extracted-layers` and the JSON-LD import `kg.jsonld.import`; this line is the rule over
  all of them. *Test:* test_imported_facts_say_their_source.py.
- `etp.authority.one-interface` — **[GAP]** (#7819, #4757) one interface with the five operations above; the
  table of authorities is its registry; the Wikidata service is rebuilt as its first adapter with no change in
  what the enrich sheet does; a source is offered only for the kinds it serves (`kg.enrich.per-type`); Settings
  lists the sources in the owner's order, each with its licence, on or off (`kg.enrich.sources.settings`). An
  adapter is data plus one small module, so a new source is one step. *Test:* test_authority_source_interface.py.
- `etp.authority.nothing-restricted-is-sent-unasked` — **[GAP]** (#7819; ruled R30) every search, fetch and
  reconcile passes the gate for what leaves with the purpose "send to an outside source": a living person
  (`people.privacy.a-person-record-never-leaves-unasked`) and an item that is restricted or sensitive are left
  out of any automatic or bulk look-up and counted in its report ("12 not sent: 9 living, 3 sensitive"); a person
  with the owner's or an editor's role may send one by hand, from a sheet that shows the words that will be sent
  and the address, and that sending is audited. Where nobody is there to ask (a look-up running as a recipe step
  or a scheduled job), the look-up for that item is **held**: it is skipped, the rest of the job goes on, and the
  item is put on the Waiting for You list with what would be sent and where (R40). A viewer sends nothing. *Test:*
  test_outside_lookup_passes_the_gate.py, OutsideLookupSheetTests.swift.
- `etp.authority.factgrid` — **[GAP]** (#7819) FactGrid: search, fetch and reconcile through its Wikibase
  interface, and its SPARQL address for a federated query. *Use:* a historian of early modern Europe finds people
  and offices that Wikidata lacks. *Test:* test_authority_factgrid.py (recorded answers; no network in a test).
- `etp.authority.getty` — **[GAP]** (#7819) the Getty vocabularies: ULAN for makers, TGN for places (its
  identifier exists), and AAT for **categories**, so a category in the project's tree can be matched to an AAT
  concept by a link the person accepts (`la:equivalent`, R32; a looser one `skos:closeMatch`), and a starter tree can be taken
  from a branch of AAT (`proto.taxonomy.starter-trees-are-offered-never-imposed`). *Use:* "candlesticks" in one
  project and in another, or in a museum's data, are known to be the same category. *Test:*
  test_authority_getty.py.
- `etp.authority.whg` — **[GAP]** (#7819, #5123) the World Historical Gazetteer: search and reconcile for places,
  with a period; its Linked Places records fetched as dated names and geometries in the imported layer. The
  identifier, the address and Linked Places out exist. *Test:* test_authority_whg.py.
- `etp.authority.bne` — **[GAP]** (#7819) the Biblioteca Nacional de España's authority file: search and fetch
  for people, organisations and works; a record that names a work feeds `etp.lib.work-edition-copy`. *Test:*
  test_authority_bne.py.
- `etp.authority.bnf` — **[GAP]** (#7819) the Bibliothèque nationale de France's authority file, by the same
  adapter shape. *Test:* test_authority_bnf.py.
- `etp.authority.gnd` — **[GAP]** (#7819) the German national library's Gemeinsame Normdatei, by the same adapter
  shape. *Test:* test_authority_gnd.py.
- `etp.authority.periodo` — **[GAP]** (#7819) PeriodO: a named period with the dates a source gives it, offered
  wherever a date is a period's name, and as the date token of a Graph search. *Test:* test_authority_periodo.py.
- `etp.authority.europeana` — **[GAP]** (#7819) Europeana: objects in European collections, with their rights
  statements carried into the rights record as the provider's claim. *Test:* test_authority_europeana.py.
- `etp.authority.nomisma` — **[GAP]** (#7819) Nomisma: mints, denominations and rulers, for the category "coins".
  *Test:* test_authority_nomisma.py.
- `etp.authority.viaf-and-loc` — **[GAP]** (#7819; ruled R13) VIAF and the Library of Congress, whose identifiers
  and addresses exist in the registry, get search and fetch through the interface, listed after the owner's
  eight. *Test:* test_authority_viaf_and_loc.py.
- `etp.authority.pleiades-and-geonames` — **[GAP]** (#7819; ruled R13) Pleiades (ancient places) and GeoNames
  (modern places), whose identifiers and addresses exist, get search and fetch through the interface, listed
  after the owner's eight; GeoNames' offline copy is `kg/kg-enrichment.md`'s. *Test:*
  test_authority_pleiades_and_geonames.py.
- `etp.ld.federated-query-is-asked-for` — **[GAP]** (#7819; ruled R6; #5547 lists it among later items) a SPARQL
  query may ask an outside endpoint (`SERVICE`) only when that source is on in Settings, only from the owner's or
  an editor's account, and only after the console has shown which address will be asked and what part of the
  query goes there; a query that would send a living person's name, or anything restricted or sensitive, is
  refused with the reason; with the source off the refusal of `etp.ld.service-is-refused-until-asked-for`
  stands. *Use:* "which of my places does Wikidata place elsewhere than my sources do". *Test:*
  test_sparql_federation_is_gated.py.

## Searching the graph

The graph must be easy to search from the search field the app already has, not only from the SPARQL console
(owner, 2026-12-15). Search is owned by `../ui/search.md` (one field, top right; the kinds of search and how they
combine, its section T; the graph scopes, its section D) and `kg/kg-confidence-and-provenance.md` section J
(`kg.search.one-field`, `kg.search.filters-are-the-lens`, `kg.search.what-connects-two-names`). This section adds
what the entity picture needs and goes past what search can answer today. It makes no second field and no second
grammar.

**What exists.** The field is the native toolbar field (`search.native-toolbar-field` [OK]). Ask and Keyword are
rows of the one search button's own menu, the kind menu (`search.one-toolbar-button-with-the-kind-menu`
[PARTIAL], #5024, which replaced the scope bar of `search.ask-keyword-native-scopes`). A question is turned into a search
on Fichero Server (`search.ask.turns-a-question-into-a-search` [PARTIAL]). `people:`, `places:`,
`organizations:` and `events:` before a name find the pages where it is written
(`search.graph.scopes-read-the-record` [OK]). Fichero Server searches names, statements, notes and annotations
(`GET /api/kg/search`), names and statements by meaning, and the path between two names; the app calls none of
these (`kg.search.one-field` [PARTIAL]). A name or a statement is not yet a row of its own
(`search.name-and-statement-hits-are-their-own-rows` [GAP], #4604). Tokens in the field are designed and not built
(`search.filter.tokens-are-one-grammar` [GAP]). Nothing in search knows a kind beyond the first four, a category,
a card value, a transaction, a chain, a gap or a rights label, and no search shows the query it ran.

**The design: three ways of writing one search** (R20). The field's kind menu gains a third row, Graph. Each is a
way of writing the same search (`../ui/search.md` section T: the kinds are parts of one request), and switching
keeps what was written wherever it can be kept.

**One word, two meanings, kept apart.** In `../ui/search.md` section T, "graph" names one of the four *parts* of a
search: what is searched (words, segments, the graph, metadata). Here **Graph** names a *way of writing* a search
and of *listing* its result: tokens in, and entities, statements and events out as rows instead of pages. A Graph
search still carries all four parts in its one request. Where the two could be confused this spec says "a Graph
query" for the way of writing.

| Way | The person writes | What comes back |
|---|---|---|
| **Keyword** | words, with the prefixes that exist | pages, and names, statements, places, things, events and categories **as their own rows**, grouped by kind with a count each |
| **Graph** | tokens in the field, each chosen from what the project holds: a kind, a category (with everything beneath it), a relation and whom it is to, a role, a kind of event, a date range, a place (by name, inside a region, within so many kilometres), a holder, "has a gap", "sources disagree", "at least N", "within N steps" | entities, statements or events as rows, with the columns the tokens name |
| **Ask** | a question in plain language | the search it was turned into, **shown as Graph tokens before it runs** and editable; then the rows, and the answer above them with its pages (`search.ask.answers-with-cited-pages`) |

**Every search has its query, and the query is not what runs.** A search runs on the database, as every search
does, and holds the budgets of `search.kinds.each-holds-its-budget` (a graph part in 0.3 s, a path in 1 s, at
50,000 pages on the 8 GB M1). One function on Fichero Server also compiles the same typed request into SPARQL
over the graph of "Data model as RDF": that query is the search's *equivalent*, for Show Query, for saving and
for export, and a test holds the two to the same rows. Show Query opens it in the SPARQL console, where it can be
edited, saved, rerun and its results exported; a saved search keeps its tokens and its query. Three things SPARQL
cannot say compile to functions of Fichero's own (matching by letters and by meaning, distance, and what may
leave); Show Query marks each such part as Fichero's, and Export offers the search "as a portable query", with
those parts taken out and a comment saying what was taken out (R21; "Problems", 17).

**Questions search cannot answer today**, which way answers each, and the line that makes it possible:

| A historian asks | Today | Way | Line |
|---|---|---|---|
| Things that passed through more than one owner in a decade | no search knows an owner or a count | Graph: kind object · strand ownership · "at least 2 changes" · within 10 years of each other | `etp.search.counts-and-spans` (pairs of events compared, not a count alone); needs `things.chain.computed-from-accepted-transactions` |
| People linked to two places 50 km apart in the same year | no distance, no "same year" | Graph: kind person · two places · "at least 50 km apart" · same year | `etp.search.near-and-far` |
| Statements where sources disagree | a contradiction route exists, with no screen (`ContradictionTriageSheet`, not mounted) | Graph: "sources disagree", narrowed by kind, date or entity | `etp.search.sources-disagree` |
| Everyone within two steps of a person through membership of a confraternity | the neighbourhood walk is by any link, with no type | Graph: from a name · relation "member of" · within 2 steps | `etp.search.within-steps-by-relation`; `kg.query.walks-are-bounded` |
| Things with gaps in their chain of holders | no chain | Graph: kind object · "has a gap" · longer than N years | `etp.search.gaps-in-chains` |
| Every object given to a confraternity between 1700 and 1750, with the page | none | Graph: event "given" · receiver in category "confraternity" · 1700 to 1750 | `etp.search.graph-is-written-with-tokens` |
| All altar furniture, in the sources' own words | none | Keyword in a category, or Graph: category "altar furniture" and beneath | `etp.search.keyword-rows-for-every-kind`, `etp.search.graph-is-written-with-tokens` |
| What connects these two people | a route, no door | Graph: two names · "what connects" | `kg.search.what-connects-two-names` (#5551) |
| Facts of a life that rest on one witness | a route, no screen | Graph: an entity · "backed by one source" | `etp.screen.fact-cross-check`, `etp.search.counts-and-spans` |
| Which finds came from layers below the floor of 1650 | none | Graph: kind object · context "below" a named context | `etp.search.within-steps-by-relation`, `etp.arch.stratigraphy-is-relations` |
| What may I publish about this family | none | Graph: an entity or a category · "may leave: publish" | `etp.search.what-may-leave` (the gate's answer for the asker, not a stored fact); after Alpha's first searches |
| Which women appear as owners of land before 1700 | prefixes find pages, not owners | Ask, shown as: kind person · your category "women" · holder (strand ownership) · of a thing of kind land · before 1700 | `etp.search.ask-shows-its-search-first`; "owner" is read from the chain, not from a role in one statement, so it needs the chain |
| What was done to this altarpiece, and when is nothing recorded | none | Graph: an entity · strand "conservation" · "has a gap" | `etp.life.an-added-strand-is-a-chain-like-any-other`, `etp.search.gaps-in-chains` |

### Behaviours: searching the graph

- `etp.search.three-ways-of-writing-one-search` — **[GAP]** (#7819, #7207; ruled R20) the search button's kind
  menu offers Ask, Keyword and Graph; the first two exist (`search.one-toolbar-button-with-the-kind-menu`). All three produce the one typed
  request of `search.kinds.one-request-carries-every-kind`; switching from Ask or Keyword to Graph shows the
  current search as tokens, and switching back keeps the tokens as narrowings beside the words. The choice is
  kept per window. Menu: Find › Search as Question, as Keywords, as Graph Query, each with a key. a11y:
  `search.kind.graph`, beside the two identifiers the kind menu has. *Use:* a historian starts with a word,
  narrows with a token, and never has to learn a query language to do it. *Test:* SearchKindMenuGraphTests.swift.
- `etp.search.keyword-rows-for-every-kind` — **[GAP]** (#7819, #4604) a keyword search returns, beside pages, a row
  for each matching entity of any kind (a person, a place, a thing, an organisation, an event, a spiritual being,
  one known only by the sources' word), each matching statement, each matching category and each matching card
  value, grouped by kind with a count that narrows when clicked (`search.kinds.facets-count-the-whole-result`); a
  name matches by any form, by the sources' own word for it and by an authority's other names
  (`kg.search.one-field`); every row opens what it names and lists its sources
  (`search.kg.a-hit-lists-every-source`). It extends `search.name-and-statement-hits-are-their-own-rows`, which
  covers names and statements, to every kind. One route, three lines, said once: this line's step extends the
  search route that exists (`GET /api/kg/search`) with the rows for every kind and writes its tests;
  `search.name-and-statement-hits-are-their-own-rows` (#4604, `kg/kg-rendering.md` Step 1.5) draws those rows in
  the app; `kg.search.one-field` (#6770, `kg/kg-confidence-and-provenance.md` Step 4.4) later adds folded names
  and authority names to the same route and only extends the tests. *Use:* typing "blandón" finds the
  candlesticks, not only the pages. *Test:* test_search_rows_for_every_kind.py, SearchEntityRowsTests.swift.
- `etp.search.graph-is-written-with-tokens` — **[GAP]** (#7819, #7207) in Graph, the field holds tokens in the one
  grammar (`search.filter.tokens-are-one-grammar`), each picked from a menu of what the project holds so nothing
  has to be spelled: kind; category, with "and beneath" on by default; relation with its other end; role; kind of
  event with its roles (from, to, the thing, the place); date as a range or a period's name; place by name, inside
  a region, or within a distance; strand, and holder in a strand; the sources' word; rights and sensitivity; who
  or what made it; how sure. A token whose data is not built yet is absent from the menu, not dimmed. Tokens of
  different words must all hold and the same word twice means either
  (`search.filter.combined-and-removable`); the field says in a line beneath what it understood
  (`search.syntax.the-field-says-what-it-understood`); an unknown token is refused in words
  (`search.filter.unknown-key-is-refused`). a11y: `search.token.<key>`, `search.token.menu`. *Test:*
  test_graph_search_tokens.py, GraphSearchTokensTests.swift.
- `etp.search.ask-shows-its-search-first` — **[GAP]** (#7819, #7207) in Ask, a question is turned into Graph tokens
  and words by the model the project chose (`search.ask.uses-the-chosen-text-model`), and the result is shown in
  the field **before anything runs**, with Run and Edit; the model invents no token that is not in the project's
  lists (`search.ask.invents-no-filter`), and what it could not express is said in a line ("not searched: 'poor
  families', which is not one of your categories"). What is sent to the model to turn the question into tokens
  is the question and the project's lists of kinds, categories, relation types and event kinds, and never a
  passage, a name or a card value; the test asserts the request holds nothing else. That holds whether or not
  `source.rights.model-use` is built (it is [GAP] in `../source/rights-and-access.md`, and governs the passages
  the answer is written from, which is that spec's). The answer above the rows cites its pages
  (`search.ask.answers-with-cited-pages`). Built: the question is turned into words and scopes and run at once.
  *Use:* the historian sees what was asked on their behalf and can correct it, which a silent rewrite never
  allows. *Test:* test_ask_compiles_to_tokens.py, AskShowsItsSearchTests.swift.
- `etp.search.compiles-to-sparql-by-one-function` — **[GAP]** (#7819, #7207; ruled R21) one function on Fichero
  Server turns a typed search request into a SPARQL query over the mapped graph, and one read returns it for any
  search. The search itself runs on the database within `search.kinds.each-holds-its-budget`; the compiled query
  is its equivalent, and a test runs every token alone and in pairs both ways on the fixtures (through search,
  and as the compiled query on the endpoint) and the rows are the same. The parts SPARQL cannot say compile to
  Fichero's own functions (`fichero:textMatch`, `fichero:distanceKm`, `fichero:mayLeave`), each named as
  Fichero's own in a comment on its line. *RDF:* this line is what makes every search exportable as a query.
  *Test:* test_search_compiles_to_sparql.py.
- `etp.search.every-search-opens-saves-reruns-and-exports` — **[GAP]** (#7819, #7549, #4114; ruled R21) any search
  has Show Query (the compiled SPARQL, opened in the console, editable there, the parts that are Fichero's own
  marked), Save (a smart folder that keeps the tokens, the question if there was one and the query:
  `search.saved.each-kind-its-own-field`, `kg.sparql.queries-are-kept`), Run Again, and Export Results (CSV, a
  workbook, JSON, the query as a file, and "as a portable query": the same query with Fichero's own functions
  removed and a comment saying what was removed and that the rows may differ), through the one gate for what
  leaves. A query edited in the console that no longer matches tokens is kept as a
  query and says so. a11y: `search.show-query`, `search.export-results`. *Test:* SearchShowQueryTests.swift,
  test_search_export_results.py.
- `etp.search.results-are-rows-that-open` — **[GAP]** (#7819, #7549) the result of a Graph or Ask search is rows in
  the Items list like any other (`search.results-render-as-library-nodes`), with the columns the tokens name
  (the thing, the receiver, the date, the page), each cell opening what it names
  (`kg.sparql.results-open-what-they-name`); the same result can be shown on the map and along time by the views
  that take any set (`explore.place.map-of-any-set`). Empty says which token held nothing. *Test:*
  GraphSearchResultsTests.swift.
- `etp.search.counts-and-spans` — **[GAP]** (#7819) a Graph search can count and bound: "at least N" or "at most
  N" of a role or a relation (owners, sources, places, mentions), optionally "within N years" of each other or
  "in the same year". *Use:* things that changed hands more than once in a decade; facts with one witness.
  *RDF:* a plain count compiles to a grouped query with a `HAVING` clause; "within N years of each other" and
  "in the same year" compile to a join of the events with themselves and a filter on the two dates, which is
  what the database runs too. *Test:* test_search_counts_and_spans.py.
- `etp.search.gaps-in-chains` — **[GAP]** (#7819) "has a gap" finds things whose chain has a gap, in ownership
  unless a strand token says another, optionally longer than N years or inside a date range, and each row gives
  the holders on either side (either may be unknown, at an end of the chain) and the years; "no chain" finds
  things with no transaction at all. A gap drawn on a life page has Search for This
  Gap, which fills the field with the tokens for that thing and those years. Waits for `things.chain.recorded-or-gap`. *Use:* the
  worklist of provenance research, and of restitution research. *RDF:* `fichero:ProvenanceGap`. *Test:*
  test_search_gaps_in_chains.py.
- `etp.search.sources-disagree` — **[GAP]** (#7819, #4828) "sources disagree" finds the statements that contradict
  one another (the links of type contradicts, and the forks of a chain: `things.chain.disagreements-fork`,
  `people.bio.conflicts-side-by-side`), each row both statements with their pages, narrowed by kind, entity, date
  or place; the contradiction analysis that exists on Fichero Server feeds it, and the triage sheet that is
  written and not mounted is replaced by these rows or mounted from them (one decision, on #4828). *RDF:*
  `fichero:contradicts` between two statements. *Test:* test_search_sources_disagree.py.
- `etp.search.within-steps-by-relation` — **[GAP]** (#7819, #5551, #6758) "within N steps" of a named entity
  follows only the relation types and roles the person picks (member of, kin of, witness for, above or below a
  context), up to a stated limit of steps and rows (`kg.query.walks-are-bounded`), and each row says the path
  that reached it, every step a statement with its page. *Use:* everyone tied to a steward through one
  confraternity. *RDF:* compiles to a property path over the chosen predicates. *Test:*
  test_search_within_steps.py.
- `etp.search.near-and-far` — **[GAP]** (#7819) a Graph search can compare places: "within N km of" a place, and
  "at least N km apart" between two places tied to one entity, optionally in the same year; a place with a shape
  is measured from its nearest edge and a place the project cannot locate is left out and counted
  (`explore.place.unplaced-is-counted`). *Use:* people attested in two towns far apart in one year are either
  travellers or two people. *RDF:* compiles to a filter on a distance function Fichero Server's endpoint answers
  (`fichero:distanceKm`, over the `geo:asWKT` geometries), named as Fichero's own. *Test:*
  test_search_near_and_far.py.

- `etp.search.what-may-leave` — **[GAP]** (#7819) a Graph search has a token "may leave" with a purpose (export,
  publish, send to a model, send to an outside source) and a value (yes, no, waits for a decision): it lists the
  entities, statements and sources for which the gate gives that answer to the person asking, each row with the
  reason and where the rule comes from (its own record, the source above it, a label, a living person). It is
  the gate's answer at the moment of asking, not a stored fact, so it compiles to `fichero:mayLeave` and is left
  out of a portable query. Waits for `etp.rights.one-gate-for-everything-that-leaves`. *Use:* "what may I
  publish about this family", and the worklist of what still waits for a decision before an export. *Test:*
  test_search_what_may_leave.py.

The same search through MCP and the command line is `search.doors.same-result-through-every-door`'s; a search is
filtered for the caller as every read is (`search.acl.every-search-route-filters`).

## Rights and permissions of cultural property

**Prior art.** RightsStatements.org (twelve statements about the copyright status of a digital object, each an
address: in copyright, no copyright, and the unclear cases between; they are not for works under an open licence,
which carry the licence instead). Creative Commons licences and the public domain marks. The CARE principles for
Indigenous data governance (collective benefit, authority to control, responsibility, ethics), beside FAIR. Local
Contexts: the Traditional Knowledge and Biocultural labels a community applies to its own material, and the
notices an institution or a researcher places while that conversation has not happened; the labels are the
community's, made and changed by it through the Local Contexts Hub, and a label's text may have translations and
a recording. Many labels ask for something other than restriction (attribution, a named use, a provenance to be
kept). Museum practice for sacred, secret and sensitive material, and for human remains: shown by decision. We
adopt all of these as published, and invent no label.

**Reviewed 2026-12-15 (R33)** against Local Contexts' own pages on the Labels, the Notices and the Hub's API
(version 2, the default since February 2025). What the review found and this section now says:

- **Labels are the community's; Notices are for institutions and researchers.** Labels come in three groups:
  **provenance** (TK Attribution, Clan, Family, Multiple Communities, Community Voice, Creative; BC Provenance,
  Multiple Communities, Clan), **protocol** (TK Verified, Non-Verified, Seasonal, Women General, Men General,
  Women Restricted, Men Restricted, Culturally Sensitive, Secret/Sacred; BC Consent Verified, Consent
  Non-Verified) and **permission** (TK Open to Commercialization, Non-Commercial, Community Use Only, Outreach,
  Open to Collaboration; BC Research Use, Open to Collaboration, Open to Commercialization, Outreach,
  Non-Commercial). Protocol labels "outline traditional protocols associated with access to this material".
  Notices come in three groups too: engagement (Open to Collaborate), disclosure (Attribution Incomplete, TK
  Notice, BC Notice) and collections care (Authorization, Belonging, Caring, Gender Aware, Leave Undisturbed,
  Safety, Viewing, Withholding).
- **A label informs.** Local Contexts calls the Labels "an educative and informational strategy"; nothing it
  publishes makes one a legal instrument. This is R26.
- **Showing one.** "The icons for the Labels cannot be changed"; a label's title and the community's customised
  description "should always be easily accessible"; for a notice "the title, icon, and text must all be
  displayed". Labels "should be incorporated into a rights management or similar field". A community may
  translate a title and embed a recording in it.
- **The Hub's API.** A key from a Hub account is needed for everything, public projects included. Keys are held
  by confirmed communities, subscribed institutions, subscribed researchers and certified integration partners,
  so the historian's own researcher account can hold the key, not only a community's or an institution's. One
  project is read by its identifier, several at once, and a third call says which have changed since a date. A
  project set to private at the Hub is not served at all. There is a sandbox with the same calls.
- **Keeping up.** Changes at the Hub are served at once, and "regular updates should be scheduled or manually
  run periodically"; Local Contexts suggests the small hours, Pacific time.

**What the review could not check, for the expert to start with:** the names of the fields the API returns (the
page that lists them refused the request; Step 2.9 reads them from the API itself); the name of the header the
key travels in; any rate limit; whether a community can withdraw a label and how the API shows it; the
address form of a Hub project's public page; and the "TK and BC Labels usage and style guide", a PDF this
review did not read. **Two independent AI reviews read this section before 1.0** (R41, in place of a person who works with Local Contexts, none being available)
(`etp.ld.mapping-is-expert-reviewed-before-1-0`).

**What exists.** `../source/rights-and-access.md` owns the rights and consent record and its enforcement, and its
engine half is built in part: a record on a project, a source or a segment, with holders, consent, conditions,
open labels, a restriction that names who may see, and model use; passed down and only tightened
(`source.rights.tighten-only`); and, in part, enforced by the one permission check on reads, so an entity or a
statement resting only on a page a caller may not read is hidden from them and counted as withheld
(`source.rights.one-check`, `source.rights.record` and
`source.rights.claims-with-only-denied-evidence-are-hidden` are [PARTIAL]). Not built there:
`source.rights.exports-leave-out`, `source.rights.model-use` and `source.rights.restricted-is-said` ([GAP]). The
export gate is designed once, in the record stream (`profile.private-never-leaves`), and living people are held
back (`people.privacy.*`, `site.living-withheld`). No screen shows or sets any of it.

**What is missing for cultural property**, and what this section adds: a record on a **thing** (an entity), not
only on the page that pictures it; a rule for a **statement**; the shared **vocabularies** as typed values; the
community's **labels**, read from the Hub; **sensitivity** as something a person sets and that makes Fichero ask
before an item leaves; one **gate** that every way out passes through; and an **audit** of what left.

**Three words, kept apart** (R8 with R26):

| Word | Who sets it | What it does |
|---|---|---|
| **Restricted** | a person, in a rights record | names who may see; everyone else is refused, in the app and on every way out |
| **Sensitive** | a person; or a default (human remains, anything a community label covers, the kinds and categories a project adds) | before the item leaves the project, Fichero **asks a person**: include it, leave it out, or show something in its place. With nobody there to ask, the item is **held** and listed under Waiting for You (R40). Inside the project nothing is hidden |
| **Labelled** | the community, through the Hub | **informs**: the label is shown with the item and travels with it. It never refuses anything by itself; being labelled makes an item sensitive by default, and so asked about |

**Rights are enforced inside Alpha** (R25). Sensitivity, the gate at export, publishing and the API, and the audit
row are built before any export step of this spec, and the Rights section of the Inspector is not shipped before
the gate that makes it true (Alpha order).

- `etp.rights.on-an-entity` — **[GAP]** (#7819, #4953) a rights record can be attached to an entity, with the
  fields that are about a thing: its holder, its custodian, its community, its labels, a restriction naming who
  may see, its sensitivity and consent, by the same audited, undoable actions as on a source (`rights.set`,
  `rights.withdraw`). A copyright statement or a licence is not among them: those are about a digital object and
  stay on sources and segments. The record covers the entity's own record, card, life and every picture, model or
  scan linked as the thing itself; it passes down to the entity's parts and only tightens. Built for a library,
  a source and a segment only. *Use:* a sacred object is restricted as a thing, wherever it is mentioned, not
  page by page. *RDF:* the rights rows of the mapping, on the entity's address. *Test:*
  test_rights_on_an_entity.py.
- `etp.rights.a-statement-follows-its-evidence-and-its-entities` — **[GAP]** (#7819, #5182) a statement may leave
  (an export, a site, a query's answer) only if every source it rests on may, and every entity it names may; it
  may also carry a record of its own that tightens further. The first half is built for reads, in part
  (`source.rights.claims-with-only-denied-evidence-are-hidden`); the entity half and a record on a statement are
  not. *Test:* test_statement_rights_are_derived.py.
- `etp.rights.statements-and-licences-from-the-vocabularies` — **[GAP]** (#7819) a rights record on a source or a
  segment has **one** copyright-status field beside its free conditions: either a rights statement, one of the
  twelve of RightsStatements.org, or a licence or public-domain mark of Creative Commons; never both, and a
  change that would leave both is refused in words. It is stored as its address and shown by its own name and
  icon; an imported value (a IIIF manifest's rights, a Europeana record's) fills it as the provider's claim,
  marked as theirs. A value outside the lists is kept as text and is not a rights statement. Separately, an
  export of the project's own data names the licence of that data, chosen by the person at export (CC0 is
  offered first, and nothing is chosen for them). *Use:* a reader of the export knows what they may do, in
  terms their repository already uses. *Test:* test_rights_vocabularies.py.
- `etp.rights.hub-connection-reads-the-projects-labels` — **[GAP]** (#7819, #4953; ruled R7) Settings ›
  Knowledge › Local Contexts connects the project to one or more projects on the Local Contexts Hub, each by its
  identifier there, with a key from a Hub account: the community's, the institution's, or the historian's own
  researcher account. The key is kept in the Keychain of this Mac, never in the project's files, an export or a
  log. Connected, Fichero reads each Hub project through the Hub's API (version 2) and keeps, for each label and
  notice, what the Hub returns: its name, its group, the community's own text, every translation, the addresses
  of its icon and of its recording where it has one, the community it is from or who placed it. It offers
  exactly those for attaching; a label is never typed, composed or pasted in by hand. Reading is a call to the
  Hub: only the owner or an editor makes it, the sheet shows the address first, and nothing of the project is
  sent. Without a connection the Rights section says "Connect to the Local Contexts Hub to use a community's
  labels". Offline, the labels last read are used and the date they were read is shown. Empty: "This Hub project
  has no labels yet." A project the Hub does not serve (it is private there, or the key may not read it) says
  so in the Hub's words, with Try Again. Development and tests use the Hub's sandbox and recorded answers. a11y: `settings.localcontexts.connect`,
  `settings.localcontexts.project`, `settings.localcontexts.refresh`. *Use:* a community that has made its
  labels sees them, unaltered, on its material in the historian's project. *Test:* test_hub_connection.py
  (recorded answers; no network in a test), LocalContextsSettingsTests.swift.
- `etp.rights.community-labels-are-carried-never-invented` — **[GAP]** (#7819, #4953; ruled R26) a label or a
  notice read from the Hub is attached to a source, a segment, an entity or a statement by a person, and from
  then on is shown with the community's own name, text and icon, unchanged and untranslated by Fichero, wherever
  the item is shown, exported or published; its translations travel whole. Where there is room for the icon
  only, its title and text are one click away; a notice always shows its title, icon and text together. In an
  export a label sits in the rights field of its item as well as in its own record, as Local Contexts asks. **A label informs.** It refuses
  nothing and hides nothing by itself; what the historian does about it is the historian's decision, recorded.
  An item a label covers is sensitive by default (`etp.rights.sensitive-by-default-asks-first`). A notice says
  who placed it (an institution or a researcher) and is never shown as a community's label. A project's own
  labels are kept apart and named as the project's (`source.rights.record`'s open labels). *Use:* a community's
  terms travel with its material. *Test:* test_community_labels_are_carried.py.
- `etp.rights.labels-refresh-and-say-who-decided` — **[GAP]** (#7819; CARE's "authority to control") the labels
  read from the Hub are read again on request, before every publish, and once a day while the project is open
  and online, by the Hub's call that says which projects changed since a date; a label whose text changed, or that the
  community has withdrawn, is listed for the historian with what changed, and nothing is removed or altered
  silently: a withdrawn label stays on the item marked "withdrawn by the community" with the date, until a person
  acts. The project records, for a community, who speaks for it in this project (a name, a role and how they
  were consulted, kept private to the project and never exported unless that person asks). A sensitivity mark
  whose reason is "at the community's request" must name who decided and when; the other reasons may. *Test:*
  test_labels_refresh.py, test_who_decided_is_required.py.
- `etp.rights.sensitivity-is-set-by-a-person` — **[GAP]** (#7819; ruled R25) an item (a source, a segment, an
  entity, a statement) can be marked sensitive with a reason from a short list a project may extend (sacred or
  ceremonial; secret; human remains; a living or recently dead person; a location to be protected; at the
  community's request), with who decided and when, and with what to show in its place when it does leave
  (nothing; that something is withheld; a description without its image; a place blurred to a region). Where the
  choice is "nothing", neither the item nor a count of it is shown to anyone who may not know it exists. No
  model sets or proposes a mark. *Use:* a find spot of a burial is published as "this valley", not as a point.
  *Test:* test_sensitivity_marks.py.
- `etp.rights.sensitive-by-default-asks-first` — **[GAP]** (#7819; ruled R8, R25, R26) with no mark from a person,
  these are sensitive by default: human remains (a find or a relic in a category of human remains, and its find
  spot), and any item a community label covers; a project adds kinds and categories of its own (spiritual
  beings, images, a category it names). Sensitive means **asks first**: an export, a publish or a hand-made
  look-up that would carry such an item shows a sheet listing them, by reason, and a person decides for each, or
  for all of one reason: include, leave out, or show in its place. The decision is recorded (who, when, for
  which purpose) and stands until the item, its label or the purpose changes. In the sheet, items under a
  protocol label are listed first, with the label's own text. Where no person is there to ask (a scheduled
  export, a look-up running in a job, a call through MCP, the command line or the SPARQL endpoint), the item is
  **held** (R40): it is skipped, the rest of the work goes on, and the item is put on the project's **Waiting
  for You** list with the purpose, where it would have gone and when it was held. A person opens the list
  (Knowledge › Waiting for You…; a count beside the Entities row while it is not empty), decides each item or
  all of one reason, and may then run the held part again. A held item is a question not yet answered, never a
  refusal made by a label. Inside the project nothing is hidden from its own people. *Test:* test_sensitive_by_default_asks_first.py, SensitiveAsksFirstSheetTests.swift.
- `etp.rights.one-gate-for-everything-that-leaves` — **[GAP]** (#7819, #4953; ruled R25) one function decides what
  may leave, for one caller and one purpose (read, export, publish, answer the API, train, send to a model, send
  to an outside source), and answers yes, no, or "ask" with the reason and where the rule comes from. It is the
  exporter's one filter (`source.format.rights-filtered-once`, `source.rights.exports-leave-out`), and this line
  puts it behind the knowledge ways out that exist: the RDF export route, the SPARQL endpoint, and the table
  exports. Publishing is stricter than exporting: it leaves out everything restricted, and everything sensitive
  that no person has decided to include, whoever asks. A new way out that does not call it fails a guard, as a
  new knowledge route does today
  (`test_a_new_knowledge_route_must_filter_its_rows_or_refuse_a_caller_with_a_deny`). *Test:*
  test_one_gate_for_what_leaves.py.
- `etp.rights.the-gate-is-behind-every-other-door` — **[GAP]** (#7819, #4953) the same function answers the IIIF
  routes, the published site, MCP tools, the command line, the passages and names Ask sends to a model
  (`source.rights.model-use` is the segment's rule; this is the entity's and the statement's), every outside
  look-up (`etp.authority.nothing-restricted-is-sent-unasked`) and a federated query; each is named in the
  guard's list of ways out, and the guard fails for a way out that is not on the list. *Test:*
  test_every_door_calls_the_gate.py.
- `etp.rights.every-release-is-audited` — **[GAP]** (#7819; ruled R3) every export and every publish writes one
  audit row: who, when, the scope asked for, the format, where it went (a folder, a remote), how many items left
  and how many were withheld or waiting under each reason; it holds no content and no names. A deliberate
  inclusion of sensitive or restricted material is its own audited act (`source.rights.exports-leave-out`). The
  rows are read in the app from the export sheet's "Earlier Exports…". This reverses, for exports, the ruling of
  2026-09-19 that Fichero keeps no list of what was exported ("Problems", 5). *Use:* when consent is withdrawn,
  the historian can see where the material went. *Test:* test_release_audit.py.
- `etp.rights.seen-and-set-in-the-app` — **[GAP]** (#7819, #4953) the Inspector has a Rights section for a source,
  a segment, an entity and a statement: the effective record (what applies here and from where above it came),
  the copyright status (on a source or a segment), the labels with their icons and their text, the holder, the
  custodian, the community, consent, sensitivity with its reason and who decided, and who may see; owners and
  editors set and withdraw them there and from Knowledge › Rights…; a restricted item says it is restricted and
  why wherever it would appear (`source.rights.restricted-is-said`); the export sheet and the publish sheet show,
  before anything is written, how many items will be withheld under each reason and how many wait for a
  decision, and open the sheet of `etp.rights.sensitive-by-default-asks-first`. The **Waiting for You** list
  shows what was held while nobody was there (R40): each item, the reason, the purpose and the date, with
  Include, Leave Out, Show in Its Place, and Run Again for the held part; empty, it says "Nothing is waiting
  for you." a11y: `kg.waiting-for-you`, `kg.waiting-for-you.row.<id>`, `inspector.rights`,
  `inspector.rights.status`, `inspector.rights.label.<id>`, `inspector.rights.sensitivity`,
  `export.withheld-report`, `export.asks-first`, `export.earlier-exports`. *Test:* RightsInspectorTests.swift,
  test_rights_api_refuses.py.

Redaction, purge on withdrawal of consent, and whether a segment may be sent to a model stay
`../source/rights-and-access.md`'s lines, unchanged (`source.rights.redact`, `source.rights.purge*`,
`source.rights.model-use`).

## Screens for everything

The rule (owner, 2026-12-14 and 2026-12-15; #7758, #7820): a capability is not done until a person can reach it
in the app. A step that adds a route adds its screen in the same step or names the later step that does, and the
guard of #7820 holds the rest. The homes exist and no new window is made for entities (owner, 2026-12-09): the
**Entities table** and the sidebar's Entities row; the **Inspector**; the **Reader**, for a life page; the **map
views**; the **graph**; the **SPARQL console**; **Settings**; **File › Import and Export**.

Every capability of this picture, the home it takes and the line that owns the screen. "Audit" is the audit of
2026-12-15 (built in the engine with no screen; branch `integration` at `43578faab`).

| Capability | Fichero Server today | Screen today | Home | Line that owns the screen |
|---|---|---|---|---|
| Kinds on an entity, in whose words; Change Kind | one type | the Type column; change one type | card head, Inspector, context menu | `ontology.shown.kinds-on-the-entity`, `ontology.edit.kind-of-an-entity-with-undo` (#7379) |
| The project's types and category trees, edited | routes built | none (audit: not called) | Entities table grouped by kind | `ontology.edit.types-in-the-table` (#7380), `proto.taxonomy.browser-is-a-table-with-counts` |
| Statement kinds and certainty levels, edited | 8 routes built | none (audit: no spec line) | the same table | `etp.screen.statement-kinds-and-certainty` |
| Strands of a life, added and renamed | not built | none | the same table, a group "Strands"; the life page's strand menu | `etp.screen.strands-are-added-and-renamed` |
| The card of an entity | not built | none | Inspector, head of the life page | `kg.card.shown-and-edited-where-the-entity-is` |
| The full entity page (history, notes, sources by group) | built | `EntityDetailView` written, not mounted | Reader | `etp.screen.written-views-are-mounted` |
| Other names of an entity | 3 routes built | none | Inspector | `kg.entity.alias-editing` (#4828) |
| Same-entity review pairs | 6 routes built | none | review surface | `people.bench.decide-by-key` (#7012), `people.record.link-is-a-proposal-with-reasons` (#7003) |
| Statement review queues | built | `ClaimReviewQueueSheet` written, not mounted | review surface | `kg.claim.review-queue` (#372) |
| Suggested links and facts | 14 routes built | `HeuristicReviewSheet` written, not mounted | Inspector "Suggested" | now, on what is built: `etp.screen.suggested-shows-what-is-built` (R39); later, fed by the predictor: `kg.predict.inspector-suggested-section` (#7369) |
| The life page and its paragraph | biography and paragraph routes built | none | Reader | `people.bio.is-a-reader-rendition` (#7008), `kg/kg-paragraph-realisation.md` (the Reader draws it, #4838; it says who says so, #7822) |
| Transactions and the chain | not built | none | life page | `things.chain.shown-on-the-life-page` (#7384) |
| How many sources back a fact | 3 routes built | none (audit: no spec line) | Inspector, on a statement; a column | `etp.screen.fact-cross-check` |
| Links between statements (supports, contradicts) | 6 routes built | a link can be made, not listed or removed | Inspector, on a statement | `etp.screen.statement-links` |
| Standing curation rules | 8 routes built, 6 unreached | made in bulk, never seen | Settings › Knowledge | `etp.screen.curation-rules-list` |
| Undo a statement merge; find duplicates in bulk | 3 routes built (audit: 2 unreached, 1 with no client) | none | Inspector, on a merged statement; Entities table and statements table | `etp.screen.statement-unmerge-and-bulk-duplicates` |
| Include or leave out an item from a project's graph | 2 routes built, unreached | none | the tables' context menu and a column; the Inspector | `etp.screen.inclusion-in-a-projects-graph` |
| Comments on names and statements | 1 route built (the read), no client, no spec | none | the Inspector, on a name and on a statement | `etp.screen.comments-on-names-and-statements` |
| Names across scripts and languages (detect, transliterate, normalise, search) | 6 routes built, unreached | none | Search; the Inspector's other names | `../source/languages-scripts-signs.md` (#4939) owns the scripts; `kg.search.one-field` (#6770) owns folded names in search. Named here so the guard's baseline has an owner for the row; no line of this spec |
| Interpretive frameworks, patterns and the reading circle | 16 routes built, no client | interpretations written, frameworks listed | the hermeneutic child's | `hermeneutic.pattern-and-circle-state-have-no-app-surface` (#4692, #7024) |
| The second SPARQL door (`POST /api/kg/sparql`, an older twin of the query route) | built, unreached by the app | the console uses the query route | Settings › Knowledge, "SPARQL endpoint": both addresses shown; the API reference | `etp.screen.second-sparql-door-is-a-documented-alias` |
| Statements grouped by who says them; two speakers compared | views written (`SpeakerComparisonView`, `SpeakerGroupView`: "groups claims by speaker"), not mounted | none | the statements table (Group by Speaker); an entity's page | `etp.screen.statements-by-speaker` (#4828 names speaker comparison) |
| Things held while nobody was there to ask | not built | none | Knowledge › Waiting for You… | `etp.rights.seen-and-set-in-the-app`, `etp.rights.sensitive-by-default-asks-first` |
| Top names, documents of a name, what it appears with | 5 routes built | `EntityDigestView` written, not mounted | Entities table, Inspector | `etp.screen.entity-browsing-aids` |
| One search across names and statements | 3 routes built | none | Search | `search.name-and-statement-hits-are-their-own-rows` (#4604; `kg/kg-rendering.md` Step 1.5) |
| Network measures; the whole-project graph | 10 routes and a page built | neighbourhood and Find Path only | graph | `explore/networks.md` (#5551); `etp.screen.whole-project-graph` |
| Link to an authority, refresh, on or off | 4 routes built | `EntityAuthorityLinkSheet` written, not mounted | Inspector; Settings | `kg.entity.authority-link-create` (#4828), `etp.authority.one-interface` |
| Look-ups in bulk | not built | none | Entities table, review list | `kg.enrich.bulk-review` (#3528) |
| A place as of a date; Linked Places | built | none | place card; File › Export | `etp.place.as-of-and-linked-places-have-a-door` |
| Places, tracks and journeys on a map | places drawn | `KGMapView`, `KGScopeMapView`, `DatasetMapView` | map views | `explore/place.md`, `etp.place.track-drawn-on-either-map` |
| Georeferencing a map; the overlay | engine partly built | none | map surface | `source.geo.control-points-placed-on-scan-and-ground`, `source.geo.overlay-drawn-over-the-contemporary-map` |
| The gazetteer and the name list | partly | the Entities table | the same table, filtered | `gazetteer.*`, `names.*` |
| A SPARQL query | built | the console | SPARQL console | `kg.sparql.*` (#7549) |
| Searching the graph from the search field: keywords, a question, a query built with tokens | names, statements and paths searched by routes the app does not call | Ask and Keyword find pages | the search field | `etp.search.*`, `../ui/search.md` |
| Statements where sources disagree | built | `ContradictionTriageSheet` written, not mounted | search rows | `etp.search.sources-disagree` |
| Export the graph | built | none | File › Export | `kg.rdf-export-visible` (#4827), `etp.ld.export-profiles` |
| Rights, labels, sensitivity | record built; enforcement built for reads only | none | Inspector; export and publish sheets; Settings › Knowledge › Local Contexts | `etp.rights.seen-and-set-in-the-app`, `etp.rights.hub-connection-reads-the-projects-labels` |
| The stratigraphic matrix, drawn and edited | not built | none | Reader | `etp.arch.matrix-is-drawn-from-the-relations`, `etp.arch.matrix-is-edited-where-it-is-drawn` |
| A point cloud; a reflectance image | not built | none | Preview | `etp.model3d.point-cloud-viewer`, `etp.model3d.rti-relight-viewer` |
| How often each model's names were right | function built, no route | none | Models window | #7758 (`kg/kg-confidence-and-provenance.md`, section K) |
| A 3D model; a find and its context; a library record | not built | none | Preview; entity page; File › Import | `etp.model3d.viewer`, `etp.arch.seen-in-the-app`, `etp.lib.seen-in-the-app` |
| Rebuild the graph; time periods on statements | built | none | Knowledge menu | `etp.screen.rebuild-graph-is-a-command`, `etp.screen.time-period-stamp-is-retired` (R17); `search.doors.routes-nobody-calls-are-wired-or-gone` (#2571) |

Two tags in `kg/kg-tables.md` are out of date by the audit: `EntitySplitSheet` and `WikidataEnrichmentSheet` are
presented from the Entities table today (`Views/Library/ViewModes/Table/EntitiesLibraryContent.swift`). That
spec's lane corrects them; nothing here re-specifies split or the enrich sheet.

### Behaviours: screens

- `etp.screen.every-capability-has-a-screen` — **[GAP]** (#7820, #7758) every row of the table above has a screen
  a person can reach, and the guard of #7820 (a script #7820 writes, named there)
  holds it: a route under the entity, statement, knowledge-graph, rights and place families is called by Swift
  code a view reaches, or is marked internal, or sits in the shrink-only baseline seeded from the audit. This
  line is met when that baseline has no row from those families; the rows whose owner is another spec (names
  across scripts, the interpretive frameworks) leave the baseline by that spec's steps, and this line waits for
  them. *Test:* the guard's own self-test;
  EntitiesScreensReachabilityTests.swift (each home opens from the app's entry points).
- `etp.screen.written-views-are-mounted` — **[GAP]** (#7819, #4828) the entity views that are written and that
  nothing opens are mounted in their homes or deleted, each by a decision recorded on #4828: `EntityDetailView`
  with `EntityNotesSection` and `EntitySourceGroupsView` (the entity page, in the Reader), `EntityKindChartView`
  (a summary above the Entities table grouped by kind), `EntityDigestView`, `EntityKindBlock`. A view that is
  mounted reads through the generated client. `SpeakerComparisonView` and `SpeakerGroupView` are mounted by
  `etp.screen.statements-by-speaker`, and `HeuristicReviewSheet`'s content by
  `etp.screen.suggested-shows-what-is-built`. *Test:* EntitiesScreensReachabilityTests.swift.
- `etp.screen.statement-kinds-and-certainty` — **[GAP]** (#7819, #7380) the project's list of statement kinds and
  its list of certainty levels are read and edited (add, rename, retire) as two more groups of the Entities
  table grouped by kind, under "Your types", by the commands and rules of `ontology.edit.types-in-the-table`;
  the routes exist (`/api/registries/claim-kinds` and `/api/registries/epistemic-statuses`) and the app calls none. *Use:* a
  project that distinguishes "sworn testimony" from "hearsay" can say so and count by it. *RDF:* each list a
  `skos:ConceptScheme`. *Test:* OntologyTableEditTests.swift.
- `etp.screen.fact-cross-check` — **[GAP]** (#7819) a statement's row and the Inspector show how many independent
  sources back it and which rest on one, opening those sources; the entity's page has the same count per fact and
  a Recount command; the routes exist (`routes/kg/triangulation.py`,
  fichero-server/tests/unit/kg/test_triangulation.py). Independence is the engine's stated rule, shown in the
  help of the column. *Use:* which facts of a life rest on a single witness. *RDF:* the count is derived and not
  exported; the statements and their sources are. *Test:* FactCrossCheckTests.swift.
- `etp.screen.statement-links` — **[GAP]** (#7819, #4828) the Inspector lists a statement's links to other
  statements (supports, contradicts, the same event), each opening the other statement, with Edit and Remove as
  audited, undoable actions; the routes exist (`routes/claim/links.py`). *RDF:* a link is a statement about two
  statements, with its type as the predicate. *Test:* StatementLinksInspectorTests.swift.
- `etp.screen.curation-rules-list` — **[GAP]** (#7819, #4828) Settings › Knowledge lists the standing rules that
  bulk decisions made ("always hide this name"), each with who made it and when, and Delete with undo; the routes
  exist (`routes/kg/curation_rules.py`: eight, of which the app reaches the two batch ones). *Use:* a rule made by mistake six months ago can be found and removed.
  *Test:* CurationRulesListTests.swift.
- `etp.screen.entity-browsing-aids` — **[GAP]** (#7819, #5032) the Entities table has a Mentions column that
  sorts (the most-named first), and the Inspector of an entity lists the documents it is in and what it is named
  beside, each opening; the routes exist (`GET /api/entities/top`, `/{id}/documents`, `/{id}/co-occurrence`).
  *Test:* EntityBrowsingAidsTests.swift.
- `etp.screen.whole-project-graph` — **[GAP]** (#7819, #5551; ruled R17) the graph view has a scope of "the whole
  project", opening the page that exists (`GET /view/kg/global`, whose address `DocumentKGWebPane+Route.swift`
  already builds), with the kinds control and the limits of `kg.query.walks-are-bounded`; a project too large to
  draw whole says so and offers the most-connected part. a11y: `kg.graph.scope.project`. *Test:*
  WholeProjectGraphScopeTests.swift.
- `etp.screen.rebuild-graph-is-a-command` — **[GAP]** (#7819, #2571; ruled R17) Knowledge › Rebuild Graph runs
  the rebuild that exists as a job in Activity with progress and Stop, says when it last ran, and is offered
  where a derived store says it is stale. *Test:* RebuildGraphCommandTests.swift.
- `etp.screen.time-period-stamp-is-retired` — **[GAP]** (#7819; ruled R17) the route that stamps statements with
  a time period, which gives no reason for the period it writes, is removed once
  `kg.predict.date-interval-shown-with-reasons` (`kg/kg-predictions.md` Step 3.3, #7374) has landed; stamps
  already written are kept and marked as made by the old stamp; its tests are replaced by that step's, none
  deleted before then. *Test:* test_time_period_stamp_is_gone.py.
- `etp.screen.strands-are-added-and-renamed` — **[GAP]** (#7819; ruled R31) the Entities table grouped by kind
  has a group "Strands" under Your types, where a strand is added (its name, its question, its kinds of event,
  the role it follows, whether silence is a gap), renamed, reordered and retired by the commands and rules of
  `ontology.edit.types-in-the-table`; the life page has a strand menu that shows and hides strands and a row
  "Add a Strand…" that opens the same sheet. Empty: the four seeded strands are listed. a11y:
  `kg.strands.add`, `kg.strands.row.<id>`, `kg.life.strand-menu`. *Use:* a researcher with a question of their
  own makes it a line on every thing's life in one step. *Test:* StrandsEditTests.swift.
- `etp.screen.statement-unmerge-and-bulk-duplicates` — **[GAP]** (#7819, #4828; #1689 was closed with the unmerge
  screen unbuilt, `ClaimStore.swift` says so) a merged statement has Unmerge in the Inspector and the tables,
  restoring both as they were; Knowledge › Find Duplicates… lists likely duplicate names and likely duplicate
  statements as proposals with their evidence, decided one at a time or together, each merge undoable. The
  routes exist (`POST /api/kg/claims/unmerge`, `/api/kg/claims/dedupe`, `/api/kg/entity-curation/dedupe`); the
  merge itself is `kg/kg-tables.md`'s. *Test:* StatementUnmergeTests.swift, FindDuplicatesTests.swift.
- `etp.screen.suggested-shows-what-is-built` — **[GAP]** (#7819, #4759; ruled R39) the Inspector of a selected
  entity has a Suggested section that lists the suggestions Fichero Server already makes (the routes the
  unmounted `HeuristicReviewSheet` was written for): each row says what is suggested, why, and that it is a
  suggestion and not a statement, with Accept, Reject and Cannot Tell as audited, undoable actions; nothing
  suggested is drawn, counted or exported as a fact. Empty: "Nothing suggested for this yet." It is the section
  `kg.predict.inspector-suggested-section` describes, built first on what exists; when the predictor of
  `kg/kg-predictions.md` lands (#7365 to #7369) it replaces what feeds the section and adds its measured band in
  words, and the screen does not change. a11y: `inspector.suggested`, `inspector.suggested.row.<id>`. *Use:*
  Alpha 1 shows a historian that Fichero proposes and they decide. *Test:* SuggestedSectionTests.swift.
- `etp.screen.inclusion-in-a-projects-graph` — **[GAP]** (#7819, #4828; ruled R37) a document, a name or a
  statement can be marked as in or out of a project's graph from the context menu of the tables and from the
  Inspector (Include in Graph, Leave Out of Graph), as an audited, undoable action on the routes that exist
  (`POST` and `GET /api/kg/inclusion`); a column "In graph" shows and filters it, and the Inspector says which
  projects include the item. Leaving a thing out of the graph does not delete it, hide it from search or change
  its rights. *Use:* a historian keeps a doubtful register out of the network without losing its names. *Test:*
  InclusionInGraphTests.swift.
- `etp.screen.comments-on-names-and-statements` — **[GAP]** (#7819, #4828; ruled R37) the Inspector of a name
  and of a statement has a Comments section: the thread that exists is read (`GET /api/kg/comments`), oldest
  first, a reply under what it answers, and a person with the editor's role adds a comment or a reply as an
  audited action. A comment is talk between the project's people about the record; it is not a note of the
  historian's (`kg/kg-entity-inspector.md`) and not an interpretation (`kg/hermeneutic-layer.md`), and it is
  never exported with the graph unless the export asks for comments. Nothing is listed on an item the reader
  may not see. Empty: "No comments yet." a11y: `inspector.comments`, `inspector.comments.add`. *Use:* two
  people working on one archive settle whether two Juan Pérez are one, where the question arose. *Test:*
  test_kg_comments_write.py, CommentsInspectorTests.swift.
- `etp.screen.statements-by-speaker` — **[GAP]** (#7819, #4828; ruled R37) the statements table has Group by
  Speaker, which gathers statements under who says them in the source (a witness, a notary, a narrator), and an
  entity's page has Compare Speakers, which sets what two speakers say about it side by side, each statement
  with its page; the two written views (`SpeakerGroupView`, `SpeakerComparisonView`) are mounted for these and
  read through the generated client. A statement whose source names no speaker is under "No speaker named" and
  counted. *Use:* in a lawsuit, what each witness says about the image, side by side. *RDF:* the speaker is the
  statement's `fichero:statedBySpeaker`, an entity; who says so in the *project* is the act of stating. *Test:*
  StatementsBySpeakerTests.swift.
- `etp.screen.second-sparql-door-is-a-documented-alias` — **[GAP]** (#7819, #7549; ruled R37) the older SPARQL
  route (`POST /api/kg/sparql`) is kept as an alias of the query route for scripts written against it: it is
  marked as an alias in the API reference and in the guard's list, it passes the same request check (updates
  and `SERVICE` refused), the same gate and the same limits, and a test asks both doors the same queries and
  gets the same answers and the same refusals. Settings › Knowledge shows the endpoint's two addresses and says
  who may call them (R27). The app's console goes on using the query route. *Test:*
  test_sparql_alias_is_the_same_door.py.

## Problems in the current plan

Each is a contradiction or a gap found while putting the specs together, or by the independent review of
2026-12-15, with why it matters and the fix. Each says whether it is ruled or is still a question at the end.

1. **Three statements of when the knowledge graph is built.** the roadmap data (folded into the specs, #8514)'s phase list put every knowledge
   milestone after 1.0; its own summary of 1.0 said the knowledge graph ships as a Beta in 1.0; #7819 rules it is
   worked on now, for Alpha. *Fixed and ruled (R1, R22):* the roadmap data (folded into the specs, #8514) has a phase `knowledge` beside the Alpha
   phases with two lanes, and the build order (the GitHub Project's milestones; snapshot `milestones.txt`) says tier 6 is worked beside tiers 1 to 5. **Still
   contradicting:** the master plan of 2026-11-28 (folded into the specs' Decisions, #8514) says the knowledge graph is "after 1.0, from June" and
   "explicitly not in 1.0", and that Alpha 1 "stays on 20 December". This pass adds a dated pointer at its head;
   the plan's own text is the manager's to revise. the roadmap data (folded into the specs, #8514)'s `rotate:` listed two knowledge lanes from
   when they had one rotating slot; *done (R38):* they leave it, having two lanes of their own.
2. **One list of kinds is built by four steps in four specs.** `kg/people-and-lives.md` Step 1.2 (#7002) builds
   the closed list with five kinds; its Step 6.1 (not filed) adds the other six and makes kind a set;
   `../source/structured-data.md` Step 2.1 adds things and works as kinds; `kg/ontological-layer.md` Step 1.1
   (#7377) serves the lists. *Ruled (R2):* the list of eleven is built as a set once, by #7002 joined with the
   kinds half of Step 6.1; the child specs carry a dated note saying so.
3. **"No project adds a kind" against what is built.** The engine lets a project add an entity type
   (`LibraryEntityType`), the Find Names step uses it, and `../source/processing-model.md` Step 3.2 says the
   kinds of names are the project's entity types. *Already ruled, and cited here instead of proposed:*
   `ontology.today.type-list-and-project-types` says the per-project entity types of today become the historian's
   types (categories), and R2 confirms it. **What no step said:** who moves the stored values. This spec says the
   stored spellings (`location`, `organization`) do not change, only the label and the added class ("Data model
   as RDF", "What does not change"), and `kg/ontological-layer.md` Step 1.1 moves a project's own types into its
   category tree as one audited, undoable migration.
4. **A thing has no rights of its own.** A rights record attaches to a project, a source or a segment. A sacred
   object named on an unrestricted page cannot be restricted, and its card, life and chain would be exported.
   *Fixed:* `etp.rights.on-an-entity`, `etp.rights.a-statement-follows-its-evidence-and-its-entities`.
5. **"Fichero keeps no list of what was exported" against "audited".** *Ruled (R3):* one audit row per export and
   per publish, with counts and no content; the ruling of 2026-09-19 is reversed for exports.
6. **"Everything speaks SPARQL" against the size of the graph.** The first draft said the query route builds the
   graph on every query. That was wrong: it is cached per project by the key the network graph uses (#992). What
   is true is narrower: any write rebuilds the whole graph, nothing says its age, nothing measures it at 500,000
   statements on the 8 GB M1, and the mapped graph will hold several times the triples of today's (the network
   graph built the same way took 20 seconds and 8.5 GB, #6760). *Ruled (R5):* keep the library, measure, and add
   an embedded store only if the measurement fails. `etp.ld.sparql-graph-is-kept-not-rebuilt` is retagged
   [PARTIAL] and Step 4.4 measures first.
7. **A federated query can be sent today.** The request check refuses updates and not `SERVICE`, and the query
   library dials the address named. That breaks three rulings at once: a person's record never leaves unasked,
   a viewer may not use the network, and outside look-ups are the owner's switch. *Ruled (R6) and treated as a
   bug:* `etp.ld.service-is-refused-until-asked-for` is the first step of the whole order; the gated form is
   later.
8. **The owner's order of outside sources leaves out four that are built.** *Ruled (R13):* VIAF, the Library of
   Congress, Pleiades and GeoNames are kept, after the eight.
9. **CIDOC-CRM cannot say that a statue, a river or a saint acted.** Its "carried out by" needs a human actor or
   a group, and it has no class for a spiritual being. *Ruled (R11):* the export writes the source's proposition
   (the statement), not an activity carried out by the image, and types a spiritual being with a class of
   Fichero's own under the most general CIDOC-CRM class.
10. **The authority link, and a ruling made on a wrong premise.** The first draft said an authority link "is
    written as `owl:sameAs` today" and recommended `skos:exactMatch` with `owl:sameAs` kept beside it for a
    release; the owner ruled so (R12). Both halves of the premise were wrong. No RDF export writes an authority
    link today (only Linked Places, which writes `exactMatch`), so there is nothing to keep for a release. And
    `skos:exactMatch` relates concepts: on a person, a place or a chalice it says that thing is a concept. Linked
    Art writes `la:equivalent` for every kind of record, types included (the second draft of this spec said it
    used `skos:exactMatch` for types; the review of 2026-12-15 found its context has no such term). *The intent
    of R12 stands* (a confirmed link is a match and not an identity; a proposed one is never exported). *Ruled
    (R32):* `la:equivalent`.
11. **A source can be a thing, and nothing says so.** *Ruled (R9):* `etp.life.a-source-can-be-the-thing`; this
    also answers the first open question of `kg/things-and-their-lives.md`.
12. **Wording in three child lines that the closed list contradicts.** `things.record.mentions-add-up-to-a-thing`
    speaks of kinds "beneath `thing`" (ruled R2: read "any kind but person"). `kg.card.book-copy-and-work` says "a
    thing of kind `book`", and `kg.card.kinds-reach-things-and-works` lists "animal, plant or crop" as kinds; the
    closed list has none of these (a book, an animal and a crop are categories). *Done (R38):* the two card
    lines are reworded in `kg/kg-entities-and-statements.md`; the first is read as R2 rules it.
13. **Human remains.** The ruling of 2026-12-09 makes a body kept as a relic two records, the person and the
    thing, joined by a link; so does a saint who was a historical person. Archaeology brings burials. *Ruled
    (R8):* human remains are sensitive by default; the link has a row in the mapping.
14. **Two lists nobody specified.** Statement kinds and certainty levels have eight routes, no spec line and no
    screen. *Fixed:* `etp.screen.statement-kinds-and-certainty`.
15. **The order of milestones against the dependencies of steps.** the build order (the GitHub Project's milestones; snapshot `milestones.txt`) orders whole milestones while
    their steps interleave, and the first draft's Alpha table left out steps its own rows waited on. *Fixed:* the
    Alpha order below is by step, across the child specs, with a column of what each row waits for, checked so
    that no row waits for a later one.
16. **"Graph is a part of every search" against "a mode the person switches to".** *Ruled (R20):* Graph is a
    third way of writing the one search; the two meanings of the word are kept apart in "Searching the graph".
17. **"Every mode compiles to SPARQL" against what SPARQL cannot say.** Matching by letters and by meaning,
    distance, and what may leave are not expressible. *Ruled (R21):* they compile to three functions of
    Fichero's own, marked in Show Query, and Export offers a portable query without them.
18. **The standing ruling on CIDOC-CRM and Linked Art.** #4826 was closed with "needs the maintainer's domain
    review before anyone implements", and `kg/kg-enrichment.md` says the two profiles are "deliberately not
    advertised". The first draft's mapping never cited it and had errors a practitioner would have caught (a
    statement's date put on the act of asserting it; a sale and a bequest indistinguishable; names taken from two
    versions of an extension). *Ruled (R33):* reviewed on 2026-12-15 against the published standards, with what
    changed and what could not be checked written under "Data model as RDF" and "Rights"; a human expert reviews
    before 1.0 (Step 4.13), and until then the two exports stay below the Release tier. *Corrected (R41):* no
    human expert is available, so two independent AI reviews and machine validation stand in.
19. **A label that restricts against a label that informs.** R8 makes anything a label covers sensitive by
    default; R26 says a label only informs. *Reconciled, as the owner asked:* sensitive means "asks first"; the
    table of three words under "Rights". With nobody there to ask: *ruled (R40)*, held and put on the Waiting
    for You list.
20. **"Suggested" at Alpha 1.** R22 names Suggested among Alpha 1's first screens. The Suggested section is
    `kg.predict.inspector-suggested-section` (#7369), which waits for four unbuilt steps of `kg/kg-predictions.md`
    that themselves wait for `../compute/correct-measure-distil.md`. Suggestions of an older kind are built
    (fourteen routes, with `HeuristicReviewSheet` written and not mounted), and that spec's Step 2.2 removes the
    old sheet. *Ruled (R39):* Alpha 1 shows the suggestions that are built (`etp.screen.suggested-shows-what-is-built`,
    Step 1.14, Alpha row 25); the predictor replaces what feeds the section later (rows 89 and 90), and that
    spec's Step 2.2 then removes the old sheet's file, whose content the section already shows.
21. **A child's build order names a step that moved.** `kg/people-and-lives.md` Step 1.1 waits for
    `kg.one.mention-is-the-link` "(`kg/kg-entities-and-statements.md` Step 1.3)"; that line is in Step 1.5 there.
    *Fixed here:* the Alpha order names Step 1.5; the child's sentence is corrected in this pass.
22. **The platform does not draw three of the five new kinds of evidence.** RealityKit and Quick Look load
    USD-family files, not glTF, point clouds or RTI files. *Fixed in the design; the dependencies are approved
    (R34, R35)* and named under "New kinds of evidence".
24. **The paragraph states what a source states.** The owner's review of real output (#7822) found "En 1736,
    sanó a un niño enfermo" said of an image as fact, no source named anywhere, and sources that disagree
    flattened. `kg/kg-paragraph-realisation.md` already has the lines (doubt as attribution, disputes in one
    sentence, the name once) in steps not yet built, and R11 already rules that agency which is not a person's
    is the source's proposition. *Placed:* Alpha row 26, before the acceptance of Alpha 1.
25. **Four built things had no home.** *Ruled (R37) and placed:* Steps 1.10 to 1.13.
23. **Three strands, and a fourth the owner named.** `things.chain.three-strands` fixes owner, keeper and place;
    the owner's own list is ownership, custody and location, and use, and the owner asked that the list be open.
    *Ruled (R31):* four seeded, any number added; the child's line is unchanged and is the first three.
26. **A triple cannot hold what a source says, and the plan was built on triples.** #7823 asked for "one triple
    per clause" with "other adverbials into qualifiers"; the statement has no place for a role or a second
    participant, while `kg.card.transaction-is-an-event-with-roles` (Alpha row 53) says a sale is an event with
    roles. The extractor and its gold set would have been built to a shape the plan replaces. *Fixed (R43):*
    the shape is written first (Step 11.1) and everything else in rows 22.1 to 22.81 is built to it.
27. **Four homes for "who says so", and none used.** The record has `speaker_*`, `attribution_chain`,
    `claim_speaker` and `scribe_name`; the extractor folded reported, hedged and speculated into "tentative",
    and the paragraph read "tentative" as doubt ("apparently"), which hides the speaker. *Fixed:*
    `etp.statement.who-says-so-is-a-named-field`, `etp.statement.modality-is-its-own-value`.
28. **A person's confirmation turned attribution off.** Rule 2 of the paragraph's doubt table said a confirmed
    statement is "said plainly"; a historian confirming that the book of miracles says the image healed a
    child was made to assert the miracle. Two sources agreeing did the same. *Fixed:*
    `etp.para.attributed-by-default-and-on-confirmation`; the child's line stands (no hedge) and its table
    carries a dated note.
29. **A denial in the source was read as a rejection by a person, and vanished;** and the parser tier dropped
    the "no", asserting the opposite of the page. *Fixed:* `etp.statement.a-denial-is-kept-and-is-not-a-rejection`,
    `etp.extract.grounding-is-a-verbatim-slice-with-offsets`.
30. **The grounding gate was not a grounding gate, and the date gate dropped dates written in words.** The
    first accepted a statement when two thirds of its words occurred anywhere on the page; the second kept a
    date only if its four-digit year stood on the page in digits. The code cited "#4666" as the grounding
    contract; that issue is about panes. *Fixed:* Steps 11.3 and 11.4.
31. **Translation was specified twice, differently** (#7825's cache by paragraph against #7162's record on the
    statement). *Fixed:* `etp.lang.one-design-for-translation`; #7825 is the label, the gloss and the Reader's
    toggle, on #7162's design.
32. **Three of the four issues were in no row of the order,** so Alpha 1 would have shipped the paragraph the
    owner had just rejected over the triples the owner had just rejected. *Fixed:* rows 22.1 to 22.81.
33. **The first answer to the review was rules for each genre; the owner ruled against it.** The review
    proposed formulae for each kind of document as the free tier. *Ruled (R43):* no; a model extracts, a
    model reviews, genres are guidance on an open list, and code checks only what is true of every source.
    The parser tier and its three formula patterns that ship are kept as an optional proposer and are not
    grown.
34. **"Deterministic, on Grammatical Framework" against "statements keep their source's words".** A resource
    grammar earns its cost by inflecting words it knows; a statement's words are quoted, so what is left to
    generate is list joining, date phrases and a few prepositions, which published locale data gives for every
    language. *Ruled (R45):* CLDR is the base; Grammatical Framework is a measured spike (Step 11.24), adopted
    for a language only where the bake-off shows it helps.
35. **A rule was given both "happened twice" and "the sources disagree" to tell apart.** The same subject, verb
    and object at two dates is a repeat for a sale and a disagreement for a birth, and nothing wrote a
    `contradicts` link but a person and the predictor. *Fixed:* `etp.extract.once-only-events-that-disagree-are-proposed`;
    the paragraph never says "twice".
36. **Nothing checked for living people before a page went to a model,** though R30 forbids sending them.
    *Fixed:* Step 11.6, which the extraction, the review and the translation all wait for.

## Consolidation

One rule decided each case: **fold** a spec when it is short, has no milestone on GitHub and no filed steps, and
its lines sit wholly inside this picture; **keep** it as a child when it has a milestone, filed step issues or
tests that cite its ids, because moving those ids would break the issues and tests that point at them and would
make this file too long to build from. A kept child gains a line in its header naming this umbrella. No line was
dropped and no id was changed.

| Spec | Decision | Why |
|---|---|---|
| `kg/project-gazetteer-and-names.md` | **folded in**; the file is a pointer | 99 lines, 8 behaviours, no milestone on GitHub, no step; every line overlapped `../source/maps-and-georeference.md` or `kg/kg-enrichment.md` and is now stated once, here, with the same ids |
| `kg/ontological-layer.md` | kept; **the canonical taxonomy** | the owner's ruling of 2026-12-13 makes it the one place; steps #7377 to #7380 are filed |
| `kg/things-and-their-lives.md` | kept as a child | milestone and steps #7381 to #7384 filed; its ids are cited by five specs |
| `kg/people-and-lives.md` | kept as a child | 18 filed steps; the machinery every other life uses |
| `../source/attributes-and-prototypes.md` (section 8), `../source/structured-data.md` (Stage 2) | kept as children | they own the card and the category trees; the planned `entity-taxonomy` milestone was a selection of their steps and is replaced by this spec's Alpha order |
| `kg/kg-entities-and-statements.md`, `kg/kg-entity-inspector.md`, `kg/kg-tables.md`, `kg/kg-rendering.md`, `kg/kg-readable-representation.md`, `kg/kg-paragraph-realisation.md`, `kg/kg-confidence-and-provenance.md`, `kg/kg-predictions.md`, `kg/reconstruct-the-record.md`, `kg/hermeneutic-layer.md`, `kg/review-names-and-statements.md`, `kg/kg-interactions.md` | kept as children | each owns one job (names and statements, the Inspector, the tables, drawing, the paragraph, confidence, suggestions, the check set, the historian's readings) with its own milestone, tests and issues |
| `kg/kg-store-and-query.md` | kept as a child | owns the store and the SPARQL operation (section G); this spec adds what the graph says |
| `kg/kg-enrichment.md` | kept as a child | owns look-ups and RDF and JSON-LD in and out; this spec adds the one interface and the owner's order |
| `../explore/place.md`, `../source/maps-and-georeference.md` | kept as children | own the maps a historian reads and the georeferencing data model |
| `../explore/concepts-and-terms.md` | kept as a child | words and concepts are not entities; it shares only the life of a word |
| `../source/undeciphered-scripts.md` | kept; not a child | it asked first for 3D scans and RTI sets as sources (`decipher.source.3d-and-rti`, #5366); that line stays there and stands on the source kinds this spec defines (R15) |
| `../source/languages-scripts-signs.md` | kept; not a child | owns names across scripts; named in "Screens for everything" so the six built routes have an owner |
| `../ui/search.md` | kept; not a child | owns the search field, its kinds and its tokens; this spec adds the rows, tokens and questions the entity picture needs |
| `../source/source-model.md`, `../source/iiif.md`, `../source/catalogue-export.md` | kept; not children | this spec uses them (a source kind, IIIF, the workbook) and changes nothing in them |
| `../source/rights-and-access.md` | kept as a child | owns the rights record and its enforcement, built in part on the engine side; this spec adds entities, statements, the vocabularies, the Hub connection, sensitivity, the one gate, the audit and the screens |
| `../export/open-standards-profile.md`, `../export/public-site.md`, `../export/exporter.md` | kept; not children | own the bundle, the site and the record stream; this spec's exports are layers of that bundle |

### Where each old line went

Every line of the folded spec, and every removal. "Same id" means the line is in this file under the id it had.

| Old line (`kg/project-gazetteer-and-names.md`) | Now | Note |
|---|---|---|
| `gazetteer.one-per-project` | same id, "Places" | adds: it is a view of the Entities table, never a second list; adds its RDF |
| `names.one-per-project` | same id, "Places" | unchanged |
| `names.preferred-form-rule` | same id, "Places" | unchanged |
| `gazetteer.links-proposed-confirmed` | same id, "Places" | kept; says which built lines of `../source/maps-and-georeference.md` it rests on; adds "met when the same holds for people and bodies and a person can do it in the app", and that a proposed link is never exported |
| `gazetteer.enrichment-kept-apart` | same id, "Places" | kept; says the layer is `kg.enrich.imported-vs-extracted-layers` |
| `names.merge-is-a-proposal` | same id, "Places" | kept; says the machinery is `people.record.*`; adds "met when the two lists offer it" |
| `gazetteer.quality-shown` | same id, "Places" | unchanged |
| `gazetteer.export` | same id, "Places" | kept, with the published site's place and name pages (restored in the second pass; the first dropped them); says Linked Places out is built on the engine side |
| its Intent, "An entry", the preferred form, links, enrichment, merges, quality | "Places", the paragraph "An entry" | moved whole; the ranking of candidates (by name, type, place and period, each with its evidence) restored in the second pass |
| its "Export" paragraph | "Places", "An entry", the sentence "Export" | moved whole |
| its Prior art (World Historical Gazetteer and Linked Places Format, Pleiades, Getty TGN, GeoNames, Wikidata, authority files for people, prosopography's rule, record-linkage practice) | "Places", "Practice carried from the folded spec"; the table of sources under "Linked data" | moved; the three descriptions restored in the second pass |
| its references to `kg/kg-tables.md` (merge), `kg/kg-readable-representation.md` (resolution), `EvidentialPlace` and the master plan's section 16, item 4 | "Places", "Practice carried from the folded spec" | restored in the second pass |
| its test matrix's fixtures (the archive and the 1740 sale records, variant spellings, Wikidata and World Historical Gazetteer matches) | "Places", "Practice carried from the folded spec"; Steps 5.1 to 5.3 | restored in the second pass |
| its open question 1 (which authorities by default, "others added per project"; ruled by the manager 2026-11-30) | "Places", "An entry"; R13 | carried, with the owner's order of 2026-12-15 |
| its open question 2 (links proposed as a recipe step, throttled; ruled by the manager) | "Places", "An entry"; R18 | carried as ruled |
| its open question 3 (the living withheld on a public site; ruled by the manager) | "Places", "An entry"; R18 | carried as ruled; `site.living-withheld` |
| **Removed as duplicates** | none | no line of any spec was removed |
| **Removed as obsolete** | none | what looked superseded was a question, now ruled or still asked below |

Lines of child specs are not in this table because none moved: each is where it was, under its id.

### Behaviours: colonial records, place names (cited from section M of `kg-entities-and-statements.md`)

The full behaviour, its found counts and its test are in section M of `kg/kg-entities-and-statements.md`; the line
here names the same identifier and does not restate it.

- `etp.colonial.place-variants-merge-by-review` — **[GAP]** (#8362) a place or a hacienda has one entity, its
  spellings and abbreviations stored on its names with language and source, and a reviewed pass proposes the merge
  groups, each with its evidence line from the page. Full: `kg.review.variant-names-merge-by-a-reviewed-pass`. *Test
  (to write):* test_variant_merge_pass.py.
