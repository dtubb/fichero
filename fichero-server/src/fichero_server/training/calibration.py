"""The fit of a reader's confidence to a probability (#6971, `hands.calib.fitted-per-hand-and-shown`).

A reader's character confidences are pooled: a word's score is the mean log-probability of its characters, a line's is
the mean of its words' scores. The raw figure of a unit is `exp(score)`. A mapping from raw figure to probability is
fitted on the pairs of the fit half's lines (`held_out.half_of`) and measured on the report half's: temperature scaling
below `ISOTONIC_FROM` fit lines, isotonic regression from there. Below `MIN_LINES` fit lines no mapping is made, and the
row says how many more lines are needed. From `MIN_LINES` to `SMALL_SAMPLE` lines the mapping is made and marked as a
small sample, with the range of raw figures it was fitted on.

The row (`fit_row`) is written on the evaluation entry of the reader's card, which is dated: a refit is a later entry.
`calibrated` computes a probability through a row's mapping; the reading keeps its raw
figure.
"""
from __future__ import annotations

import math
import re
from pathlib import PurePath
from typing import Any

MIN_LINES = 20
SMALL_SAMPLE = 100
ISOTONIC_FROM = 500
#: The four bands of a calibrated probability, highest first: `(name, lowest probability in it)`. A word with no
#: figure is `NOT_READ`. The one table the endpoint and the app's legend read.
BANDS = (("trusted", 0.95), ("likely", 0.80), ("unsure", 0.0))
NOT_READ = "not read"
BINS = 10
_EPS = 1e-6


def pooled(text: str, char_confidences: list[float]) -> tuple[float, list[tuple[str, float]]] | None:
    """(the line's score, [(word, its score)]) from a line's text and one confidence per character. None when the
    confidences are not one per character or the text has no word."""
    if len(char_confidences) != len(text):
        return None
    words, at = [], 0
    for word in text.split():
        start = text.index(word, at)
        at = start + len(word)
        logs = [math.log(max(float(c), _EPS)) for c in char_confidences[start:at]]
        words.append((word, sum(logs) / len(logs)))
    if not words:
        return None
    return sum(score for _, score in words) / len(words), words


def pairs_of_line(text: str, char_confidences: list[float], reference: str) -> dict[str, Any] | None:
    """One evaluated line as `{"line": [raw, ok], "words": [[raw, ok], ...]}`: raw is `exp(score)`, ok is whether the line
    (or word) was read as the reference has it. Words are paired only when the line and its reference have as many
    words; otherwise the line's own pair is kept alone."""
    made = pooled(text, char_confidences)
    if made is None:
        return None
    line, words = made
    ref_words = reference.split()
    pairs = [[math.exp(s), w == r] for (w, s), r in zip(words, ref_words)] if len(ref_words) == len(words) else []
    return {"line": [math.exp(line), text == reference], "words": pairs}


def _logit(p: float) -> float:
    p = min(max(p, _EPS), 1 - _EPS)
    return math.log(p / (1 - p))


def _sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-x)) if x >= 0 else math.exp(x) / (1 + math.exp(x))


def _fit_temperature(pairs: list[list[Any]]) -> dict[str, Any]:
    """The temperature T that minimises the log loss of `sigmoid(logit(raw) / T)`, found by golden-section search over
    log T in [-3, 3]."""
    logits = [(_logit(p), 1.0 if ok else 0.0) for p, ok in pairs]

    def loss(log_t: float) -> float:
        t = math.exp(log_t)
        total = 0.0
        for z, y in logits:
            q = min(max(_sigmoid(z / t), _EPS), 1 - _EPS)
            total -= y * math.log(q) + (1 - y) * math.log(1 - q)
        return total

    lo, hi, phi = -3.0, 3.0, (math.sqrt(5) - 1) / 2
    a, b = hi - phi * (hi - lo), lo + phi * (hi - lo)
    fa, fb = loss(a), loss(b)
    for _ in range(60):
        if fa < fb:
            hi, b, fb = b, a, fa
            a = hi - phi * (hi - lo)
            fa = loss(a)
        else:
            lo, a, fa = a, b, fb
            b = lo + phi * (hi - lo)
            fb = loss(b)
    return {"method": "temperature", "temperature": round(math.exp((lo + hi) / 2), 6)}


def _fit_isotonic(pairs: list[list[Any]]) -> dict[str, Any]:
    """Isotonic regression (pool adjacent violators) of the outcome on the raw figure: knots `[raw, probability]`, the
    probability rising with the raw figure."""
    blocks: list[list[float]] = []  # [sum of raw, sum of outcome, count]
    for p, ok in sorted(pairs, key=lambda x: x[0]):
        blocks.append([p, 1.0 if ok else 0.0, 1.0])
        while len(blocks) > 1 and blocks[-2][1] / blocks[-2][2] >= blocks[-1][1] / blocks[-1][2]:
            last = blocks.pop()
            blocks[-1] = [x + y for x, y in zip(blocks[-1], last)]
    return {"method": "isotonic", "knots": [[round(b[0] / b[2], 6), round(b[1] / b[2], 6)] for b in blocks]}


def calibrated(mapping: dict[str, Any], raw: float) -> float:
    """The probability a mapping gives a raw figure. The raw figure is not changed or kept by this call."""
    if mapping["method"] == "temperature":
        return _sigmoid(_logit(raw) / mapping["temperature"])
    knots = mapping["knots"]
    if raw <= knots[0][0]:
        return knots[0][1]
    for (x0, y0), (x1, y1) in zip(knots, knots[1:]):
        if raw <= x1:
            return y0 + (y1 - y0) * (raw - x0) / (x1 - x0)
    return knots[-1][1]


