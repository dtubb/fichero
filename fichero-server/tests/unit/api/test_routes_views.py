"""Tests for the hosted document knowledge-surface HTML route (#1228)."""

import json
import re
from pathlib import Path

from fichero_server.models.knowledge import EntityType, KnowledgeClaim, KnowledgeEntity
from fichero_server.db import Database
from fichero_server.models import Document, DocType, FileType, Status


def _make_document(*, doc_id: str, name: str, doc_type: DocType, page_content: str | None = None, parent_id: str | None = None, sequence: int | None = None, file_type: FileType | None = None) -> Document:
    return Document(
        id=doc_id,
        name=name,
        doc_type=doc_type,
        file_type=file_type,
        parent_id=parent_id,
        page_content=page_content,
        sequence=sequence,
        status=Status.completed,
    )


class TestReaderRenderPathGuard:
    """The reader /view/document render path had NO guard, so when jinja2 (a
    declared dep) went missing from the engine env the route 500'd silently and
    only Daniel found it. This is that guard: a real document renders 200 with a
    real HTML body — it fails on a missing jinja2, a broken template, or a
    render-time exception.
    """

    def test_document_view_renders_non_empty_html(self, client, db):
        doc = _make_document(
            doc_id="reader-render-guard",
            name="ReaderGuard.pdf",
            doc_type=DocType.file,
            file_type=FileType.pdf,
            page_content="A transcript the reader must render.",
        )
        db.save(doc)

        response = client.get(f"/view/document/{doc.id}")

        # A missing jinja2 (or a template break) surfaces as a 500 right here.
        assert response.status_code == 200
        assert "text/html" in response.headers.get("content-type", "").lower()
        body = response.text
        assert len(body) > 500, "the reader returned an empty/truncated body"
        assert "<html" in body.lower()
        assert "<title>ReaderGuard.pdf</title>" in body


