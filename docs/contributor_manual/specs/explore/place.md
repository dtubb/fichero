# Explore: by place — maps, journeys, changing places — Design Spec (#5032)

> Milestone: explore
> Manual: TBD — a section of "Exploring a project": seeing a project's places on a map; why a
> place may be a circle, a region or a question mark rather than a pin; following a diary's
> journeys through a year; laying a scanned historical map over the modern one.
>
> **Status: DRAFT — first pass, 2026-09-20.** Foundation, words and common rules: `explore.md`.
>
> **Umbrella (2026-12-15, #7819):** this spec is a child of `kg/entities-things-and-places.md`, which gives the one picture of entities,
> things and places, the Alpha build order across the child specs and the data model as RDF. This file keeps its
> lines, ids, tests and steps; the umbrella points here and restates none of them.

## Intent (the design)

The maintainer's own example sets the target: **a diary's locations mapped over time**. A
researcher chooses a diary, asks for the place map, and sees where the writer was through the
year, can slide or play the year, and can open any stop to the entry that records it. Behind
that sit the same honesty problems as time: a historical place may be known only roughly
("somewhere on the upper Atrato"), may have been renamed, may have moved, and may have belonged
to different jurisdictions at different dates. A pin on a modern map hides all of that.

Lives in: the Library's existing Map view mode (`Views/Library/ViewModes/Dataset/Map/`), and the
knowledge-graph map (`Views/Library/ViewModes/Graph/KGMapView.swift`) promoted from the Reader
to a Library view mode for claims and entities; both MapKit today.

## Prior art

HGIS de las Indias (places and jurisdictions with dates), the World Historical Gazetteer and
its Linked Places format (a GeoJSON extension for places with names and extents that change over
time; the standard to export to), Pleiades and GeoNames as gazetteers to reconcile against,
SlaveVoyages' time-lapse route maps, Kindred Britain's linked geography. The source-model set
already specifies control points that tie a scanned map to the earth
(`source.geo.segment-to-world`, `source.geo.names-a-place`, → #4933); this family draws what that
makes possible and does not restate it.

## What exists

- The claim and entity model holds a point with an uncertainty radius in metres, a named place,
  and a list of evidential places with geometry type, a geographic bounding box, **GeoJSON**,
  basis, confidence, source and rationale (`models/knowledge.py`). Richer than any view uses.
- **Not modelled:** a place whose name, extent or jurisdiction changes over time; a gazetteer;
  a link from a place entity to an outside gazetteer record other than Wikidata enrichment.
- Two map views, both MapKit pins: the dataset Map (a folder's rows with a "lat,lon" attribute;
  rows without a coordinate are counted beneath) and the knowledge-graph map (Reader tab only,
  one document, 500 claims, asserted against inferred drawn differently). No uncertainty
  radius, no regions, no pin clustering, no time, no routes.
- MapKit draws Apple's modern map, fetched from Apple as the researcher pans. No research data
  is sent, but the REGION being looked at is visible to Apple, a modern political map is the
  wrong ground for 1790, and it does not work offline (open; see Open questions below).
- No GeoJSON exporter. Georeferencing a scanned map has an old open issue (#1755) and the
  source-model behaviours above, all [GAP].

## What the person sees

For the claims map of a folder or the project (`explore.place.map-of-any-set`).

- **Where it opens.** In the Library, show Claims and choose Map as the view mode
  (`LibraryView+ContentBranches.swift`, `claimsContent`). In a folder it maps that folder's
  statements and its subfolders'; with the whole project selected it maps the project's. The Reader's
  Map lens maps the one document.
- **Empty.** A scope with no statements says "No mapped claims" and "Claims will appear here once
  extraction has run"; with statements but none carrying a coordinate, "Claims need coordinates
  (claimGeo) to plot on the map". Names with no coordinate are listed beside the map under
  "Unplaced".
- **Loading.** "Loading map…" until the statements arrive.
- **Error.** A scope that cannot load says "Couldn't load map" with the reason; with no project it
  says "No project".
- **Show Inferred.** A switch in the map head, off by default. Off, only places the sources name
  are pinned; geocoded or coarse places are not drawn and the head says how many ("N inferred
  hidden"). On, they are drawn as open, dimmed pins. When the scope has 500 statements or more the
  head says "first 500 statements".
- **Acceptance.** In a folder whose statements name Quibdó (a point the source gives, two
  statements) and Istmina (a geocoder's point): the map shows one pin for Quibdó and the head says
  "1 inferred hidden"; turning Show Inferred on adds an open pin for Istmina; clicking the Quibdó
  pin lists its two statements, and clicking one opens that statement's page and passage in the
  Reader and the Preview.

## Behaviors

Honest places
- `explore.place.a-place-has-a-shape` — **[PARTIAL]** (#5032) a place is drawn as what is known:
  a point, a circle of uncertainty, a line, a region, or a named area with no coordinates at
  all. The model holds the radius, the bounding box and GeoJSON; both map views draw only pins.
- `explore.place.basis-and-confidence-are-visible` — **[PARTIAL]** (#5032) a place stated in the
  source, a place matched to a gazetteer by a person, and a place guessed by a model are drawn
  differently, and the confidence and asserter controls apply. Asserted against inferred is
  built in the knowledge-graph map only.
- `explore.place.unplaced-is-counted` — **[PARTIAL]** (#5032) items with a place NAME but no
  coordinates, and items with no place at all, are two counts beside the map, each opening to a
  list from which a place can be given. Built only as one count in the dataset Map.
- `explore.place.places-change` — **[GAP]** (#5032) a place entity can hold names, extents and
  jurisdictions each with their own dates, and the map draws the one that held "as of". Needs a
  model change; PROPOSED, not yet ruled (open; see Open questions below).
- `explore.place.gazetteer-link-is-a-claim` — **[GAP]** (#5032) tying a place in the sources to
  a gazetteer record is a statement with an author, a confidence and evidence, like any other;
  a model may suggest, a person decides.

The place map
- `explore.place.map-of-any-set` — **[PARTIAL]** (#5032) a place map can be asked for on a
  folder, a search result, a collection of claims or entities, or one entity, as a Library view
  mode. Built for folder rows; the claims map exists only as a Reader tab.
  Built: (#5037, Swift uncompiled) the Claims content of a folder or the project in Map mode shows the claims map (`KGScopeMapView`, `KGMapPlaces.scopeId`); Show Inferred is off by default, so only places the sources name are pinned and the hidden ones are counted; a pin lists its statements and each opens its passage. Tests: `fichero/Tests/Unit/general/Views/Library/KGMapPlacesTests.swift`.
- `explore.place.one-map` — **[GAP]** (#5032) the dataset map and the knowledge-graph map become
  one drawing, not two code paths.
- `explore.place.pins-gather-when-many` — **[GAP]** (#5032) many marks near each other are drawn
  as one mark with a count that opens to a list; zooming in separates them. This replaces the
  500-claim cap.
- `explore.place.size-and-colour-by-any-field` — **[GAP]** (#5032) a mark's size can say how many
  claims or entries stand behind it, and its colour a chosen field (kind, person, group by
  meaning, asserter).

Over time
- `explore.place.as-of` — **[GAP]** (#5032) the map obeys the shared "as of" control
  (`explore.time.as-of-control`): marks outside the window fade, and it can be played.
- `explore.place.journeys` — **[GAP]** (#5032) for one person or one diary, dated places in
  order are joined as a journey. A leg is drawn as a plain connector between two recorded
  stops, styled so that it cannot be mistaken for a recorded route; when a route IS recorded
  (the river, the road), it can be given and is drawn as such.
- `explore.place.journey-stops-open-the-entry` — **[GAP]** (#5032) choosing a stop or a leg
  opens the entries that place the person there, with the words highlighted in the Source view.
- `explore.place.flows-between-places` — **[GAP]** (#5032) for many people or many movements,
  the map draws flows between places weighted by count (the SlaveVoyages route map), and
  individuals on demand.

The ground
- `explore.place.basemap-is-a-choice` — **[GAP]** (#5032) the ground under the marks can be
  Apple's modern map, a plain ground that needs no network (coastlines and rivers bundled), or
  one of the project's own georeferenced historical maps. The default is a ruling (open; see Open questions below).
- `explore.place.works-offline` — **[GAP]** (#5032) with the plain ground, the place map works
  with no network and sends nothing anywhere.
- `explore.place.historical-map-as-ground` — **[GAP]** (#5032, waits on → #4933) a scanned map
  with control points can be laid under the marks, with its transparency adjustable against the
  modern ground; places labelled on it lead to their place entities.

Historical maps the project holds (ruled by the owner, 2026-11-30)

A project may hold scanned historical maps: a plan of the city, a map of the district's estates. The owner's
ruling: historical maps are laid over contemporary maps (georeferenced with control points), and items and entities
are linked to locations on either. The map surface that does it is specified and built in
`../source/maps-and-georeference.md` ("The map surface" and its Build order, Stage 5), which is the one owner of
every map step; the three lines below say what the place map draws on it. A place the sources
name is placeable on such a map as well as on a modern one, with control points or without. The pieces exist
in the source-model set and are drawn here: a map page is a page; a control point is a segment
(`source.geo.gcp-is-a-segment`); a segment that names a place is tied to its entity
(`source.geo.place-segment-names-entity`); on a georeferenced map any segment has a world shape
(`source.geo.world-shape`). The engine has the routes (`api/routes/document/georeference.py`: the transformation,
`/transform`, a segment's world shape, a page's GeoJSON); the app lists a page's georeferencing passes
(`Models/InspectorMaking.swift`) and draws no map image under or over anything.

- `explore.place.placed-by-hand-on-a-historical-map` — **[GAP]** (#5032, #4933 → #NEW-14) with a map page open and a
  place entity, or any item or entity that is to be linked to a location, chosen, a person puts a point, a line or
  an area on the map image; it is a place segment on that page
  tied to the entity, made by one audited action with undo, labelled as placed by a person, with the map page as
  its evidence; when the map is georeferenced the mark's world shape is worked out through the map's transformation
  and offered to the entity as one more evidential place with its basis ("placed on <map>") and the map's residual
  as its uncertainty, as evidence and never written as the coordinate, nor over a coordinate a person set; when the map is not georeferenced the mark stays
  a place on that image and gives the entity no coordinates. *Test (to write):* test_place_on_a_map_image.py.
- `explore.place.unreferenced-map-is-a-ground-of-its-own` — **[GAP]** (#5032, #1755 → #NEW-14) a map page with no
  control points can still be chosen as the ground of a place map: the marks drawn are the entities that have a
  place segment on that page, at the segment's position on the image; entities placed nowhere on it are counted
  beside it (`explore.place.unplaced-is-counted`); nothing is drawn by guessing where a coordinate would fall, and
  the view says the map is not tied to the earth. *Test (to write):* HistoricalGroundTests.swift.
- `explore.place.two-grounds-one-selection` — **[GAP]** (#5032 → #NEW-14) a historical ground and the modern ground
  can be shown side by side or one over the other (`explore.place.historical-map-as-ground`), sharing the selection,
  the "as of" window and the filters; a mark chosen on one is chosen on the other; a place that is on only one of
  them is counted on the other. *Test (to write):* HistoricalGroundTests.swift.

Out
- `explore.place.geojson-out` — **[GAP]** (#5034) the places of any set leave as GeoJSON (and,
  where places change over time, Linked Places format), each feature carrying its dates, basis,
  confidence, asserter and the citable reference of its evidence, so the work continues in
  QGIS. Rights are applied (`explore.care.rights-apply-everywhere`).

## How it is drawn (decided per kind; RULED 2026-09-20)

**Native is recommended.** The place map is a Library view mode (the existing Map mode, grown).
Two MapKit views already exist; uncertainty circles, regions, journeys and flows are native
overlays; nothing here is easier on the web, and an HTML map would cost
about 500 MB for its WebKit process, as measured on the 16 GB M1 the app is tested on (#4999, #4997)
and would fetch its own tiles from somewhere. In detail: MapKit where a modern or satellite ground is wanted; a native plain ground otherwise.
Flows and journeys are overlays on the same map view. Published saved views are drawn by HTML
from the same data; the publishing basemap must be one the researcher has the right to publish
(Apple's tiles are not; see Open questions below).

## Test matrix (legs this family touches)

Pure Swift (which shape is drawn for which evidence; gathering rule; journey leg styling);
backend (places of a set with evidence ids and the two "unplaced" counts; GeoJSON validates
against the standard); CLI and MCP (GeoJSON export); click-around (choose a stop, the Source
view shows the entry); load (a project's places gather without a cap).

## Open questions for the creative director

Still open, not blocking: the ground a place map stands on, and that Apple's map tiles come from
Apple; places that change, and a gazetteer (now or later?).

Ruled by the owner, 2026-11-30, for historical maps (the four questions asked that day are removed):
- The maps spec is to be done: historical maps overlaid on contemporary maps by control points, and items and
  entities linked to locations on either. It is built in `../source/maps-and-georeference.md`, Stage 5; no new
  map-view spec is written.
- A map with no control points is a ground for placing by hand and gives no coordinates
  (`explore.place.unreferenced-map-is-a-ground-of-its-own`).
- A position worked out through a georeferenced map is evidence, one more evidential place with the map as its
  basis, never written as the coordinate (`explore.place.placed-by-hand-on-a-historical-map`).
- The default ground is the project's historical map when a map page is marked as such, else the plain ground that
  needs no network (`explore.place.basemap-is-a-choice`). This answers the default in the standing question above;
  Apple's tiles remain a choice a person makes.
