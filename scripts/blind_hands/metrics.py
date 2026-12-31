"""What counts as an error (#7357, `hands.metric.as-written-is-the-headline`, `hands.metric.invented-and-dropped-lines-counted`).

Every character figure comes from the engine's own scorer (`training.evaluation.score_page`, which calls
`character_error_rate` under each named policy); nothing here re-implements an edit distance on text. The headline is
the `diplomatic` policy on the whole page, the text as written; `layout-insensitive` and `lenient` are kept beside it
and labelled, and the gap between the as-written and the lenient figure is the reader's normalisation rate.

`line_faults` aligns a reading's lines to the reference's by the same scorer, one to one, best pair first: a pair
whose diplomatic line error is at most `MATCH_CER` matches. A reading line matching none is invented, a reference line
matched by none is dropped, and a line repeated `LOOP_RUN` times in a row beyond the first is a repeated run. An answer
that is empty, shorter than the engine's `READ_SHARE` of the reference, or looping is a failure, not a reading.
"""

from __future__ import annotations

HEADLINE = "diplomatic"
BESIDE = ("layout-insensitive", "lenient")
MATCH_CER = 0.5
LOOP_RUN = 3


def page_figures(reference: list[str], reads: list[str]) -> dict:
    """`{"headline": {policy, cer}, "beside": {policy: cer}, "normalisation_rate"}` for one page."""
    from fichero_server.training.evaluation import score_page

    scores = score_page(reference, reads)
    headline = scores[HEADLINE]["cer"]
    beside = {name: scores[name]["cer"] for name in BESIDE}
    rate = None if headline is None or beside["lenient"] is None else headline - beside["lenient"]
    return {"headline": {"policy": HEADLINE, "cer": headline}, "beside": beside, "normalisation_rate": rate}


def _repeats(reads: list[str]) -> int:
    runs, run = 0, 1
    for prev, line in zip(reads, reads[1:]):
        run = run + 1 if line == prev and line.strip() else 1
        if run == LOOP_RUN:
            runs += 1
    return runs


def line_faults(reference: list[str], reads: list[str]) -> dict:
    """The page's invented, dropped and repeated-run counts, or `{"failure": why}` for an answer that is no reading."""
    from fichero_server.training.evaluation import READ_SHARE
    from fichero_server.workflows.transcription_accuracy import character_error_rate

    ref_chars = sum(len(x) for x in reference)
    read_chars = sum(len(x.strip()) for x in reads)
    if read_chars == 0:
        return {"failure": "unreadable: the answer holds no text"}
    if read_chars < READ_SHARE * ref_chars:
        return {"failure": f"too short: {read_chars} characters against {ref_chars} in the reference"}
    repeated = _repeats(reads)
    if repeated:
        return {"failure": f"looping: a line repeated {LOOP_RUN} times or more in a row"}
    pairs = []
    for i, ref in enumerate(reference):
        for j, read in enumerate(reads):
            if not ref.strip() or not read.strip():
                continue
            pairs.append((character_error_rate(ref, read, policy=HEADLINE).cer, i, j))
    used_ref, used_read = set(), set()
    for cer, i, j in sorted(pairs):
        if cer <= MATCH_CER and i not in used_ref and j not in used_read:
            used_ref.add(i)
            used_read.add(j)
    invented = sum(1 for j, x in enumerate(reads) if x.strip() and j not in used_read)
    dropped = sum(1 for i, x in enumerate(reference) if x.strip() and i not in used_ref)
    return {"invented": invented, "dropped": dropped, "repeated_runs": repeated}


def no_more_than(local: dict, compared: dict) -> bool:
    """The claim's part 2 holds on faults only where the local reader's invented and dropped lines are no more."""
    return local["invented"] <= compared["invented"] and local["dropped"] <= compared["dropped"]


def totals(pages: list[dict]) -> dict:
    """A round's figures over its pages: pooled, median and worst-page character error over the pages read, the
    repeated runs summed, and the share of pages that were no reading. A page is `{"distance", "reference_chars"}`
    (optionally `"repeated_runs"`) or `{"failure": why}`; a failure is counted in the rate, never dropped."""
    read = [p for p in pages if "failure" not in p and p["reference_chars"]]
    cers = sorted(p["distance"] / p["reference_chars"] for p in read)
    chars = sum(p["reference_chars"] for p in read)
    mid = len(cers) // 2
    median = None if not cers else cers[mid] if len(cers) % 2 else (cers[mid - 1] + cers[mid]) / 2
    return {"pooled_cer": sum(p["distance"] for p in read) / chars if chars else None,
            "median_cer": median, "worst_page_cer": cers[-1] if cers else None,
            "repetitions": sum(p.get("repeated_runs", 0) for p in pages),
            "failure_rate": sum(1 for p in pages if "failure" in p) / len(pages) if pages else None,
            "pages_read": len(read), "pages_total": len(pages)}