class TestDocumentViewRoute:
    def test_html_route_seeds_document_entities_and_claims(self, client, db):
        doc = _make_document(
            doc_id="doc-1",
            name="Letter.pdf",
            doc_type=DocType.file,
            file_type=FileType.pdf,
            page_content="Alice signed the deed.",
        )
        db.save(doc)

        entity = KnowledgeEntity(
            id="entity-1",
            canonical_name="Alice",
            entity_type=EntityType.person,
            aliases=[],
        )
        db.save(entity)

        claim = KnowledgeClaim(
            id="claim-1",
            text="Alice signed the deed.",
            source_document_id=doc.id,
            source_page_label="p.4",
            source_excerpt="signed the deed",
            entity_ids=[entity.id],
            subject_canonical="Alice",
            predicate_verb="signed",
            object_phrase="the deed",
        )
        db.save(claim)

        response = client.get(f"/view/document/{doc.id}")
        assert response.status_code == 200
        # The page no longer carries an eyebrow/title header — the app's
        # selection already says what's shown (#1244). The document name lives
        # only in the browser <title>, and the redundant in-page chrome is gone.
        assert "<title>Letter.pdf</title>" in response.text
        assert '<div class="eyebrow">' not in response.text
        assert '"id": "claim-1"' in response.text
        assert '"canonical_name": "Alice"' in response.text
        assert "Transcript" in response.text
        assert "Digest" in response.text
        assert "Graph" in response.text
        assert "Timeline" in response.text
        assert "Map" in response.text

    def test_html_uses_apple_system_fonts_and_native_tab_bridge(self, client, db):
        # #1228 follow-up: fonts are Apple system defaults, the in-page tab bar
        # is hidden (the native Swift toolbar owns it), and `fichero.showTab`
        # exists so the toolbar can drive the web content.
        doc = _make_document(
            doc_id="doc-fonts",
            name="Fonts.pdf",
            doc_type=DocType.file,
            file_type=FileType.pdf,
            page_content="Body text.",
        )
        db.save(doc)

        response = client.get(f"/view/document/{doc.id}")
        assert response.status_code == 200
        # Apple system font stack present; the old serif stack is gone.
        assert "-apple-system" in response.text
        assert "ui-serif, Georgia, serif" not in response.text
        # Native toolbar drives the tabs; in-page tab bar is hidden but its
        # showTab hook is available.
        assert "showTab(tab)" in response.text

    def test_page_children_are_folded_into_transcript_when_parent_has_none(self, client, db):
        doc = _make_document(
            doc_id="pdf-1",
            name="Bundle.pdf",
            doc_type=DocType.file,
            file_type=FileType.pdf,
        )
        page1 = _make_document(
            doc_id="page-1",
            name="Page 1",
            doc_type=DocType.page,
            page_content="First page transcript",
            parent_id=doc.id,
            sequence=1,
        )
        page2 = _make_document(
            doc_id="page-2",
            name="Page 2",
            doc_type=DocType.page,
            page_content="Second page transcript",
            parent_id=doc.id,
            sequence=2,
        )
        db.save(doc)
        db.save(page1)
        db.save(page2)

        response = client.get(f"/view/document/{doc.id}")
        assert response.status_code == 200
        assert "Page 1" in response.text
        assert "First page transcript" in response.text
        assert "Page 2" in response.text
        assert "Second page transcript" in response.text

    def test_page_child_claims_appear_in_parent_view(self, client, db):
        """Claims stored on page child docs must surface in the parent document view (#1249)."""
        doc = _make_document(
            doc_id="pdf-parent",
            name="Archive.pdf",
            doc_type=DocType.file,
            file_type=FileType.pdf,
        )
        page = _make_document(
            doc_id="page-child-1",
            name="Page 1",
            doc_type=DocType.page,
            page_content="Hernández sold the estate.",
            parent_id=doc.id,
            sequence=1,
        )
        db.save(doc)
        db.save(page)

        entity = KnowledgeEntity(
            id="entity-pg1",
            canonical_name="Hernández",
            entity_type=EntityType.person,
            aliases=[],
        )
        db.save(entity)

        # Claim is scoped to the PAGE child doc, not the parent.
        claim = KnowledgeClaim(
            id="claim-pg1",
            text="Hernández sold the estate.",
            source_document_id=page.id,
            source_page_label="p.1",
            source_excerpt="sold the estate",
            entity_ids=[entity.id],
            subject_canonical="Hernández",
            predicate_verb="sold",
            object_phrase="the estate",
        )
        db.save(claim)

        response = client.get(f"/view/document/{doc.id}")
        assert response.status_code == 200
        assert '"id": "claim-pg1"' in response.text
        assert '"canonical_name": "Hernández"' in response.text

    def test_document_view_uses_scoped_queries_not_full_table_scans(
        self, client, db, monkeypatch
    ):
        doc = _make_document(
            doc_id="scoped-parent", name="Scoped.pdf", doc_type=DocType.file
        )
        page = _make_document(
            doc_id="scoped-page",
            name="Page 1",
            doc_type=DocType.page,
            parent_id=doc.id,
        )
        db.save(doc)
        db.save(page)
        db.save(
            KnowledgeClaim(
                id="scoped-claim", text="Scoped claim", source_document_id=page.id
            )
        )

        original_all = Database.all

        def no_full_scan(self, model):
            if model in {Document, KnowledgeClaim, KnowledgeEntity}:
                raise AssertionError(f"unexpected full scan of {model.__name__}")
            return original_all(self, model)

        monkeypatch.setattr(Database, "all", no_full_scan)

        response = client.get(f"/view/document/{doc.id}")

        assert response.status_code == 200
        assert '"id": "scoped-claim"' in response.text

    def test_document_view_includes_doc_scoped_event_entities_without_claim_links(self, client, db):
        doc = _make_document(
            doc_id="doc-events",
            name="Diary.pdf",
            doc_type=DocType.file,
            file_type=FileType.pdf,
            page_content="Friday, October 19, 1923. Andagoya.",
        )
        db.save(doc)

        event = KnowledgeEntity(
            id="event-1",
            canonical_name="Friday, October 19, 1923",
            entity_type=EntityType.event,
            source_document_ids=[doc.id],
            date_values=[{
                "start": "1923-10-19",
                "label": "Friday, October 19, 1923",
                "basis": "asserted",
            }],
        )
        place = KnowledgeEntity(
            id="place-1",
            canonical_name="Andagoya",
            entity_type=EntityType.location,
            source_document_ids=[doc.id],
            place_values=[{
                "label": "Andagoya",
                "lat": 5.093,
                "lon": -76.695,
                "basis": "asserted",
            }],
        )
        db.save(event)
        db.save(place)

        response = client.get(f"/view/document/{doc.id}")
        assert response.status_code == 200
        assert '"id": "event-1"' in response.text
        assert '"entity_type": "event"' in response.text
        assert '"date_values": [{"id":' in response.text
        assert '"id": "place-1"' in response.text
        assert '"place_values": [{"id":' in response.text

    def test_page_payload_carries_every_page_including_untranscribed(self, client, db):
        """The reader's page list is the page CHILDREN, gaps included (#4356)."""
        doc = _make_document(
            doc_id="pdf-gaps",
            name="Gappy.pdf",
            doc_type=DocType.file,
            file_type=FileType.pdf,
        )
        db.save(doc)
        db.save(
            _make_document(
                doc_id="gap-page-1",
                name="Page 1",
                doc_type=DocType.page,
                page_content="First page transcript",
                parent_id=doc.id,
                sequence=1,
            )
        )
        # Page 2 has NO transcription — it must still appear, in position.
        db.save(
            _make_document(
                doc_id="gap-page-2",
                name="Page 2",
                doc_type=DocType.page,
                parent_id=doc.id,
                sequence=2,
            )
        )
        db.save(
            _make_document(
                doc_id="gap-page-3",
                name="Page 3",
                doc_type=DocType.page,
                page_content="Third page transcript",
                parent_id=doc.id,
                sequence=3,
            )
        )

        response = client.get(f"/view/document/{doc.id}")
        assert response.status_code == 200
        payload = json.loads(
            re.search(r"const documentData = (\{.*?\});\n", response.text, re.S).group(1)
        )
        pages = payload["pages"]
        assert [page["number"] for page in pages] == [1, 2, 3]
        assert [page["has_content"] for page in pages] == [True, False, True]
        assert pages[1]["content"] == ""
        # The flat transcript keeps carrying only pages WITH content: claim
        # char offsets index into it, so empty pages must not shift them.
        # The transcript is now DERIVED from these pages rather than shipped
        # alongside them (it was on the wire twice), so the invariant is
        # asserted against the derived string — same rule, one copy.
        from fichero_server.api.routes.system.views import (
            TRANSCRIPT_FROM_PAGES,
            transcript_text,
        )

        assert payload["transcript_source"] == TRANSCRIPT_FROM_PAGES
        assert payload["page_content"] is None
        assert "Page 2\n" not in transcript_text(pages)

    def test_transcript_pages_is_pure_over_loaded_documents(self):
        """Ordering + the empty-page rule are testable without a database."""
        from fichero_server.api.routes.system.views import transcript_pages, transcript_text

        parent = _make_document(doc_id="p", name="Deed.pdf", doc_type=DocType.file)
        children = [
            _make_document(
                doc_id="c2", name="Page 2", doc_type=DocType.page, sequence=2, parent_id="p"
            ),
            _make_document(
                doc_id="c1",
                name="Page 1",
                doc_type=DocType.page,
                sequence=1,
                parent_id="p",
                page_content="only text",
            ),
        ]
        # Callers hand pages in sequence; the payload preserves that order.
        pages = transcript_pages(parent, sorted(children, key=lambda d: d.sequence or 0))
        assert [page["number"] for page in pages] == [1, 2]
        assert pages[1]["has_content"] is False
        assert transcript_text(pages) == "Page 1\nonly text"

    def test_a_page_level_reading_with_no_segment_fills_an_empty_page(self):
        """#6470: a Regularised reading stored on the page itself (segment_id None) is the page's
        shown reading; the Reader said "No transcription yet" because only line-derived text counted."""
        from fichero_server.api.routes.system.views import with_page_level_readings
        from fichero_server.models import ContentRepresentation, SourceAnchor

        pages = [
            {"id": "a", "number": 1, "content": "", "has_content": False},
            {"id": "b", "number": 2, "content": "from lines", "has_content": True},
            {"id": "c", "number": 3, "content": "", "has_content": False},
        ]
        def reading(doc, text, level, **kw):
            return ContentRepresentation(document_id=doc, segment_id=None, kind="transcription",
                                         content=text, level=level, **kw,
                                         source_anchor=SourceAnchor(document_id=doc, granularity="page"))
        readings = [
            reading("a", "regularised page", "regularised"),
            reading("a", "as written page", "as_written"),
            reading("b", "ignored", "regularised"),
            reading("c", "   ", "regularised"),
        ]
        shown = with_page_level_readings(pages, readings)
        assert shown[0]["content"] == "as written page"
        assert shown[0]["has_content"] is True
        assert shown[0]["reading_level"] == "as_written"
        assert shown[1]["content"] == "from lines"
        assert shown[2]["has_content"] is False
        only_regularised = with_page_level_readings(pages[:1], readings[:1])
        assert only_regularised[0]["content"] == "regularised page"
        assert only_regularised[0]["reading_level"] == "regularised"

    def test_the_document_view_shows_a_pages_own_reading_without_a_line_map(self, client, db):
        """`reader.content.a-page-shows-its-own-reading` (#6470): the wiring, not just the helper."""
        from fichero_server.models import ContentRepresentation, SourceAnchor

        doc = _make_document(doc_id="own-doc", name="Deed.pdf", doc_type=DocType.file, file_type=FileType.pdf)
        db.save(doc)
        for number in (1, 2):
            db.save(_make_document(doc_id=f"own-p{number}", name=f"Page {number}", doc_type=DocType.page,
                                   parent_id=doc.id, sequence=number))
        db.save(ContentRepresentation(
            document_id="own-p1", segment_id=None, kind="transcription", content="regularised page one",
            level="regularised", source_anchor=SourceAnchor(document_id="own-p1", granularity="page")))
        response = client.get(f"/view/document/{doc.id}")
        pages = json.loads(re.search(r"const documentData = (\{.*?\});\n", response.text, re.S).group(1))["pages"]
        assert pages[0]["content"] == "regularised page one"
        assert pages[0]["has_content"] is True
        assert pages[0]["reading_level"] == "regularised"
        assert "lines" not in pages[0]
        assert pages[1]["has_content"] is False
        assert "reading_level" not in pages[1]

    def test_transcript_pages_of_leaf_document_is_its_own_page(self):
        from fichero_server.api.routes.system.views import transcript_pages

        leaf = _make_document(
            doc_id="leaf",
            name="Note.txt",
            doc_type=DocType.file,
            page_content="body text",
        )
        pages = transcript_pages(leaf, [])
        assert len(pages) == 1
        assert pages[0]["has_content"] is True
        # A leaf with no content at all yields no pages — the reader then shows
        # its own "nothing here yet" state rather than a fake page 1.
        empty = _make_document(doc_id="leaf2", name="Empty.txt", doc_type=DocType.file)
        assert transcript_pages(empty, []) == []

    def test_a_page_with_no_text_carries_the_importers_reason(self):
        """`importer.format-coverage-gaps` (#7263): the sentence the importer left on a file it could not
        read rides the page, so the Reader shows it where the text would be."""
        from fichero_server.api.routes.system.views import transcript_pages

        reason = "No text: this recording has no transcript."

        def unread(**kw):
            doc = _make_document(**kw)
            doc.metadata["no_text_reason"] = reason
            return doc

        recording = unread(doc_id="rec", name="talk.mp3", doc_type=DocType.file)
        pages = transcript_pages(recording, [])
        assert [(p["id"], p["has_content"], p["no_text_reason"]) for p in pages] == [("rec", False, reason)]

        item = _make_document(doc_id="item", name="Item", doc_type=DocType.file)
        photo = unread(doc_id="photo", name="IMG_1.heic", doc_type=DocType.page, parent_id="item", sequence=1)
        blank = _make_document(doc_id="blank", name="scan.jpg", doc_type=DocType.page, parent_id="item", sequence=2)
        read = unread(doc_id="read", name="b.heic", doc_type=DocType.page, parent_id="item", sequence=3,
                      page_content="now read")
        pages = transcript_pages(item, [photo, blank, read])
        assert pages[0]["no_text_reason"] == reason
        # No reason stored, or text has arrived since: nothing to say.
        assert "no_text_reason" not in pages[1]
        assert "no_text_reason" not in pages[2]

    def test_a_page_header_says_what_the_page_is(self):
        """#5290: every Reader page header read "PAGE 1", whatever the page was.

        A page of a PDF names the PDF and the page; an image in an item is its own file
        name; a document that is its own page is its own name. A storage temp name
        (``fichero_upload_...``) is never shown: it falls back to "Page N". If this goes
        red, the Reader is back to headers that do not say which file you are reading.
        """
        from fichero_server.api.routes.system.views import transcript_pages

        pdf = _make_document(doc_id="p", name="18590129.pdf", doc_type=DocType.file, file_type=FileType.pdf)
        pdf_page = _make_document(
            doc_id="p1", name="fichero_upload_x1.pdf - Page 1", doc_type=DocType.page,
            sequence=1, parent_id="p", page_content="text",
        )
        assert transcript_pages(pdf, [pdf_page])[0]["title"] == "18590129.pdf › Page 1"

        item = _make_document(doc_id="i", name="EAP1740 box 3", doc_type=DocType.file)
        scan = _make_document(
            doc_id="i1", name="EAP1740_NP_T19_1700_001_03.jpg", doc_type=DocType.page,
            sequence=1, parent_id="i", page_content="text",
        )
        assert transcript_pages(item, [scan])[0]["title"] == "EAP1740_NP_T19_1700_001_03.jpg"

        leaf = _make_document(doc_id="l", name="Letter.jpg", doc_type=DocType.file, page_content="text")
        assert transcript_pages(leaf, [])[0]["title"] == "Letter.jpg"

        temp_parent = _make_document(doc_id="t", name="fichero_upload_x2.pdf", doc_type=DocType.file, file_type=FileType.pdf)
        temp_page = _make_document(
            doc_id="t1", name="fichero_upload_x2.pdf - Page 3", doc_type=DocType.page,
            sequence=3, parent_id="t", page_content="text",
        )
        assert transcript_pages(temp_parent, [temp_page])[0]["title"] == "Page 3"

    def test_the_page_header_shows_one_icon_and_the_title(self):
        """#5290: the header drew the thumbnail AND the fallback glyph (WebKit's `[hidden]`
        rule does not reach SVG), uppercased "PAGE 1" beside them. The template must hide
        the hidden glyph and print the served title as written."""
        import fichero_server.api.routes.system.views as views

        template = (Path(views.__file__).parents[2] / "templates" / "document_view.html").read_text()
        assert ".page-proxy svg[hidden]" in template
        assert "page.title" in template
        marker_rule = template.split(".page-marker {", 1)[1].split("}", 1)[0]
        assert "uppercase" not in marker_rule, "a file name must not be shouted"

    def test_missing_document_returns_404(self, client):
        response = client.get("/view/document/no-such-document")
        assert response.status_code == 404

    def test_global_kg_view_returns_shared_graph_payload(self, client, db):
        entity = KnowledgeEntity(
            id="entity-global-1",
            canonical_name="Canal Company",
            entity_type=EntityType.organization,
            aliases=[],
        )
        db.save(entity)
        claim = KnowledgeClaim(
            id="claim-global-1",
            text="Canal Company financed the works.",
            source_document_id="doc-any",
            entity_ids=[entity.id],
            subject_canonical="Canal Company",
            predicate_verb="financed",
            object_phrase="the works",
        )
        db.save(claim)

        response = client.get("/view/kg/global")
        assert response.status_code == 200
        assert "<title>Knowledge Graph</title>" in response.text
        assert '"id": "entity-global-1"' in response.text
        assert '"id": "claim-global-1"' in response.text

    def test_global_kg_view_caps_embedded_graph_payload(self, client, db, monkeypatch):
        db.save(
            KnowledgeEntity(
                id="global-capped-entity",
                canonical_name="Global Capped Entity",
                entity_type=EntityType.person,
            )
        )
        calls: list[tuple[type, int]] = []
        original_query_page = Database.query_page
        original_count = Database.count

        def counting_query_page(self, model, *, limit, offset=0):
            calls.append((model, limit))
            return original_query_page(self, model, limit=limit, offset=offset)

        def large_count(self, model, **filters):
            if model is KnowledgeEntity:
                return 251
            return original_count(self, model, **filters)

        from fichero_server.api.routes.system.views import _GLOBAL_KG_LIMIT

        monkeypatch.setattr(Database, "query_page", counting_query_page)
        monkeypatch.setattr(Database, "count", large_count)

        response = client.get("/view/kg/global")

        assert response.status_code == 200
        assert calls == [
            (KnowledgeEntity, _GLOBAL_KG_LIMIT),
            (KnowledgeClaim, _GLOBAL_KG_LIMIT),
        ]
        assert '"shown_entities": 1' in response.text
        assert '"total_entities": 251' in response.text
        assert "select a node to load its neighborhood" in response.text


