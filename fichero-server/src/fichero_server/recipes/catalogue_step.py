"""The Catalogue stage of a started recipe (`catalogue.folder-description-fields`, #6087): last, at folder level, one
archival description per folder written from what the folder holds, describe only. A folder is redone only when what
it covers changed, so pages added later redo the new folder and the folders above it, nothing else
(`source.recipe.catalogue-follows-new-material`)."""
from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import unicodedata
from pathlib import Path
from typing import Any

from fichero_server.core.naturalsort import natural_key
from fichero_server.llm.catalogue_lint import FOLDER_DESCRIPTION_MAX_WORDS, MAX_WORDS, cut_to_cap, other_language_markers

logger = logging.getLogger(__name__)

ARTIFACT_TYPE = "catalogue.narrative"
PAGE_CHARS = 1500  # of one page's reading given to the model
TOTAL_CHARS = 24000  # of all the pages' readings for one folder


def _is_folder(doc: Any) -> bool:
    return getattr(doc.doc_type, "value", doc.doc_type) == "folder"


def folders_covering(db: Any, page_ids: list[str], memo: dict | None = None) -> list[Any]:
    """The folders above these pages (all the way up), deepest first; each once. Reads the pages and then each level of
    their parents, a read a level, not the library (#6268), and only the tree's columns: a whole box's 35k pages read
    whole raised the engine's peak by 2 GiB."""
    from fichero_server.models import Document

    nodes: dict[str, Any] = {} if memo is None else memo.setdefault("catalogue_nodes", {})
    todo = set(page_ids) - nodes.keys()
    while todo:
        for doc in db.query_fields_in(Document, ("id", "name", "parent_id", "doc_type", "deleted_at"), "id", todo):
            nodes[doc.id] = doc
        todo = {d.parent_id for d in nodes.values() if d.parent_id and d.parent_id not in nodes} - todo
    seen: dict[str, Any] = {}
    for page_id in page_ids:
        node = nodes.get(page_id)
        while node is not None and node.parent_id:
            node = nodes.get(node.parent_id)
            if node is not None and _is_folder(node) and not node.deleted_at:
                seen.setdefault(node.id, node)
    depth: dict[str, int] = {}

    def level(doc: Any) -> int:
        if doc.id not in depth:
            parent = nodes.get(doc.parent_id) if doc.parent_id else None
            depth[doc.id] = 0 if parent is None else 1 + level(parent)
        return depth[doc.id]

    return sorted(seen.values(), key=lambda d: (-level(d), natural_key(d.name)))


#: What `_below`'s readers use of a node. Never `metadata`: a read page's line boxes are most of its row, and reading them
#: for every page under a folder on each plan was the third query to fail at the Air's cap (2026-10-30).
_BELOW_FIELDS = ("id", "name", "doc_type", "deleted_at", "sequence", "page_content")


def _below(db: Any, folder_id: str) -> tuple[list[Any], list[Any]]:
    """(direct child folders, every non-folder node under the folder at any depth), live ones only, `_BELOW_FIELDS` of each."""
    from fichero_server.models import Document

    # ponytail: holds the subtree's text in Python (170 MB for a whole 69k box); sha1(page_content) in SQL if a plan shows up in RSS
    children = [c for c in db.query_fields(Document, _BELOW_FIELDS, parent_id=folder_id) if not c.deleted_at]
    folders = [c for c in children if _is_folder(c)]
    leaves = [c for c in children if not _is_folder(c)]
    for sub in folders:
        leaves.extend(_below(db, sub.id)[1])
    return folders, leaves


def folders_below(db: Any, folder_id: str) -> list[Any]:
    """Every folder under the folder at any depth, live ones only."""
    found = []
    for sub in _below(db, folder_id)[0]:
        found += [sub, *folders_below(db, sub.id)]
    return found


def coverage(leaves: list[Any]) -> str:
    """A digest of what a folder covers: each node under it and its reading, so any added or changed page changes it."""
    h = hashlib.sha1(usedforsecurity=False)
    for doc in sorted(leaves, key=lambda d: d.id):
        h.update(doc.id.encode())
        h.update(hashlib.sha1((doc.page_content or "").encode(), usedforsecurity=False).digest())
    return h.hexdigest()


def _latest(db: Any, folder_id: str) -> Any | None:
    from fichero_server.models import Artifact

    rows = [a for a in db.query(Artifact, document_id=folder_id) or []
            if a.artifact_type == ARTIFACT_TYPE and not getattr(a, "deleted_at", None)]
    return max(rows, key=lambda a: (a.version, a.created_at), default=None)


def _material(db: Any, folder: Any, child_folders: list[Any], leaves: list[Any]) -> str:
    """What the model is given: the facts, the subfolders' own descriptions, then the pages' readings (cut)."""
    texts = [(d.name, (d.page_content or "").strip()) for d in sorted(leaves, key=lambda d: (d.sequence or 0, natural_key(d.name)))]
    with_text = [(n, t) for n, t in texts if t]
    parts = [f"Folder name: {folder.name}", f"Pages and files under it: {len(leaves)}; with a reading: {len(with_text)}"]
    if child_folders:
        parts.append("Subfolders: " + "; ".join(c.name for c in child_folders))
        for sub in child_folders:
            art = _latest(db, sub.id)
            if art is not None and art.content:
                parts.append(f"Description of subfolder {sub.name}:\n{art.content}")
    used = 0
    for name, text in with_text:
        piece = text[:PAGE_CHARS]
        if used + len(piece) > TOTAL_CHARS:
            parts.append(f"(readings of {len(with_text)} pages; the rest are not shown)")
            break
        used += len(piece)
        parts.append(f"Page {name}:\n{piece}")
    return "\n\n".join(parts)


