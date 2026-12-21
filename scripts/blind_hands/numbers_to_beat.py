"""The numbers to beat (#7357, `hands.claim.numbers-to-beat-are-committed`, `hands.claim.public-protocol-beside-the-whole-page`).

`numbers_to_beat.json` is the committed table of the field's figures, one row per figure with the benchmark, the
system, the figure, its metric and grain, the normalisation, whether the hand was seen, the source's address, the date
it was read and whether the source page itself was read. `load` refuses a row with no source, no date, or whose source
page was not read. A report prints these in a column of their own: `side_by_side` returns ours and the field's apart,
and `mean_of_ours` refuses a quoted row, so a quoted figure is never in a mean. A public-track hand has two columns,
its benchmark's own protocol and the whole page as a run produces it; `compare` refuses a whole-page figure against a
published given-lines one.
"""

from __future__ import annotations

import json
from pathlib import Path

TABLE = Path(__file__).with_name("numbers_to_beat.json")
ROW_KEYS = {"id", "benchmark", "system", "figure", "metric", "grain", "normalisation", "hand_seen", "source", "read_on",
            "source_read"}
WHOLE_PAGE, GIVEN_LINES = "whole page", "given lines"


class TableError(ValueError):
    pass


def validate(table: dict) -> dict:
    ids = set()
    for row in table["rows"]:
        missing = ROW_KEYS - row.keys()
        if missing:
            raise TableError(f"row {row.get('id')!r} lacks {sorted(missing)}")
        if not str(row["source"]).strip():
            raise TableError(f"row {row['id']!r} has no source")
        if not str(row["read_on"]).strip():
            raise TableError(f"row {row['id']!r} has no date it was read")
        if row["source_read"] is not True:
            raise TableError(f"row {row['id']!r}: the source page was not read, so the figure is not committed")
        if row["id"] in ids:
            raise TableError(f"row {row['id']!r} is listed twice")
        ids.add(row["id"])
    return table


def load(path: Path = TABLE) -> dict:
    return validate(json.loads(Path(path).read_text()))


def side_by_side(ours: list[dict], table: dict) -> dict:
    """Our rows and the field's, in two columns that are never merged."""
    return {"ours": list(ours), "field": [dict(r, quoted=True) for r in table["rows"]]}


def mean_of_ours(rows: list[dict], key: str = "figure") -> float:
    """The mean of our figures; a quoted row (the field's) refuses."""
    for row in rows:
        if row.get("quoted"):
            raise TableError(f"row {row.get('id')!r} is quoted from {row.get('source')!r} and is never in a mean")
    return sum(r[key] for r in rows) / len(rows)


def public_row(hand: dict, protocol: dict, whole_page: dict) -> dict:
    """A public-track hand's two columns: its benchmark's own protocol and the whole page as a run produces it."""
    if hand.get("track") != "public":
        raise TableError(f"hand {hand['id']!r} is not in the public track: it has no benchmark protocol")
    if protocol.get("grain") not in (GIVEN_LINES, WHOLE_PAGE) or whole_page.get("grain") != WHOLE_PAGE:
        raise TableError("the protocol figure names its grain; the second column is the whole page")
    return {"hand": hand["id"], "benchmark": hand["benchmark"], "split": hand["split"],
            "benchmark_protocol": protocol, "whole_page": whole_page}


def compare(figure: dict, published: dict) -> float:
    """Our figure minus a published one; refuses a whole-page figure against a given-lines one, and the reverse."""
    if figure["grain"] != published["grain"]:
        raise TableError(f"a {figure['grain']} figure is never compared with a published {published['grain']} figure")
    return figure["figure"] - published["figure"]
