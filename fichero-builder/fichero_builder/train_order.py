"""#8701: the order a train takes its waiting steps in when more are ready than it carries (GitHub Order: milestone, then wave,
then step). Standard library only; the queue calls it."""
from __future__ import annotations

import re

from fichero_builder import target_milestones


def github_order(root: str, p: tuple) -> tuple:
    """GitHub Order of a waiting (lane, step): its milestone's place in build order (milestones.txt), then the step's wave and
    step numbers (`N.M`). A milestone not listed, or a step name with no `N.M`, sorts after the ones that have them."""
    x, s = p
    name = x.get("milestone") or s.get("milestone") or ""
    at = target_milestones.position(name, root) if name and root else None
    m = re.match(r"(\d+)\.(\d+)$", s["step"])
    return (at[0] if at else 1 << 30, int(m[1]) if m else 1 << 30, int(m[2]) if m else 1 << 30)
