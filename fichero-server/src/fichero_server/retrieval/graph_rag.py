from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from fichero_server.models.knowledge import KnowledgeEntity
from fichero_server.models import DocType, Document


# What a chat prompt holds of one page: the passages that matched with a little either side (#6789).
_PASSAGE_BEFORE = 200
_PASSAGE_AFTER = 400
_PASSAGES_PER_PAGE = 3
_EXCERPT_LEAD = 40  # a source's excerpt starts this far before the first match
_PAGE_PASSAGE_CHARS = 1500
_PAGE_HEAD_CHARS = 1000  # a page named by scope, or a hit with no anchor, has no matched passage: its head


@dataclass
class RetrievalPayload:
    context_docs: list[dict[str, Any]] = field(default_factory=list)
    sources: list[dict[str, Any]] = field(default_factory=list)
    kg_claims_used: int = 0
    kg_entities_used: int = 0


class GraphAwareRetriever:
    """Shared retrieval engine for chat/researcher graph-RAG."""

    def __init__(self, db, file_reader: Callable[[str | None], str | None] | None = None):
        self.db = db
        self._file_reader = file_reader
        self._may_read: Callable[[str], bool] | None = None

    def retrieve(
        self,
        *,
        query: str,
        max_sources: int,
        include_sources: bool = True,
        document_ids: list[str] | None = None,
        graph_hops: int = 1,
        max_kg_claims: int = 12,
        search_type: str = "hybrid",
        filters: dict[str, Any] | None = None,
        min_score: float = 0.0,
        may_read: Callable[[str], bool] | None = None,
    ) -> RetrievalPayload:
        """`may_read`: a document (or a claim resting on one) this test refuses is left out of the prompt, whichever way it
        was found: the search, the named scope, or a hop of the graph (#6320)."""
        self._may_read = may_read
        payload = RetrievalPayload()
        content_by_doc_id: dict[str, str] = {}
        seed_doc_ids: list[str] = []

        if document_ids:
            for doc_id in document_ids[:max_sources]:
                doc = self.db.get(Document, doc_id)
                if doc is None or not self._readable(doc.id):
                    continue
                content = self._read_content(doc)
                if not content:
                    continue
                self._add_page(payload, doc, content, 1.0, [(0, min(len(content), _PAGE_HEAD_CHARS))], include_sources)
                seed_doc_ids.append(doc.id)
                content_by_doc_id[doc.id] = content
        else:
            search_results, _, _ = self.db.search(
                query=query,
                limit=max_sources,
                min_score=min_score,
                search_type=search_type,
                filters=filters or {},
            )
            for result in search_results:
                doc = self.db.get(Document, result.document_id)
                if doc is None or not self._readable(doc.id):
                    continue
                content = self._read_content(doc)
                if not content:
                    continue
                self._add_page(
                    payload, doc, content, result.score, self._matched_windows(content, result), include_sources,
                    anchor=self._first_match(content, result),
                )
                seed_doc_ids.append(doc.id)
                content_by_doc_id[doc.id] = content

        if not seed_doc_ids:
            return payload

        self._augment_with_kg(
            payload=payload,
            query=query,
            seed_doc_ids=seed_doc_ids,
            content_by_doc_id=content_by_doc_id,
            graph_hops=graph_hops,
            max_kg_claims=max_kg_claims,
            include_sources=include_sources,
        )
        return payload

    def _add_page(
        self,
        payload: RetrievalPayload,
        doc: Document,
        content: str,
        score: float,
        windows: list[tuple[int, int]],
        include_sources: bool,
        anchor: int | None = None,
    ) -> None:
        """One page into the prompt as its passages, and into the sources under the number the prompt gives it."""
        passage = " … ".join(content[start:end] for start, end in windows)
        payload.context_docs.append(
            {"id": doc.id, "name": doc.name, "content": passage, "kind": "document", "search_score": score}
        )
        if include_sources:
            start, end = windows[0]
            if anchor is not None:
                start = max(start, anchor - _EXCERPT_LEAD)
            payload.sources.append(
                {
                    "document_id": doc.id,
                    "document_name": doc.name,
                    "excerpt": self._excerpt(content[start:end]),
                    "relevance_score": score,
                    "label": len(payload.context_docs),
                    "kind": "page",
                    "char_start": start,
                    "char_end": end,
                    "page_number": doc.sequence if doc.doc_type == DocType.page else None,
                    "page_label": doc.page_label,
                }
            )

    @staticmethod
    def _first_match(content: str, result: Any) -> int | None:
        starts = [ex.char_start for ex in (result.transcript_excerpts or []) if ex.char_start < len(content)]
        return min(starts) if starts else None

    @staticmethod
    def _matched_windows(content: str, result: Any) -> list[tuple[int, int]]:
        """The passages that matched, each with a little either side, merged, as (start, end) in the page's text.
        A hit that carries no anchor gets the page head."""
        spans = sorted(
            (max(0, ex.char_start - _PASSAGE_BEFORE), min(len(content), ex.char_end + _PASSAGE_AFTER))
            for ex in (result.transcript_excerpts or [])[:_PASSAGES_PER_PAGE]
            if ex.char_start < len(content)
        )
        merged: list[tuple[int, int]] = []
        for start, end in spans:
            if merged and start <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], end))
            else:
                merged.append((start, end))
        if not merged:
            return [(0, min(len(content), _PAGE_HEAD_CHARS))]
        kept: list[tuple[int, int]] = []
        room = _PAGE_PASSAGE_CHARS
        for start, end in merged:
            if room <= 0:
                break
            end = min(end, start + room)
            kept.append((start, end))
            room -= end - start
        return kept

    def _augment_with_kg(
        self,
        *,
        payload: RetrievalPayload,
        query: str,
        seed_doc_ids: list[str],
        content_by_doc_id: dict[str, str],
        graph_hops: int,
        max_kg_claims: int,
        include_sources: bool = False,
    ) -> None:
        # --- Bounded KG augmentation (#3241) ---
        # Instead of loading the ENTIRE knowledge graph, we:
        # 1. Seed claims by source_document_id (filtered query)
        # 2. Expand per hop using claim↔entity intersection (filtered query)
        # 3. Cap gathered_claim_ids at 10× max_kg_claims to prevent
        #    hub entities from pulling the whole graph
        # 4. Fetch only referenced entities (single IN query)

        if not seed_doc_ids or max_kg_claims <= 0:
            return

        seed_claims = [c for c in self.db.knowledge_claims_for_seed_documents(set(seed_doc_ids)) if self._readable(c.source_document_id)]
        if not seed_claims:
            return

        claim_by_id = {claim.id: claim for claim in seed_claims}
        seed_claim_ids = set(claim_by_id.keys())

        seed_entity_ids: set[str] = set()
        for claim in seed_claims:
            for eid in (claim.entity_ids or []):
                seed_entity_ids.add(eid)

        if seed_entity_ids:
            all_relevant_entities = self.db.query_in(KnowledgeEntity, "id", list(seed_entity_ids))
        else:
            all_relevant_entities = []
        entity_by_id = {ent.id: ent for ent in all_relevant_entities}

        frontier_entities: set[str] = set()
        for claim_id in seed_claim_ids:
            claim = claim_by_id[claim_id]
            frontier_entities.update(eid for eid in (claim.entity_ids or []) if eid in entity_by_id)

        seen_entities = set(frontier_entities)
        gathered_claim_ids: set[str] = set(seed_claim_ids)

        max_gathered = max_kg_claims * 10
        frontier = set(frontier_entities)

        for _ in range(max(graph_hops, 0)):
            if not frontier:
                break
            new_claims = self.db.knowledge_claims_for_entity_frontier(
                frontier,
                exclude_ids=gathered_claim_ids,
                limit=max(0, max_gathered - len(gathered_claim_ids)),
            )
            new_claims = [c for c in new_claims or [] if self._readable(c.source_document_id)]
            if not new_claims:
                break
            for claim in new_claims:
                claim_by_id[claim.id] = claim
            new_claim_ids = {claim.id for claim in new_claims}

            gathered_claim_ids.update(new_claim_ids)
            if len(gathered_claim_ids) >= max_gathered:
                break

            new_entity_ids: set[str] = set()
            for claim in new_claims:
                for eid in (claim.entity_ids or []):
                    if eid not in entity_by_id and eid not in seen_entities:
                        new_entity_ids.add(eid)

            if new_entity_ids:
                new_ents = self.db.query_in(KnowledgeEntity, "id", list(new_entity_ids))
                for ent in new_ents:
                    entity_by_id[ent.id] = ent

            next_frontier: set[str] = set()
            for claim in new_claims:
                for eid in (claim.entity_ids or []):
                    if eid in entity_by_id and eid not in seen_entities:
                        seen_entities.add(eid)
                        next_frontier.add(eid)
            frontier = next_frontier

        # RELEVANCE-ranked injection (2026-08-11): the gathered pool used to
        # be cut to max_kg_claims sorted by (seed-first, UUID) — which claims
        # made it into the prompt was effectively arbitrary while the claim
        # embeddings sat unread. Rank against the query first; the old
        # deterministic order fills any remaining slots (and is the whole
        # order when ranking is degraded — no embeddings, model mismatch).
        ranked_ids = self.db.rank_claim_ids_by_query(
            query, set(gathered_claim_ids), max_kg_claims
        ) if hasattr(self.db, "rank_claim_ids_by_query") else []
        deterministic = sorted(
            (claim_by_id[cid] for cid in gathered_claim_ids if cid in claim_by_id),
            key=lambda c: (
                0 if c.source_document_id in seed_doc_ids else 1,
                c.id,
            ),
        )
        ordered_claims = [
            claim_by_id[cid] for cid in ranked_ids if cid in claim_by_id
        ]
        ranked_set = {c.id for c in ordered_claims}
        ordered_claims += [c for c in deterministic if c.id not in ranked_set]
        ordered_claims = ordered_claims[:max_kg_claims]

        source_doc_by_id = {}
        if include_sources:
            source_ids = {c.source_document_id for c in ordered_claims if c.source_document_id}
            if source_ids:
                source_doc_by_id = {d.id: d for d in self.db.query_in(Document, "id", list(source_ids))}

        for claim in ordered_claims:
            entity_names = [
                entity_by_id[eid].canonical_name
                for eid in (claim.entity_ids or [])
                if eid in entity_by_id
            ]
            source_text = content_by_doc_id.get(claim.source_document_id, "")
            content = (
                f"Claim: {claim.text}\n"
                f"Entities: {', '.join(entity_names) if entity_names else 'None'}\n"
                f"SVO: {claim.subject_canonical or ''} | {claim.predicate_verb or ''} | {claim.object_phrase or ''}\n"
                f"Source excerpt: {claim.source_excerpt or self._excerpt(source_text, max_chars=280)}"
            )
            payload.context_docs.append(
                {
                    "id": f"kg-claim:{claim.id}",
                    "name": f"KG claim {claim.id}",
                    "content": content,
                    "kind": "kg_claim",
                }
            )
            if include_sources:
                source_doc = source_doc_by_id.get(claim.source_document_id)
                payload.sources.append(
                    {
                        "document_id": claim.source_document_id or "",
                        "document_name": source_doc.name if source_doc else "",
                        "excerpt": self._excerpt(claim.text),
                        "relevance_score": 0.0,
                        "label": len(payload.context_docs),
                        "kind": "statement",
                        "claim_id": claim.id,
                        "page_label": claim.source_page_label,
                        "char_start": claim.source_char_start,
                        "char_end": claim.source_char_end,
                    }
                )

        payload.kg_claims_used = len(ordered_claims)
        payload.kg_entities_used = len(seen_entities)

    def _readable(self, doc_id: str | None) -> bool:
        return self._may_read is None or not doc_id or self._may_read(doc_id)

    def _read_content(self, doc: Document) -> str | None:
        if doc.page_content:
            return doc.page_content
        if self._file_reader is None:
            return None
        return self._file_reader(doc.path)

    @staticmethod
    def _excerpt(text: str | None, max_chars: int = 200) -> str:
        if not text:
            return ""
        return text[:max_chars] + "..." if len(text) > max_chars else text
