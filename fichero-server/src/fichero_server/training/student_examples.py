"""Teacher outputs of the two pilot steps as attributed student examples (`distill.loop.teacher-any-step`,
`distill.train.card-names-teacher`, #8125).

A recorded teacher output (a model's names on a page, a model's modernised reading) becomes one `StudentExample` that keeps
WHO made it (`teacher`) and, for Modernize, the target it was asked for. Teacher labels are never human truth: every
example says `origin="teacher"`, so a set builder keeps them apart from checked pages. Three things are refused, each
counted in the report by reason: a page held out (the caller's `is_held_out`, normally `training.held_out.is_held_out`),
a name whose span is not the words it claims (fabricated), and an empty source or answer.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

NAMES = "find-names-tag-words"
MODERNIZE = "translate-transliterate-normalise"


@dataclass(frozen=True)
class StudentExample:
    step: str
    page_id: str
    teacher: str
    source: str
    #: Names: ((char_start, char_end, kind), ...); Modernize: the modernised text.
    answer: Any
    #: Modernize: the target the teacher was asked for; "" for names.
    target: str = ""
    origin: str = "teacher"


def _convert(records: Iterable[dict], is_held_out: Callable[[str], bool], make) -> tuple[list[StudentExample], dict[str, int]]:
    out: list[StudentExample] = []
    left: dict[str, int] = {}
    for rec in records:
        page_id = str(rec.get("page_id") or "")
        reason = None
        if not rec.get("teacher"):
            reason = "no_teacher"
        elif is_held_out(page_id):
            reason = "held_out"
        else:
            example, reason = make(rec, page_id)
            if example is not None:
                out.append(example)
        if reason:
            left[reason] = left.get(reason, 0) + 1
    return out, left


def names_examples(records: Iterable[dict], *, is_held_out: Callable[[str], bool]) -> tuple[list[StudentExample], dict[str, int]]:
    """A record is {page_id, teacher, text, mentions: [{char_start, char_end, entity_type, excerpt}]}. A page with a
    fabricated span (outside the text, or whose words are not its `excerpt`) is left out whole, not trimmed."""
    def make(rec: dict, page_id: str):
        text = rec.get("text") or ""
        if not text:
            return None, "empty_source"
        spans = []
        for m in rec.get("mentions") or []:
            start, end = m.get("char_start"), m.get("char_end")
            if not isinstance(start, int) or not isinstance(end, int) or not 0 <= start < end <= len(text) \
                    or text[start:end] != m.get("excerpt") or not m.get("entity_type"):
                return None, "fabricated_span"
            spans.append((start, end, m["entity_type"]))
        return StudentExample(NAMES, page_id, rec["teacher"], text, tuple(sorted(spans))), None
    return _convert(records, is_held_out, make)


def modernize_examples(records: Iterable[dict], *, is_held_out: Callable[[str], bool]) -> tuple[list[StudentExample], dict[str, int]]:
    """A record is {page_id, teacher, target, text, output}: the reading and the teacher's modernised version of it."""
    def make(rec: dict, page_id: str):
        text, output = (rec.get("text") or "").strip(), (rec.get("output") or "").strip()
        if not text:
            return None, "empty_source"
        if not output or not rec.get("target"):
            return None, "empty_answer"
        return StudentExample(MODERNIZE, page_id, rec["teacher"], text, output, rec["target"]), None
    return _convert(records, is_held_out, make)
