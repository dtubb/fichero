"""The held-out draw of a working project (#6969, `hands.heldout.one-in-ten-silently`).

The first time a person's reading lands on a page (`representation.create`, which every correction route is), the
page is drawn: a SHA-256 of the project's salt and the page id, held out when it falls on one value in `SHARE`. The
draw is kept in `recipe/held-out.json` in the project folder, beside the salt, and is not made again: a later
correction on the page reads the kept draw. Two rules come before the hash:

* a page named in the `held_out` list of a card of any model trained in this project is kept as held out;
* a page an adopted model was trained on is kept as not held out. Adopted is a model a step or an override of the
  project's recipe names as `{"trained": id}`; trained on is the card's `training_set.trained_on`. A card with no
  such list (landed before the list was written) counts every page outside its `held_out` list as trained on.

`is_held_out` answers from the kept draws, and from the yardstick: a page frozen into the yardstick is always held out
(`agent-setup.yardstick.reading`), so no set builder that asks `is_held_out` trains on it. A page no person's reading has
landed on, and that is not in the yardstick, is not held out.

ponytail: one JSON file read and rewritten per first correction of a page, with no lock of its own; a table in the
library when a project's draws outgrow a file.
"""
from __future__ import annotations

import hashlib
import json
import secrets
from pathlib import Path
from typing import Any

#: One page in this many is held out.
SHARE = 10
FILE = "held-out.json"
YARDSTICK_FILE = "yardstick.json"


def _path(db: Any) -> Path:
    from fichero_server.recipes.project import FOLDER

    return Path(db.path).parent / FOLDER / FILE


#: The kept draws, by file, modified time and size: a set builder asks `is_held_out` once per page in scope, so the
#: file is read again only when it changes.
_KEPT: dict[str, tuple[tuple[int, int], dict[str, Any]]] = {}


def _read(db: Any) -> dict[str, Any] | None:
    """The kept file's content, None when there is none. The dict is shared between callers: copy before changing."""
    path = _path(db)
    try:
        stat = path.stat()
    except FileNotFoundError:
        return None
    stamp = (stat.st_mtime_ns, stat.st_size)
    kept = _KEPT.get(str(path))
    if kept is None or kept[0] != stamp:
        kept = _KEPT[str(path)] = (stamp, json.loads(path.read_text(encoding="utf-8")))
    return kept[1]


def _number(page_id: str, salt: str) -> int:
    return int.from_bytes(hashlib.sha256(f"{salt}:{page_id}".encode()).digest()[:8], "big")


def falls_held_out(page_id: str, salt: str) -> bool:
    """Whether the hash of the salt and the page id falls on the held-out value."""
    return _number(page_id, salt) % SHARE == 0


def half_of(page_id: str, salt: str) -> str:
    """"fit" or "report": the half of the held-out pages a page is in, from a bit of the same hash that is not the one
    the draw reads, so a page is in one half and the same page is in the same half every time."""
    return "fit" if (_number(page_id, salt) >> 32) & 1 == 0 else "report"


def salt(db: Any) -> str | None:
    """The project's salt, None until its first draw."""
    stored = _read(db)
    return stored["salt"] if stored else None


def ensure_salt(db: Any) -> str:
    """The project's salt; the first call on a project with none keeps a new one beside the page draws."""
    from fichero_server.core.atomic_json import write_json_atomic

    kept = _read(db)
    if kept:
        return kept["salt"]
    path = _path(db)
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = {"salt": secrets.token_hex(16), "pages": {}}
    write_json_atomic(path, fresh)
    return fresh["salt"]


def decision_draw(db: Any, decision_id: str) -> str | None:
    """"fit" or "report" when the decision is held out (`record.check.one-in-ten-held-out`), None when it is not.
    The same hash and halves as a page, from the project's salt; nothing is stored per decision."""
    key = ensure_salt(db)
    return half_of(decision_id, key) if falls_held_out(decision_id, key) else None