def description_prompt(language: str, max_words: int, version: int = 5) -> str:
    """The folder description prompt for a description written in `language`, its uncertainty and illegible markers in that
    language (#6277). Versions before 5 name no marker of their own and are rendered as they were."""
    from fichero_server.llm.catalogue_lint import markers
    from fichero_server.llm.prompts import get_prompt

    fields: dict[str, Any] = {"output_language": language, "max_words": max_words}
    if version >= 5:
        fields["uncertain_marker"], fields["illegible_marker"] = markers(language)
    return get_prompt("catalogue", "folder_description", version=version).render(**fields)


async def _write(material: str, config: Any, language: str, max_words: int, flags: list[str]) -> str:
    from fichero_server.llm import chat_with_fallback
    from fichero_server.llm.catalogue_lint import enforce

    system = description_prompt(language, max_words, version=5)

    async def call(note: str = "") -> str:
        return (await chat_with_fallback(material, config=config, system=system + ("\n\n" + note if note else ""),
                                         permissive_guardrails=True)).strip()

    text, found = await enforce(await call(), call, long_item=False, source=material, max_words=max_words, aim_min=0,
                                language=language)
    flags.extend(found)
    return _cap_description(text)


def _cap_description(text: str) -> str:
    """The `Description:` field (the last) is never over MAX_WORDS (#6123), cut at a sentence end like any entry."""
    head, sep, tail = text.rpartition("Description:")
    if not sep or (head and not head.endswith("\n")):
        return text
    return head + sep + " " + cut_to_cap(tail.strip(), MAX_WORDS)


def unread_pages(db: Any, leaves: list[Any], run_pages: list[str], failed_ids: Any = ()) -> list[Any]:
    """The pages of a folder a reading step failed to read (#6275). Only a page the reading steps were due to read counts: one
    of the run's own pages (`done.pages_for`'s material, so never a photograph or PDF that holds cut pages), that is not called
    blank (`done._blank_by`, the same call the reading steps make), and that has a line not left out (Leave Out marks a line
    `is_furniture`). Such a page is unread when it has no text; a page whose read failed in this run is unread too
    (`done.failed_reads`), and so is a page the run itself noted failed (`failed_ids`, kept by the runner as each step ends).
    A blank verso, a left-out page, an excluded page or a parent node never counts."""
    from fichero_server.models.segments import Segment
    from fichero_server.recipes.done import _blank_by, failed_reads

    mine = {d.id: d for d in leaves if d.id in set(run_pages)}
    with_a_line = {s.document_id for s in db.query_in(Segment, "document_id", list(mine))
                   if s.kind == "line" and not s.deleted_at and not s.is_furniture}
    failed = {page for page, _why in failed_reads(db, list(with_a_line))} | set(failed_ids)
    return [d for d in mine.values() if _blank_by(db, d.id) is None
            and (d.id in failed or (d.id in with_a_line and not (d.page_content or "").strip()))]


def folders_to_describe(db: Any, page_ids: list[str], memo: dict | None = None) -> tuple[list[Any], int]:
    """(the folders above these pages a run would describe, how many are already described): `describe_folders`'s own rule,
    read without running it. A folder with no reading under it is neither. Each level of the tree is read once for all the
    folders on it, and each page's digest is taken once, so a box's pages are not read again for each folder above them;
    `memo`, one plan's, keeps that across the estimate and the notes."""
    memo = {} if memo is None else memo
    folders = folders_covering(db, page_ids, memo)
    state = memo.setdefault("catalogue_state", {})
    _read_the_trees(db, [f.id for f in folders if f.id not in state], memo)
    todo, current = [], 0
    for folder in folders:
        if folder.id not in state:
            state[folder.id] = _folder_state(db, folder.id, memo)
        current += state[folder.id] == "current"
        if state[folder.id] == "todo":
            todo.append(folder)
    return todo, current


def _read_the_trees(db: Any, folder_ids: list[str], memo: dict) -> None:
    """Under these folders, each level once: `memo["catalogue_under"]` is a folder's (child folder ids, its pages' (id, digest
    of the reading, has a reading)). The text is hashed and let go, and a saved description is read only for these folders."""
    from fichero_server.models import Artifact, Document

    under = memo.setdefault("catalogue_under", {})
    level = [f for f in folder_ids if f not in under]
    while level:
        for f in level:
            under[f] = ([], [])
        for start in range(0, len(level), 500):
            for c in db.query_fields_in(Document, _BELOW_FIELDS + ("parent_id",), "parent_id", level[start : start + 500]):
                if c.deleted_at or c.parent_id not in under:
                    continue
                if _is_folder(c):
                    under[c.parent_id][0].append(c.id)
                else:
                    text = c.page_content or ""
                    under[c.parent_id][1].append((c.id, hashlib.sha1(text.encode(), usedforsecurity=False).digest(), bool(text.strip())))
        level = [c for f in level for c in under[f][0] if c not in under]
    described = memo.setdefault("catalogue_described", {})
    wanted = [f for f in under if f not in described]
    for f in wanted:
        described[f] = None
    for start in range(0, len(wanted), 500):
        for a in db.query_fields_in(Artifact, ("document_id", "artifact_type", "version", "created_at", "data"), "document_id", wanted[start : start + 500]):
            if a.artifact_type == ARTIFACT_TYPE and (described[a.document_id] is None or (a.version, a.created_at) > described[a.document_id][:2]):
                described[a.document_id] = (a.version, a.created_at, (a.data or {}).get("covers"))