class TestTranscriptIsNotSentTwice:
    """The document text rode the wire twice: once as `pages[].content` and
    again as the `page_content` transcript that is a pure re-join of those same
    strings. Measured on a 20-page document: 135.7 KB of document JSON for
    68 KB of unique text, exactly 2x — and the transcript is ~96% of the payload
    for a document with no claims yet.

    The client rebuilds it. These tests pin the two things that makes safe:
    the join must be byte-identical, and the reader must be told which reading
    applies rather than inferring it from a null.
    """

    @staticmethod
    def _payload(response):
        return json.loads(
            re.search(r"const documentData = (\{.*?\});\n", response.text, re.S).group(1)
        )

    @staticmethod
    def _js_join(pages):
        """The template's join, transcribed. If this and `transcript_text`
        disagree by one byte, every claim highlight in the document shifts.
        """
        return "\n\n".join(
            f"Page {page['number']}\n{page['content']}"
            for page in pages
            if page["has_content"]
        )

    def _seed_pdf(self, db, *, pages, doc_id="pdf-dedupe"):
        parent = _make_document(
            doc_id=doc_id, name="Diary.pdf", doc_type=DocType.file, file_type=FileType.pdf
        )
        db.save(parent)
        for number, text in enumerate(pages, start=1):
            db.save(
                _make_document(
                    doc_id=f"{doc_id}-p{number}",
                    name=f"Page {number}",
                    doc_type=DocType.page,
                    parent_id=parent.id,
                    sequence=number,
                    page_content=text,
                )
            )
        return parent

    def test_a_page_derived_transcript_is_not_shipped(self, client, db):
        parent = self._seed_pdf(db, pages=["First page text.", "Second page text."])

        payload = self._payload(client.get(f"/view/document/{parent.id}"))

        assert payload["transcript_source"] == "pages"
        assert payload["page_content"] is None, "the transcript must not ride along when it is derivable"
        assert [page["content"] for page in payload["pages"]] == [
            "First page text.",
            "Second page text.",
        ]

    def test_the_client_join_is_byte_identical_to_the_server_one(self, client, db):
        """The whole change rests on this. Claim `source_char_start`/`_end` are
        offsets into the flat transcript, so a single differing byte silently
        mis-highlights every claim rather than failing loudly.
        """
        from fichero_server.api.routes.system.views import transcript_text

        pages = ["Alice signed the deed.", "", "Bearing witness: Bob.", "  ", "Final page."]
        parent = self._seed_pdf(db, pages=pages, doc_id="pdf-identical")

        payload = self._payload(client.get(f"/view/document/{parent.id}"))
        rebuilt = self._js_join(payload["pages"])

        assert rebuilt == transcript_text(payload["pages"])
        # And the empty/whitespace-only pages are excluded from BOTH, so the
        # offsets are the same ones the claims were extracted against.
        assert "Page 2\n" not in rebuilt
        assert "Page 4\n" not in rebuilt
        assert rebuilt.startswith("Page 1\nAlice signed the deed.")

    def test_a_document_that_owns_its_text_still_ships_it(self, client, db):
        """A leaf document's transcript is NOT derivable from page children —
        there are none. It must still travel, and say so.
        """
        doc = _make_document(
            doc_id="leaf-1",
            name="Letter.txt",
            doc_type=DocType.file,
            page_content="A single letter, no pages.",
        )
        db.save(doc)

        payload = self._payload(client.get(f"/view/document/{doc.id}"))

        assert payload["transcript_source"] == "document"
        assert payload["page_content"] == "A single letter, no pages."

    def test_the_reading_is_stated_not_inferred_from_a_null(self, client, db):
        """`page_content: null` alone is ambiguous — "derive it" and "this
        document has no text" are different facts. The discriminator is explicit.
        """
        empty = _make_document(doc_id="empty-1", name="Blank.pdf", doc_type=DocType.file)
        db.save(empty)

        payload = self._payload(client.get(f"/view/document/{empty.id}"))

        assert payload["transcript_source"] in {"document", "pages"}
        assert "transcript_source" in payload

    def test_the_template_join_matches_the_python_one(self):
        """Guard the actual template text, not a copy of it: the JS join is the
        thing that has to stay in step, and it lives in HTML where no Python
        test would otherwise look.
        """
        from pathlib import Path

        import fichero_server

        template = (
            Path(fichero_server.__file__).parent / "api" / "templates" / "document_view.html"
        ).read_text()

        assert "const documentTranscript" in template, "the derived transcript is gone"
        assert '.filter((page) => page.has_content)' in template, "empty pages must stay excluded"
        assert '`Page ${page.number}\\n${page.content}`' in template, "the join shape must match transcript_text"
        assert '.join("\\n\\n")' in template, "pages are separated by a blank line, as on the server"


