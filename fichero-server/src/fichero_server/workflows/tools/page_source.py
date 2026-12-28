"""What a page says about its own source for a reading prompt: resolved script, direction and language, and the note
a whole-page prompt ends with (#8408). Split from `vision_base` (its size ratchet allows no growth)."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def page_direction(library_path: str | None, doc_id: str | None) -> dict[str, str]:
    """The page's direction as the keyword Kraken's line finding takes (`source.onboard.direction-chosen`, #5728):
    stated on the page, its source or the project (setup's `directions`), else worked out from its script, by the
    one cascade every caller reads (`direction_rungs`). Nothing for left to right, an unknown page or none known,
    so a stand-in segmenter that takes no direction still stands in."""
    if not library_path or not doc_id:
        return {}
    try:
        from fichero_server.api.routes.document.segment_readings import direction_rungs
        from fichero_server.db import db_manager
        from fichero_server.llm.language_policy import STATUS_UNKNOWN, resolve_direction
        from fichero_server.models import Document

        db = db_manager.get_database(library_path)
        document = db.get(Document, doc_id)
        if document is None:
            return {}
        resolved = resolve_direction(document=document, **direction_rungs(db, document))
    except Exception as exc:  # noqa: BLE001 -- the lines are still found, left to right, and the log says why
        logger.warning("page_direction: no direction for %s: %s", doc_id, exc)
        return {}
    said = resolved.language if resolved.status != STATUS_UNKNOWN else None
    return {"direction": said} if said and said != "ltr" else {}


def page_finder_kw(library_path: str | None, doc_id: str | None, *, with_regions: bool = True,
                   region_ids: list[str] | str | None = None) -> dict[str, Any]:
    """What the line finder is given for a page: its direction and the regions a person drew, which it works inside
    (#8403), the regions only when `with_regions`. `region_ids` narrows those to the named regions (`"all"` or None:
    every region, `segmentation.lines-in-region`, #8433). The direction is always the page's."""
    kw: dict[str, Any] = dict(page_direction(library_path, doc_id))
    if with_regions and library_path and doc_id:
        from fichero_server.db import db_manager
        from fichero_server.llm.region_lines import choose_regions, person_regions

        found = person_regions(db_manager.get_database(library_path), doc_id)
        if found:
            kw["regions"] = choose_regions(found, region_ids)
    return kw


def page_source_note(library_path: str | None, doc_id: str | None) -> str:
    """The source note a whole-page prompt ends with (#8408): the page's own recorded language, its resolved script and
    direction, and the script's reading guide, from the one builder every reading path uses (`llm/reading_prompt`).
    "" when the page records no language: the step's default is not a fact about the page."""
    if not library_path or not doc_id:
        return ""
    try:
        from fichero_server.db import db_manager
        from fichero_server.llm.language_policy import read_document_language
        from fichero_server.llm.reading_prompt import guide_note, source_hint
        from fichero_server.models import Document

        document = db_manager.get_database(library_path).get(Document, doc_id)
        said = read_document_language(document) if document is not None else None
        if said is None or not said.is_known:
            return ""
        source = page_reading_source(library_path, doc_id)
        hint = source_hint(said.language, source.get("script"), source.get("direction"))
        if not hint:
            return ""
        return "The page is written in " + hint[len(" (in "):-1] + "." + guide_note(said.language, source.get("script"))
    except Exception as exc:  # noqa: BLE001 -- the page is read without the note, and the log says why
        logger.warning("page_source_note: no note for %s: %s", doc_id, exc)
        return ""


def page_reading_source(library_path: str | None, doc_id: str | None) -> dict[str, str]:
    """The resolved script and direction of a page, as the keywords `read_lines` and `re_ask` take for the reading prompt
    (`llm/reading_prompt.source_hint`, #8408). The same cascade as `page_direction`; a script nothing states is left out."""
    out = dict(page_direction(library_path, doc_id))
    if not library_path or not doc_id:
        return out
    from fichero_server.db import db_manager
    from fichero_server.llm.language_policy import STATUS_UNKNOWN, resolve_script, stated_source
    from fichero_server.models import Document
    from fichero_server.models.source_declarations import project_facts

    db = db_manager.get_database(library_path)
    document = db.get(Document, doc_id)
    if document is not None:
        resolved = resolve_script(document=document, project=project_facts(db),
                                  source=stated_source(lambda i: db.get(Document, i), document, "script"))
        if resolved.status != STATUS_UNKNOWN and resolved.language:
            out["script"] = resolved.language
    from fichero_server.recipes.assemble import READ_MATERIALS
    from fichero_server.recipes.project import read_saved_answers

    saved = read_saved_answers(Path(db.path).parent)
    said = [m for m in (*(saved.get("materials") or ()), saved.get("material")) if m in READ_MATERIALS]
    kinds = list(dict.fromkeys(said))
    if kinds:
        out["material"] = kinds[0] if len(kinds) == 1 else "mixed"
    return out


def with_source_note(shared: str, page_context: str, library_path: str | None, doc_id: str | None) -> tuple[str, str]:
    """(shared prompt, final prompt) with the page's source note after the shared instructions, and the cache prefix set."""
    from fichero_server.llm import cloud_pages

    note = page_source_note(library_path, doc_id)
    if note:
        shared = f"{shared}\n\n{note.strip()}"
    final = f"{shared}\n\n{page_context}" if page_context else shared
    if note:
        cloud_pages.shared_prefix.set(shared)
    return shared, final