def _folder_state(db: Any, folder_id: str, memo: dict) -> str | None:
    """"current" (its saved description covers what is under it now), "todo", or None (no reading under it)."""
    under, stack, pages = memo["catalogue_under"], [folder_id], []
    while stack:
        subs, own = under[stack.pop()]
        stack += subs
        pages += own
    old = memo["catalogue_described"][folder_id]
    if old is not None:
        h = hashlib.sha1(usedforsecurity=False)
        for page, digest, _ in sorted(pages):
            h.update(page.encode())
            h.update(digest)
        if old[2] == h.hexdigest():
            return "current"
    return "todo" if any(has_text for *_, has_text in pages) else None


#: `Document.metadata` key marking a folder's content as the Catalogue stage's description (the artifact it came from),
#: so a re-run may replace its own text and never a person's (#6131).
CONTENT_FROM = "catalogue_content_from"


class ReembedNotQueued(RuntimeError):
    """The folder's content is saved but queueing its re-embed failed (#6131): search has not been told."""


def put_in_content(db: Any, folder_id: str, text: str, artifact_id: str) -> bool:
    """The description as the folder's content (#6131): what selecting the folder shows and search and export read. Only
    where the folder has no content, or has the Catalogue stage's own earlier description: text a person wrote, or
    edited, stays the content (the description is still its `description` reading). True when written."""
    from fichero_server.models import Document
    from fichero_server.workflows.curation_guard import page_content_is_user_edited, page_text_is_derived

    doc = db.get(Document, folder_id)
    if doc is None or page_content_is_user_edited(doc) or page_text_is_derived(db, folder_id):
        return False
    metadata = dict(doc.metadata or {})
    if (doc.page_content or "").strip() and CONTENT_FROM not in metadata:
        return False
    doc.page_content = text
    doc.metadata = {**metadata, CONTENT_FROM: artifact_id}
    db.save(doc)
    from fichero_server.actions.page_text_cache import queue_reembed

    try:
        queue_reembed(db, [folder_id])  # search reads it
    except Exception as exc:  # noqa: BLE001 -- typed, so the caller tells it from a failed save
        raise ReembedNotQueued(str(exc)) from exc  # raised AFTER the content is saved
    return True


#: The description's labelled fields that also become the folder's attributes (#6141): label -> (attribute key, a list?).
ATTRIBUTE_FIELDS = {
    "Title": ("catalogue_title", False), "Dates": ("catalogue_dates", False), "Extent": ("catalogue_extent", False),
    "Creator and hands": ("catalogue_creators", True), "Language and script": ("catalogue_language_script", False),
    "Condition": ("catalogue_condition", False), "Access points": ("catalogue_access_points", True),
    "Scope and content": ("catalogue_scope_content", False), "Arrangement": ("catalogue_arrangement", False),
}
#: Labels that end the field before them but are no attribute of their own: the prose, and the model's EDTF reading of the
#: Dates (`catalogue.export.dates-prompt-returns-edtf`), which `check_date` weighs against the parser's.
_BOUNDARY_LABELS = ("Description", "Dates EDTF")
_YEAR = re.compile(r"(?<!\d)(1\d{3}|20\d{2})(?!\d)")
# "1913 - 19 de febrero": a number followed by "de <month>" is a day, not a short end year
# ... and a short end year is read only when nothing follows it but punctuation or a joining word: "1910 - 12 hojas" is not 1912
_SHORT_END = re.compile(r"(?<!\d)(1\d{3}|20\d{2})\s*[-\u2013\u2014/]\s*(\d{2})(?!\d)(?=\s*(?:$|[.,;:)\]\"\u201d]|(?:y|e|o|and|or)\b|[-\u2013\u2014/]))")
_UNIT = r"(?:pesos|reales|folios|fojas|hojas|varas|centavos|usd|kilos?|libras|m2|arrobas|\$)"  # what a number counts, when it is no year
# Spanish "1.918" = 1918, only straight after a month name or "año(s)": "Marzo 4 de 1.918", "marzo 1.918", "año de 1.910".
# Any other dotted number ("pesos 1.918", "1.850 a 1.900") stays a number, and so does one a unit follows ("marzo 1.918 pesos").
_MONTHS_ES = "enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|diciembre"
_DOTTED_YEAR = re.compile(
    r"(\b(?:(?:" + _MONTHS_ES + r")\s+(?:\d{1,2}\s+)?|años?\s+)(?:de\s+|del\s+)?)((?:1\.[89]\d{2}|2\.0\d{2}))(?!\d)(?![.,]\d)", re.I)