class TestPagesFilter:
    """`?pages=` narrows the assembled transcript to a SELECTION of child
    pages (2026-08-25: the multi-select reader rides the same renderer)."""

    def _bundle(self, db):
        doc = _make_document(
            doc_id="pf-doc", name="Bundle.pdf", doc_type=DocType.file,
            file_type=FileType.pdf,
        )
        pages = [
            _make_document(
                doc_id=f"pf-page-{n}", name=f"Page {n}", doc_type=DocType.page,
                page_content=f"Transcript {n}", parent_id=doc.id, sequence=n,
            )
            for n in (1, 2, 3)
        ]
        db.save(doc)
        for page in pages:
            db.save(page)
        return doc

    def test_filter_renders_only_the_selected_pages(self, client, db):
        doc = self._bundle(db)
        response = client.get(f"/view/document/{doc.id}?pages=pf-page-1,pf-page-3")
        assert response.status_code == 200
        assert "Transcript 1" in response.text
        assert "Transcript 3" in response.text
        assert "Transcript 2" not in response.text

    def test_filter_ignores_the_parents_own_page_content(self, client, db):
        """A parent with its own page_content must NOT widen a filtered view
        back to the whole document."""
        doc = self._bundle(db)
        doc.page_content = "WHOLE DOCUMENT TEXT"
        db.save(doc)
        response = client.get(f"/view/document/{doc.id}?pages=pf-page-2")
        assert response.status_code == 200
        assert "Transcript 2" in response.text
        assert "WHOLE DOCUMENT TEXT" not in response.text

    def test_unknown_ids_are_ignored_not_404(self, client, db):
        doc = self._bundle(db)
        response = client.get(f"/view/document/{doc.id}?pages=pf-page-2,gone")
        assert response.status_code == 200
        assert "Transcript 2" in response.text

    def test_no_filter_is_unchanged(self, client, db):
        doc = self._bundle(db)
        response = client.get(f"/view/document/{doc.id}")
        assert response.status_code == 200
        for n in (1, 2, 3):
            assert f"Transcript {n}" in response.text


