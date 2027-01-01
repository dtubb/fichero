"""The computed measure of each recipe step that had none (#9425). One function per measure; a measure with nothing
checked to compare against answers `None` and says why, never zero."""
from __future__ import annotations

from typing import Any

from fichero_server.recipes.adopt import match_boxes


def region_scores(found: list[list[float]], checked: list[list[float]], min_iou: float = 0.5) -> dict[str, Any]:
    """Find regions: boxes `[x, y, w, h]` matched one to one with the checked ones, best overlap first, at least
    `min_iou`. Precision, recall, F1 and the mean IoU of the matched pairs."""
    if not checked:
        return {"precision": None, "recall": None, "f1": None, "mean_iou": None, "matched": 0, "found": len(found),
                "checked": 0, "why": "no checked regions to compare with"}
    ious = [score for _, _, score in match_boxes(list(enumerate(map(tuple, found))), list(enumerate(map(tuple, checked))), min_iou)]
    matched = len(ious)
    return {"precision": matched / len(found) if found else None, "recall": matched / len(checked),
            "f1": 2 * matched / (len(found) + len(checked)), "mean_iou": sum(ious) / matched if matched else None,
            "matched": matched, "found": len(found), "checked": len(checked), "why": None}
