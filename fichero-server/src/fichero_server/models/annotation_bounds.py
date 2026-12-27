"""Annotation bbox bounds (moved out of `models/knowledge.py`, #6761)."""


def validate_annotation_bbox(value: list[float] | None) -> list[float] | None:
    if value is None:
        return value
    if len(value) != 4:
        raise ValueError(
            f"bbox must have exactly 4 elements [x, y, width, height], got {len(value)}"
        )
    for index, component in enumerate(value):
        if component != component or component in (float("inf"), float("-inf")):
            raise ValueError(f"bbox[{index}] must be finite, got {component}")
        if component < 0 or component > 1:
            raise ValueError(f"bbox[{index}] must be in [0, 1], got {component}")
    if value[2] <= 0:
        raise ValueError(f"bbox width must be > 0, got {value[2]}")
    if value[3] <= 0:
        raise ValueError(f"bbox height must be > 0, got {value[3]}")
    return value
