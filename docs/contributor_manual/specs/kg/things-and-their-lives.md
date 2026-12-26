# Things and their lives — kinds of thing, the object record, transactions and the provenance chain — Design Spec (#1678, #5546)

> Milestone: things-and-their-lives
> Spec: kg/things-and-their-lives.md
> Manual: TBD — a "Things in your archive" section, written for a historian: how to start from an object (a chalice,
> a house, a piece of land, a painting, a book) and read everything the sources say about it; how Fichero proposes
> that two mentions are one object and shows its reasons; how a sale, a gift, a bequest or a move is recorded as what
> a source says, with its page; how to read an object's provenance chain, with its gaps; and how to export it.
>
> Design-led (Testing Constitution). **Status: DRAFT 2026-12-03** (from the owner's direction of 2026-12-03 on the
> entity taxonomy; the owner approves). Nothing here is built unless tagged [OK]. This spec is the twin of
> `kg/people-and-lives.md` for things: it uses that spec's machinery (mentions add up to a record, links are
> proposals a person decides, the life page, the stitch bench) and never builds a second copy of it. It rests on
> `kg/ontological-layer.md`, which owns the closed list of kinds and the rule that kind is a set; on
> `../source/attributes-and-prototypes.md` section 8, which owns categories as trees of kinds (`proto.taxonomy.*`);
> on `kg/kg-entities-and-statements.md` section L, which owns the card, the transaction event with roles and the parts
> of a whole; and on `../source/structured-data.md`, which reads inventories, wills and sales into rows. This file owns
> what a historian sees and does with a THING: the object record, its biography, the transactions that move it and
> the provenance chain made from them.
> Tags: **[OK]** built and pinned · **[PARTIAL]** exists in part · **[GAP]** designed, not built · **[BROKEN]** built and
> contradicting the line. Every non-[OK] line cites an issue; the number after "→" is the issue of its build-order
> step, on the milestone `things-and-their-lives` (filed 2026-12-09).
>
> **Reviewed 2026-12-09** (owner's direction on predictions and kinds): placed in tier 6 of the retired build order after
> `ontological-layer`; the section "One life, hybrids, maps and suggestions" was added; no behaviour changed.
>
> **Revised 2026-12-26** (step spec-entities-gaps-3, DRAFT, not yet ruled by the owner): the transactions section adds the
> property acts of the period (lease, lien, dowry, exchange, auction sale, entail, partition) and maps each transaction
> kind to the relation kinds of `kg.review.relation-kinds-and-typed-amounts` (#8366); the chain section states which
> disagreements fork a holder and which do not. Two behaviours are added (`things.transaction.property-acts-are-seeded`,
> `things.transaction.relation-kinds-are-the-registry`), both [GAP] and untested. No behaviour is built; no tag changed to [OK].
>
> **Umbrella (2026-12-15, #7819):** this spec is a child of `kg/entities-things-and-places.md`, which gives the one picture of entities,
> things and places, the Alpha build order across the child specs and the data model as RDF. This file keeps its
> lines, ids, tests and steps; the umbrella points here and restates none of them.

## The problem, stated plainly

Archives record things the way they record people: in fragments. A chalice is listed in a church inventory of 1650,
valued in a bishop's visit of 1672, pawned in a notary's act of 1690, and named in a lawsuit over a will in 1702, each
time described in other words. A house is bought, rented, mortgaged, left to a daughter, sold again. A painting moves
from a convent to a collector to a dealer to a museum. Who held a thing, when, how it passed from one hand to the
next, and where the record goes silent is its provenance. Historians of material culture, art historians,
restitution researchers and economic historians each rebuild these chains by hand, one object at a time.

## Exploring your archive: things (for a historian)

You start from an object: a line in an inventory, a name you typed, a thing named in a will you are reading. Its page
is a biography put together from fragments, laid out as a person's is: each line is something a source says, and one
click opens the page image with the words lit. Under the head of the page are the kinds the sources give it (a
devotional image may be an object and a spiritual being) and the categories you sorted it into, each marked as yours.

The transactions come next: bought, sold, given, inherited, moved, pawned, stolen, valued. Each is a statement a source
makes, with who gave and who received, the date, the place and the price as written. From them the page draws the
provenance chain: one link per known holder, in date order, each link opening the act that records it. Where the
record says nothing between two holders, the chain shows a gap, not a guessed hand. Where two sources disagree (a
price, a date, a buyer) both stand side by side.

Fichero's part is the fetching and the bookkeeping: it gathers the mentions, proposes that two of them are one object
and says why (the same description, the same owner, the same place, a matching value), and shows what speaks against
it. You decide same, different or cannot tell, and can undo it.

## Owner direction 2026-12-03 (paraphrased)

1. **"Taxonomy" means the entity taxonomy in the knowledge graph**: the kinds of thing, objects as entities, objects
   with biographies, objects bought, sold, given and moved, and provenance chains, treated as
   `kg/people-and-lives.md` treats a person.
2. **It is not the sidebar prototypes.** The prototypes of `../source/attributes-and-prototypes.md` are for
   documents, nodes and folders; its `proto.taxonomy` rules (categories as trees, a person accepts a membership) do
   apply to things.
3. **It comes after the source and reading tiers**, as part of the knowledge-graph tier (tier 6), after
   people-and-lives.

## Intent (the design)

A historian can open any thing the sources name and see (a) its record, made of its mentions; (b) its biography, every
line one source's statement; (c) the transactions that moved it, each a sourced event with roles; and (d) its
provenance chain, built by rule from the accepted transactions, with gaps and disagreements shown. The engine owns the
record, the transaction kinds, and the chain as a payload (`fichero-server/src/fichero_server/models/knowledge.py`,
whose `EntityType` today is person, location, organization, event, concept, citation, other); the app shows the chain
on the life page in the Reader. No model writes a transaction, a holder or a link of the chain: a model may propose,
labelled, and a person accepts.

## Prior art (what we adopt)

- **CIDOC-CRM** (ISO 21127): a human-made object (E22) changes owner in an Acquisition (E8), changes keeper in a
  Transfer of Custody (E10), and changes place in a Move (E9). We adopt the three as the separate kinds of change: who
  owns, who holds, where it is. A sale is an acquisition; a loan or a pawn is a transfer of custody; carrying an image
  to another church is a move.
- **Linked Art** (the CIDOC-CRM profile for art and cultural heritage): provenance as a list of activities, each with
  its parts (the acquisition, the payment). Its JSON-LD shape is the export target for a chain.
- **The provenance-text convention of art museums** (the American Alliance of Museums' guide to provenance research,
  used by the Getty Provenance Index): one entry per holder in date order; a known direct transfer and an unknown
  link between two holders are written differently. We adopt the distinction: the chain marks a link as recorded or
  as a gap.
- **The factoid model** (the prosopographies of the Byzantine world and of medieval Scotland): every assertion is a
  source's, about an entity, and the record is the set of factoids. We adopt it as `kg/people-and-lives.md` does.

What we do differently: museum provenance is written as prose by a curator; here every link of the chain is a
statement with its page, and the chain is computed from them, never written.

## What exists today (read 2026-12-03)

- `EntityType` (`models/knowledge.py`) has no kind for an object, a building, land or an image; the list of kinds that
  reaches them is `ontology.kinds.beyond-people` and `kg.card.kinds-reach-things-and-works`, both [GAP].
- A **document's own** custody is a list of steps on the document (`Document.provenance_chain` in
  `models/__init__.py`: "filed 1933, copied 1965, scanned 2019"), set by a person or an import and read by the
  Inspector and by `_entity_writer.py` as a date anchor. It is the custody of the source as held, not a chain built
  from statements in sources. How the two meet is a question for the owner (below).
- Transactions as events with roles are designed in `kg.card.transaction-is-an-event-with-roles` (#NEW-6 of
  `../source/structured-data.md`), and the disposal of a thing in an inventory row in
  `structured.entry.disposal-is-a-value`; neither is built.
- The life page for any kind is designed in `people.life.any-entity-with-a-history` (people-and-lives Step 6.1).

## The design

### The kinds of thing

This spec adds no list. The whole entity taxonomy is in one place, `kg/ontological-layer.md` ("The entity taxonomy,
in one place"). The kinds are its closed list (`ontology.kinds.beyond-people`:
object, building, land, image, nature, spiritual being, beside person, place, organisation, event, document), and an
entity carries a set of them (`ontology.kinds.an-entity-has-a-set-of-kinds`). The finer sorting (textiles and linens,
furniture, books, sacred objects; under those sheets, candle holders, chalices) is the project's own category tree,
stored as trees of kinds with card fields (`proto.taxonomy.is-the-prototype-tree`), owned by the historian; a model
may propose a membership, never a category. A person is never under a kind of thing
(`kg.card.person-is-never-under-thing`).

### The object record

A thing is the set of its mentions, as a person is (`people.record.mentions-add-up-to-a-person`): the line of an
inventory, the clause of a will, the item of a sale. A same-thing link is a proposal with its reasons and its
counter-reasons, decided by a person, split and merged with undo, through the same link records and the same bench as
people (`people.record.link-is-a-proposal-with-reasons`, `people.record.split-and-merge-are-undoable`). The reasons
differ: the description's words, the category, the measures and materials, the holder at that date, the place, a
value within a stated band. A thing that is a part of another (the paten of a chalice, a room of a house) is a
`part_of` link (`kg.card.parts-are-links`).

### Transactions

A transaction is an event of a project-owned kind with roles (`kg.card.transaction-is-an-event-with-roles`). This spec
seeds the kinds that change a thing's owner, keeper or place, each mapped to one CIDOC-CRM change. The last column names
the relation kinds of the registry of `kg.review.relation-kinds-and-typed-amounts` (#8366, section M of
`kg/kg-entities-and-statements.md`) that a transaction of that kind writes. This spec adds no relation kind of its own.

| Kind | Changes | Roles | Relation kinds (#8366) |
|---|---|---|---|
| bought / sold (one event, two sides) | owner | the thing, from, to, the price, an agent | sold to, bought by, price of |
| given, donated | owner | the thing, from, to | owned by (from the date) |
| inherited, bequeathed | owner | the thing, the dead, the heir, the will | owned by (from the date) |
| pawned, lent, deposited, returned | keeper | the thing, from, to, the term | none in the registry yet: proposed `holds in custody of` |
| confiscated, stolen, lost, found | owner or keeper | the thing, from, to if named | owned by |
| moved | place | the thing, from place, to place, who carried it | located in |
| valued, inventoried | none (an attestation) | the thing, the holder, the valuer, the amount | price of |

The property acts of the period are seeded the same way. Each is one event with roles, proposed by a model pass from
the reading and accepted by a person:

| Kind | Changes | Roles | Relation kinds (#8366) |
|---|---|---|---|
| leased (arrendamiento, arriendo) | keeper, for the term | the thing, lessor, lessee, the term, the rent | leased to, price of |
| mortgaged, pledged as security (hipoteca, censo) | none (a lien: an encumbrance, not a holder) | the thing, debtor, creditor, the sum, the term | none: a lien is a statement on the thing |
| dowered (dote) | owner | the thing, the giver, the recipient, the marriage | owned by (from the date) |
| exchanged (permuta) | owner, both ways in one event | the thing given, the thing received, each party | sold to, bought by (one per side) |
| sold at auction, adjudicated (remate, adjudicación) | owner | the thing, the buyer, the court or auctioneer, the price, the auction | sold to, bought by, price of |
| entailed (vinculación, mayorazgo) | none (a restriction on the holder's right, not a holder) | the thing, the founder, the entail's heirs, the instrument | owned by |
| divided among heirs (partición) | owner, per share | the thing, the estate, each heir, the share | owned by (from the date) |

Each role rests on the source's words; a role the source does not name stays empty and is shown as not stated.
The project may add kinds; the seeded ones may be renamed, never silently removed. A lien and an entail change no
holder, so they are never a link of the chain; they are statements on the thing, shown in its page's sections.
A relation kind the registry does not hold is refused, never written as a free verb
(`things.transaction.relation-kinds-are-the-registry`). The keeper kind `holds in custody of` is not in the registry
of #8366 and is a proposed addition to it, for the owner to accept or refuse.

### The provenance chain

The chain is computed, not written. From the accepted (or attested) transactions of one thing, in date order, the
engine returns one link per holder: who, from when to when as the sources bound it, and the event that starts and ends
the holding, each with its source. Between two links the chain says whether the passage is recorded (an event names
both sides) or a gap (the next holder is attested with no event from the last). An inventory or valuation that names a
holder confirms the holding without making a link. Two sources that disagree on who held the thing (two buyers, two heirs,
two dates of one sale) both stay in the chain as a fork, side by side. A disagreement on a price, a term or a rent is a
field of two events and is not a fork of the holder. A lease passes the keeper strand only, a lien and an entail pass no
strand, and a partition gives each heir a share of the owner strand; each of these is a link only if an event names
its holder. Owner, keeper and place are three strands; the default view shows ownership and the other two on request.

### Shared with people-and-lives

| Machinery | Owned by | Here |
|---|---|---|
| record = mentions, unnamed kept | `people.record.*` | a thing's record, same routes, the kind filter set |
| link proposals, decisions, split/merge with undo | `people.record.*` | same link records; thing reasons |
| life page, sections by kind | `people.life.any-entity-with-a-history`, `people.life.sections-vary-by-entity-kind` | the thing's page; the transaction kinds are its sections |
| stitch bench | `people` Stage 3 | the same bench lists same-thing candidates |
| network panel | `people.life.network-panel-of-recorded-ties` | holders, makers, places, each edge a statement |
| card at the head | `people.card.heads-the-life-page`, `kg.card.*` | the thing's category fields |

### One life, hybrids, maps and suggestions (2026-12-09; cited, not copied)

- **One model of a life.** A thing's record, page, band, relations and chain are the parts of the one life model of
  `kg/ontological-layer.md` ("One model of a life, for every kind": `ontology.life.one-model-for-every-kind`,
  `ontology.life.band-and-chain-for-any-kind`). This spec owns the chain and the thing's own reasons; it has no
  second page, band or relations view.
- **Hybrids.** A thing that is also a being or an institution (a devotional image that owns land, a relic, a house
  that is a lineage) is one record with several kinds (`ontology.kinds.hybrid-is-first-class`); its chain is served
  as any thing's is, and where it acts (owns, sues, receives) it fills the role as any agent does
  (`ontology.agency.any-kind-fills-the-agent-role`). A thing the sources name in a way that fits no kind keeps the
  source's word (`ontology.kinds.source-category-stands-without-a-kind`).
- **Evidence.** A mention of a thing is a segment of a source: a line of an inventory, or a region of an image or
  of a map on which the thing is drawn (`source.point.anchor-names-its-segment`,
  `source.geo.items-and-entities-link-to-locations-on-either-map`). A link of the chain opens the Reader on it.
- **The thing's history as text** is the paragraph of `kg.para.*` served for any kind (`kg.read.genre.gazetteer`
  for a place; `ontology.life.one-model-for-every-kind`), every sentence cited, never a model's prose.
- **Suggestions.** A suggested link, a lost record (the sale that must lie between two holders), an inferred date
  and "named only in passing" apply to things as to people (`kg.predict.every-kind-alike`,
  `kg.predict.lost-record-from-what-answers-it`, `kg.predict.silences-named-only-in-passing`). A gap in a chain
  (`things.chain.recorded-or-gap`) is one of the questions Read Next takes (`kg.predict.read-next-ranks-unread-pages`).
  A suggestion never closes a gap or makes a link of the chain.

## Behaviours

### A. The object record

- `things.record.mentions-add-up-to-a-thing` — **[GAP]** (#1678 → #7381) a thing of any kind beneath `thing` in
  `ontology.kinds.beyond-people` is the set of its mentions, read and linked through the routes and records of
  `people.record.mentions-add-up-to-a-person`; an unnamed thing ("a silver lamp", "the house on the square") is kept as
  a record. *Test (to write):* test_thing_is_its_mentions.py.
- `things.record.same-thing-reasons` — **[GAP]** (#1678 → #7381) a same-thing proposal carries its reasons and its
  counter-reasons from the thing's own evidence (description words, category, measures and material, holder at the
  date, place, value within a stated band), each opening the lines it rests on, and is decided by a person through the
  same link states as people; a model's account cannot accept one. *Test (to write):* test_same_thing_reasons.py.

### B. Transactions

- `things.transaction.kinds-are-seeded` — **[GAP]** (#5546, #3808 → #7382) a new project holds the event kinds of
  the transactions table (bought/sold, given, inherited, pawned, lent, deposited, returned, confiscated, stolen, lost,
  found, moved, valued), each marked with the change it makes (owner, keeper, place or none) and its roles; the kinds
  are the project's and a person may rename them or add others. *Test (to write):* test_transaction_kinds_seeded.py.
- `things.transaction.roles-rest-on-words` — **[GAP]** (#5546 → #7382) every filled role of a transaction rests on
  the source's words for it; a role the source does not give is empty and returned as `not_stated`, never filled from
  another event; an amount is the typed value of `kg.card.transaction-is-an-event-with-roles`. *Test (to write):*
  test_transaction_roles_rest_on_words.py.
- `things.transaction.property-acts-are-seeded` — **[GAP]** (#5546 → #7382) the property acts of the period (leased,
  mortgaged or pledged, dowered, exchanged, sold at auction or adjudicated, entailed, divided among heirs) are seeded
  as event kinds beside the table's, each marked with its change (owner, keeper, place, a lien or a restriction that
  changes no holder) and its roles; a model pass proposes an act from the reading and a person accepts it, and no
  model writes one. *Test (to write):* test_property_act_kinds_seeded.py (a lease changes the keeper and no owner; a
  mortgage changes no holder and yields no chain link; an auction sale yields the buyer role and the price).
- `things.transaction.relation-kinds-are-the-registry` — **[GAP]** (#8366 → #7382) each transaction kind writes only
  the relation kinds of the registry of `kg.review.relation-kinds-and-typed-amounts` (#8366), with typed ends and the
  event's span; an amount is that registry's typed value, never prose in an object phrase; a kind the registry does not
  hold is refused. *Test (to write):* test_transaction_relation_kinds.py (a sale of a thing for 3501 pesos writes "sold
  to" and "bought by" with typed ends and the amount typed; a pawn with an unregistered custody kind is refused).

### C. The provenance chain

- `things.chain.computed-from-accepted-transactions` — **[GAP]** (#1678 → #7383) one route returns a thing's chain:
  one link per holder in date order, each with its start and end events and their sources, built only from accepted
  or attested transactions; a proposed transaction is absent until accepted; the payload holds no text a model
  composed. *Test (to write):* test_provenance_chain_payload.py.
- `things.chain.recorded-or-gap` — **[GAP]** (#1678 → #7383) each passage between two links is `recorded` (one
  event names both sides) or `gap` (no event joins them); an inventory or valuation naming a holder confirms that
  holding and never closes a gap. *Test (to write):* test_provenance_chain_gaps.py.
- `things.chain.disagreements-fork` — **[GAP]** (#1678 → #7383) where accepted sources disagree on a buyer, an heir
  or a date, the chain holds both as a fork, each branch with its source; nothing picks one. *Test (to write):*
  test_provenance_chain_forks.py.
- `things.chain.three-strands` — **[GAP]** (#1678 → #7383) owner, keeper and place are separate strands of the
  chain, each from the events that change it; the route returns all three and the view shows ownership first.
  *Test (to write):* test_provenance_chain_strands.py.
- `things.chain.shown-on-the-life-page` — **[GAP]** (#1678 → #7384) the thing's life page shows the chain under its
  head: each link opens its act with the words lit, a gap is drawn as a gap with its years, a fork as two branches.
  *Test (to write):* ProvenanceChainViewTests.swift.
- `things.chain.exported-with-citations` — **[GAP]** (#1678 → #7384) a chain exports as Linked Art JSON-LD
  (activities with their parts) and as a table, every link with its citation, gaps and forks kept; it reads back on
  import with nothing lost. *Test (to write):* test_provenance_chain_export.py.

## Lines of other specs built here (cited, not copied)

`ontology.kinds.beyond-people`, `ontology.kinds.an-entity-has-a-set-of-kinds` and `people.life.any-entity-with-a-history`
are built in `kg/people-and-lives.md` Step 6.1; `kg.card.transaction-is-an-event-with-roles`,
`kg.card.parts-are-links` and `kg.card.person-is-never-under-thing` in `../source/structured-data.md`; the category
tree in `../source/attributes-and-prototypes.md` Stage 4. This spec's steps wait for them.

## Build order

Engine before app; each step ships alone. Stage 1 waits for `kg/people-and-lives.md` Steps 1.1, 1.2 and 1.3 (owner ruling
2026-12-15, #7819: the kinds a thing needs are built in Step 1.2; it said "1.1, 1.3 and 6.1"). Step 2.2, which draws the
chain on the life page, waits for what is left of that spec's Step 6.1 (the life page for a thing). The three strands of
Step 2.1 are the first three of an open list (`etp.life.strands-are-a-seeded-open-list`, owner ruling 2026-12-15).

### Stage 1 — The thing and its transactions

#### Step 1.1 — A thing is its mentions; same-thing proposals with the thing's own reasons (#7381)
- Behaviours: `things.record.mentions-add-up-to-a-thing`, `things.record.same-thing-reasons`
- Tests: test_thing_is_its_mentions.py, test_same_thing_reasons.py
- Size: M


#### Step 1.2 — Transaction kinds seeded, with roles resting on the source's words (#7382)
- Behaviours: `things.transaction.kinds-are-seeded`, `things.transaction.roles-rest-on-words`, `things.transaction.property-acts-are-seeded`, `things.transaction.relation-kinds-are-the-registry`
- Tests: test_transaction_kinds_seeded.py, test_transaction_roles_rest_on_words.py, test_property_act_kinds_seeded.py, test_transaction_relation_kinds.py
- Waits for: `kg.review.relation-kinds-and-typed-amounts` (#8366) for the registry the last two behaviours write into
- Size: M


### Stage 2 — The provenance chain

#### Step 2.1 — The chain as data: links, gaps, forks, three strands (#7383)
- Behaviours: `things.chain.computed-from-accepted-transactions`, `things.chain.recorded-or-gap`, `things.chain.disagreements-fork`, `things.chain.three-strands`
- Tests: test_provenance_chain_payload.py, test_provenance_chain_gaps.py, test_provenance_chain_forks.py, test_provenance_chain_strands.py
- Depends on: 1.2
- Size: M


#### Step 2.2 — The chain on the life page, and exported with its citations (#7384)
- Behaviours: `things.chain.shown-on-the-life-page`, `things.chain.exported-with-citations`
- Tests: ProvenanceChainViewTests.swift, test_provenance_chain_export.py
- Depends on: 2.1
- Size: M


## Acceptance

The milestone is finished when a historian can open one object named in three sources (an inventory, a sale and a
will), see one record made of three mentions joined by links they accepted, read its sale and bequest as events with
their roles and pages, and read a chain of three holders with one recorded passage and one gap, exported as JSON-LD
that reads back unchanged.

## For the owner (open product choices)

1. **A document's own custody and the chain.** `Document.provenance_chain` holds the custody of a source as the
   archive tells it (filed, copied, scanned). Options: (a) keep it apart, as the record of the source; (b) show it in
   the same chain view, as the chain of the document taken as a thing, its steps marked as the archive's record;
   (c) convert it into statements whose source is the catalogue record. (a) changes nothing; (c) is one model.
2. **The seeded transaction kinds.** Are the two tables above the right starting list for the projects you see (colonial
   notarial records, church inventories, estate papers), and should valuation count as a transaction or only as an
   attestation of a holder? The property-act rows are a proposal from the 2026-12-26 revision; the owner accepts, renames
   or drops each. Also for the owner: add `holds in custody of` to the registry of `kg.review.relation-kinds-and-typed-amounts`
   (#8366), which the pawn, loan and deposit rows need.
3. **Three strands or one.** Show owner, keeper and place as three strands (closer to CIDOC-CRM, more to read), or one
   chain with the kind of change on each link?
4. **Answered** (the owner's ruling of 2026-11-30, quoted at `kg/kg-entities-and-statements.md` `kg.card.enslavement-is-an-event-the-source-asserts`, with `kg.card.person-is-never-under-thing`): no transaction kind takes a person in the thing role; such acts are section L's events. **A thing that is also a person's property in law.** A person held in slavery is never a thing
   (`kg.card.person-is-never-under-thing`, `kg.card.enslavement-is-an-event-the-source-asserts`); confirm that no
   transaction kind of this spec may take a person in the thing role, and that such acts are the events of
   `kg/kg-entities-and-statements.md` section L only.
5. **Restitution use.** Should the export carry the gaps in the form restitution research reads (for example, a
   flagged gap in a stated span of years), or is that a view for later?

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Backend (pytest) | y | the record, same-thing reasons, the seeded kinds, roles, the chain's links, gaps, forks and strands, the export | the files named above |
| MCP | y | a thing, its transactions and its chain are read tools; accepting a link or a transaction is refused to a model's account | `fichero-mcp/tests/test_mcp_generated.py` |
| Click-around (XCUITest, Mac) | y | a chain link opens its act; a gap shows its years | to write |
| Load | y | a thing with 500 mentions returns its chain in bounded queries | to write |