class TestRegionScopedView:
    """A region-scoped reader shows ALL regions of that view (Daniel,
    2026-08-29) — same page, same output type — through the ONE renderer."""

    def _page_with_regions(self, db):
        from fichero_server.models import NodeRegion

        page = _make_document(
            doc_id="rg-page", name="Sheet 4", doc_type=DocType.file,
            file_type=FileType.image, page_content="THE WHOLE SHEET TEXT",
        )
        db.save(page)
        regions = []
        for n in (1, 2, 3):
            region = Document(
                id=f"rg-entry-{n}", name=f"1933-01-0{n}", parent_id=page.id,
                doc_type=DocType.file, node_kind="entry", sequence=n,
                page_content=f"Entry text {n}", status=Status.completed,
                region_in_parent=NodeRegion(rect=[0.0, 0.1 * n, 1.0, 0.1]),
            )
            db.save(region)
            regions.append(region)
        return page, regions

    def test_region_children_fold_into_the_transcript(self, client, db):
        page, _ = self._page_with_regions(db)
        response = client.get(f"/view/document/{page.id}")
        assert response.status_code == 200
        for n in (1, 2, 3):
            assert f"Entry text {n}" in response.text
        # The parent's own flat text must not double the region list.
        assert "THE WHOLE SHEET TEXT" not in response.text
        # Region sections are marked so the reader shows their NAMES —
        # ordinary sheets stay numbers only.
        assert '"is_region": true' in response.text

    def test_requesting_one_region_shows_the_whole_cohort(self, client, db):
        page, regions = self._page_with_regions(db)
        response = client.get(f"/view/document/{regions[1].id}")
        assert response.status_code == 200
        for n in (1, 2, 3):
            assert f"Entry text {n}" in response.text

    def test_cohort_excludes_other_producers_and_deleted_regions(self, client, db):
        from fichero_server.core.timeutil import utc_now
        from fichero_server.models import NodeRegion

        page, regions = self._page_with_regions(db)
        other = Document(
            id="rg-segment", name="Segment", parent_id=page.id,
            doc_type=DocType.file, node_kind="segment", sequence=9,
            page_content="A segment from a different tool",
            status=Status.completed,
            region_in_parent=NodeRegion(rect=[0.0, 0.5, 1.0, 0.1]),
        )
        db.save(other)
        regions[2].deleted_at = utc_now()
        db.save(regions[2])
        response = client.get(f"/view/document/{regions[0].id}")
        assert response.status_code == 200
        assert "Entry text 1" in response.text
        assert "Entry text 2" in response.text
        # Removed by a re-run: soft-deleted regions stay out.
        assert "Entry text 3" not in response.text
        # A different producer's output is a different view, not this cohort.
        assert "A segment from a different tool" not in response.text

    def test_pages_filter_applies_to_regions_too(self, client, db):
        page, _ = self._page_with_regions(db)
        response = client.get(f"/view/document/{page.id}?pages=rg-entry-2")
        assert response.status_code == 200
        assert "Entry text 2" in response.text
        assert "Entry text 1" not in response.text

    def test_region_cohort_is_pure(self):
        from fichero_server.api.routes.system.views import region_cohort
        from fichero_server.models import NodeRegion

        region = NodeRegion(rect=[0.0, 0.0, 1.0, 0.5])
        anchor = Document(
            id="a", name="a", doc_type=DocType.file, node_kind="entry",
            status=Status.completed, region_in_parent=region,
        )
        sibling = Document(
            id="b", name="b", doc_type=DocType.file, node_kind="entry",
            status=Status.completed, region_in_parent=region,
        )
        stranger = Document(
            id="c", name="c", doc_type=DocType.file, node_kind="segment",
            status=Status.completed, region_in_parent=region,
        )
        cohort = region_cohort([anchor, sibling, stranger], anchor)
        assert [doc.id for doc in cohort] == ["a", "b"]


class TestRepresentationParameter:
    """`?representation=` flips the SAME page to another reading of the same
    scope (Daniel, 2026-08-29): each page's content becomes its latest
    artifact of that type; pages without one stay in sequence, empty."""

    def _bundle_with_artifacts(self, db):
        from fichero_server.models import Artifact

        doc = _make_document(
            doc_id="rp-doc", name="Letters.pdf", doc_type=DocType.file,
            file_type=FileType.pdf,
        )
        db.save(doc)
        for n in (1, 2):
            db.save(_make_document(
                doc_id=f"rp-page-{n}", name=f"Page {n}", doc_type=DocType.page,
                page_content=f"Live content {n}", parent_id=doc.id, sequence=n,
            ))
        db.save(Artifact(
            id="rp-art-old", document_id="rp-page-1",
            artifact_type="translation", content="OLD translation 1", version=1,
        ))
        db.save(Artifact(
            id="rp-art-new", document_id="rp-page-1",
            artifact_type="translation", content="NEW translation 1", version=2,
        ))
        return doc

    def test_representation_substitutes_latest_artifact_content(self, client, db):
        doc = self._bundle_with_artifacts(db)
        response = client.get(f"/view/document/{doc.id}?representation=translation")
        assert response.status_code == 200
        assert "NEW translation 1" in response.text
        assert "OLD translation 1" not in response.text
        # The live text does not leak into a representation view.
        assert "Live content 1" not in response.text

    def test_page_without_that_representation_stays_in_sequence_empty(self, client, db):
        doc = self._bundle_with_artifacts(db)
        response = client.get(f"/view/document/{doc.id}?representation=translation")
        match = re.search(r'"pages": (\[.*?\])[,}]', response.text, re.S)
        assert match is not None
        pages = json.loads(match.group(1))
        assert [p["number"] for p in pages] == [1, 2]
        assert pages[1]["has_content"] is False
        assert '"representation": "translation"' in response.text

    def test_content_representation_is_the_default_reading(self, client, db):
        doc = self._bundle_with_artifacts(db)
        response = client.get(f"/view/document/{doc.id}?representation=content")
        assert response.status_code == 200
        assert "Live content 1" in response.text
        assert "NEW translation 1" not in response.text

    def test_represented_pages_is_pure(self):
        from fichero_server.api.routes.system.views import represented_pages
        from fichero_server.models import Artifact

        pages = [
            {"id": "p1", "number": 1, "label": "Page 1", "content": "live", "has_content": True},
            {"id": "p2", "number": 2, "label": "Page 2", "content": "live", "has_content": True},
        ]
        artifacts = [
            Artifact(document_id="p1", artifact_type="translation", content="hola"),
            Artifact(document_id="p1", artifact_type="summary", content="not this type"),
            Artifact(document_id="p2", artifact_type="translation", content="   "),
        ]
        result = represented_pages(pages, artifacts, "translation")
        assert result[0]["content"] == "hola"
        assert result[0]["has_content"] is True
        # Whitespace-only artifact content is not a reading.
        assert result[1]["content"] == ""
        assert result[1]["has_content"] is False


