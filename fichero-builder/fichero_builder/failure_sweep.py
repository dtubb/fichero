"""The daily failure sweep, Part 1 (#9260): group parsed failures by signature, group delay notes by route, step and stack,
drop noise, and redact private text before any public issue body. Pure functions: no reads, no `gh` calls. Part 2 (filing or
commenting, the daily schedule, the performance issues that feed #9259) is not here.

A record is a `Failure`. Its frames are (path, function) pairs; a path that starts with "/" is outside the repository and is
never part of a signature or a stack.
"""
from __future__ import annotations

import hashlib
import re
import statistics
from collections import defaultdict
from dataclasses import dataclass

PLACEHOLDER = "<private>"
TOP = 3  # in-repo frames that make a signature
# Noise rules as data: a record whose exception and text match one of these is dropped before grouping.
NOISE = (r"connection reset by peer", r"KeyboardInterrupt", r"BrokenPipeError")


@dataclass(frozen=True)
class Failure:
    kind: str  # engine | crash | ui | nightly | journal | delay
    when: str  # ISO 8601, so first and last are plain string order
    exc: str  # the exception type, or "" for a red with none
    frames: tuple[tuple[str, str], ...] = ()  # (path, function), innermost first
    text: str = ""
    milestone: str = ""
    route: str = ""  # delay notes only
    step: str = ""  # delay notes only
    ms: float = 0.0  # delay notes only


@dataclass(frozen=True)
class Group:
    signature: str
    kind: str
    exc: str
    count: int
    first: str
    last: str
    stack: tuple[str, ...]
    milestones: tuple[str, ...]


@dataclass(frozen=True)
class DelayGroup:
    route: str
    step: str
    stack: tuple[str, ...]
    count: int
    worst_ms: float
    median_ms: float


def _in_repo(f: Failure) -> tuple[str, ...]:
    # ponytail: "outside the repo" is the leading "/" of an absolute path; a repo-root-relative check needs the root, which is not passed here.
    return tuple(f"{p} {fn}" for p, fn in f.frames if not p.startswith("/"))


def signature(f: Failure) -> str:
    """A hash of the kind, the exception type and the top in-repo frames. Line numbers and paths outside the repo are not part of it.
    With no exception and no in-repo frame, the text stands in, with every token that holds a digit (a date, a sha, an id) dropped."""
    frames = _in_repo(f)[:TOP]
    key = f"{f.kind}|{f.exc}|" + "|".join(frames)
    if not f.exc and not frames:
        key = f"{f.kind}|" + " ".join(re.sub(r"\b\w*\d\w*\b", "", f.text).split())
    return hashlib.sha256(key.encode()).hexdigest()[:12]


def _noisy(f: Failure, noise: tuple[str, ...]) -> bool:
    return any(re.search(p, f"{f.exc} {f.text}") for p in noise)


def group(records: list[Failure], noise: tuple[str, ...] = NOISE) -> list[Group]:
    """One group per signature, the largest first. A record the noise rules match is dropped."""
    by: dict[str, list[Failure]] = defaultdict(list)
    for f in records:
        if not _noisy(f, noise):
            by[signature(f)].append(f)
    out = []
    for sig, fs in by.items():
        whens = [f.when for f in fs]
        out.append(Group(signature=sig, kind=fs[0].kind, exc=fs[0].exc, count=len(fs), first=min(whens), last=max(whens),
                         stack=_in_repo(fs[0]), milestones=tuple(sorted({f.milestone for f in fs if f.milestone}))))
    return sorted(out, key=lambda g: -g.count)


def delay_groups(records: list[Failure]) -> list[DelayGroup]:
    """Delay notes (kind "delay") grouped by route, step and in-repo stack: count, worst and median delay in ms, the largest count first."""
    by: dict[tuple[str, str, tuple[str, ...]], list[float]] = defaultdict(list)
    for f in records:
        if f.kind == "delay":
            by[(f.route, f.step, _in_repo(f))].append(f.ms)
    out = [DelayGroup(route=r, step=s, stack=st, count=len(v), worst_ms=max(v), median_ms=statistics.median(v))
           for (r, s, st), v in by.items()]
    return sorted(out, key=lambda g: -g.count)


def redact(text: str, private: list[str]) -> str:
    """`text` with every private string (a library path, a document title) replaced by PLACEHOLDER; the longest first."""
    for p in sorted((p for p in private if p), key=len, reverse=True):
        text = text.replace(p, PLACEHOLDER)
    return text


def issue_body(groups: list[Group], private: list[str]) -> str:
    """The public issue text for groups: signature, count, first and last seen, owning milestones, exception and stack, redacted.
    A record's own text is left out, since it can hold a title."""
    lines = []
    for g in groups:
        lines += [f"signature: {g.signature}", f"count: {g.count}", f"first seen: {g.first}", f"last seen: {g.last}",
                  f"milestones: {', '.join(g.milestones) or 'none'}", f"exception: {g.exc or 'none'}", "stack:"]
        lines += [f"  {frame}" for frame in g.stack] or ["  (none in the repository)"]
        lines.append("")
    return redact("\n".join(lines), private)