# what may follow it (and the last number of a range it starts: "1.900 a 1.950"): the end, punctuation, a joining word, or a
# "de <month>"; anything else ("pesos", "en pesos", "cabezas") makes the whole range an amount, so no year in it is read
_RANGE_TAIL = re.compile(r"\s*(?:a|al|hasta|[-\u2013\u2014])\s*(?:de\s+)?\d[\d.,]*")
_FOLLOW = re.compile(r"\s*(?:$|[,;.:)\]\u2013\u2014/-]|(?:y|e|a|al|hasta)\b|de\s+(?:" + _MONTHS_ES + r")\b|\((?!\s*" + _UNIT + r"))", re.I)
# a number written like a dotted year, in a range side: the side is not "a side with no year" (see `_date_range`)
_DOTTED_LIKE = re.compile(r"(?<!\d)(?:1\.[89]\d{2}|2\.0\d{2})(?!\d)")


def _dedot(text: str) -> str:
    """The dotted years of a Dates text without the dot (only straight after a month name or "año(s)", and only when nothing
    but an allowed follower comes after it or the range it starts)."""
    def one(m: re.Match) -> str:
        tail = _RANGE_TAIL.match(text, m.end())
        if not _FOLLOW.match(text, tail.end() if tail else m.end()):
            return m.group(0)
        return m.group(1) + m.group(2).replace(".", "")
    return _DOTTED_YEAR.sub(one, text)


# "del 914", "de 914", "a 914", "al 914": a year with the 1 dropped is named as a date, never as a bare number
_DROPPED_ONE = re.compile(r"\b(?:del|de|al|a)\s+([89]\d{2})(?![\d.])(?!\s*" + _UNIT + ")", re.I)
_NUMBER_BEFORE = re.compile(r"(?<![\d.])\d{1,3}\s*$|\b(?:folios?|fojas?|hojas?|ff?\.)\s*$", re.I)  # "1 a 914", "folios 1 a 914"


_ONES = {w: n for n, w in enumerate("uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince".split(), 1)}
_ONES.update(dieciseis=16, diecisiete=17, dieciocho=18, diecinueve=19, veinte=20, treinta=30, cuarenta=40, cincuenta=50,
             sesenta=60, setenta=70, ochenta=80, noventa=90, cien=100, ciento=100, doscientos=200, trescientos=300,
             cuatrocientos=400, quinientos=500, seiscientos=600, setecientos=700, ochocientos=800, novecientos=900)
_ONES.update({f"veinti{w}": 20 + n for w, n in list(_ONES.items())[:9]})
_RANGE = re.compile(r"\s*[\u2013\u2014]\s*|\s+-\s+|\s+(?:to|hasta)\s+")
_DAY_AL = re.compile(r"(?<=\d)\s+al\s+(?=\d)")  # "19 al 25 de mayo de 1910"


def _sides(dates: str) -> list[str]:
    """A Dates field's one or two sides of a range; a bare day before "al" takes the month and year of the day after it."""
    sides = _RANGE.split(dates, maxsplit=1)
    if len(sides) == 1:
        sides = _DAY_AL.split(dates, maxsplit=1)
        if len(sides) == 2 and re.fullmatch(r"\s*\d{1,2}\s*", sides[0]) and (rest := re.match(r"\s*\d{1,2}\s+(.*\d{4}.*)", sides[1])):
            sides[0] = f"{sides[0].strip()} {rest.group(1)}"
    return sides


def _spoken_years(dates: str) -> list[str]:
    """Years written as Spanish words ("mil novecientos seis" = 1906, "dos mil veinticuatro" = 2024)."""
    years = []
    for side in _RANGE.split(dates):  # a range's second date must not run on into the first one's number words
        words = re.sub(r"[^a-z ]", " ", unicodedata.normalize("NFD", side.lower()).encode("ascii", "ignore").decode()).split()
        for i, word in enumerate(words):
            if word != "mil":
                continue
            year, used = (2000 if words[i - 1:i] == ["dos"] else 1000), 0
            for part in words[i + 1:]:
                if part != "y" and part not in _ONES:
                    break
                year, used = year + _ONES.get(part, 0), used + 1
            if used and 1000 <= year <= 2099:  # "mil pesos" is money, not the year 1000
                years.append(str(year))
    return years


def _years(dates: str) -> list[str]:
    """The years a Dates field names, digits or Spanish words; a short end of a range ("1850-60", "1850/60") is the year it
    ends: 1860."""
    dates = _dedot(dates)
    years = _YEAR.findall(dates) + _spoken_years(dates)
    for start, tail in _SHORT_END.findall(dates):
        end = int(start[:2] + tail)
        years.append(str(end + 100 if end < int(start) else end))  # "1899-01" ends in 1901, not 1801
    for found in _DROPPED_ONE.finditer(dates):  # only next to a full year within 30 years: "914" beside 1906
        year = 1000 + int(found.group(1))
        if not _NUMBER_BEFORE.search(dates[:found.start()]) and any(abs(year - int(y)) <= 30 for y in years):
            years.append(str(year))
    return years


#: The attributes one reading of the Dates field writes together: a person's hold on one is a hold on all.
DATE_KEYS = ("catalogue_dates", "catalogue_date_start", "catalogue_date_end", "catalogue_date_normalised")


def _date_range(dates: str) -> tuple[str, str] | None:
    """(start, end) years of a Dates field, or None when a range's first side names no year: the end then stands alone, and
    to put it down as the start too (1918 for "... seis - ... 1918") says something the text does not (#6270)."""
    sides = _sides(dates)
    if len(sides) == 2 and not _years(sides[0]) and not _DOTTED_LIKE.search(sides[0]):
        return None  # (a side that is only a dotted number is not read, but the other side's date stands: "1.909 - mil novecientos nueve")
    years = _years(dates)
    return (min(years), max(years)) if years else None


