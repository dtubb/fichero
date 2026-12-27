"""The page number a claim's source label names (moved out of `claims.py`, #6761)."""


def _page_number(value: str | None) -> int | None:
    if not value:
        return None
    digits = "".join(ch for ch in value if ch.isdigit())
    return int(digits) if digits else None