class TestTableRepresentation:
    """Table-family artifacts render as a REAL table (Daniel, 2026-08-29
    bedtime): ?representation=table parses the artifact server-side — stdlib
    csv, never a hand-rolled split — and ships headers + rows."""

    def _page(self):
        return {"id": "p1", "number": 1, "label": "Page 1", "content": "live", "has_content": True}

    def test_quoted_comma_csv_keeps_its_columns(self):
        from fichero_server.api.routes.system.views import represented_pages
        from fichero_server.models import Artifact

        csv_text = (
            '"entry_text","amount_original","notes"\n'
            '"Cash, on hand","iiiUdcccxx","carried, then checked"\n'
            '"He said ""monta""","78.13",""\n'
        )
        artifact = Artifact(document_id="p1", artifact_type="table", content=csv_text)
        result = represented_pages([self._page()], [artifact], "table")
        table = result[0]["table"]
        assert table["headers"] == ["entry_text", "amount_original", "notes"]
        # The quoted comma stays INSIDE its field — the whole point.
        assert table["rows"][0] == ["Cash, on hand", "iiiUdcccxx", "carried, then checked"]
        # Doubled quotes decode to a literal quote.
        assert table["rows"][1][0] == 'He said "monta"'

    def test_ragged_rows_are_padded_never_dropped(self):
        from fichero_server.api.routes.system.views import represented_pages
        from fichero_server.models import Artifact

        artifact = Artifact(
            document_id="p1", artifact_type="table",
            content="a,b,c\n1,2\n4,5,6,7\n",
        )
        result = represented_pages([self._page()], [artifact], "table")
        table = result[0]["table"]
        # Width follows the widest row; short rows pad with empty cells.
        assert table["headers"] == ["a", "b", "c", ""]
        assert table["rows"] == [["1", "2", "", ""], ["4", "5", "6", "7"]]

    def test_json_rows_payload_renders_through_the_same_table(self):
        from fichero_server.api.routes.system.views import represented_pages
        from fichero_server.models import Artifact

        artifact = Artifact(
            document_id="p1", artifact_type="table", content=None,
            data={"headers": ["date", "amount"], "rows": [["1933-01-01", 78.13]]},
        )
        result = represented_pages([self._page()], [artifact], "table")
        table = result[0]["table"]
        assert table["headers"] == ["date", "amount"]
        # Cells stringify — the template escapes strings, not floats.
        assert table["rows"] == [["1933-01-01", "78.13"]]
        # A data-only table IS content.
        assert result[0]["has_content"] is True

    def test_untabular_table_artifact_falls_back_to_text(self):
        from fichero_server.api.routes.system.views import represented_pages
        from fichero_server.models import Artifact

        artifact = Artifact(
            document_id="p1", artifact_type="table",
            content="MEMORANDA\nCash On Hand Jan. 1, 1933\n",
        )
        result = represented_pages([self._page()], [artifact], "table")
        # Plain-text output (the Marshall v4 pre-CSV runs look like this)
        # still parses: lines become rows, padded to one consistent width —
        # never an exception, never a dropped line.
        table = result[0]["table"]
        assert table is not None
        # First line heads (include_headers defaults on), the rest are rows,
        # all padded to one consistent width.
        assert table["headers"] is not None
        assert len({len(row) for row in [table["headers"], *table["rows"]]}) == 1

    def test_table_view_ships_the_parsed_table_over_the_route(self, client, db):
        from fichero_server.models import Artifact

        doc = _make_document(
            doc_id="tb-doc", name="Ledger.pdf", doc_type=DocType.file,
            file_type=FileType.pdf,
        )
        db.save(doc)
        db.save(_make_document(
            doc_id="tb-page-1", name="Page 1", doc_type=DocType.page,
            page_content="live text", parent_id=doc.id, sequence=1,
        ))
        db.save(Artifact(
            id="tb-art", document_id="tb-page-1", artifact_type="table",
            content='"date","amount"\n"Jan 1, 1933","78.13"\n',
        ))
        response = client.get(f"/view/document/{doc.id}?representation=table")
        assert response.status_code == 200
        assert '"headers": ["date", "amount"]' in response.text
        assert '"Jan 1, 1933"' in response.text
        # A prose representation never grows a table key.
        plain = client.get(f"/view/document/{doc.id}?representation=transcription")
        assert '"table"' not in plain.text

    def test_template_renders_a_real_table_with_scroll_wrap(self):
        template = (
            Path(__file__).resolve().parents[3]
            / "src" / "fichero_server" / "api" / "templates" / "document_view.html"
        ).read_text()
        assert "function tableMarkup(table)" in template
        assert '<div class="table-scroll">' in template
        assert "overflow-x: auto" in template
        # Every cell goes through escapeHtml — table data is model output.
        assert "`<td>${escapeHtml(cell)}</td>`" in template
        assert "`<th>${escapeHtml(cell)}</th>`" in template


class TestArtifactView:
    """?artifact_id renders exactly ONE artifact (Daniel, 2026-08-30: the
    reader needs an artifact view — "the extract csv, rendered. or a
    translation"). Pure-function coverage for artifact_pages."""

    def _pages(self):
        return [
            {"id": "p1", "number": 1, "label": "Page 1", "content": "live1", "has_content": True},
            {"id": "p2", "number": 2, "label": "Page 2", "content": "live2", "has_content": True},
        ]

    def test_owner_page_carries_the_artifact_others_go_quiet(self):
        from fichero_server.api.routes.system.views import artifact_pages
        from fichero_server.models import Artifact

        artifact = Artifact(document_id="p2", artifact_type="translation", content="hola")
        result = artifact_pages(self._pages(), artifact)
        assert [p["content"] for p in result] == ["", "hola"]
        assert [p["has_content"] for p in result] == [False, True]
        # The sequence still matches the preview (#4356) — no page dropped.
        assert [p["id"] for p in result] == ["p1", "p2"]

    def test_table_artifact_parses_on_its_page(self):
        from fichero_server.api.routes.system.views import artifact_pages
        from fichero_server.models import Artifact

        artifact = Artifact(
            document_id="p1", artifact_type="table",
            content='"a","b"\n"1","2"\n',
        )
        result = artifact_pages(self._pages(), artifact)
        assert result[0]["table"]["headers"] == ["a", "b"]
        assert result[0]["table"]["rows"] == [["1", "2"]]
        assert "table" not in result[1]

    def test_parent_anchored_artifact_becomes_one_section(self):
        from fichero_server.api.routes.system.views import artifact_pages
        from fichero_server.models import Artifact

        # A document-level CSV names no listed page — one section, not a
        # silent all-empty page walk.
        artifact = Artifact(
            document_id="parent-doc", artifact_type="table",
            content='"x"\n"1"\n', step_name="Extract Accounts",
        )
        result = artifact_pages(self._pages(), artifact)
        assert len(result) == 1
        assert result[0]["id"] == "parent-doc"
        assert result[0]["name"] == "Extract Accounts"
        assert result[0]["has_content"] is True
        assert result[0]["table"]["headers"] == ["x"]

    def test_parent_anchored_artifact_does_not_crash_transcript_text(self, client, db):
        """#6578: a document-level artifact (no listed page) gave an entry with no
        "number" and the view 500'd with KeyError in transcript_text."""
        from fichero_server.api.routes.system.views import transcript_text
        from fichero_server.models import Artifact, DocType
        doc = _make_document(doc_id="av-doc3", name="C.pdf", doc_type=DocType.file)
        db.save(doc)
        artifact = Artifact(document_id=doc.id, artifact_type="regularised", content="plain text")
        db.save(artifact)
        response = client.get(f"/view/document/{doc.id}", params={"artifact_id": artifact.id})
        assert response.status_code == 200
        assert "plain text" in response.text
        assert transcript_text([{"id": "x", "content": "t", "has_content": True}]) == "Page 1\nt"
        assert transcript_text([{"number": 3, "content": "t", "has_content": True}]) == "Page 3\nt"

    def test_route_404s_on_unknown_artifact(self, client, db):
        from fichero_server.models import DocType
        doc = _make_document(doc_id="av-doc", name="A.pdf", doc_type=DocType.file)
        db.save(doc)
        response = client.get(f"/view/document/{doc.id}", params={"artifact_id": "nope"})
        assert response.status_code == 404

    def test_route_renders_the_named_artifact(self, client, db):
        from fichero_server.models import Artifact, DocType
        doc = _make_document(doc_id="av-doc2", name="B.pdf", doc_type=DocType.file)
        db.save(doc)
        db.save(_make_document(
            doc_id="av-page-1", name="Page 1", doc_type=DocType.page,
            page_content="Live content", parent_id=doc.id, sequence=1,
        ))
        db.save(Artifact(
            id="av-art-1", document_id="av-page-1",
            artifact_type="translation", content="AV translated text",
        ))
        response = client.get(f"/view/document/{doc.id}", params={"artifact_id": "av-art-1"})
        assert response.status_code == 200
        assert "AV translated text" in response.text
        assert "Live content" not in response.text