def reliability(mapping: dict[str, Any], pairs: list[list[Any]]) -> dict[str, Any]:
    """The expected calibration error and the ten-bin table of a mapping on pairs it was not fitted on. No pairs: both
    are None/empty."""
    bins: list[list[float]] = [[0.0, 0.0, 0.0] for _ in range(BINS)]  # [sum probability, sum outcome, count]
    for raw, ok in pairs:
        q = calibrated(mapping, raw)
        cell = bins[min(int(q * BINS), BINS - 1)]
        cell[0] += q
        cell[1] += 1.0 if ok else 0.0
        cell[2] += 1.0
    n = len(pairs)
    table = [{"from": i / BINS, "to": (i + 1) / BINS, "n": int(c[2]),
              "mean_probability": round(c[0] / c[2], 4) if c[2] else None,
              "share_right": round(c[1] / c[2], 4) if c[2] else None} for i, c in enumerate(bins)]
    ece = sum(abs(c[1] - c[0]) for c in bins) / n if n else None
    return {"ece": None if ece is None else round(ece, 4), "table": table, "n": n}


def _fitted(unit_pairs_fit: list[list[Any]], unit_pairs_report: list[list[Any]], method: str) -> dict[str, Any] | None:
    if not unit_pairs_fit:
        return None
    mapping = _fit_isotonic(unit_pairs_fit) if method == "isotonic" else _fit_temperature(unit_pairs_fit)
    raws = [p for p, _ in unit_pairs_fit]
    return {"mapping": mapping, "fitted_range": [round(min(raws), 4), round(max(raws), 4)],
            "report": reliability(mapping, unit_pairs_report), "fit_pairs": len(unit_pairs_fit)}


def fit_row(fit_lines: list[dict[str, Any]], report_lines: list[dict[str, Any]]) -> dict[str, Any]:
    """The row kept on an evaluation entry: from the fit half's lines (`pairs_of_line`) the mapping for lines and for
    words, and on the report half's lines each mapping's error and table. Reads only the lists it is given: the caller
    puts each page in one half."""
    n = len(fit_lines)
    base = {"fit_lines": n, "report_lines": len(report_lines)}
    if n < MIN_LINES:
        return {**base, "fitted": False, "lines_needed": MIN_LINES - n,
                "why": f"{n} corrected lines in the fit half: {MIN_LINES - n} more are needed to fit"}
    method = "isotonic" if n >= ISOTONIC_FROM else "temperature"
    return {**base, "fitted": True, "method": method, "small_sample": n < SMALL_SAMPLE,
            "line": _fitted([x["line"] for x in fit_lines], [x["line"] for x in report_lines], method),
            "word": _fitted([w for x in fit_lines for w in x["words"]],
                            [w for x in report_lines for w in x["words"]], method)}


def band_of(probability: float | None) -> str:
    """The band of a calibrated probability: `trusted` from 0.95, `likely` from 0.80, else `unsure`; no figure is `not read`."""
    if probability is None:
        return NOT_READ
    return next(name for name, low in BANDS if probability >= low)


def latest_word_fit(model: str) -> dict[str, Any] | None:
    """The newest fitted row on the Kraken reader's card whose word mapping exists (a refit is a later entry), or None.
    A name that is empty, absolute or has a `..` part is not a reader's id: no card is looked for."""
    from fichero_server.training.evaluation import model_evaluations

    parts = PurePath(model).parts
    if not model or "\0" in model or PurePath(model).is_absolute() or ".." in parts:
        return None
    for entry in reversed(model_evaluations(model, "kraken")):
        row = entry.get("calibration")
        if row and row.get("fitted") and (row.get("word") or {}).get("mapping"):
            return row
    return None


NOT_CALIBRATED = "not_calibrated"
NO_CHARACTER_CONFIDENCES = "no_character_confidences"


def word_bands(text: str, char_confidences: list[float] | None, row: dict[str, Any] | None) -> dict[str, Any]:
    """Each word of a reading with its raw figure, calibrated probability and band, through the row's word mapping.
    When nothing can be given, `calibrated` is False and `why` is a reason code (`NOT_CALIBRATED`,
    `NO_CHARACTER_CONFIDENCES`); the reading's own figures are not changed."""
    if row is None:
        return {"calibrated": False, "why": NOT_CALIBRATED, "words": []}
    made = pooled(text, char_confidences) if char_confidences else None
    if made is None:
        return {"calibrated": False, "why": NO_CHARACTER_CONFIDENCES, "words": []}
    mapping, words = row["word"]["mapping"], []
    for (word, score), found in zip(made[1], re.finditer(r"\S+", text)):
        raw = math.exp(score)
        p = round(calibrated(mapping, raw), 4)
        words.append({"text": word, "start": found.start(), "end": found.end(), "raw": round(raw, 4),
                      "probability": p, "band": band_of(p)})
    return {"calibrated": True, "why": None, "words": words, "fitted_at": row.get("fitted_at"),
            "ece": row["word"]["report"]["ece"], "method": row["method"],
            "small_sample": bool(row.get("small_sample")),
            "bounds": [{"band": n, "lowest": low} for n, low in BANDS]}