def _fold(text: str) -> str:
    """Lower case without accents, the same length as `text` (so a match here is a place in the original)."""
    return "".join(unicodedata.normalize("NFD", c)[0] for c in text).lower()


_DAYS = {w: n for w, n in _ONES.items() if n <= 31}
_DAYS.update({"primero": 1, "primer": 1, "un": 1, "una": 1, "veintiun": 21, "veintiuna": 21,
              "treinta y uno": 31, "treinta y un": 31, "treinta y una": 31})
_DAYS.update({f"veinte y {w}": 20 + n for w, n in list(_ONES.items())[:9]})  # "veinte y cinco" beside "veinticinco"
_BY_LENGTH = lambda words: "|".join(sorted(map(re.escape, words), key=len, reverse=True))  # noqa: E731
_SPOKEN_YEAR = re.compile(r"\b(?:dos\s+)?mil(?:(?:\s+y)?\s+(?:" + _BY_LENGTH(_ONES) + r")\b)+")
_SPOKEN_DAY = re.compile(r"\b(?:a\s+los\s+)?(" + _BY_LENGTH(_DAYS) + r"|\d{1,2})(?:\s+dias)?\s+(?:del\s+mes\s+de|de)\s+(?=(?:"
                         + _MONTHS_ES + r")\b)")
_APPROX = re.compile(r"\b(?:a\s+)?(?:mediados|principios|comienzos|fines|finales)\s+de\s+")


def _digits_for_words(text: str) -> str:
    """A date's year and day written in Spanish words as digits, for histdate: "a los ocho días del mes de mayo de mil
    novecientos nueve" is "8 de mayo de 1909"; "primero de enero de mil ochocientos noventa" is "1 de enero de 1890"."""
    def year(m: re.Match) -> str:
        words = _fold(m.group(0)).split()
        total = 2000 if words[0] == "dos" else 1000
        total += sum(_ONES.get(w, 0) for w in words[words.index("mil") + 1:])
        return str(total) if 1000 <= total <= 2099 else m.group(0)

    def swap(pattern: re.Pattern, replace: Any, text: str) -> str:
        folded, out, at = _fold(text), [], 0
        for m in pattern.finditer(folded):
            out += [text[at:m.start()], replace(m)]
            at = m.end()
        return "".join(out) + text[at:]

    text = swap(_SPOKEN_YEAR, year, text)
    return swap(_SPOKEN_DAY, lambda m: f"{_DAYS.get(m.group(1)) or int(m.group(1))} de ", text)


def _edtf_side(side: str, fallback: str) -> str:
    """One side of a Dates field as EDTF at the precision the text supports, read by histdate (#1470's parser; Spanish months
    included; days, months and years in words are put in digits first). A side it cannot read is the year the span found.
    `?` marks an uncertain date, `~` an approximate one ("circa", "a mediados de"), `%` both."""
    from fichero_server.histdate import parse_historical_date

    unsure = bool(re.search(r"\?|incierto|uncertain", side, re.I))
    approx = bool(_APPROX.search(_fold(side)))
    text = re.sub(r"\?|\[?(?:incierto|uncertain)\]?", "", _dedot(side)).strip(" .,;")
    text = re.sub(r"(?<=\d)\s*[\u00b0\u00ba]\.?", "", _APPROX.sub("", _digits_for_words(text)))  # "1° de mayo": the ordinal sign
    text = re.sub(r"^(?:el|en|a|de)\s+(?=\d)", "", text.strip(), flags=re.I)  # "el 1 de mayo de 1910": histdate reads the date alone
    text = re.sub(r"([^\W\d]+\s+\d{1,2})\s+de\s+(\d{4})", r"\1 \2", text)  # "Mayo 8 de 1906": month first, as histdate reads it
    read = parse_historical_date(text)
    mark = lambda circa: ("%" if unsure else "~") if circa or approx else ("?" if unsure else "")  # noqa: E731
    if read is None:
        return fallback + mark(False)
    precision, iso = read.meta.get("precision"), str(read.meta.get("converted_gregorian_iso"))
    if precision == "circa":
        return iso[:4] + mark(True)
    return iso[:{"year": 4, "month": 7}.get(str(precision), 10)] + mark(False)


def _plain(edtf: str) -> str:
    return edtf.strip("?~%")


def _pair(part: str) -> tuple[str, str] | None:
    """(start, end) EDTF of one date or range, None when it names no year."""
    years = _years(part)
    if not years:
        return None
    low, high = min(years), max(years)
    sides = _sides(part)
    first, last = (sides[0], sides[1]) if len(sides) == 2 else (part, part)
    start, end = _edtf_side(first, low), _edtf_side(last, high)
    if len(sides) == 2 and _plain(start) == low and _plain(end) != high and end[:4] == low:
        start = end  # the first side is only the year the span found (unread, as a dotted year is): the date the other side reads stands
    elif len(sides) == 2 and _plain(end) == high and _plain(start) != low and start[:4] == high:
        end = start
    if len(sides) == 2 and _plain(start) > _plain(end):
        start, end = end, start  # "1918 - 1906" is the interval 1906/1918
    return (start, end) if (start[:4], end[:4]) == (low, high) else (low, high)  # a side that disagrees: the years found


