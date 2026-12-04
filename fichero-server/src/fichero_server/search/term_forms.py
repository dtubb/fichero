"""The forms of a term: spellings grouped into PROPOSALS that a person accepts (`terms.forms.variants-are-proposals`; #7018).

A proposal is made by one named method (`METHOD`) from the keys of the words the set's trusted readings hold; it changes no
count. A grouping counts as one term only after `terms.forms.accept` by a person, and `terms.forms.cut` takes it apart, so
the counts of its spellings are separate again. Accepted groupings are kept in the library's settings under `SETTING_ID`.
"""

from __future__ import annotations

import json
import unicodedata
from collections import defaultdict
from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict

from fichero_server.actions.registry import ActionContext, ChangeSpec, action
from fichero_server.db import Database
from fichero_server.models.knowledge import LibrarySetting, ProvenanceKind

SETTING_ID = "terms.forms"
#: The method that groups spellings. It reads only the letters of the keys; it knows no language and no meaning.
METHOD = {
    "name": "spelling-fold",
    "version": 1,
    "describes": "keys that are the same after the diacritics are removed, long s is s, v is u and j is i",
}
_FOLD = str.maketrans({"ſ": "s", "ß": "s", "v": "u", "j": "i"})


def fold(key: str) -> str:
    """The key of a spelling under `METHOD`."""
    stripped = "".join(c for c in unicodedata.normalize("NFD", key) if not unicodedata.combining(c))
    return unicodedata.normalize("NFC", stripped).translate(_FOLD)


def accepted(db: Database) -> list[dict[str, Any]]:
    """The accepted groupings, each `{"term": head spelling key, "forms": [keys, head first]}`."""
    row = db.get(LibrarySetting, SETTING_ID)
    return json.loads(row.value)["groups"] if row else []


def head_of(db: Database) -> dict[str, str]:
    """Each accepted spelling key -> the key of its term."""
    return {form: group["term"] for group in accepted(db) for form in group["forms"]}


def _save(db: Database, groups: list[dict[str, Any]]) -> None:
    db.save(LibrarySetting(id=SETTING_ID, value=json.dumps({"groups": groups}, ensure_ascii=False)))


def proposals(counts: dict[str, int], grouped: dict[str, str]) -> list[dict[str, Any]]:
    """The groupings `METHOD` proposes from `counts` (spelling key -> count): two or more spellings that fold alike and are
    in no accepted grouping, the most used first as the head."""
    by_fold: dict[str, list[str]] = defaultdict(list)
    for key in counts:
        if key not in grouped:
            by_fold[fold(key)].append(key)
    out = []
    for keys in by_fold.values():
        if len(keys) > 1:
            keys.sort(key=lambda k: (-counts[k], k))
            out.append({"term": keys[0], "forms": keys, "counts": [counts[k] for k in keys], "method": METHOD})
    return sorted(out, key=lambda p: p["term"])


class AcceptParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    forms: list[str]
    term: str | None = None


class CutParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    term: str


def invert_accept(before: dict | None, after: dict | None, ctx: ActionContext) -> tuple[str, dict] | None:
    group = after or before
    return ("terms.forms.cut", {"term": group["term"]}) if group else None


def invert_cut(before: dict | None, after: dict | None, ctx: ActionContext) -> tuple[str, dict] | None:
    group = before or after
    return ("terms.forms.accept", {"forms": group["forms"], "term": group["term"]}) if group else None


def _person_only(ctx: ActionContext) -> None:
    from fichero_server.api.routes.document.segments import provenance_kind_from_ctx

    if provenance_kind_from_ctx(ctx) is not ProvenanceKind.human:
        raise HTTPException(status_code=403, detail="a person accepts or cuts a grouping of forms; no run or agent does")


@action("terms.forms.accept", AcceptParams, domains=["terms"], undoable=True, invert=invert_accept)
def _accept(db: Database, params: AcceptParams, ctx: ActionContext):
    """Accept a grouping of spellings as one term. Refused unless the forms are two or more different keys that `METHOD`
    groups together and none is already in an accepted grouping."""
    _person_only(ctx)
    forms = list(dict.fromkeys(params.forms))
    if len(forms) < 2:
        raise HTTPException(status_code=422, detail="a grouping holds two or more different forms")
    if len({fold(f) for f in forms}) != 1:
        raise HTTPException(status_code=422, detail=f"these forms are not a proposal of the method {METHOD['name']}")
    groups = accepted(db)
    taken = set(head_of(db))
    if taken & set(forms):
        raise HTTPException(status_code=422, detail="a form is already in an accepted grouping; cut that one first")
    head = params.term or forms[0]
    if head not in forms:
        raise HTTPException(status_code=422, detail="the term must be one of the forms")
    forms = [head] + [f for f in forms if f != head]
    group = {"term": head, "forms": forms, "method": METHOD}
    _save(db, groups + [group])
    return {"term": head, "forms": forms}, ChangeSpec(
        domains=["terms"], target_ids=[head], before=None, after={"term": head, "forms": forms},
        emit_type="terms.forms.changed")


@action("terms.forms.cut", CutParams, domains=["terms"], undoable=True, invert=invert_cut)
def _cut(db: Database, params: CutParams, ctx: ActionContext):
    """Take an accepted grouping apart: its spellings count as separate terms again."""
    _person_only(ctx)
    groups = accepted(db)
    gone = [g for g in groups if g["term"] == params.term]
    if not gone:
        raise HTTPException(status_code=404, detail=f"{params.term!r} is not the term of an accepted grouping")
    _save(db, [g for g in groups if g["term"] != params.term])
    was = {"term": gone[0]["term"], "forms": gone[0]["forms"]}
    return was, ChangeSpec(domains=["terms"], target_ids=[params.term], before=was, after=None, emit_type="terms.forms.changed")
