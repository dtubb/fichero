# Source Model — Undeciphered and partly deciphered scripts — Design Spec (#5328)

> Milestone: undeciphered-scripts
> Manual: TBD — a section, "Working with a script nobody can read yet", explaining how to mark
> signs whose meaning is unknown, keep rival sign lists and rival identifications side by side,
> let a model propose segments, groupings and readings, look for patterns in how signs combine,
> record a hypothesis and test it against the corpus, and share all of it with other researchers.
>
> Design-led (Testing Constitution). **Status: DRAFT** (approved by the maintainer 2026-10-04,
> #5328; APPROVED status waits on the manual section, the Test matrix and a citing test; see
> Rulings). A slice of the source model: read
> `source-model.md` and `languages-scripts-signs.md` first. This slice builds on declared signs
> (#4939), letterforms and hands (#4935), rival readings (#4934), training sets (#4947), remote
> compute (`compute/`), and the meaning map (`explore/meaning.md`). It adds what those do not
> cover: identification as a debated judgement, rival sign lists, sign parts, machine proposals
> for unlabelled signs, the statistics of sign sequences, and hypotheses tested against the corpus.

## Intent

Some scripts cannot be read by anyone. For others only part is understood: a number system and
little else, say, as with proto-Elamite. The people working on them mark up the images, argue about
which marks are one sign and which are two, and argue about whether a small stroke changes a
sign's meaning or is a scribe's habit. They keep sign lists that other scholars dispute. They
want to move from "these are the signs" to "these are the patterns" to "this is what they might
mean", and a growing number of them use machine learning on the way.

Fichero should make that work **possible, honest and shareable**:

- **Possible:** a mark can be recorded before anyone knows what it is; several sign lists and
  several opinions about one mark can sit side by side; models can propose segments, groupings
  and identifications; and the corpus can be counted and modelled as sequences of signs.
- **Honest:** every identification says who made it and how sure they were; every statistic
  says which sign list, which identifications and which pages it was computed from, and how
  much it changes under a rival list; and a model's proposal is never mistaken for a scholar's
  judgement.
- **Shareable:** the sign list, the instances with their pictures, the rival identifications,
  the sequences and the analyses leave as standard, citable data, so other researchers can
  check the work and build on it, with or without Fichero.

This is not a decipherment engine. Fichero does not claim to read a script. It keeps the
evidence, runs the methods the field already uses, and shows their results with their
uncertainty, so the people doing the reading can argue from the same evidence.

## Prior art / best practices

- **Sign lists and concordances.** Undeciphered and early scripts are worked through numbered
  sign lists (for example GORILA for Linear A, the Mahadevan and Parpola concordances for the
  Indus script, Barthel's catalogue for rongorongo, the CDLI and Meriggi lists for proto-Elamite).
  Lists disagree on how many signs there are. Scholars cite by list and number and keep
  concordances between lists. Fichero models lists as authorities and keeps concordances as
  claims with authors, never one merged list.
- **Palaeography's model.** Archetype and DigiPal describe a mark as character, allograph and
  hand, with components and features from controlled lists. Fichero already follows it
  (`source.letterform.*`). This slice adds that the *character* itself may be unknown or disputed.
- **Distributional linguistics.** Two forms that never occur in the same context (complementary
  distribution) are likely variants of one unit; two that contrast in the same context are
  likely distinct. This is the classic test for "is this stroke significant?", and it can be
  computed from the corpus.
- **Statistics of undeciphered corpora.** Sign frequency and its distribution (Zipf), n-grams
  and conditional probabilities, positional preferences (signs that open or close an entry), and
  conditional entropy (Rao et al. 2009 for the Indus script). The entropy argument was strongly
  contested (Sproat 2010 and later), which teaches the rule this spec adopts: **every statistic is
  shown against baselines**, such as a shuffled corpus or texts in known languages and non-linguistic
  sign systems, and never on its own.
- **Machine learning on sign images.**
  - Object detection, in the YOLO family, finds sign boxes on tablets and seals.
  - Classification over a sign list proposes identifications with confidence.
  - Metric learning (Siamese or contrastive networks) and self-supervised vision encoders
    (DINOv2 and similar) give each sign picture a vector, so similar marks are near each other.
  - Clustering (HDBSCAN) proposes groups. Outlier scores flag possible new signs or bad cuts.
  - Active learning asks people to label the cases that would teach the model most.
- **Distributional embeddings of signs.** word2vec-style vectors trained on sign *sequences*
  place signs used in similar contexts near each other. Read together with visual similarity,
  they help with "these two look alike, but are they the same sign?".
- **Restoration models.** Ithaca (Assael et al. 2022) predicts missing characters of damaged
  Greek inscriptions, with ranked alternatives. A sign-sequence model can do the same for a
  broken sign, and can flag a transcription that the rest of the corpus makes improbable.
- **Annotation practice.** Double, blind annotation with agreement measured by Cohen's kappa or
  Krippendorff's alpha, followed by adjudication. Low agreement on a sign is itself evidence that
  the sign is debated.
- **Arithmetic as a check.** Where a number system is known, accounting texts that state totals
  let readings of numeral signs be checked against their sums. This method has been used on
  proto-cuneiform and proto-Elamite tablets.
- **Interchange.** TEI `<charDecl>` and `<glyph>` for signs (written for signs that
  have a code point, `source.sign.export-honest` [PARTIAL]), IIIF and W3C annotations for instances on images (`iiif.md`), and
  Hugging Face datasets and Zenodo for published sets (`source.train.*`, `compute.publish.*`).

## What exists today (and what this slice reuses)

- **Signs:** `DeclaredSign` (`models/signs.py`) and the `sign.declare` action, with `GET /api/signs` and
  `/api/signs/{id}/instances` (`api/routes/document/signs.py`). A sign can be known only by a
  list number. Instances are found by code point, so a sign with no code point cannot yet be
  gathered (`source.sign.*`, #4939). In the app, the Inspector's Signs section shows a character's
  declared sign and how many instances it has, read-only, and the Segments pane gathers every
  instance of a sign (the `Built, app half` notes on `source.sign.declared` and
  `source.sign.gather-instances` in `languages-scripts-signs.md`). Declaring, editing and searching signs have no
  surface yet (#5166).
- **Letterforms and hands:** the character, allograph and hand chain; components and features
  from open lists; and rival hand attributions with certainty and judge (`source.letterform.*`,
  `source.hand.attributed`, #4935), all [PARTIAL]. The Inspector's Hands section attributes a
  segment to a hand, the Signs section reads a character's letterform, and the Segments pane gathers
  everything in a hand (the `Built` notes on `source.hand.attributed`, `source.hand.record` and
  `source.letterform.chain` in `readings-and-apparatus.md`); comparing letterforms has no surface yet.
- **Segments:** a character or sign is a segment with an open kind, cut to its shape
  (`source.segment.one-primitive`, `source.segment.picture-by-shape`). Every segment and reading
  records its maker.
- **Readings:** rival readings coexist, and a project rule works out which counts
  (`source.reading.equal-alternatives`, `source.reading.chosen-follows-project-rule`).
- **Detection and training:** YOLO in and out (`source.format.yolo-*`, [OK]). Sign-picture training
  sets and measuring a model against ground truth are designed (`source.train.sign-pictures`,
  `source.train.measured`, #4947). Training on a cluster is designed (`compute.tune.*`, #5240).
- **Vectors:** text-only today (LanceDB through `db/embeddings.py`). There is no image vector, no
  clustering and no projection (`explore/meaning.md` says so itself). Projection and grouping
  are designed there (`explore.meaning.*`, #5030, #5033, #5035, #5036).
- **Interpretive lenses:** `kg/hermeneutic-layer.md` (#4692) applies a named lens to material.
  This slice uses it to view a corpus under a hypothesis.

## The design

### 1. A mark before a sign

A **mark** is a segment of kind sign (or character) that nobody has identified yet. It needs
nothing but its shape on the page. Students can box every mark on a tablet first and argue about
identity later. A mark's picture, position, line and neighbours are known from the start, so it
can already be counted, compared and clustered.

### 2. Identification is a judgement, and judgements compete

Saying "this mark is sign 23" is an **identification**: a claim about a mark, made by a person or
a model, with a certainty from 0 to 1, a sign list, and an optional note giving the argument. It
is the same shape as a hand attribution (`source.hand.attributed`), and it is stored the same
way, never as an overwrite.

- A mark can carry several identifications at once: two students who disagree, a model's top
  three, and the lead's adjudication.
- **Which one counts** follows the project's rule, as readings do: the adjudicated one; else the
  most certain human one; else none. Machine proposals never count until a person accepts them.
- A mark can be identified as *unclear*, *damaged* or *not a sign* (a crack, a ruling), and these
  are values in their own right. They are not missing data (`explore.count.missing-is-a-value`).
- The text of a line is **derived** from the counting identifications in reading order. So
  changing an identification changes every count, search and export that reads the line, with
  nothing to resynchronise.

### 3. Sign lists are authorities, and they disagree

- A project can hold **several sign lists**: its own, a published one it imports (CSV, TEI
  `<charDecl>`, or another Fichero project's export), and a colleague's. Each list is **versioned**.
  A sign merged, split or renumbered makes a new version, and the old one stays readable, because
  published arguments cite it.
- **Concordances** relate signs across lists: the same; splits into; merges with; the
  relation disputed. Each relation has an author and a note, like an identification.
- **One active list per view.** The corpus can be *read through* any list. Identifications made
  against list A are translated through the concordance into list B where they can be. Where they
  cannot, they are shown as unresolved, never guessed. Every count, chart and model states the
  list and version it used.

### 4. Parts of a sign, and whether they matter

A sign can be described by its **components**, such as a crossing stroke, a middle line or a
number of dots. A component is either a sub-segment drawn on the sign or a feature from the
project's list (`source.letterform.features`).

The question "does this component change the sign?" gets a tool, not just a field:

- Compare the two forms (with the component and without) by **distribution**: their positions
  in a line or entry, and the signs before and after them. The tool reports whether they behave
  alike (complementary or overlapping distribution, suggesting variants) or contrast (minimal
  pairs, suggesting different signs). It shows the evidence instances, the counts, and how much
  data the answer rests on.
- Compare them by **context** as well: covariates such as site, period, object type, hand and
  scribe. A variant that follows the site or the period is more likely a regional or dated habit
  than a difference in meaning.
- The answer is recorded as a **hypothesis** (section 8), with its evidence. The sign list is
  not changed automatically.

### 5. Ground truth with students

- **Campaigns** assign pages or tablets to annotators under a named, versioned guideline
  (`source.reading.author-and-guideline`). Annotation can be blind, so annotators don't see each
  other's identifications until they have finished.
- **Agreement** is measured per sign, per annotator and per page (Cohen's kappa for pairs,
  Krippendorff's alpha for more). The signs people most disagree on are listed. That list is
  itself a finding: where the sign list is weakest.
- **Adjudication** is a separate step. The lead sees the rival identifications side by side,
  with the pictures, and records a decision, which is again an identification with its maker.

### 6. Models that propose

Each of these leaves its output as a **pass** of proposals with the model's maker (a mark, an
identification or a grouping), never as accepted fact (`source.pass.never-overwrites`).

- **Find the signs.** A detector (YOLO family, trained from the students' boxes) proposes marks
  on new images. Kraken proposes lines where the script has them.
- **Propose identities.** A classifier trained on the current list proposes the top few signs
  for each mark, with confidence.
- **Picture vectors.** Every mark's picture gets a vector from a named image encoder: a pretrained
  self-supervised one (DINOv2, Oquab et al. 2023, or similar), or one fine-tuned on the project's identified marks. "More like this mark"
  then works across the whole corpus, and the meaning map (`explore.meaning.view-mode`) can lay
  marks out by look.
- **Propose groups.** Clustering over the picture vectors proposes "these marks may be one sign".
  Each group says how **stable** it is, that is, whether it survives re-running on resampled data.
  The odd ones out are listed as candidate new signs or bad cuts.
- **Ask the right questions.** Active learning orders the marks so that annotators label first
  the ones the model is least sure of, or that would most change it.
- **Measured honestly.** Every model reports its accuracy on marks it was not trained on, split by
  tablet or manuscript, never by line (`source.train.split-by-manuscript`). It reports per sign,
  so rare signs aren't hidden behind common ones.
- **Where it runs.** Small jobs run on the Mac and throttle themselves (the "machine always
  useful" rule). Training a detector, a classifier or an encoder, and embedding tens of thousands
  of marks, can go to a cluster as a job (`compute.job.*`, `compute.tune.*`). Results land as passes
  (`compute.land.*`).

### 7. Patterns in how signs combine

Analyses read the corpus as **sequences of signs**: the counting identifications, through one
sign list, over a chosen set of pages, lines or entries.

- **Counts:** frequency of each sign, rank against frequency, hapax signs, and signs by position
  (first, last, alone).
- **Sequences:** n-grams, and the probability of a sign given the one or two before it
  ("after A and B, C is likely; D is never seen"). Recurring groups are proposed as possible
  words or formulae (repeated-sequence and minimum-description-length segmentation).
- **Signs by their company:** sequence-trained vectors put signs used in similar contexts near
  each other. Shown beside the picture vectors, they separate "look alike and behave alike" from
  "look alike and behave differently".
- **Prediction:** a sign-sequence model, from an n-gram model up to a small transformer, does
  three jobs:
  - it proposes ranked candidates for a damaged or missing sign, as a restoration;
  - it flags identifications the rest of the corpus makes improbable, as a check for errors;
  - it scores how well each rival sign list or hypothesis explains the corpus (held-out
    likelihood).
- **Structure:** for texts with a layout (headings, entries, totals), the position of a sign
  within an entry is a variable like any other.
- **Known subsystems:** where some signs' values are known (a number system), those values are
  entered, and arithmetic checks run where a text states a total. A failed sum flags the readings
  of its entries for checking.

Every result is **shown with its controls**:
- the same statistic on a shuffled version of the corpus;
- on reference corpora where the project supplies them (a known language, a non-linguistic sign
  system);
- under each rival sign list, as a sensitivity check.

A result that does not stand clear of its baselines says so. The meaning map's rule applies
here too: a distance or a score is not a measurement of meaning
(`explore.meaning.distance-is-not-a-measurement`).

### 8. Hypotheses are records, and they can be tried on

A **hypothesis** ("sign 23 is the numeral ten"; "the middle stroke is a variant, not a new
sign"; "the sign before a total is a commodity sign") is a record with:
- an author;
- a statement;
- the evidence it cites (marks, analyses and texts, each by link);
- a status: proposed, supported, contradicted or withdrawn;
- a discussion.

A hypothesis can be **applied as a lens** (`kg/hermeneutic-layer.md`): the corpus is re-read
under it, with values or merges substituted, and every analysis can be re-run to show what
changes. Fichero never applies a hypothesis to the stored identifications on its own. Accepting
one is a person's act, recorded with its maker and undoable.

### 9. Sharing it with other researchers

- **A citable package.** It contains:
  - the sign list (all versions) and the concordances;
  - every mark, with its picture and its IIIF location on the page (`iiif.md`);
  - every identification, with maker and certainty;
  - the sequences, read through any list;
  - the analyses, with their inputs.

  The package leaves as CSV and Parquet, TEI, W3C annotations, and a Hugging Face dataset, with
  the rights and licence of the images and of the work (#4953). It can be published to Zenodo
  for a DOI.
- **Reproducible analyses.** Every analysis is saved as a recipe: its inputs (list version, page
  set, identification rule, model versions) and its method. It can be re-run in Fichero, or
  exported as a notebook that reproduces it from the package without Fichero.
- **Importing another team's work.** Another team's package imports as their list, their
  identifications and their hypotheses, all attributed to them, beside the project's own,
  never merged into it.

### 10. Seeing signs, and correcting them where you see them

Arguing about signs is done with the pictures in front of you. Each of these is a **view mode
over a selection of marks**: a sign, a group the model proposed, a page, a search. Each one is
**also a place to correct**. Selecting marks in any view and identifying them, splitting them
off, merging them into another sign or marking them unclear is an identification with its
maker, audited and undoable. Every mark in every view opens its page with the mark highlighted.

- **Instance sheet.** Every instance of a sign (or a proposed group) as a grid of its cut
  pictures, at one scale and aligned on their centres. It can be sorted or grouped by:
  - closeness to the typical form (the odd ones out first or last);
  - confidence;
  - who identified it;
  - site, period, hand or object type.

  Dragging instances onto another sign re-identifies them. This is the main working view.
- **Side by side.** Two signs, or two proposed groups, as two sheets with their distribution
  test (section 4) between them: "do these behave as one sign?" answered next to "do they look
  like one?".
- **Overlay.** The instances of a sign superimposed, as an average image and a variance image,
  to show the typical form and where scribes differed. The difference between two signs'
  averages shows exactly which part sets them apart, the middle stroke for example.
- **Map of the picture space.** Every mark as its thumbnail, placed by its picture vector,
  projected to two dimensions with the method named (`explore.meaning.methods-are-named`). It can
  be coloured by:
  - the current identification;
  - the annotator;
  - the model's proposal;
  - site or period;
  - agreement.

  Marks whose identification differs from their neighbours' stand out. A lasso selects a
  region of the map for identifying. The projection's distortions are stated, since distance on
  the map is not a measurement (`explore.meaning.distance-is-not-a-measurement`).
- **Two maps, linked.** The picture-space map beside the context-space map (section 7): selecting
  a sign in one lights it in the other, so "looks alike" and "used alike" are read together.
- **Confusion grid.** Rows are one judge's identifications and columns another's: two students,
  a student and the lead, or the model and the people. Each cell opens its instances, so the
  pairs of signs people confuse can be seen and corrected.
- **Sign in context.** Every occurrence of a sign, lined up on the sign with its neighbours to
  the left and right (keyword in context, as in `explore.corpus.keyword-in-context`, but with sign
  pictures), sortable by the sign before or after.
- **Variation across place and time.** A sign as small multiples: one cell per site, period or
  hand, each holding its typical form and count. This shows whether a variant is a place's or a
  period's habit.
- **Components.** Instances filtered by a component, with or without it, and the component
  highlighted on each picture.
- **Sequence views.** A transition diagram (which signs follow which, with arrow widths by
  probability, against the baseline) and a position grid (signs against position in a line or
  entry). Clicking a cell opens the instances.
- **The sign list as a table.** Every sign with its picture, its numbers in each list, its
  frequency, its agreement score and its open hypotheses, sortable. This is the index the other
  views open from.

The same selection carries from view to view, so a group found on the map can be checked on an
instance sheet, overlaid, tested by distribution and corrected, without being lost.

### 11. Tablets and seals: 3D sources and vector glyphs (2026-10-01)

Cuneiform and other impressed or carved writing is not ink: a wedge is a dent in clay, and a
photograph shows its shadow, which changes with the light.

- **3D and many-light sources are read as sources.** A 3D scan (PLY, OBJ or glTF; GigaMesh's
  curvature renderings of cuneiform scans are the field's precedent) or an RTI or raking-light
  set (one object photographed under many lights) comes in as a source of its own kind. Fichero
  makes its **renditions**: views lit from chosen angles, a curvature map where wedges stand out.
  Segmenting, models and people work on those renditions like any page image, and every segment
  names the rendition it was drawn on; a segment can also keep where it lies on the 3D surface.
- **A sign can become a vector glyph.** Three ways, from crudest to best:
  - **tracing** the sign's picture (a fallback, good for ink, poor for impressed signs);
  - **detecting the wedges**, each as a head point, a direction and a length, with the same
    detector machinery as layout (`compute.tune.yolo-layout`), and drawing each as a clean wedge.
    This is the main path for cuneiform: the glyph says how the sign is built (how many wedges,
    at what angles), so variants can be compared by structure;
  - **a vision model's SVG**, as a draft for a person to correct; every correction is training data
    for the wedge detector.
- The vector glyph becomes the sign's picture in the sign list and each instance's own form;
  where Unicode has the sign, a standard cuneiform font draws the conventional form beside it.

### 12. The order of the leaves (2026-10-06, #5548)

A manuscript can be read in the wrong order because it was bound wrongly. In October 2026 Colin
Layfield and Lisa Fagin Davis (*Digital Medievalist*) argued that the Voynich manuscript's leaves
were stacked like folded cards rather than nested, and used latent semantic analysis of each page's
text to infer which sheets were once next to each other. Fichero supports this for any manuscript,
deciphered or not:
- **A collation model.** Leaves, conjugate bifolia, quires and the binding order are recorded on the
  source; a page has a physical position (where it is bound) and a reading position (where it
  belongs), kept apart as the page model's physical and logical orders.
- **Adjacency from evidence.** Page-to-page similarity from the text (topic models, latent semantic
  analysis, embeddings; over sign sequences where the script is undeciphered), from layout and hand,
  and from physical marks (stains, offsets, catchwords, quire signatures) ranks which sheets were
  once neighbours, each with its reasons.
- **Reorderings are hypotheses** (§8): tried on without changing the source, compared by how coherent
  the text runs become, and shared.
- **Seen.** A collation diagram drawn from the model, and the pages placed in a 2D or 3D map by
  similarity (#5549) so neighbours and outliers can be seen.
The Voynich (Beinecke MS 408, published through IIIF) is the first test material; the licence of
its transcriptions is checked before use.

## Behaviors

Tablets and vector glyphs:
- `decipher.source.3d-and-rti` — **[GAP]** (#5366) a 3D scan or an RTI set is a source; its renditions (lit
  views, a curvature map) are what segmenting and models read, and each segment names its rendition.
- `decipher.glyph.vector` — **[GAP]** (#5366) a sign's instance can be turned into a vector glyph by tracing,
  by detecting its wedges (head, direction, length), or from a vision model's SVG drafted for
  correction.

Seeing and correcting:
- `decipher.see.correct-in-any-view` — **[GAP]** (#5339) selecting marks in any of these views lets a
  person identify, split, merge or mark them unclear, audited and undoable, and every mark opens
  its page with the mark highlighted.
- `decipher.see.instance-sheet` — **[GAP]** (#5339) every instance of a sign or group is shown as an
  aligned grid of pictures, sortable by closeness to the typical form, confidence, judge and
  context, and dragging instances re-identifies them.
- `decipher.see.side-by-side` — **[GAP]** (#5339) two signs or groups are shown as two sheets with their
  distribution test between them.
- `decipher.see.overlay` — **[GAP]** (#5339) a sign's instances are superimposed as average and variance
  images, and two signs' averages can be differenced.
- `decipher.see.picture-map` — **[GAP]** (#5339) marks are laid out as thumbnails by picture vector, with
  the method and its distortions named, coloured by identification, judge, proposal, context or
  agreement, with a lasso to select.
- `decipher.see.linked-maps` — **[GAP]** (#5339) the picture-space and context-space maps are linked, so
  selecting a sign in one lights it in the other.
- `decipher.see.confusion-grid` — **[GAP]** (#5339) one judge's identifications against another's, with
  each cell opening its instances.
- `decipher.see.in-context` — **[GAP]** (#5339) every occurrence of a sign is lined up with its
  neighbours, as pictures, and sortable by the sign before or after.
- `decipher.see.variation` — **[GAP]** (#5339) a sign is shown as small multiples by site, period or hand.
- `decipher.see.components` — **[GAP]** (#5339) instances are filtered by a component and the component
  is highlighted on each picture.
- `decipher.see.sequences` — **[GAP]** (#5339) a transition diagram and a position grid, against the
  baseline, with each cell opening its instances.
- `decipher.see.list-table` — **[GAP]** (#5339) the sign list as a sortable table with picture, numbers in
  each list, frequency, agreement and open hypotheses.
- `decipher.see.selection-carries` — **[GAP]** (#5339) the same selection carries from view to view.

Marks and identifications:
- `decipher.mark.before-sign` — **[GAP]** (#5329) a mark can be recorded with only its shape and
  no identification, and is counted, compared and clustered as a mark.
- `decipher.ident.is-a-judgement` — **[GAP]** (#5329) identifying a mark as a sign is a claim
  with its maker, certainty, sign list and note, and never overwrites another identification.
- `decipher.ident.rivals-coexist` — **[GAP]** (#5329) a mark can carry several identifications
  at once, from people and models, shown side by side.
- `decipher.ident.counting-rule` — **[GAP]** (#5329) which identification counts follows the
  project's rule; a machine proposal never counts until a person accepts it.
- `decipher.ident.unclear-is-a-value` — **[GAP]** (#5329) unclear, damaged and not-a-sign are
  values, counted as such.
- `decipher.text.derived-from-identifications` — **[GAP]** (#5329) a line's text is worked out
  from its counting identifications, so a change reaches every count, search and export.
- `decipher.instances.without-code-point` — **[GAP]** (#4939) every instance of a sign is gathered with
  its picture, including a sign with no code point, found through the identifications that name it
  (extends `source.sign.gather-instances`, which finds instances by code point only).

Sign lists:
- `decipher.list.several` — **[GAP]** (#5330) a project holds several sign lists, its own and
  imported ones, each attributed.
- `decipher.list.versioned` — **[GAP]** (#5330) a merge, split or renumbering makes a new version
  of a list, and earlier versions stay readable and citable.
- `decipher.list.import` — **[GAP]** (#5330) a published list imports from CSV, TEI `<charDecl>`,
  or another project's export (closes the "importing someone else's list" half of
  `source.sign.project-list`).
- `decipher.concordance.claims` — **[GAP]** (#5330) relations between signs in different lists
  (same, splits, merges, disputed) are claims with authors.
- `decipher.list.read-through` — **[GAP]** (#5330) the corpus can be read through any list;
  identifications that cannot be translated are shown as unresolved; every result names the list
  and version it used.

Parts of signs:
- `decipher.parts.recorded` — **[PARTIAL]** (#4935) a sign's components are recorded as sub-segments or
  features. **Built:** features from open lists, engine side (`source.letterform.features`).
- `decipher.parts.distribution-test` — **[GAP]** (#5331) two forms that differ by a component are
  compared by position and neighbours, and the tool reports complementary, overlapping or
  contrastive distribution, with the evidence and the amount of data.
- `decipher.parts.covariates` — **[GAP]** (#5331) the same comparison runs against site, period,
  object type, hand and scribe.

Ground truth:
- `decipher.campaign.blind` — **[GAP]** (#5329) a campaign assigns pages to annotators under a
  versioned guideline. In a blind campaign the engine withholds other annotators' identifications
  of the campaign's marks from each annotator (reads and the gathered instances alike) until the
  campaign is closed or the annotator has finished their pages.
- `decipher.campaign.agreement` — **[GAP]** (#5329) agreement is measured per sign, annotator and
  page, and the most-disputed signs are listed.
- `decipher.campaign.adjudication` — **[GAP]** (#5329) the lead adjudicates rival
  identifications side by side, and the decision is an identification with its maker.

Models:
- `decipher.model.detect` — **[PARTIAL]** (#5332) a detector trained from the project's boxes
  proposes marks as a pass. **Built:** YOLO in and out (`source.format.yolo-*`).
- `decipher.model.classify` — **[GAP]** (#5332) a classifier over the active list proposes the top
  few identities for each mark, with confidence, as machine identifications.
- `decipher.model.picture-vectors` — **[GAP]** (#5332) every mark's picture has a vector from a named
  encoder, and "more like this mark" works across the corpus.
- `decipher.model.groups-with-stability` — **[GAP]** (#5332) clustering proposes groups of marks,
  each with its stability under resampling, and lists the odd ones out.
- `decipher.model.active-learning` — **[GAP]** (#5332) annotators can be shown first the marks the
  model is least sure of.
- `decipher.model.measured-per-sign` — **[GAP]** (#4947) a model reports accuracy on held-out tablets,
  per sign.
- `decipher.model.runs-where-it-fits` — **[GAP]** (#5240) training and large embedding jobs can run on
  a cluster, and their results land as passes.

Sequences:
- `decipher.seq.counts` — **[GAP]** (#5333) frequency, rank and frequency, hapaxes, and position
  within a line or entry, for any page set read through any list.
- `decipher.seq.ngrams` — **[GAP]** (#5333) n-grams and the probability of a sign given those before
  it, with the instances behind each number.
- `decipher.seq.recurring-groups` — **[GAP]** (#5333) recurring sign groups are proposed as possible
  words or formulae.
- `decipher.seq.context-vectors` — **[GAP]** (#5333) signs get vectors from the contexts they occur in,
  shown beside their picture vectors.
- `decipher.seq.restore` — **[GAP]** (#5333) a damaged or missing sign gets ranked candidates from a
  sign-sequence model.
- `decipher.seq.flag-improbable` — **[GAP]** (#5333) identifications the corpus makes improbable are
  flagged for checking.
- `decipher.seq.compare-lists` — **[GAP]** (#5333) rival lists and hypotheses are scored by how well
  they explain held-out text.
- `decipher.seq.baselines` — **[GAP]** (#5333) every statistic is shown beside a shuffled corpus,
  any reference corpora, and each rival list; a result that does not stand clear says so.

Known subsystems and hypotheses:
- `decipher.known.values` — **[GAP]** (#5334) known values (a number system) can be entered for
  signs.
- `decipher.known.sums-check` — **[GAP]** (#5334) where a text states a total, the sum is checked and
  a failure flags the entries' readings.
- `decipher.hyp.record` — **[GAP]** (#5334) a hypothesis is a record with author, statement, linked
  evidence, status and discussion.
- `decipher.hyp.as-lens` — **[GAP]** (#5334, #4692) a hypothesis can be applied as a lens. Every
  `decipher.seq.*` and `decipher.parts.*` analysis accepts a lens and returns its result under the
  lens beside the result without it, and both are saved with the analysis recipe. Stored
  identifications do not change.
- `decipher.hyp.accept-is-a-person` — **[GAP]** (#5334) accepting a hypothesis into the
  identifications is a person's audited, undoable act.

Sharing:
- `decipher.share.package` — **[GAP]** (#5335) the list, concordances, marks with pictures and IIIF
  locations, identifications, sequences and analyses leave as one package (CSV and Parquet, TEI,
  W3C annotations, Hugging Face dataset), with rights and licence.
- `decipher.share.publish` — **[GAP]** (#5335) a package can be published for a DOI
  (`compute.publish.*`).
- `decipher.share.recipes` — **[GAP]** (#5335) every analysis is a re-runnable recipe, exportable
  as a notebook that works from the package alone.
- `decipher.share.import-attributed` — **[GAP]** (#5335) another team's package imports beside the
  project's own, attributed and never merged.

## Build order

### Stage 1 — Marks and identifications

#### Step 1.1 — A mark with no identification, and identifications as rival claims with a maker (#5329)
- Behaviours: `decipher.mark.before-sign`, `decipher.ident.is-a-judgement`, `decipher.ident.rivals-coexist`, `decipher.ident.unclear-is-a-value`
- Tests: fichero-server/tests/unit/api/ (to write: test_sign_identifications)
- Size: M

#### Step 1.2 — The project's rule says which identification counts, and a line's text follows it (#5329)
- Behaviours: `decipher.ident.counting-rule`, `decipher.text.derived-from-identifications`
- Tests: fichero-server/tests/unit/api/ (to write: test_sign_identifications), fichero-server/tests/unit/api/ (to write: test_line_text_from_identifications)
- Depends on: 1.1
- Size: M

#### Step 1.3 — A sign's instances are gathered through its identifications, code point or not (#4939)
- Behaviours: `decipher.instances.without-code-point`
- Tests: fichero-server/tests/unit/api/test_declared_signs.py (extended)
- Depends on: 1.2
- Size: S

### Stage 2 — Sign lists

#### Step 2.1 — A project holds several attributed sign lists, each with versions that stay readable (#5330)
- Behaviours: `decipher.list.several`, `decipher.list.versioned`
- Tests: fichero-server/tests/unit/api/ (to write: test_sign_lists), fichero-server/tests/unit/api/test_declared_signs.py (extended)
- Depends on: 1.1
- Size: M

#### Step 2.2 — A published list imports from CSV, TEI or another project's export (#5330)
- Behaviours: `decipher.list.import`
- Tests: fichero-server/tests/unit/formats/ (to write: test_sign_list_import), fichero-server/tests/unit/formats/test_tei.py (extended)
- Depends on: 2.1
- Size: M

#### Step 2.3 — Concordances are claims with authors, and the corpus reads through any list (#5330)
- Behaviours: `decipher.concordance.claims`, `decipher.list.read-through`
- Tests: fichero-server/tests/unit/api/ (to write: test_sign_lists), fichero-server/tests/unit/api/ (to write: test_line_text_from_identifications)
- Depends on: 1.2, 2.1
- Size: M

### Stage 3 — Ground truth with annotators

#### Step 3.1 — A blind campaign withholds other annotators' identifications until it closes (#5329)
- Behaviours: `decipher.campaign.blind`
- Tests: fichero-server/tests/unit/api/ (to write: test_annotation_campaigns)
- Depends on: 1.1
- Size: M

#### Step 3.2 — Agreement per sign, annotator and page, and the lead's adjudication (#5329)
- Behaviours: `decipher.campaign.agreement`, `decipher.campaign.adjudication`
- Tests: fichero-server/tests/unit/api/ (to write: test_annotation_campaigns)
- Depends on: 1.2, 3.1
- Size: M

### Stage 4 — Parts of signs

#### Step 4.1 — A sign's components are recorded as sub-segments as well as features (#4935)
- Behaviours: `decipher.parts.recorded`
- Tests: fichero-server/tests/unit/api/test_letterforms.py (extended)
- Size: S

#### Step 4.2 — Two forms that differ by a component are compared by distribution and by context (#5331)
- Behaviours: `decipher.parts.distribution-test`, `decipher.parts.covariates`
- Tests: fichero-server/tests/unit/api/ (to write: test_sign_distribution)
- Depends on: 1.2, 4.1
- Size: M

### Stage 5 — Sequences of signs

#### Step 5.1 — Counts and n-grams over any page set and list, each beside its baselines (#5333)
- Behaviours: `decipher.seq.counts`, `decipher.seq.ngrams`, `decipher.seq.baselines`
- Tests: fichero-server/tests/unit/api/ (to write: test_sign_sequences)
- Depends on: 1.2, 2.3
- Size: M

#### Step 5.2 — Recurring groups are proposed, and signs get vectors from their contexts (#5333)
- Behaviours: `decipher.seq.recurring-groups`, `decipher.seq.context-vectors`
- Tests: fichero-server/tests/unit/api/ (to write: test_sign_sequences)
- Depends on: 5.1
- Size: M

#### Step 5.3 — A sequence model restores a damaged sign, flags improbable identifications and scores rival lists (#5333)
- Behaviours: `decipher.seq.restore`, `decipher.seq.flag-improbable`, `decipher.seq.compare-lists`
- Tests: fichero-server/tests/unit/api/ (to write: test_sign_sequence_model)
- Depends on: 5.1
- Size: M

### Stage 6 — Known values and hypotheses

#### Step 6.1 — Known values are entered for signs, and stated totals are checked against their sums (#5334)
- Behaviours: `decipher.known.values`, `decipher.known.sums-check`
- Tests: fichero-server/tests/unit/api/ (to write: test_sign_values_and_sums)
- Depends on: 1.2
- Size: M

#### Step 6.2 — A hypothesis is a record, and accepting one is a person's undoable act (#5334)
- Behaviours: `decipher.hyp.record`, `decipher.hyp.accept-is-a-person`
- Tests: fichero-server/tests/unit/api/ (to write: test_sign_hypotheses)
- Depends on: 1.1
- Size: M

#### Step 6.3 — A hypothesis is applied as a lens, and each analysis answers with and without it (#5334)
- Behaviours: `decipher.hyp.as-lens`
- Tests: fichero-server/tests/unit/api/ (to write: test_sign_hypotheses), fichero-server/tests/unit/api/test_routes_hermeneutics.py (extended)
- Depends on: 4.2, 5.1, 6.2
- Size: M

### Stage 7 — Models that propose

#### Step 7.1 — A detector trained from the project's boxes proposes marks as a pass (#5332)
- Behaviours: `decipher.model.detect`
- Tests: fichero-server/tests/unit/training/test_yolo_regions_training.py (extended), fichero-server/tests/unit/formats/test_hocr_and_yolo.py (extended)
- Depends on: 1.1
- Size: M

#### Step 7.2 — Every mark's picture has a vector from a named encoder, and "more like this mark" works (#5332)
- Behaviours: `decipher.model.picture-vectors`
- Tests: fichero-server/tests/unit/api/ (to write: test_mark_picture_vectors)
- Depends on: 1.1
- Size: M

#### Step 7.3 — A classifier proposes identities, measured per sign on held-out tablets (#5332)
- Behaviours: `decipher.model.classify`, `decipher.model.measured-per-sign`
- Tests: fichero-server/tests/unit/training/ (to write: test_sign_classifier)
- Depends on: 1.1, 2.1
- Size: M

#### Step 7.4 — Clustering proposes groups with their stability, and marks are ordered for labelling (#5332)
- Behaviours: `decipher.model.groups-with-stability`, `decipher.model.active-learning`
- Tests: fichero-server/tests/unit/api/ (to write: test_mark_groups)
- Depends on: 7.2, 7.3
- Size: M

#### Step 7.5 — Training and large embedding jobs run on a cluster and land as passes (#5240)
- Behaviours: `decipher.model.runs-where-it-fits`
- Tests: fichero-server/tests/unit/training/test_train_on_a_cluster_5769.py (extended)
- Depends on: 7.2, 7.3
- Size: M

### Stage 8 — Sharing

#### Step 8.1 — The list, marks, identifications, sequences and analyses leave as one package (#5335)
- Behaviours: `decipher.share.package`
- Tests: fichero-server/tests/unit/export/ (to write: test_sign_package)
- Depends on: 2.3, 5.1
- Size: M

#### Step 8.2 — Every analysis is a recipe that re-runs, and exports as a notebook (#5335)
- Behaviours: `decipher.share.recipes`
- Tests: fichero-server/tests/unit/export/ (to write: test_sign_analysis_recipes)
- Depends on: 5.1, 8.1
- Size: M

#### Step 8.3 — Another team's package imports beside the project's own, and a package is published for a DOI (#5335)
- Behaviours: `decipher.share.import-attributed`, `decipher.share.publish`
- Tests: fichero-server/tests/unit/export/ (to write: test_sign_package)
- Depends on: 8.1
- Size: M

### Stage 9 — Tablets: 3D sources and vector glyphs

#### Step 9.1 — A 3D scan or RTI set is a source, and each segment names the rendition it was drawn on (#5366)
- Behaviours: `decipher.source.3d-and-rti`
- Tests: fichero-server/tests/unit/importers/ (to write: test_3d_and_rti_sources), fichero-server/tests/unit/api/test_renditions_route.py (extended)
- Size: M

#### Step 9.2 — A sign's instance becomes a vector glyph by tracing, by its wedges or from a model's draft (#5366)
- Behaviours: `decipher.glyph.vector`
- Tests: fichero-server/tests/unit/api/ (to write: test_sign_vector_glyphs)
- Depends on: 1.1
- Size: M

### Stage 10 — Seeing and correcting, in the app

#### Step 10.1 — The Signs view: the sign list as a table, and a sign's instance sheet (#5339)
- Behaviours: `decipher.see.list-table`, `decipher.see.instance-sheet`
- Tests: fichero-server/tests/unit/api/ (to write: test_sign_lists), fichero/Tests/Unit/general/Views/Signs/ (to write: SignListTableTests), fichero/Tests/Unit/general/Views/Signs/ (to write: SignInstanceSheetTests)
- Depends on: 1.3, 2.1
- Size: M

#### Step 10.2 — Marks are corrected in any view, and the selection carries between views (#5339)
- Behaviours: `decipher.see.correct-in-any-view`, `decipher.see.selection-carries`
- Tests: fichero/Tests/Unit/general/Views/Signs/ (to write: SignSelectionAndCorrectionTests)
- Depends on: 10.1
- Size: M

#### Step 10.3 — A sign in context, the transition diagram and the position grid (#5339)
- Behaviours: `decipher.see.in-context`, `decipher.see.sequences`
- Tests: fichero/Tests/Unit/general/Views/Signs/ (to write: SignSequenceViewsTests)
- Depends on: 5.1, 10.1
- Size: M

#### Step 10.4 — Two signs side by side, instances by component, and a sign across place and time (#5339)
- Behaviours: `decipher.see.side-by-side`, `decipher.see.components`, `decipher.see.variation`
- Tests: fichero/Tests/Unit/general/Views/Signs/ (to write: SignComparisonViewsTests)
- Depends on: 4.2, 10.1
- Size: M

#### Step 10.5 — A sign's instances overlaid as average and variance images (#5339)
- Behaviours: `decipher.see.overlay`
- Tests: fichero-server/tests/unit/api/ (to write: test_sign_overlay), fichero/Tests/Unit/general/Views/Signs/ (to write: SignOverlayTests)
- Depends on: 10.1
- Size: M

#### Step 10.6 — The map of the picture space, linked to the map of the context space (#5339)
- Behaviours: `decipher.see.picture-map`, `decipher.see.linked-maps`
- Tests: fichero/Tests/Unit/general/Views/Signs/ (to write: SignPictureMapTests)
- Depends on: 5.2, 7.2, 10.2
- Size: M

#### Step 10.7 — The confusion grid of one judge against another (#5339)
- Behaviours: `decipher.see.confusion-grid`
- Tests: fichero/Tests/Unit/general/Views/Signs/ (to write: SignConfusionGridTests)
- Depends on: 3.2, 10.1
- Size: S

## Documentation matrix, preview harness, accessibility identifiers, UX completeness

Filled at approval, from the surfaces this spec settles (see Open questions). Listed here as
missing so the gap is visible: none of the four is written yet. [MISSING]

## Test matrix

To be filled at approval. The fixtures are real, openly licensed corpora: a public proto-Elamite or
proto-cuneiform set (CDLI) for numerals and sums, and a small Linear A set with two published
sign lists and their concordance, for list versions and concordances.
They are not invented signs. The statistics tests pin both a known result on a reference corpus
and its baseline.

## Rulings

- **2026-10-04 (#5328): the spec is approved by the maintainer with its four recommendations.**
  (1) A Signs view holds the sign list and the marks, and the analyses live in Explore, linked both
  ways. (2) A general self-supervised image encoder ships first; fine-tuning one is a job (cluster
  or Mac) once a project has enough identified marks. (3) A project counts the adjudicated
  identification, else the most certain human one, and the rule is shown on every result. (4)
  Fichero ships two small openly licensed reference corpora for baselines, and projects add their
  own. Status stays DRAFT: approved by the maintainer 2026-10-04; APPROVED status waits on a
  `Manual:` section (it reads TBD), a filled Test matrix and a test that cites this spec.

## Open questions

All four answered 2026-10-04 by taking each recommendation; see Rulings. Kept for the reasoning.

1. **Answered** (maintainer 2026-10-04: undeciphered scripts approved as recommended): As the spec recommends. **Where does this live in the app?** As its own view mode for a project ("Signs"), holding
   the list, marks, groups and analyses, with the analysis charts in Explore. Or spread across
   the Inspector, the Segments pane and Explore. Recommendation: a Signs view for the list and
   marks, and Explore for analyses, linked both ways.
2. **Answered** (maintainer 2026-10-04: undeciphered scripts approved as recommended): As the spec recommends. **Which image encoder ships first?** A general self-supervised encoder works on day one but
   knows nothing about the script. A fine-tuned one needs identified marks. Recommendation: ship
   the general one, and make fine-tuning a job (cluster or Mac) once a project has enough marks.
3. **Answered** (maintainer 2026-10-04: undeciphered scripts approved as recommended): As the spec recommends. **Default counting rule** for identifications in a project with students: the adjudicated one
   only, or also the most certain human one when nobody has adjudicated? Recommendation: the
   adjudicated one, else the most certain human one, with the rule shown on every result.
4. **Answered** (maintainer 2026-10-04: undeciphered scripts approved as recommended): As the spec recommends. **Reference corpora** for baselines: does Fichero ship some (a known language, a
   non-linguistic sign system), or does each project bring its own? Recommendation: ship two small
   openly licensed ones, and let projects add their own.