def _date_normalised(dates: str, span: tuple[str, str]) -> str:
    """The Dates field as an EDTF interval ("1906-03/1918-02-19"), one date when both ends are the same. Dates and ranges
    separated by ";" run from the earliest to the latest. Its years are always the span's: if they disagree, the span as years."""
    pairs = [pair for part in dates.split(";") if (pair := _pair(part))]
    if not pairs:
        return span[0] if span[0] == span[1] else f"{span[0]}/{span[1]}"
    start, end = min((p[0] for p in pairs), key=_plain), max((p[1] for p in pairs), key=_plain)
    if (start[:4], end[:4]) != span:
        start, end = span
    return start if start == end else f"{start}/{end}"


_MULTI_WORD = [label for label in (*ATTRIBUTE_FIELDS, *_BOUNDARY_LABELS) if " " in label]
# A label starts a field on its own line or after a sentence's end or closing mark ("... [uncertain] Condition:" too); a
# label of several words ("Access points") is specific enough to start one after any space.
_LABEL = re.compile(
    r"(?:(?:^|(?<=[.;!?\]\)\"\u201d]\s)|(?<=\n))\s*(?P<a>" + "|".join(map(re.escape, [*ATTRIBUTE_FIELDS, *_BOUNDARY_LABELS]))
    + r")|(?<=\s)(?P<b>" + "|".join(map(re.escape, _MULTI_WORD)) + r"))\s*:", re.M)


def _one_field(chunk: str) -> str:
    """A field's own text: it ends at a blank line, or at the end of its line unless the line breaks mid-list (ends in ; or ,)
    or the next line carries on in lower case; the unlabelled text after it is not part of it."""
    lines = chunk.split("\n")
    kept = [lines[0]]
    for line in lines[1:]:
        if not line.strip() or not (kept[-1].rstrip().endswith((";", ",")) or line.lstrip()[:1].islower()):
            break
        kept.append(line)
    return "\n".join(kept)


def parse_fields(text: str, language: str | None = None) -> dict[str, Any]:
    """The folder attributes in a description's labelled fields (#6141): `{attribute key: value}`, a list for creators and access
    points (split at semicolons), and the Dates field also as ISO 8601 years (`catalogue_date_start`, `catalogue_date_end`: the
    earliest and latest year it names; none when it names none, or when a range's first year cannot be read). A label starts a
    field on its own line or inline after a sentence ("... 1918. Access points: ..."): the field before it ends there (#6270).
    A field the text lacks is not in the result. A marker of another listed language (the English `[uncertain]` in a Spanish
    description made with prompt v1 to v4) is put in the description's language in the attribute."""
    found: dict[str, Any] = {}
    marks = list(_LABEL.finditer(text))
    for mark, after in zip(marks, [*marks[1:], None]):
        label = mark.group("a") or mark.group("b")
        if label not in ATTRIBUTE_FIELDS:
            continue  # Description is prose and Dates EDTF the model's reading: each ends the field before it
        key, is_list = ATTRIBUTE_FIELDS[label]
        value = " ".join(_one_field(text[mark.end():after.start() if after else len(text)]).split())
        value = value.rstrip(".") if is_list else value
        for theirs, mine in other_language_markers(language).items():  # the one table, `catalogue_lint.MARKERS`
            value = value.replace(theirs, mine)
        if value:
            found[key] = [part.strip() for part in value.split(";") if part.strip()] if is_list else value
    if dates := found.get("catalogue_dates"):
        if span := _date_range(dates):
            found["catalogue_date_start"], found["catalogue_date_end"] = span
            found["catalogue_date_normalised"] = _date_normalised(dates, span)
    return found


_EDTF = re.compile(r"-?\d{4}(?:-\d{2}(?:-\d{2})?)?[?~%]?(?:/-?\d{4}(?:-\d{2}(?:-\d{2})?)?[?~%]?)?")
DATE_KEY = "catalogue_date_normalised"
#: How the parser's and the model's readings of the Dates stood against each other, kept on the value's source.
AGREE, PARSER_ONLY, MODEL_ONLY, DISAGREE = "agree", "parser-only", "model-only", "disagree"


def model_date(text: str) -> tuple[str, str] | None:
    """(EDTF, the words it was read from) in the description's `Dates EDTF:` field (prompt v4), or None when the model gave
    none or something that is no EDTF date: a model's guess in another shape is not a reading."""
    mark = next((m for m in re.finditer(r"(?m)^[ \t]*Dates EDTF[ \t]*:[ \t]*(.*)$", text)), None)
    if mark is None:
        return None
    value, _, rest = mark.group(1).strip().partition(" ")
    if not _EDTF.fullmatch(value):
        return None
    return value, rest.strip(" []\"\u201c\u201d\u00ab\u00bb.")


def check_date(parser: str | None, model: tuple[str, str] | None) -> tuple[str | None, str | None]:
    """(the value to write, how the two stood): agree writes the model's EDTF, checked; only one reading stands as read; two
    that differ (after the `?~%` marks) write nothing and leave both to a person. (None, None) when neither read a date."""
    if parser and model:
        if _plain(parser) == _plain(model[0]):
            return model[0], AGREE
        return None, DISAGREE
    if model:
        return model[0], MODEL_ONLY
    return (parser, PARSER_ONLY) if parser else (None, None)