def drawn(db: Any) -> dict[str, bool]:
    """Every page drawn so far: True for held out."""
    stored = _read(db)
    return dict(stored["pages"]) if stored else {}


def is_held_out(db: Any, page_id: str) -> bool:
    """Whether the page was drawn held out or is frozen in the yardstick. Any other page is not held out."""
    return ((_read(db) or {}).get("pages") or {}).get(page_id) is True or page_id in yardstick_ids(db)


def _ids_sha(ids: list[str]) -> str:
    return hashlib.sha256("\n".join(ids).encode("utf-8")).hexdigest()


def yardstick_ids(db: Any) -> list[str]:
    """The frozen yardstick's page ids, sorted; empty before the freeze. A file whose ids no longer match its hash
    raises: the yardstick is never quietly read as something else."""
    path = _path(db).with_name(YARDSTICK_FILE)
    try:
        stat = path.stat()
    except FileNotFoundError:
        return []
    stamp = (stat.st_mtime_ns, stat.st_size)
    kept = _KEPT.get(str(path))
    if kept is None or kept[0] != stamp:
        kept = _KEPT[str(path)] = (stamp, json.loads(path.read_text(encoding="utf-8")))
    ids = kept[1].get("ids") or []
    if kept[1].get("sha256") != _ids_sha(ids):
        raise ValueError(f"The yardstick file {path.name} does not match its hash; it was changed by hand.")
    return list(ids)


def freeze_yardstick(db: Any, ids: list[str]) -> dict[str, Any]:
    """Freeze the yardstick's page ids with a hash. It may grow to meet a floor; a page already frozen is never taken
    out (ValueError), so a set built against it stays built against it."""
    from fichero_server.core.atomic_json import write_json_atomic

    frozen = yardstick_ids(db)
    fresh = sorted(set(ids))
    if missing := sorted(set(frozen) - set(fresh)):
        raise ValueError(f"The yardstick is frozen; it cannot lose {', '.join(missing)}.")
    record = {"ids": fresh, "sha256": _ids_sha(fresh)}
    path = _path(db).with_name(YARDSTICK_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json_atomic(path, record)
    return record


def _held_on(card: dict[str, Any]) -> set[str]:
    return {str(h["document_id"]) for h in card.get("held_out") or [] if isinstance(h, dict) and h.get("document_id")}


def _adopted(db: Any) -> set[str]:
    """The trained models the project's recipe names on a step or an override."""
    from fichero_server.recipes.project import read_project_setup

    recipe = read_project_setup(Path(db.path).parent).get("recipe") or {}
    pins = [row.get("model") for row in [*(recipe.get("steps") or []), *(recipe.get("overrides") or [])]]
    return {str(pin["trained"]) for pin in pins if isinstance(pin, dict) and pin.get("trained")}


def _taught(card: dict[str, Any], page_id: str) -> bool:
    if page_id in _held_on(card):
        return False
    ts = card.get("training_set")
    pages = ts.get("trained_on") if isinstance(ts, dict) else None
    return pages is None or page_id in pages


def draw_on_correction(db: Any, page_id: str) -> None:
    """Draw the page if it was not drawn, and keep the draw."""
    from fichero_server.core.atomic_json import write_json_atomic
    from fichero_server.training.model_nodes import _nodes

    kept = _read(db) or {"salt": secrets.token_hex(16), "pages": {}}
    if page_id in kept["pages"]:
        return
    stored = {"salt": kept["salt"], "pages": dict(kept["pages"])}
    cards = {node["id"]: node["card"] for node in _nodes(db, True)}
    if any(page_id in _held_on(card) for card in cards.values()):
        held = True
    else:
        # An adopted model whose card is not among this project's has no list to read: it counts as trained on the page.
        held = falls_held_out(page_id, stored["salt"]) and not any(
            _taught(cards.get(model_id, {}), page_id) for model_id in _adopted(db))
    stored["pages"][page_id] = held
    path = _path(db)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json_atomic(path, stored)
