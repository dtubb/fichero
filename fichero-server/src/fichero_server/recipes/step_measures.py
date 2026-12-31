"""The computed measure of each recipe step that had none (#9425). One function per measure; a measure with nothing
checked to compare against answers `None` and says why, never zero."""
from __future__ import annotations

from typing import Any

from fichero_server.recipes.samples import _iou  # ponytail: make _iou public when a second measure needs it


def region_scores(found: list[list[float]], checked: list[list[float]], min_iou: float = 0.5) -> dict[str, Any]:
    """Find regions: boxes `[x, y, w, h]` matched one to one with the checked ones, best overlap first, at least
    `min_iou`. Precision, recall, F1 and the mean IoU of the matched pairs."""
    if not checked:
        return {"precision": None, "recall": None, "f1": None, "mean_iou": None, "matched": 0, "found": len(found),
                "checked": 0, "why": "no checked regions to compare with"}
    pairs = sorted(((_iou(f, c), i, j) for i, f in enumerate(found) for j, c in enumerate(checked)), reverse=True)
    used_f: set[int] = set()
    used_c: set[int] = set()
    ious: list[float] = []
    for score, i, j in pairs:
        if score < min_iou:
            break
        if i not in used_f and j not in used_c:
            used_f.add(i)
            used_c.add(j)
            ious.append(score)
    matched = len(ious)
    return {"precision": matched / len(found) if found else None, "recall": matched / len(checked),
            "f1": 2 * matched / (len(found) + len(checked)), "mean_iou": sum(ious) / matched if matched else None,
            "matched": matched, "found": len(found), "checked": len(checked), "why": None}