def date_problems(doc: Any) -> list[str]:
    """The date clauses of Problemas for a folder, read from what it holds and never stored (`catalogue.export.problems-column`)."""
    from fichero_server.workflows import attribute_sources as sources

    attrs = doc.attributes if isinstance(doc.attributes, dict) else {}
    source = sources.sources(doc).get(DATE_KEY) or {}
    seen = source.get("date_check") or {}
    value, out = attrs.get(DATE_KEY), []
    if seen.get("verdict") == DISAGREE and sources.pending(doc, DATE_KEY):
        out.append(f"fecha: el analizador leyó {seen.get('parser')}, el modelo {seen.get('model')}")
    elif seen.get("verdict") == MODEL_ONLY and value:
        out.append("fecha: leída por el modelo, sin comprobar")
    elif not value and attrs.get("catalogue_dates"):
        out.append(f"fecha sin normalizar: \u00ab{attrs['catalogue_dates']}\u00bb")
    if value and re.search(r"[?~%]", str(value)):
        out.append("fecha incierta")
    return out


def asked_fields(db: Any, folder: Any) -> set[str] | None:
    """The attribute keys the Catalogue stage fills on this folder: the declared fields of its EFFECTIVE prototype
    (its own, else the one a box above gives it, `proto.runs.read-the-effective-prototype`), never only its own key; None
    when it declares none of the stage's own keys, which is today's fixed set (a prototype that is silent on the catalogue
    still gets its folders described). The working keys the declared ones rest on stay: the Dates text and
    the years beside a declared date, and the access points the typed lists are made from."""
    from fichero_server.models.node_prototypes import PrototypeResolutionError, resolve_node_prototype, resolve_prototype_attributes
    from fichero_server.models.prototype_schema import attribute_declarations

    key = resolve_node_prototype(db, folder).key
    if not key:
        return None
    try:
        declared = {k for k, d in attribute_declarations(resolve_prototype_attributes(db, key)).items() if not d.source}
    except PrototypeResolutionError:
        return None
    if not declared & ({key for key, _ in ATTRIBUTE_FIELDS.values()} | set(DATE_KEYS)):
        return None
    # ponytail: the stage's own keys stay a fixed list; a prototype's own extra fields are asked once the prompt can name them
    return declared | {"catalogue_access_points"} | (set(DATE_KEYS) if DATE_KEY in declared else set())


def put_in_attributes(db: Any, folder_id: str, text: str, artifact_id: str, *, run_id: str | None, provider: str,
                      model: str, language: str | None = None) -> list[str]:
    """The description's fields as the folder's attributes, through the one attribute path (#6141): each value cites this run
    and its artifact; a value a person set is never overwritten, and a value an earlier run wrote that this description no
    longer has is taken away. Returns the keys written."""
    from fichero_server.models import Document
    from fichero_server.workflows import attribute_sources as sources

    doc = db.get(Document, folder_id)
    if doc is None:
        return []
    asked = asked_fields(db, doc)
    asking = (lambda key: True) if asked is None else (lambda key: key in asked)
    values = {k: v for k, v in parse_fields(text, language).items() if asking(k)}
    every = [k for k in [key for key, _ in ATTRIBUTE_FIELDS.values()] + ["catalogue_date_start", "catalogue_date_end", DATE_KEY]
             if asking(k)]
    gone = {k: None for k in every if k not in values and sources.sources(doc).get(k, {}).get("by") == sources.BY_MACHINE}
    source = sources.machine_source(tool="catalogue", step="catalogue", run_id=run_id, artifact_id=artifact_id,
                                    provider=provider, model=model, said=text)
    answers = {k: (v, source) for k, v in {**values, **gone}.items()}
    if asking(DATE_KEY):
        answers.update(_date_answer(doc, values.get(DATE_KEY), model_date(text), source))
    return sources.write_answers_from_run(db, doc, answers)


def _date_answer(doc: Any, parser: str | None, model: tuple[str, str] | None, source: dict) -> dict[str, tuple[Any, dict]]:
    """The normalised date's answer after the parser and the model are weighed (`check_date`): the value, with the check on its
    source; a disagreement writes none (the cell stays empty) and keeps the model's reading as a pending proposal. A date
    a person set is not touched (`write_answers_from_run` leaves it) and no proposal is made over it."""
    from fichero_server.workflows import attribute_sources as sources

    value, verdict = check_date(parser, model)
    if verdict is None:
        return {}
    seen = {"verdict": verdict, "parser": parser, "model": model[0] if model else None}
    if model:
        seen["words"] = model[1]
    cited = {**source, "date_check": seen, "cites": {"kind": "words", "words": model[1]} if model and model[1] else None}
    if sources.machine_may_set(doc, DATE_KEY):  # a person's date keeps the field: no proposal over it, none cleared
        meta = dict(doc.metadata) if isinstance(doc.metadata, dict) else {}
        waiting = {k: v for k, v in sources.proposals(doc).items() if k != DATE_KEY}
        if verdict == DISAGREE and model:
            from fichero_server.core.timeutil import utc_now

            before = sources.pending(doc, DATE_KEY) or {}
            same = (before.get("value"), before.get("parser")) == (model[0], parser)  # the same disagreement again: unchanged
            waiting[DATE_KEY] = {"value": model[0], "state": sources.PROPOSED_STATE, "source": cited, "parser": parser,
                                 "proposed_at": before["proposed_at"] if same else utc_now().isoformat()}
        meta.pop(sources.PROPOSED, None)
        doc.metadata = {**meta, **({sources.PROPOSED: waiting} if waiting else {})}
    return {DATE_KEY: (value, cited)}


