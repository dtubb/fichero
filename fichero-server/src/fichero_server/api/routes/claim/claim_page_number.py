"""The page number a page label names, shared by the claim and view routes (#6761)."""


def page_number(page_label: str | None) -> int | None:
    if not page_label:
        return None
    digits = "".join(ch for ch in page_label if ch.isdigit())
    return int(digits) if digits else None