class TestAnnotationsRepresentation:
    """?representation=annotations renders the scope's markup grouped by page,
    each entry CITED to its page (Daniel, 2026-08-30 ruling 5 — the Marked
    idea: a review surface over the markup, not just marks on pages)."""

    def _pages(self):
        return [
            {"id": "p1", "number": 1, "label": "Page 1",
             "content": "Alice signed the deed in Andagoya.", "has_content": True},
            {"id": "p2", "number": 2, "label": "Page 2",
             "content": "Witness: Bob.", "has_content": True},
        ]

    def test_entries_group_by_page_and_cite_it(self):
        from fichero_server.api.routes.system.views import annotation_groups
        from fichero_server.models.knowledge import Annotation, AnnotationKind

        anns = [
            Annotation(document_id="p2", kind=AnnotationKind.note, text="check the witness"),
            Annotation(
                document_id="p1", kind=AnnotationKind.highlight,
                char_start=0, char_end=5, color="#FFFF00",
            ),
        ]
        groups = annotation_groups(anns, self._pages())
        # Groups come back in PAGE order, not creation order.
        assert [g["page_number"] for g in groups] == [1, 2]
        assert [g["citation"] for g in groups] == ["p. 1", "p. 2"]
        assert groups[0]["entries"][0]["kind"] == "highlight"
        assert groups[1]["entries"][0]["text"] == "check the witness"

    def test_char_span_slices_the_pages_transcript(self):
        from fichero_server.api.routes.system.views import annotation_groups
        from fichero_server.models.knowledge import Annotation, AnnotationKind

        ann = Annotation(
            document_id="p1", kind=AnnotationKind.highlight,
            char_start=6, char_end=21, color="#FFFF00",
        )
        groups = annotation_groups([ann], self._pages())
        assert groups[0]["entries"][0]["anchored_text"] == "signed the deed"

    def test_checks_render_their_glyphs(self):
        from fichero_server.api.routes.system.views import annotation_groups
        from fichero_server.models.knowledge import Annotation, AnnotationKind

        ann = Annotation(document_id="p1", kind=AnnotationKind.rating, rating=3)
        groups = annotation_groups([ann], self._pages())
        entry = groups[0]["entries"][0]
        assert entry["checks"] == "✓✓✓"
        assert entry["kind_label"] == "Check"
        # A rating-1 check is one glyph, not a bare number.
        one = annotation_groups(
            [Annotation(document_id="p1", kind=AnnotationKind.rating, rating=1)],
            self._pages(),
        )
        assert one[0]["entries"][0]["checks"] == "✓"

    def test_bbox_anchored_entry_shows_kind_and_captured_text(self):
        from fichero_server.api.routes.system.views import annotation_groups
        from fichero_server.models.knowledge import Annotation, AnnotationKind

        # No char span — an image-region mark. Its captured OCR text stands in.
        ann = Annotation(
            document_id="p1", kind=AnnotationKind.underline,
            anchor_kind="bbox", ocr_text="the deed",
        )
        groups = annotation_groups([ann], self._pages())
        entry = groups[0]["entries"][0]
        assert entry["kind_label"] == "Underline"
        assert entry["anchored_text"] == "the deed"

    def test_unplaced_annotation_groups_under_the_document(self):
        from fichero_server.api.routes.system.views import annotation_groups
        from fichero_server.models.knowledge import Annotation, AnnotationKind

        anns = [
            Annotation(document_id="elsewhere", kind=AnnotationKind.bookmark, text="flag"),
            Annotation(document_id="p1", kind=AnnotationKind.note, text="on the page"),
        ]
        groups = annotation_groups(anns, self._pages())
        # The document-level group comes LAST and says what it is.
        assert groups[-1]["page_number"] is None
        assert groups[-1]["citation"] == "Document"
        assert groups[-1]["entries"][0]["text"] == "flag"

    def test_entries_within_a_page_read_in_span_order(self):
        from fichero_server.api.routes.system.views import annotation_groups
        from fichero_server.models.knowledge import Annotation, AnnotationKind

        anns = [
            Annotation(document_id="p1", kind=AnnotationKind.highlight,
                       char_start=22, char_end=30, color="#FF0000"),
            Annotation(document_id="p1", kind=AnnotationKind.highlight,
                       char_start=0, char_end=5, color="#00FF00"),
            Annotation(document_id="p1", kind=AnnotationKind.rating, rating=1),
        ]
        groups = annotation_groups(anns, self._pages())
        starts = [e["anchored_text"] for e in groups[0]["entries"]]
        # Spanned entries in reading order; the spanless check after them.
        assert starts[0] == "Alice"
        assert groups[0]["entries"][-1]["kind"] == "rating"

    def test_route_ships_the_grouped_annotations(self, client, db):
        from fichero_server.models.knowledge import Annotation, AnnotationKind

        doc = _make_document(
            doc_id="an-doc", name="Deed.pdf", doc_type=DocType.file,
            file_type=FileType.pdf,
        )
        db.save(doc)
        db.save(_make_document(
            doc_id="an-page-1", name="Page 1", doc_type=DocType.page,
            page_content="Alice signed the deed.", parent_id=doc.id, sequence=1,
        ))
        # Anchored to the PAGE child — the subtree scope must find it.
        db.save(Annotation(
            document_id="an-page-1", page_id="an-page-1",
            kind=AnnotationKind.highlight, char_start=6, char_end=12,
            color="#FFFF00", tags=["labor"],
        ))
        response = client.get(f"/view/document/{doc.id}?representation=annotations")
        assert response.status_code == 200
        assert '"citation": "p. 1"' in response.text
        assert '"anchored_text": "signed"' in response.text
        assert '"representation": "annotations"' in response.text
        # The content view never grows the review payload.
        plain = client.get(f"/view/document/{doc.id}")
        assert '"annotations": null' in plain.text

    def test_template_renders_the_review_escaped(self):
        template = (
            Path(__file__).resolve().parents[3]
            / "src" / "fichero_server" / "api" / "templates" / "document_view.html"
        ).read_text()
        assert "function annotationReviewMarkup(groups)" in template
        assert "function annotationEntryMarkup(entry)" in template
        # Every user string goes through escapeHtml — markup is user data.
        assert "${escapeHtml(entry.anchored_text)}" in template
        assert "${escapeHtml(entry.text)}" in template
        # Only a well-formed hex color may reach an inline style.
        assert '/^#[0-9a-fA-F]{6}$/' in template


