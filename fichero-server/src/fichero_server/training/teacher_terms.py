"""Whether a teacher's outputs may train a student, as a fact the person recorded (`distill.licence.teacher-terms`,
#5337). Fichero ships no judgement of any provider's terms: a teacher has a verdict only where a person who read the
current terms recorded one. A teacher recorded as not allowed is refused as a source of training labels."""
from __future__ import annotations

import json
from typing import Any

ALLOWED = "allowed"
NOT_ALLOWED = "not_allowed"
UNKNOWN = "unknown"


def _id(teacher: str) -> str:
    return f"distill.teacher-terms.{teacher}"


def record(db: Any, teacher: str, verdict: str) -> None:
    if verdict not in (ALLOWED, NOT_ALLOWED):
        raise ValueError(f"a teacher's terms are recorded as {ALLOWED} or {NOT_ALLOWED}, not {verdict!r}")
    from fichero_server.models.knowledge import LibrarySetting

    db.save(LibrarySetting(id=_id(teacher), value=json.dumps({"verdict": verdict})))


def terms_of(db: Any, teacher: str) -> str:
    from fichero_server.models.knowledge import LibrarySetting

    row = db.get(LibrarySetting, _id(teacher))
    return json.loads(row.value)["verdict"] if row is not None else UNKNOWN


def refuse_if_forbidden(db: Any, teacher: str) -> None:
    """Raise, with the reason, when the teacher's recorded terms forbid training on its outputs. The person as
    teacher (their own corrections) has no terms."""
    from fichero_server.training.kraken_set import PERSON

    if teacher != PERSON and terms_of(db, teacher) == NOT_ALLOWED:
        raise ValueError(f"{teacher}'s terms, as recorded for this project, forbid training on its outputs; "
                         "its readings cannot be the labels of a trained reader")