def promote_folder(db: Any, folder: Any) -> dict[str, Any] | None:
    """Put the folder's latest saved description in its content and attributes again, with no model call (the same
    `put_in_content` and `put_in_attributes` a run uses): for a folder described before a field existed.
    Returns, for an undo, what this changed: the content if it changed, and the earlier value of each metadata and attribute key it changed (`*_added`: keys it added); None when nothing changed."""
    art = _latest(db, folder.id)
    if art is None or not (art.content or "").strip():
        return None
    from fichero_server.models import Document

    def state() -> tuple:
        doc = db.get(Document, folder.id)
        return doc.page_content, dict(doc.metadata or {}), dict(doc.attributes or {})

    was = state()
    try:
        put_in_content(db, folder.id, art.content, art.id)
    except ReembedNotQueued:  # the content stands; search catches up on the next re-embed
        logger.exception("could not queue the re-embed of folder %s", folder.id)
    put_in_attributes(db, folder.id, art.content, art.id, run_id=art.run_id, provider=art.provider, model=art.model,
                      language=(art.data or {}).get("language"))
    now = state()
    if now == was:
        return None
    from fichero_server.workflows.attribute_sources import SOURCES

    undo: dict[str, Any] = {}
    if now[0] != was[0]:
        undo["page_content"], undo["page_content_after"] = was[0], now[0]
    plain = lambda meta: {k: v for k, v in meta.items() if k != SOURCES}  # noqa: E731
    old_sources, new_sources = (dict(m.get(SOURCES) or {}) for m in (was[1], now[1]))
    for name, old, new in (("metadata", plain(was[1]), plain(now[1])), ("attributes", was[2], now[2]),
                           ("sources", old_sources, new_sources)):
        changed = [k for k in {*old, *new} if old.get(k) != new.get(k)]
        undo[name] = {k: old[k] for k in changed if k in old}  # only what promote changed, so the undo leaves the rest
        undo[f"{name}_added"] = [k for k in changed if k not in old]
    undo["attributes_after"] = {k: now[2].get(k) for k in {*undo["attributes"], *undo["attributes_added"]}}
    return undo


def describe_folders(db: Any, page_ids: list[str], config: Any, *, run_id: str | None,
                     stop: Any = lambda: False, language: str | None = None,
                     max_words: int = FOLDER_DESCRIPTION_MAX_WORDS, whole_folders_only: bool = False,
                     failed_ids: Any = ()) -> dict[str, Any]:
    """Describe the folders above `page_ids`, deepest first (a folder's subfolders are described before it). A folder
    whose coverage matches its saved description is left. With `whole_folders_only` (a reading step failed), a folder with a
    page due to be read and not read (`unread_pages`) is left too and named in `skipped`. The account: described / unchanged / no_text / skipped / failed."""
    from fichero_server.llm.lang_detect import configured_primary_language, resolve_output_language
    from fichero_server.models import Artifact
    from fichero_server.workflows.tools.catalogue import _describe_container

    library_path = str(Path(db.path).parent)
    account: dict[str, Any] = {"described": 0, "unchanged": 0, "no_text": 0, "skipped": [], "failed": [], "flags": []}
    for folder in folders_covering(db, page_ids):
        if stop():
            break
        child_folders, leaves = _below(db, folder.id)
        covers = coverage(leaves)
        old = _latest(db, folder.id)
        if old is not None and (old.data or {}).get("covers") == covers:
            account["unchanged"] += 1
            continue
        unread = unread_pages(db, leaves, page_ids, failed_ids) if whole_folders_only else []
        if unread:
            account["skipped"].append(f"{folder.name} ({len(unread)} of {len(leaves)} pages not read)")
            continue
        if not any((d.page_content or "").strip() for d in leaves):
            account["no_text"] += 1
            continue
        flags: list[str] = []
        material = _material(db, folder, child_folders, leaves)
        try:
            # The records' own language, as the Catalogue workflow resolves it ("auto"), unless one is given.
            written_in = resolve_output_language(language or "auto", material, primary_language=configured_primary_language())
            text = asyncio.run(_write(material, config, written_in, max_words, flags))
        except Exception as exc:  # noqa: BLE001 -- the model's failure, in its words, on the step
            account["failed"].append(f"{folder.name}: {exc}")
            continue
        art = Artifact(document_id=folder.id, artifact_type=ARTIFACT_TYPE, content=text,
                       data={"covers": covers, "pages": len(leaves), "flags": flags, "max_words": max_words,
                             "language": written_in},
                       provider=config.provider, model=config.model, run_id=run_id,
                       version=old.version + 1 if old is not None else 1,
                       source_artifact_id=old.id if old is not None else None)  # a rerun is the next version
        db.save(art)
        _describe_container(db, folder.id, text, art.id, [old.id] if old is not None else [],
                            run_id=run_id, library_path=library_path)
        try:
            put_in_content(db, folder.id, text, art.id)
        except ReembedNotQueued as exc:  # the content stands; a failed get or save is NOT this and still fails the step
            logger.exception("could not queue the re-embed of folder %s", folder.id)
            account["flags"].append(f"{folder.name}: its description is saved, but search was not told: {exc}")
        put_in_attributes(db, folder.id, text, art.id, run_id=run_id, provider=config.provider, model=config.model,
                          language=written_in)
        account["described"] += 1
        account["flags"].extend(f"{folder.name}: {f}" for f in flags)
    return account
