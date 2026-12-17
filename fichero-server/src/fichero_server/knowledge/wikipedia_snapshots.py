"""Wikipedia search results as authority snapshots (#7819)."""
from __future__ import annotations

from typing import Any

from fichero_server.core.timeutil import utc_now
from fichero_server.models.knowledge import AuthoritySnapshot

WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"


def wikipedia_params(query: str, limit: int) -> dict[str, Any]:
    return {"action": "query", "format": "json", "generator": "search", "gsrsearch": query, "gsrlimit": limit,
            "prop": "extracts|pageprops|info", "exintro": 1, "explaintext": 1, "exsentences": 2,
            "exlimit": "max", "ppprop": "wikibase_item", "inprop": "url"}


def wikipedia_snapshots(payload: dict[str, Any]) -> list[AuthoritySnapshot]:
    """Each article as the Wikidata item it is attached to: the article is the evidence (its opening and
    its address), the item is the identity. An article without an item is dropped."""
    now = utc_now()
    pages = sorted(payload.get("query", {}).get("pages", {}).values(), key=lambda page: page.get("index", 0))
    return [
        AuthoritySnapshot(
            authority="wikidata",
            authority_id=page["pageprops"]["wikibase_item"],
            label=page["title"],
            description=page.get("extract"),
            source_url=page["fullurl"],
            fetched_at=now,
        )
        for page in pages
        if (page.get("pageprops") or {}).get("wikibase_item")
    ]
