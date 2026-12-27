"""Scope queries and de-duplication for the semantic entity and claim legs of a search. Lives apart from `core.py`
so that module stays under its size ratchet (#8119)."""

from __future__ import annotations

from typing import Any


def search_scope_queries(
    *,
    plan: Any,
    scope_name: str,
    fallback_query: str | None,
) -> list[str]:
    values = [value.strip() for value in plan.scopes.get(scope_name, []) if value.strip()]
    if values:
        return values
    if fallback_query:
        return [fallback_query]
    return []


def fallback_semantic_query(plan: Any, retrieval_query: str) -> str | None:
    query = retrieval_query.strip()
    if not query:
        return None
    if not plan.scopes:
        return query
    if plan.has_freetext_intent:
        return query
    return None


def dedupe_semantic_hits(items: list[dict[str, Any]], *, limit: int) -> list[dict[str, Any]]:
    deduped: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for item in items:
        item_id = str(item.get("id") or "")
        if not item_id or item_id in seen_ids:
            continue
        seen_ids.add(item_id)
        deduped.append(item)
        if len(deduped) >= limit:
            break
    return deduped
