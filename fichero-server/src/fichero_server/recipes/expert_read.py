"""The expert read's checks, placement and pass (#9538, `step.read-a-page.expert-read-checks`,
`step.read-a-page.expert-read-reproducible`).

A page read by a pinned model comes back as lines (`text`, `kind`, and figures as strings). `kind` is one of
`item` (may carry `quantity` and `rate`), `total` (the page total), `carried` (the total carried to the next page)
and `brought` (the total brought forward from the previous page). Every check here is plain arithmetic on exact
decimals; a failed check flags the line for review and never changes a figure.
"""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal, InvalidOperation
from typing import Any

LABEL = "expert read"


def money(value: Any) -> Decimal:
    """A figure as an exact decimal; raises ValueError for anything that is not one."""
    try:
        return Decimal(str(value).strip())
    except InvalidOperation as exc:
        raise ValueError(f"not a figure: {value!r}") from exc


def number_lines(lines: list[dict]) -> list[dict]:
    """Copies of the lines numbered from 1 in reading order."""
    return [{**line, "n": i} for i, line in enumerate(lines, 1)]


def _flag(line: dict, check: str, why: str) -> dict:
    return {"n": line["n"], "check": check, "why": why}


def _amount(line: dict, flags: list[dict]) -> Decimal | None:
    try:
        return money(line["amount"])
    except (KeyError, ValueError):
        flags.append(_flag(line, "figure", "the amount is missing or not a figure"))
        return None


def check_page(lines: list[dict]) -> list[dict]:
    """Flags for one page: each item's quantity times rate against its amount, then the page total against the items."""
    flags: list[dict] = []
    items = Decimal(0)
    items_ok = True
    for line in lines:
        kind = line.get("kind", "item")
        amount = (
            _amount(line, flags)
            if kind in ("item", "total") or "amount" in line
            else None
        )
        if kind == "item":
            if amount is None:
                items_ok = False
                continue
            items += amount
            if "quantity" in line and "rate" in line:
                try:
                    product = money(line["quantity"]) * money(line["rate"])
                except ValueError:
                    flags.append(
                        _flag(line, "figure", "the quantity or rate is not a figure")
                    )
                    continue
                if product != amount:
                    flags.append(
                        _flag(
                            line,
                            "product",
                            f"{line['quantity']} times {line['rate']} is {product}, read {amount}",
                        )
                    )
        elif kind == "total" and amount is not None and items_ok and amount != items:
            flags.append(
                _flag(
                    line,
                    "page-total",
                    f"the lines add up to {items}, the total reads {amount}",
                )
            )
    return flags


def check_carried(page: list[dict], next_page: list[dict]) -> list[dict]:
    """The page's carried total against the next page's brought-forward line."""
    carried = next((line for line in page if line.get("kind") == "carried"), None)
    brought = next((line for line in next_page if line.get("kind") == "brought"), None)
    if carried is None or brought is None:
        return []
    flags: list[dict] = []
    a, b = _amount(carried, flags), _amount(brought, flags)
    if a is not None and b is not None and a != b:
        flags.append(
            _flag(
                carried,
                "carried-total",
                f"carried {a}, the next page brings forward {b}",
            )
        )
    return flags


def place_on_boxes(
    lines: list[dict], boxes: list[dict]
) -> tuple[list[dict], list[dict]]:
    """Lines onto the page's own line boxes in reading order, one box each; a line with no box is flagged."""
    placed, flags = [], []
    for i, line in enumerate(lines):
        if i < len(boxes):
            placed.append({**line, "box": boxes[i]["id"]})
        else:
            placed.append({**line, "box": None})
            flags.append(
                _flag(line, "no-box", "the page has no line box left for this line")
            )
    return placed, flags


def _digest(value: Any) -> str:
    raw = (
        value
        if isinstance(value, bytes)
        else json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    )
    return hashlib.sha256(raw).hexdigest()


def input_hashes(inputs: dict[str, Any]) -> dict[str, str]:
    """A SHA-256 per input (image bytes, boxes, prompt, model pin), so a rerun can be compared input by input."""
    return {name: _digest(value) for name, value in inputs.items()}


def build_pass(
    read: list[dict],
    boxes: list[dict],
    inputs: dict[str, Any],
    model: dict,
    *,
    recipe_version: str,
) -> dict:
    """The expert-read pass: numbered lines on their boxes, the flags, the label, model, recipe version and input hashes.
    Same inputs and same read give an equal pass (nothing in it is a clock or a random id)."""
    lines, flags = place_on_boxes(number_lines(read), boxes)
    flags = check_page(lines) + flags
    review = {f["n"] for f in flags}
    return {
        "label": LABEL,
        "model": model,
        "recipe_version": recipe_version,
        "input_hashes": input_hashes(inputs),
        "lines": [{**line, "review": line["n"] in review} for line in lines],
        "flags": flags,
    }
