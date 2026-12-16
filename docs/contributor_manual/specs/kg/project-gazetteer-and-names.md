# Knowledge Graph — The project gazetteer and the canonical name list — folded into the umbrella spec (#5380, #7819)

> Milestone: entities-things-and-places
> Spec: kg/entities-things-and-places.md
> Manual: TBD — the section is the umbrella spec's ("People, things and places in your archive").
>
> **Status: FOLDED 2026-12-15** (owner's direction on #7819: one spec for entities, things and places). This file
> is a pointer. Nothing was dropped: its eight behaviours keep their ids and are defined once, in
> `kg/entities-things-and-places.md`, section "Places"; its design text ("An entry", the preferred form, links,
> enrichment, merges, quality, export) is the paragraph "An entry" there; its prior art is in that spec's "Linked
> data"; its three ruled questions are that spec's questions 13 and 18. The table "Where each old line went" in
> that spec lists every line.

| Id | Where it is defined now |
|---|---|
| gazetteer.one-per-project | `kg/entities-things-and-places.md`, "Behaviours: places" |
| names.one-per-project | the same |
| names.preferred-form-rule | the same |
| gazetteer.links-proposed-confirmed | the same |
| gazetteer.enrichment-kept-apart | the same |
| names.merge-is-a-proposal | the same |
| gazetteer.quality-shown | the same |
| gazetteer.export | the same |

The data model under the gazetteer (a segment names a place, gazetteer candidates and the typed link, names and
geometries over time, Linked Places out) stays `../source/maps-and-georeference.md`'s; look-ups and the imported
layer stay `kg-enrichment.md`'s.
