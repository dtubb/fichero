"""Sign-sequence analysis: counts against a shuffled corpus (`decipher.seq.counts`, `decipher.seq.baselines`; #5333).

Spec: `undeciphered-scripts.md`, "Sequences". A line's reading is a sign sequence: each non-space
character is one sign (a declared sign's private-use character included, `source.sign.*`).
Frequency and rank are fixed by the signs a corpus holds, so a shuffle cannot test them; where a
sign stands in its line can be tested, and is shown beside the same count in a seeded shuffle of
the corpus with every line keeping its length. A position the shuffle reproduces says it does not
stand clear.

Not built here: reading through a chosen sign list (#5330), the other `decipher.seq.*` analyses.
"""

from __future__ import annotations

import random
from collections import Counter
from statistics import fmean, pstdev
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel

from fichero_server.api.library_header import optional_library_path
from fichero_server.api.main import get_library_database, readable_documents
from fichero_server.db import Database

router = APIRouter(prefix="/sequences")

#: A shuffled corpus's count is "reproduced" within this many standard deviations of its mean.
STANDS_CLEAR_SIGMAS = 3


def _signs(line: str) -> list[str]:
    return [ch for ch in line if not ch.isspace()]


def _edge_counts(lines: list[list[str]]) -> tuple[Counter, Counter]:
    first = Counter(line[0] for line in lines if line)
    last = Counter(line[-1] for line in lines if line)
    return first, last


def _clear(observed: int, runs: list[int]) -> bool:
    mean, spread = fmean(runs), pstdev(runs)
    return abs(observed - mean) > STANDS_CLEAR_SIGMAS * spread if spread else observed != mean


def count_signs(lines: list[str], shuffles: int = 100, seed: int = 0) -> list[dict]:
    """One row per sign: frequency, dense rank by frequency, hapax, and how often it opens and
    closes a line; with `shuffles` > 0 the same two counts in that many shuffled corpora."""
    seqs = [s for s in map(_signs, lines) if s]
    freq = Counter(ch for s in seqs for ch in s)
    first, last = _edge_counts(seqs)
    rank_of = {f: i + 1 for i, f in enumerate(sorted(set(freq.values()), reverse=True))}
    runs: dict[str, tuple[list[int], list[int]]] = {ch: ([], []) for ch in freq}
    if shuffles > 0:
        rng, pool, sizes = random.Random(seed), [ch for s in seqs for ch in s], [len(s) for s in seqs]
        for _ in range(shuffles):
            rng.shuffle(pool)
            at, cut = 0, []
            for n in sizes:
                cut.append(pool[at:at + n])
                at += n
            f, e = _edge_counts(cut)
            for ch, (fr, lr) in runs.items():
                fr.append(f[ch])
                lr.append(e[ch])
    rows = []
    for ch, n in sorted(freq.items(), key=lambda kv: (-kv[1], kv[0])):
        row = {"sign": ch, "code_point": f"U+{ord(ch):04X}", "frequency": n, "rank": rank_of[n],
               "hapax": n == 1, "first": first[ch], "last": last[ch]}
        if shuffles > 0:
            fr, lr = runs[ch]
            row["baseline"] = {"first_mean": fmean(fr), "last_mean": fmean(lr),
                               "stands_clear": _clear(first[ch], fr) or _clear(last[ch], lr)}
        rows.append(row)
    return rows


class SignBaseline(BaseModel):
    """A sign's line-edge counts averaged over the shuffled corpora, and whether the real counts stand clear."""

    first_mean: float
    last_mean: float
    stands_clear: bool


class SignCount(BaseModel):
    sign: str
    code_point: str
    frequency: int
    rank: int
    hapax: bool
    first: int
    last: int
    baseline: Optional[SignBaseline] = None


class SignCountsResponse(BaseModel):
    signs: list[SignCount]
    lines: int
    shuffles: int
    seed: int
    #: Pages left out because this caller may not read them (#5180): counted, never silent.
    withheld: int = 0


@router.get("/counts", response_model=SignCountsResponse)
def sign_counts(
    request: Request,
    document_ids: list[str] = Query(..., max_length=500, description="The pages whose lines are the corpus."),
    shuffles: int = Query(100, ge=0, le=1000, description="Shuffled corpora to compare with; 0 for none."),
    seed: int = Query(0, description="The shuffle's seed: the same seed gives the same baseline."),
    x_fichero_library_path: str | None = Depends(optional_library_path),
    db: Database = Depends(get_library_database),
) -> SignCountsResponse:
    readable = readable_documents(request, x_fichero_library_path, document_ids)
    lines = [content for _doc, _seg, content in db.live_reading_segments(readable)]
    return SignCountsResponse(
        signs=[SignCount(**row) for row in count_signs(lines, shuffles, seed)], lines=len(lines), shuffles=shuffles, seed=seed,
        withheld=len(document_ids) - len(readable),
    )