class TestCompareRepresentation:
    """?representation=compare&compare_types=<type> lays the scope's recent
    artifacts of that type side by side, labeled with their REAL provenance
    and word-diffed against the left neighbor (Daniel, 2026-08-30 ruling 6)."""

    def test_diff_marks_insertions_deletions_and_replacements(self):
        from fichero_server.api.routes.system.views import diff_word_tokens

        tokens = diff_word_tokens("the quick brown fox", "the slow brown fox jumps")
        assert ["the", "same"] in tokens
        assert ["quick", "del"] in tokens
        assert ["slow", "ins"] in tokens
        assert ["jumps", "ins"] in tokens
        # Order: the replaced word's old form precedes its new form.
        assert tokens.index(["quick", "del"]) < tokens.index(["slow", "ins"])

    def test_identical_texts_diff_to_all_same(self):
        from fichero_server.api.routes.system.views import diff_word_tokens

        tokens = diff_word_tokens("word for word", "word for word")
        assert all(op == "same" for _, op in tokens)

    def test_columns_are_labeled_with_real_provenance(self):
        from fichero_server.api.routes.system.views import compare_columns
        from fichero_server.models import Artifact

        artifacts = [
            Artifact(document_id="p1", artifact_type="translation",
                     content="hola mundo", model="gpt-4o", step_name="translate"),
            Artifact(document_id="p1", artifact_type="translation",
                     content="hola mundo entero", provider="qwen"),
            Artifact(document_id="p1", artifact_type="translation", content="hola"),
        ]
        result = compare_columns(artifacts, ["translation"])
        labels = [c["label"] for c in result["columns"]]
        assert "gpt-4o · translate" in labels
        assert "qwen" in labels
        # No provenance at all → the type names the column, never a fabrication.
        assert "translation" in labels

    def test_first_column_is_plain_then_neighbors_diff(self):
        from datetime import timedelta

        from fichero_server.api.routes.system.views import compare_columns
        from fichero_server.core.timeutil import utc_now
        from fichero_server.models import Artifact

        base = utc_now()
        artifacts = [
            Artifact(document_id="p1", artifact_type="translation",
                     content="the deed was signed", created_at=base),
            Artifact(document_id="p1", artifact_type="translation",
                     content="the deed was sealed", created_at=base + timedelta(minutes=1)),
        ]
        result = compare_columns(artifacts, ["translation"])
        first, second = result["columns"]
        # Oldest reads on the left, all-same; the newer column carries the diff.
        assert all(op == "same" for _, op in first["tokens"])
        assert ["signed", "del"] in second["tokens"]
        assert ["sealed", "ins"] in second["tokens"]

    def test_recent_artifacts_cap_at_the_column_limit(self):
        from datetime import timedelta

        from fichero_server.api.routes.system.views import (
            COMPARE_COLUMN_LIMIT,
            compare_columns,
        )
        from fichero_server.core.timeutil import utc_now
        from fichero_server.models import Artifact

        base = utc_now()
        artifacts = [
            Artifact(document_id="p1", artifact_type="translation",
                     content=f"text {n}", created_at=base + timedelta(minutes=n))
            for n in range(COMPARE_COLUMN_LIMIT + 3)
        ]
        result = compare_columns(artifacts, ["translation"])
        assert len(result["columns"]) == COMPARE_COLUMN_LIMIT
        # The LATEST artifacts survive the cap, oldest of them first.
        assert result["columns"][-1]["tokens"][-1][0] == str(COMPARE_COLUMN_LIMIT + 2)

    def test_compare_group_stamp_selects_the_newest_run(self):
        from datetime import timedelta

        from fichero_server.api.routes.system.views import compare_columns
        from fichero_server.core.timeutil import utc_now
        from fichero_server.models import Artifact

        base = utc_now()
        artifacts = [
            Artifact(document_id="p1", artifact_type="translation",
                     content="old run a", data={"compare_group": "run-1"},
                     created_at=base),
            Artifact(document_id="p1", artifact_type="translation",
                     content="new run a", data={"compare_group": "run-2"},
                     created_at=base + timedelta(minutes=2)),
            Artifact(document_id="p1", artifact_type="translation",
                     content="new run b", data={"compare_group": "run-2"},
                     created_at=base + timedelta(minutes=3)),
            # Unstamped stragglers stay out once a group is chosen.
            Artifact(document_id="p1", artifact_type="translation",
                     content="loose", created_at=base + timedelta(minutes=4)),
        ]
        result = compare_columns(artifacts, ["translation"])
        assert result["grouped"] is True
        assert [c["compare_group"] for c in result["columns"]] == ["run-2", "run-2"]

    def test_empty_or_missing_type_yields_no_columns(self):
        from fichero_server.api.routes.system.views import compare_columns
        from fichero_server.models import Artifact

        artifacts = [
            Artifact(document_id="p1", artifact_type="translation", content="hola"),
            Artifact(document_id="p1", artifact_type="translation", content="   "),
        ]
        assert compare_columns(artifacts, [])["columns"] == []
        assert compare_columns([], ["translation"])["columns"] == []
        # Whitespace-only content is not a comparable output.
        assert len(compare_columns(artifacts, ["translation"])["columns"]) == 1

    def test_route_ships_labeled_columns_over_the_scope(self, client, db):
        from fichero_server.models import Artifact

        doc = _make_document(
            doc_id="cm-doc", name="Diary.pdf", doc_type=DocType.file,
            file_type=FileType.pdf,
        )
        db.save(doc)
        db.save(_make_document(
            doc_id="cm-page-1", name="Page 1", doc_type=DocType.page,
            page_content="live text", parent_id=doc.id, sequence=1,
        ))
        db.save(Artifact(
            id="cm-a1", document_id="cm-page-1", artifact_type="translation",
            content="the deed was signed", model="gpt-4o",
        ))
        db.save(Artifact(
            id="cm-a2", document_id="cm-page-1", artifact_type="translation",
            content="the deed was sealed", model="qwen-vl-max",
        ))
        response = client.get(
            f"/view/document/{doc.id}?representation=compare&compare_types=translation"
        )
        assert response.status_code == 200
        assert '"representation": "compare"' in response.text
        assert '"label": "gpt-4o"' in response.text
        assert '"label": "qwen-vl-max"' in response.text
        assert '["sealed", "ins"]' in response.text
        # The content view never grows the compare payload.
        plain = client.get(f"/view/document/{doc.id}")
        assert '"compare": null' in plain.text

    def test_template_renders_columns_with_marked_diff(self):
        template = (
            Path(__file__).resolve().parents[3]
            / "src" / "fichero_server" / "api" / "templates" / "document_view.html"
        ).read_text()
        assert "function compareMarkup(compare)" in template
        assert "function compareTokensMarkup(tokens)" in template
        # Wide comparisons scroll inside their own scroller (#4385's rule).
        assert '<div class="compare-scroll">' in template
        # Diff words are escaped, then marked.
        assert 'mark class="diff-ins"' in template
        assert 'mark class="diff-del"' in template
        assert "const text = escapeHtml(word);" in template


class TestMarkupRenderPayload:
    """SVG/HTML artifacts render as themselves (Daniel, 2026-08-30: "render
    in the reader csv or html or svg or whatever") — safety by construction:
    SVG becomes a data-URI image, HTML a sandboxed iframe payload."""

    def test_svg_by_type_and_by_sniff(self):
        import base64
        from fichero_server.api.routes.system.views import markup_render_payload
        from fichero_server.models import Artifact

        svg = '<svg xmlns="http://www.w3.org/2000/svg"><rect width="4" height="4"/></svg>'
        for artifact in (
            Artifact(document_id="p1", artifact_type="svg", content=svg),
            Artifact(document_id="p1", artifact_type="conversion", content=svg),
        ):
            render = markup_render_payload(artifact)
            assert render["type"] == "svg"
            decoded = base64.b64decode(render["data_uri"].split(",", 1)[1]).decode()
            assert decoded == svg

    def test_html_sniff_and_plain_text_passthrough(self):
        from fichero_server.api.routes.system.views import markup_render_payload
        from fichero_server.models import Artifact

        html = "<!DOCTYPE html><html><body><b>hi</b></body></html>"
        render = markup_render_payload(
            Artifact(document_id="p1", artifact_type="html", content=html)
        )
        assert render == {"type": "html", "srcdoc": html}
        # Prose stays prose — no render payload.
        assert markup_render_payload(
            Artifact(document_id="p1", artifact_type="translation", content="hola")
        ) is None

    def test_artifact_view_carries_the_render(self):
        from fichero_server.api.routes.system.views import artifact_pages
        from fichero_server.models import Artifact

        svg = '<svg xmlns="http://www.w3.org/2000/svg"/>'
        artifact = Artifact(document_id="p1", artifact_type="svg", content=svg)
        pages = [{"id": "p1", "number": 1, "label": "Page 1", "content": "live", "has_content": True}]
        result = artifact_pages(pages, artifact)
        assert result[0]["markup_render"]["type"] == "svg"
        assert result[0]["has_content"] is True
