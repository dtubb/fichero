# Capture and Clip — Design Spec (#2364)

> Milestone: capture
> Manual: TBD — the user manual needs "Capturing and clipping": how to clip a web page, an image, a
> selection or a part of the screen into a project from the Mac and from the phone; that every capture keeps
> its address, the date it was taken and its citation; where a capture lands; and that what the research
> agent captures waits in Staged, marked as the agent's, until the person keeps or discards it.

> Design-led (Testing Constitution). Creative director owns intent; tests enforce it; code
> makes them pass. **Status: DRAFT — awaiting approval before tests/code.**
> Written 2026-12-01 at the owner's request ("write a capture spec; we can use it within the researcher agent
> as well"). Tags: **[OK]** built and tested · **[PARTIAL]** built, unproven or partly wired · **[GAP]**
> intended, never built · **[BROKEN]** the code contradicts the intent · **[PROPOSED]** an idea, not committed to.
>
> **What this spec owns:** the capture record, the one capture action, its doors (the Mac, the phone, the
> research agent) and the rules that say where an incoming capture goes. **What it points at:** the pipeline
> from a file arriving to a readable node is `importer/importer.md`'s; Staged, Accept and Reject are
> `ui/research.md`'s and `ui/research-agent.md`'s; the registry, the audit row and undo are
> `harness/audited-action-layer.md`'s; the phone's screens are `ui/iphone-ipad.md`'s.
>
> **Ids that move here.** `importer/importer.md` lists seven capture lines under "Triaged from the backlog":
> `importer.capture-queue-camera-intake`, `importer.capture-batches-are-normal-evidence`, `importer.clip-intake`,
> `importer.clip-is-first-class-material`, `importer.capture-rules-by-person`,
> `importer.capture-upload-is-idempotent` and `importer.url-and-share-in-entry-point`. This spec restates each as
> `capture.*` with its acceptance. In `importer/importer.md` the first six are now one pointer line to this spec
> (2026-12-01: that spec passed 800 lines); `importer.url-and-share-in-entry-point` (#2106) left it on 2026-12-06 and is owned here.

## Intent (the design)

A capture is anything brought into a project from outside the project's own files with a record of where it
came from: a web page, an image on a page, a selection of text, a part of the screen, a file behind a link, a
photograph of a page taken with the phone. The person should OBSERVE four things. First, one gesture brings
the thing in (Clip in the web pane, the system Share sheet, a Service, the phone's camera), and it appears in
the project as an ordinary document, read, searched and run through recipes like a dropped file. Second, the
document says where it came from: its address, the date and time it was taken, who took it, and a citation
made from what the page itself declares. Third, the original as it was received is kept beside the clean text
made from it, and the two are told apart. Fourth, a capture made by the research agent is marked as the
agent's and waits where the person reviews it; the person keeps it or discards it, and the agent cannot keep
its own.

There are two users of one path. A person clips. The research agent (owner ruling 2026-11-28, `ui/research.md`:
agentic research has its own window with a browser) captures what it finds. Both call ONE registered action,
`capture.create`, through the audited action layer; the document is made by the same ingest function a
dropped file goes through (`fichero_server.importers.ingest.ingest_file`, the function `import.file` calls).
There is no second import path and no capture-only record type.

Where it lives today: the engine's two research saves
(`fichero-server/src/fichero_server/api/routes/research/tools.py`, `document-fetch` and `browser-save`), the
phone's queue (`fichero/fichero/Models/MobileCaptureQueue.swift` and its extensions,
`fichero/fichero/Views/Capture/`), the Mac's Capture settings tab
(`fichero/fichero/Views/Settings/Sharing/CaptureSettingsView.swift`), the embedded browser
(`fichero/fichero/Views/Chat/Research/ResearchBrowserPane.swift`), and the document's own fields
(`provenance_chain`, `image_provenance`, `source_metadata` in
`fichero-server/src/fichero_server/models/__init__.py`).

## What exists today (grounded, read 2026-12-01)

| What | Where | State |
|------|-------|-------|
| Save a page's address as a document | `browser-save` (`fichero-server/src/fichero_server/api/routes/research/tools.py`) | the engine fetches the address behind the SSRF guard and the egress check, imports the bytes with `ingest_file` (copy), then writes `source_url`, `saved_at`, `content_type` and the research project's id into the free `metadata` dict. Not a registered action: no audit row, no undo, no actor. Lands at once where the caller says. |
| Fetch a document for the agent | `document-fetch`, same file | fetches, returns the text, saves a research source row; same gaps |
| Import a file | `import.file` (`fichero-server/src/fichero_server/api/routes/ingest/core.py`) | a registered, undoable action whose inverse is `document.delete`; takes a path on the engine's Mac, owner only |
| IIIF | `iiif.import` (`fichero-server/src/fichero_server/api/routes/ingest/iiif.py`) | a registered action, declared not undoable; by reference where the source allows |
| The phone's queue | `MobileCaptureQueue` and `MobileCaptureBackendUploadClient` | photographs and scans queue on the device, survive a relaunch, upload when the Mac is back. The upload is two requests, an import and then an update of the name and fields (`MobileCaptureQueue.swift`, `upload`), with no id of the capture sent (#3280) |
| Capture rules by person | `CaptureSettingsView` | the tab lists the Mac's accounts and saves each one's library and workflow in the Mac app's own defaults. Nothing else reads them: the engine does not know the rule, so it does not decide where an upload goes |
| Chain of custody | `Document.provenance_chain`, `Document.image_provenance` | declared fields; a capture writes neither today |
| Clip from the Mac, a Share extension, a Service | searched for by name under `fichero/` | not built |
| A selection kept as a quotation | searched for under `fichero-server/src` | not built for a capture; the selector shapes exist for highlights (`fichero-server/src/fichero_server/actions/highlight_reanchor.py`) |

## Prior art / best practices (don't invent from scratch)

- **Zotero Connector.** One button saves the item, its metadata and a snapshot of the page, with the date it
  was accessed. The metadata comes first from what the page declares: Highwire `citation_*` meta tags, Dublin
  Core, schema.org JSON-LD, COinS, Open Graph as the last resort. *Adopted:* the citation of a clip is read
  from those declared fields, in that order, and the snapshot is kept beside the item with an accessed date.
  *Not adopted:* site-by-site translators; a page that declares nothing gets its title, address, site name and
  accessed date, and the person fills the rest.
- **W3C Web Annotation Data Model, and Hypothes.is.** A selection is a target: the source's address plus
  selectors, a `TextQuoteSelector` (the exact words with a little before and after) and a
  `TextPositionSelector`. Hypothes.is re-finds a quotation by the quote when the position has moved. *Adopted:*
  a clipped selection is stored in that shape, so it can be shown again on the kept snapshot and exported as a
  Web Annotation. *Reused:* the selector handling the highlights already have, not a second one.
- **IIIF Presentation and Image APIs.** An address that is a manifest or an image service is a record with
  its own interface. *Adopted:* such an address is handed to the IIIF import that exists (`iiif.import`), by
  reference where the source allows; a IIIF page is never scraped as HTML.
- **WARC, WACZ and Webrecorder.** The archival standard for a page as it was served: the request, the
  response headers and the bytes, replayable later. *Adopted now:* what WARC records for one response (the
  address asked, the address answered after redirects, the HTTP date, the content type, a digest of the
  bytes) is kept in the capture record for every fetch. *Not adopted now:* writing WARC or WACZ files; see
  "For the owner", question 2, and `capture.archive.warc-export` below.
- **macOS itself.** The Share sheet and Services are how every Mac and iPhone app hands a page, an image or a
  selection to another app; `WKWebView` makes a `.webarchive` of the page it shows; the system screenshot
  tool makes a picture of a region and offers it to Share. *Adopted:* Fichero is a Share and Services
  destination and uses the web view's own archive; it builds no screen-recording tool and asks for no
  screen-recording permission.
- **The research specs' own rule.** An agent's import waits in Staged and a person lands it
  (`research.plan.staged-imports-wait-for-yes`, `research.result.import-is-staged`). *Reused whole:* this spec
  adds no second review place.

What is deliberately different from a web clipper: the engine, not the page's script, decides what is kept
(the web view has no read tool into the library, `research.browser-pane-trust-boundary`), and a capture is a
document like any other from the moment it lands, not an attachment to a reference.

## The capture record

One typed record, declared on the engine's Pydantic model and in OpenAPI (never a free dict), written once
when the capture is made and read by every surface:

| Field | Meaning |
|-------|---------|
| `capture_id` | an id the client makes before it sends anything; the idempotency key |
| `kind` | `page`, `image`, `selection`, `region`, `file`, `photo` |
| `source_url` | the address asked for; absent for a photograph or a screen region with no page behind it |
| `final_url` | the address that answered after redirects, when the engine fetched |
| `accessed_at` | when the thing was taken, with its zone; for a queued photograph, when the shutter closed, not when it uploaded |
| `title`, `site_name` | as the page declares them |
| `source_app`, `referrer` | the app that shared it and the page that linked to it, where the system gives them |
| `actor`, `actor_kind` | the account, and `person` or `agent`; copied from the action's context, never sent by the client |
| `device` | the paired device, when one made it (attribution only) |
| `selection` | for `selection`: the exact text and its selectors |
| `http` | for a fetch: the HTTP date, the content type and the digest of the bytes |
| `citation` | the declared bibliographic fields, each with where it was read from |

## Behaviors

### A. One action, one route in

- `capture.one-action` — **[GAP]** (#2364) every capture, from any door and any actor, is ONE registered
  action, `capture.create`, invoked through the registry (`POST /api/actions/invoke`, and one multipart route
  for a capture that carries its own bytes, which invokes the same action). It validates the capture record,
  checks that the actor may write to the destination, makes the document, writes the audit row and announces
  the change. Acceptance: a capture made by a person in the Mac, one uploaded by a paired phone and one made
  by an agent each leave exactly one audit row named `capture.create`. Tests: test_capture_action.py.
- `capture.same-route-as-a-drop` — **[GAP]** (#2364) the document of a capture is made by the same ingest
  function a dropped file goes through, so it gets the same text extraction, the same queued derivatives and
  the same place in search and recipes; nothing about a capture is a table or a kind of its own. Acceptance:
  the same bytes brought in by `import.file` and by `capture.create` give documents that differ only in the
  capture record and the chain of custody. Tests: test_capture_same_route_as_a_drop.py.
- `capture.record.declared-fields` — **[GAP]** (#2364, #2367) the capture record above is a declared model:
  every field survives `model_dump` and the OpenAPI round trip, the app's generated client reads the declared
  fields, and nothing of it travels in a free metadata dict or in `additionalProperties`. The capture also
  appends one step to the document's `provenance_chain` (who, when, from where). Tests:
  test_capture_record_contract.py; CaptureRecordDecodingTests.swift.
- `capture.actor-is-recorded` — **[GAP]** (#2364) who made a capture is the action's own actor
  (`audit.actor-cannot-be-forged`), with its kind, `person` or `agent`, and the paired device when there is
  one. A value for `actor` or `actor_kind` in the request body is refused, not ignored. Acceptance: the same
  request sent under a person's account and under the agent's account gives two records that differ in
  `actor` and `actor_kind`. Tests: test_capture_actor.py.
- `capture.idempotent-by-capture-id` — **[GAP]** (#3280) a second `capture.create` with a `capture_id` the
  project already holds makes no document: it answers the first document's id and says it was already there.
  A second request with the same id and changed fields updates those fields on the first document. Acceptance:
  the same request sent three times gives one document and one audit row of creation. Tests:
  test_capture_is_idempotent.py.
- `capture.undo-is-one-step` — **[GAP]** (#2364) a capture is undoable as one step whose inverse puts its
  document, its snapshot and its clean text in the Trash together (`safety/undo-trash-rollback.md`); redo brings them back.
  Tests: test_capture_undo.py.
- `capture.no-second-import-path` — **[GAP]** (#2364) no route, tool or view brings outside material into a
  project except through `capture.create`, the `import.*` actions, `format.import` and `iiif.import`. A guard
  lists every caller of the ingest function and of the outbound fetch helper and fails on one that is not in
  that list. Tests: test_no_second_import_path.py.

### B. What is kept

- `capture.by-address.engine-fetches-safely` — **[PARTIAL]** (#2364) a capture given only an address is
  fetched by the engine: behind the SSRF guard on every redirect hop, behind the cloud egress check, with a
  size limit and a time limit, sending nothing of the library but the address. The record keeps the address
  asked, the address that answered, the HTTP date, the content type and a digest of the bytes. *Built:* the
  guard, the egress check and the fetch in `browser-save` and `document-fetch`
  (`fichero-server/src/fichero_server/api/routes/research/tools.py`). *Not built:* the final address, the HTTP
  date and the digest in a record; one size limit for both. Tests: test_capture_fetch_is_safe.py.
- `capture.page.snapshot-and-clean-text` — **[GAP]** (#2364, #4811) a clipped page keeps two things, told
  apart in the Inspector and in the artifacts list: the original as received (the web view's `.webarchive`
  when the person clipped a page they were looking at, the response's own bytes when the engine fetched) and
  the clean reading text made from it (markdown, with the page's navigation and advertising left out). The
  original is never rewritten; the clean text is a derived artifact that names the original as its source.
  This is `m2p.saving-a-source-makes-a-node` made exact. Tests: test_capture_page_keeps_both.py.
- `capture.image.keeps-its-page` — **[GAP]** (#2364) a clipped image is the image's own bytes at the size the
  source serves, with the address of the image and the address of the page it was on both in the record.
  Tests: test_capture_image.py.
- `capture.selection.is-an-anchored-quote` — **[GAP]** (#2364) a clipped selection is a document of the
  selected text whose record holds the exact words, the words before and after, and the position, in the W3C
  Web Annotation selector shapes. When the page was clipped too, the selection is shown as a highlight on the
  kept snapshot and opens there. Tests: test_capture_selection.py.
- `capture.by-address.iiif-goes-to-the-iiif-import` — **[GAP]** (#2364) an address that answers as a IIIF
  manifest or image service is brought in by `iiif.import`, by reference where the source allows, with the
  capture record attached; it is never saved as a web page. Tests: test_capture_iiif_address.py.
- `capture.citation.from-what-the-page-declares` — **[GAP]** (#2364, #2357) the citation of a clip is read
  from the page's declared metadata, in this order: Highwire `citation_*` tags, Dublin Core, schema.org
  JSON-LD, COinS, Open Graph. It is written to the document's bibliographic fields, each with where it came
  from. A PDF's citation comes from the bibliography extractor that exists. A page that declares nothing gets
  its title, address, site name and accessed date, and no field is guessed. Tests:
  test_capture_citation_fields.py.
- `capture.duplicate-names-the-first` — **[GAP]** (#2364) a capture whose address, or whose bytes by digest,
  the project already holds is not refused and not silently doubled: the answer names the document that is
  already there, and the caller chooses to open it or to keep a second, dated copy. An agent's capture of
  something the project holds is not staged; its register row points at the document that exists
  (`research.plan.source-register`). Tests: test_capture_duplicate.py.

### C. Who made it, and review

- `capture.shows-who-source-when` — **[GAP]** (#2364) app, macOS and iOS. A captured document's Inspector
  shows, in one "Captured" group: who (the person's name, or the agent's with the word Agent), from where
  (the address, as a link), when, with which device, and the citation. A capture made by an agent carries an
  agent mark on its row in every list until a person has accepted it. Tests: CaptureInspectorTests.swift.
- `capture.agent.same-action` — **[GAP]** (#2364, #4435) the research agent's two saves, and every import tool
  an agent is given, call `capture.create` under the agent's own account. `browser-save` and `document-fetch`
  stop importing on their own: their import code is deleted and the routes invoke the action. *Built:* the
  two routes, importing directly with no audit row. Tests: test_research_saves_call_capture.py.
- `capture.agent.lands-in-staged` — **[GAP]** (#2364, #6959) the action decides where an agent's capture
  lands, and it is the research folder's Staged, nowhere else (`research.plan.staged-imports-wait-for-yes`).
  A destination in an agent's request is refused. An agent with no research folder to stage into is refused
  with a reason ("For the owner", question 3). Acceptance: after an agent's capture every other folder's
  listing is unchanged. Tests: test_capture_agent_is_staged.py.
- `capture.agent.keep-or-discard` — **[GAP]** (#2364, #6959) the person keeps or discards an agent's capture
  with Staged's own two verbs, Accept and Reject (`research.result.import-is-staged`); Reject undoes the
  capture as `capture.undo-is-one-step` says. Accepting records who accepted and when in the chain of
  custody, and the agent mark goes. No setting lets an agent accept. Tests: test_capture_accept_reject.py.
- `capture.person.lands-where-told` — **[GAP]** (#2364) a person's capture goes to the folder the person
  names, else to the project's Sources folder, as an import does (`import_parent_id`); it is theirs at once
  and undoable. (Whether a person's own add in the Research window also waits in Staged is question 8 of
  `ui/research-agent.md`, not asked again here.) Tests: test_capture_person_destination.py.

### D. Rules for incoming captures

- `capture.rules.by-person` — **[PARTIAL]** (#2380) the Mac's Settings has a Capture tab: one row per
  account, each with capture on or off, a library and a workflow. The rule is the engine's, kept with the
  accounts, so it holds whichever Mac app is open. *Built:* the tab and its manage sheet, saved in the Mac
  app's own defaults (`fichero/fichero/Views/Settings/Sharing/CaptureSettingsView.swift`). *Not built:* the
  rule in the engine; anything that reads it. Tests: test_capture_rules.py; CaptureSettingsViewTests.swift.
- `capture.rules.device-never-chooses` — **[GAP]** (#2380) a capture from a paired device names no library
  and no workflow. The engine reads the signed-in account's rule, puts the capture in that library and starts
  that workflow on it. The phone and the iPad show where captures go; they offer no control to change it.
  Tests: test_capture_rule_routes_upload.py.
- `capture.rules.no-rule-refuses` — **[GAP]** (#2380) an account with capture off, or with no rule, cannot
  capture: the engine refuses the upload with a typed reason, the device says "Capture is off for this
  account on this Mac" and keeps the item in its queue. Nothing is dropped and nothing goes to another
  account's library. Tests: test_capture_rule_refuses.py; MobileCaptureRuleRefusalTests.swift.

### E. The phone and the iPad

- `capture.mobile.camera-queue` — **[PARTIAL]** (#2353) on the iPhone and the iPad the person takes several
  photographs or scans in a row; each is queued on the device, protected at rest, survives a quit and a
  relaunch, and uploads when the paired Mac is reachable and signed in. Progress, a failure and Retry use the
  system's own components. *Built:* the queue, its persistence, its routing to the paired host and its views
  (`fichero/Tests/Unit/general/Models/MobileCaptureQueueTests.swift` and its siblings). The upload posts the
  capture's bytes to `POST /api/documents/import-batch` under its own file name, never the phone's path
  (#3281; pinned by `MobileCaptureQueueTests.testUploaderSendsTheCapturesBytesNotItsPath`). *Not built:* the
  upload as one capture (below); not seen on a device. `ios.offline.capture-only` in `ui/iphone-ipad.md`
  holds the offline promise.
- `capture.mobile.fields-while-working` — **[PARTIAL]** (#2353) while capturing the person can give a title,
  a folder or series, a page order, a note and a source or archive hint; each maps to a declared field of the
  capture record or the document, never a free key. *Built:* the catalogue fields and their editing in the
  queue. *Not built:* the mapping to declared fields. Tests: MobileCaptureFieldMappingTests.swift.
- `capture.mobile.upload-is-one-request` — **[BROKEN]** (#3280) an upload from the queue is one
  `capture.create` carrying the bytes, the fields and the item's `capture_id`. A retry after a failure midway
  never makes a second document. Today it is an import and then an update, and a failed second request leaves
  a document the retry imports again. Tests: MobileCaptureUploadIsOneRequestTests.swift.
- `capture.mobile.edit-after-upload-updates` — **[BROKEN]** (#3280) changing a field of an item that has
  uploaded sends the same `capture_id` with the changed field and updates the document that exists. Today the
  edit clears the document's id and queues the item again, which imports a second document. Tests:
  MobileCaptureEditAfterUploadTests.swift.
- `capture.mobile.share-sheet` — **[GAP]** (#2364) Fichero is in the Share sheet on the iPhone and the iPad:
  a page, an image, a PDF or selected text shared from another app is queued as a capture with its address
  and the sharing app's name, and uploads like a photograph. Tests: ShareCaptureItemTests.swift.

### F. The Mac's doors

- `capture.mac.clip-in-the-web-pane` — **[PARTIAL]** (#2364, #4811) app, macOS. In the web pane, **Clip
  Page**, and on a selection or an image **Clip Selection** and **Clip Image** (File menu, the pane's menu
  and the context menu), make a capture of what the person is looking at, with the web view's own archive as
  the original. *Built:* **Save to Project**, which sends only the address and lets the engine fetch it again
  (`fichero/fichero/Views/Chat/Research/ResearchBrowserPane.swift`). The pane's home and its tabs are
  `research.browser.tabs-in-the-web-pane`. Tests: WebPaneClipTests.swift.
- `capture.mac.share-and-services` — **[GAP]** (#2364) app, macOS. Fichero is a Share destination and offers
  a Service, **Clip to Fichero**, for a page, an address, an image, a file or selected text in any app. A
  small sheet names the project and the folder (the last one used, changeable) and has Clip and Cancel; the
  app need not come forward. This is the share half of the former `importer.url-and-share-in-entry-point` (#2106). Tests:
  ShareClipRequestTests.swift.
- `capture.mac.screen-region` — **[GAP]** (#2364) app, macOS. A part of the screen is captured with the
  system's own screenshot tool and handed to Fichero by Share, by the Service or by a drop; the capture has
  kind `region`, the frontmost app's name, and the frontmost browser page's address when the system gives
  one. Fichero records no screen itself and asks for no screen-recording permission ("For the owner",
  question 4). Tests: RegionCaptureRecordTests.swift.
- `capture.mac.says-what-happened` — **[GAP]** (#2364) app, macOS. A capture that succeeds shows its row in
  the folder with the import spinner (`import.folder-shows-at-once`) and one line in Activity; one that fails
  (the address refused, too large, the engine away) is an alert on the window that names the reason and
  offers Try Again, never a silent nothing. Tests: ClipOutcomeTests.swift.

### G. Captures are evidence like any other

- `capture.batch.normal-evidence` — **[GAP]** (#2357) a batch of captured pages runs through the catalogue,
  names, statements and citation steps as any imported pages do, and every name and statement made from it
  links back to the original image, the derived text, the run and the capture record. The Inspector tells
  apart the original capture, an enhanced copy, the reading, the catalogue entry, names, statements and
  citations by the kinds every document has; there is no capture-only kind. Tests:
  test_capture_batch_provenance.py.
- `capture.gate.clip-to-citation` — **[GAP]** (#2367) one integration test takes fixture clips (a web page,
  an address of a document, a PDF, a selection) through capture, text, names, catalogue and citation with
  deterministic stand-ins for the models, and asserts for each: the clean text, the original, the address,
  the accessed date, the citation fields and an unbroken chain of custody; and that each is found by search.
  Tests: test_clip_to_citation_gate.py.
- `capture.gate.manager-smoke` — **[GAP]** (#2367) the capture smoke matrix
  (`docs/contributor_manual/qa/capture-smoke-matrix.md`) gains the clip rows: share or Service, the document
  appears, a workflow runs, the citation and chain of custody are read in the Inspector; and the agent rows:
  an agent's capture is in Staged with its mark, Accept and Reject each do what they say. Tests:
  test_capture_smoke_matrix_rows.py.

### H. Not committed to

- `capture.archive.warc-export` — **[PROPOSED]** a project's captures exported as WACZ, one WARC record per
  fetch, from the fields the capture record already keeps.
- `capture.safari-extension` — **[PROPOSED]** a Safari Web Extension with a toolbar button, for clipping
  without the Share sheet.

## What the person sees

- **Where it opens.** On the Mac: File ▸ Clip Page, Clip Selection and Clip Image when a web pane has the
  focus, the same three in the pane's menu and the context menu; the system Share menu and Services ▸ Clip to
  Fichero in any app; Settings ▸ Capture for the rules. On the phone and the iPad: the capture button of the
  connected Mac's project, and the system Share sheet. An agent's captures are opened from Staged in the
  Research window and from the Staged folder in the main window's sidebar.
- **Empty.** The Capture tab with no account but the owner's shows the owner's row and says that people added
  in Sharing appear here. The phone's queue with nothing in it says "Nothing waiting" over where captures go.
  Staged with nothing in it says what would fill it (`ui/research-agent.md`).
- **Loading.** A clip's row is in its folder at once with the import spinner while the engine fetches and
  reads it; the phone's queue shows each item's upload as progress, and "Waiting for the Mac" when it is
  away.
- **Error.** A clip that fails is an alert on the Mac's window with the reason in words (the address is not
  allowed, the page is too large, the engine is not running) and Try Again. A refused upload stays in the
  phone's queue with its reason and Retry. A row whose fetch failed keeps an error mark and its reason in the
  Inspector, never a vanished row.
- **Acceptance.** A page clipped on the Mac, a photograph taken on the phone and a page captured by the agent
  are three documents in one project; each Inspector shows who, from where and when; the first two are in the
  folders the person and the rule named; the third is in Staged with the agent mark until Accept; undo
  removes any one of them as one step.

## Build order

Engine before app; the action first, because every other step calls it. The six issues open on the milestone
are named in the heading of the step that finishes each; a step with no number gets its issue when the spec is
approved (`builder steps`). Each Tests line names the files to write, then the existing file the step extends and
keeps green.

### Stage 1 — The one capture action

#### Step 1.1 — The capture record and the one action (#2364)
- Behaviours: `capture.one-action`, `capture.same-route-as-a-drop`, `capture.record.declared-fields`, `capture.actor-is-recorded`, `capture.undo-is-one-step`
- Tests: test_capture_action.py, test_capture_same_route_as_a_drop.py, test_capture_record_contract.py, test_capture_actor.py, test_capture_undo.py, CaptureRecordDecodingTests.swift (to write); extends fichero-server/tests/unit/actions/test_actor_attribution.py, fichero-server/tests/unit/importers/test_upload_provenance.py
- Size: M

`capture.create` in the registry with the capture record as its params model; its execute calls the ingest
function `import.file` calls, then writes the record and one `provenance_chain` step; its inverse is the
document's delete. One multipart route for bytes that invokes it.

#### Step 1.2 — One request from the phone, safe to send again (#3280)
- Behaviours: `capture.idempotent-by-capture-id`, `capture.mobile.upload-is-one-request`, `capture.mobile.edit-after-upload-updates`
- Tests: test_capture_is_idempotent.py, MobileCaptureUploadIsOneRequestTests.swift, MobileCaptureEditAfterUploadTests.swift (to write); extends fichero/Tests/Unit/general/Models/MobileCaptureQueueTests.swift
- Depends on: 1.1
- Size: M

The queue item's id becomes the `capture_id`; `MobileCaptureBackendUploadClient.upload` sends one request;
`updateCatalog` keeps `uploadedDocumentId`. The import-then-update pair is deleted.

#### Step 1.3 — Fetch by address: what is kept
- Behaviours: `capture.by-address.engine-fetches-safely`, `capture.page.snapshot-and-clean-text`, `capture.image.keeps-its-page`, `capture.by-address.iiif-goes-to-the-iiif-import`, `capture.duplicate-names-the-first`
- Tests: test_capture_fetch_is_safe.py, test_capture_page_keeps_both.py, test_capture_image.py, test_capture_iiif_address.py, test_capture_duplicate.py (to write); extends fichero-server/tests/unit/llm/test_research_tools_ssrf.py, fichero-server/tests/unit/importers/test_iiif_fetch_is_safe_and_polite.py
- Depends on: 1.1
- Size: M

#### Step 1.4 — Selections and citations
- Behaviours: `capture.selection.is-an-anchored-quote`, `capture.citation.from-what-the-page-declares`
- Tests: test_capture_selection.py, test_capture_citation_fields.py (to write); extends fichero-server/tests/unit/bibliography/test_bibliography_extractor.py
- Depends on: 1.3
- Size: M

### Stage 2 — Who made it, review and rules

#### Step 2.1 — The research saves call the action; an agent's capture is staged
- Behaviours: `capture.agent.same-action`, `capture.agent.lands-in-staged`, `capture.agent.keep-or-discard`, `capture.person.lands-where-told`, `capture.no-second-import-path`
- Tests: test_research_saves_call_capture.py, test_capture_agent_is_staged.py, test_capture_accept_reject.py, test_capture_person_destination.py, test_no_second_import_path.py (to write); extends fichero-server/tests/unit/models/test_research_fetch_save_failure_loud.py, fichero-server/tests/unit/llm/test_research_ssrf_security.py
- Depends on: 1.3
- Size: M

Needs Staged to exist (`ui/research.md` Step 3.4); until it does this step waits.

#### Step 2.2 — Capture rules by person, in the engine (#2380)
- Behaviours: `capture.rules.by-person`, `capture.rules.device-never-chooses`, `capture.rules.no-rule-refuses`
- Tests: test_capture_rules.py, test_capture_rule_routes_upload.py, test_capture_rule_refuses.py, CaptureSettingsViewTests.swift, MobileCaptureRuleRefusalTests.swift (to write); extends fichero/Tests/Unit/general/Models/MobileCaptureTargetLibraryTests.swift
- Depends on: 1.2
- Size: M

#### Step 2.3 — Capture batches are evidence like any other (#2357)
- Behaviours: `capture.batch.normal-evidence`
- Tests: test_capture_batch_provenance.py (to write); extends fichero-server/tests/unit/importers/test_camera_ingest_provenance.py
- Depends on: 1.1
- Size: M

### Stage 3 — The doors

#### Step 3.1 — The phone and the iPad: camera, fields, Share (#2353)
- Behaviours: `capture.mobile.camera-queue`, `capture.mobile.fields-while-working`, `capture.mobile.share-sheet`
- Tests: MobileCaptureFieldMappingTests.swift, ShareCaptureItemTests.swift (to write); extends fichero/Tests/Unit/general/Models/MobileCaptureQueueTests.swift, fichero/Tests/Unit/general/Models/MobileCaptureQueueRoutingTests.swift
- Depends on: 1.2, 2.2
- Size: M

#### Step 3.2 — The Mac: Clip, Share and Services, a screen region
- Behaviours: `capture.mac.clip-in-the-web-pane`, `capture.mac.share-and-services`, `capture.mac.screen-region`, `capture.mac.says-what-happened`, `capture.shows-who-source-when`
- Tests: WebPaneClipTests.swift, ShareClipRequestTests.swift, RegionCaptureRecordTests.swift, ClipOutcomeTests.swift, CaptureInspectorTests.swift (to write); extends fichero/Tests/Unit/general/Views/Inspector/SourceProvenanceTests.swift
- Depends on: 1.4
- Size: M

#### Step 3.3 — The clip-to-citation gate (#2367)
- Behaviours: `capture.gate.clip-to-citation`, `capture.gate.manager-smoke`
- Tests: test_clip_to_citation_gate.py, test_capture_smoke_matrix_rows.py (to write); extends fichero-server/tests/unit/workflows/test_camera_capture_preset.py
- Depends on: 1.4, 2.3
- Size: S

## Decisions

- 2026-12-01 owner: q.32 Capture (#373): a milestone of its own? Answer: Yes: a new milestone, capture (#373), with its own spec. The person and the researcher agent both capture through one audited path. (moved from the questions list, #8514)
- 2026-12-01 owner: A new milestone, capture (#373), with its own spec: the person and the researcher agent capture through one audited path. (moved from the master plan of 2026-11-28, §0.1 (Q32), #8514)
- undated manager: capture is a planned tier 7 milestone (#373, question 32). (moved from the old build order, §Tiers, #8514)

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | the queue item to one request; the share item to a capture record; the clip outcome | MobileCaptureUploadIsOneRequestTests.swift, ShareClipRequestTests.swift, ClipOutcomeTests.swift (to write) |
| Availability (Swift) | y | Clip in the File menu, the pane menu and the context menu; the Capture tab in Settings | WebPaneClipTests.swift, CaptureSettingsViewTests.swift (to write) |
| Backend (pytest) | y | the action, the record, idempotency, the fetch, the rules, staging | test_capture_action.py and the files named in each step (to write), under `fichero-server/tests/unit/importers/` and `fichero-server/tests/unit/actions/` |
| MCP | y | the agent's import tool is `capture.create` and lands in Staged | test_capture_agent_is_staged.py (to write); `fichero-mcp/tests/test_mcp_generated.py` |
| CLI | y | `fichero capture <address>` invokes the action | a test in `fichero-cli/tests/` (to write) |
| Click-around (XCUITest, Mac) | y | Clip Page in the web pane, the row appears, the Inspector shows who, where, when | to write |
| iPhone (iOS) | y | photograph, queue, upload, the refusal when capture is off | to write |
| iPad | y | the same on the iPad | to write |
| Load (#4634) | y | a hundred queued photographs upload bounded, none doubled | to write |

Hard-gate once approved: `capture.one-action`, `capture.idempotent-by-capture-id`,
`capture.agent.lands-in-staged` and `capture.no-second-import-path`. The rest is tracked.

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual + screenshot | y | TBD (the header's Manual line); the maintainer writes it |
| Contributor | developer docs | y | this spec; `docs/contributor_manual/architecture/fichero-server/capture_sessions_resumable_upload_contract.md` is folded into Step 1.2 and then deleted |
| AI / agent | MCP tool description | y | the generated tool for `capture.create`, saying that an agent's capture is staged |
| Scripter | CLI `--help` | y | `fichero capture` |
| Reference | capability/endpoint reference | y | generated |

## Preview harness

`CaptureInspectorPreview` draws the "Captured" group from three fixture records (a person's page, a phone's
photograph, an agent's page waiting in Staged). `ClipSheetPreview` draws the Share and Services sheet in its
three states (ready, sending, refused). Both are the source of the manual's screenshots.

## Accessibility identifiers

| Ids | What they are |
|-----|---------------|
| `capture.clip.page`, `capture.clip.selection`, `capture.clip.image` | the three Clip commands |
| `capture.sheet.project`, `capture.sheet.folder`, `capture.sheet.clip`, `capture.sheet.cancel` | the Share and Services sheet |
| `capture.inspector.who`, `capture.inspector.source`, `capture.inspector.when`, `capture.inspector.citation` | the Inspector's "Captured" group |
| `capture.settings.row.<account>`, `capture.settings.toggle`, `capture.settings.library`, `capture.settings.workflow` | Settings, Capture |
| `capture.queue.row.<id>`, `capture.queue.retry` | the phone's queue |

## UX completeness

| Control (a11y id) | Label | Tooltip/help text | Localized key | Verified by |
|---|---|---|---|---|
| `capture.clip.page` | Clip Page | Save this page to the project with its address and date | `capture.clip.page` | [MISSING] |
| `capture.clip.selection` | Clip Selection | Save the selected text as a quotation from this page | `capture.clip.selection` | [MISSING] |
| `capture.clip.image` | Clip Image | Save this image with the page it is on | `capture.clip.image` | [MISSING] |
| `capture.sheet.clip` | Clip | Save to the chosen folder | `capture.sheet.clip` | [MISSING] |
| `capture.settings.toggle` | Capture | Let this person send captures to this Mac | `capture.settings.toggle` | [MISSING] |
| `capture.queue.retry` | Retry | Send this capture again | `capture.queue.retry` | [MISSING] |

A failed clip and a refused upload ask the person to act, so each is an alert or a sheet with its buttons,
never a strip across the window.

## For the owner

Product choices only. Each has the options and the pick this draft is written to; a different answer changes
the lines named.

1. **Ruled** (manager 2026-11-30; the owner may change it): (a). **Where does a person's clip land when no folder is named?**
   (a) the project's Sources folder, as an import does today; (b) a "Clippings" folder made in each project;
   (c) ask every time. **Pick: (a)**, with the Share sheet remembering the last folder used
   (`capture.person.lands-where-told`, `capture.mac.share-and-services`).
2. **Ruled** (manager 2026-11-30; the owner may change it): (a) now, as the 2026-09-18 ruling has it. **What is the kept original of a web page?**
   (a) the web view's `.webarchive` when a person clips, the response's bytes when the engine fetches, as the
   2026-09-18 ruling has it; (b) one archival format for both, WARC or WACZ, replayable outside Fichero;
   (c) both. **Pick: (a) now**, with the WARC fields kept in the record so (b) can be an export later
   (`capture.page.snapshot-and-clean-text`, `capture.archive.warc-export`).
3. **Ruled** (manager 2026-11-30; the owner may change it): (a). **An agent that is not working in a research folder asks to capture. What happens?**
   (a) it is refused: agents capture only where there is a Staged to wait in; (b) each project gets a
   "To review" folder for such captures; (c) it lands like a person's, marked as the agent's.
   **Pick: (a)** (`capture.agent.lands-in-staged`). (c) would let an agent change the library unreviewed.
4. **Ruled** (manager 2026-11-30; the owner may change it): (a). **A part of the screen: the system's tool, or one of Fichero's own?**
   (a) the system screenshot tool, handed over by Share, Services or a drop: nothing to permit;
   (b) Fichero's own region tool, which needs the screen-recording permission and can read the window under
   the region. **Pick: (a)** (`capture.mac.screen-region`).
5. **Ruled** (manager 2026-11-30; the owner may change it): (a). **A browser extension?**
   (a) Share and Services only for 1.0; (b) also a Safari Web Extension with a toolbar button; (c) also
   extensions for other browsers. **Pick: (a)**; (b) is `capture.safari-extension`, not scheduled.
6. **Ruled** (manager 2026-11-30; the owner may change it): (a). **An account with no capture rule sends a capture. What happens?**
   (a) refused, the item waits in the device's queue with the reason; (b) it goes to the owner's default
   library. **Pick: (a)** (`capture.rules.no-rule-refuses`).
7. **Ruled** (manager 2026-11-30; the owner may change it): (b) for an agent, (a) for a person. **Does an agent keep a snapshot of every page it captures?**
   (a) yes, always, as a person's clip does; (b) only where the source's licence and robots rules allow, and
   otherwise the address, the citation and the clean text it was allowed to read; (c) never a snapshot, only
   the citation. **Pick: (b)** for an agent and (a) for a person (`capture.by-address.engine-fetches-safely`;
   the source rules are `ui/research-agent.md`'s).
8. **Ruled** (manager 2026-11-30; the owner may change it): (a). **The `capture` milestone does not exist on GitHub.**
   (a) create it and move #2353, #2357, #2364, #2367, #2380 and #3280 to it from `importer`; (b) keep the six
   under `importer` and change this spec's milestone line. **Pick: (a)**.
