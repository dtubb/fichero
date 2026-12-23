"""local.train.xctestplan-options-run-smoke: which changed unit test plans differ only in options."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path


def options_only(repo, base: str, head: str, changed: list[str], cfg) -> list[str]:
    """local.train.xctestplan-options-run-smoke: the unit plan's own `.xctestplan` files in `changed` whose test targets (their names,
    skipped and selected tests) are the same at base and head: only options (timeouts) differ. A file new at either end, or unreadable, is not one."""
    from . import check_tool, land_tool
    plan = cfg.swift_tests[list(cfg.swift_tests).index("-testPlan") + 1] if "-testPlan" in cfg.swift_tests[:-1] else ""
    out = []
    for f in (x for x in check_tool._swift_built(changed, cfg) if x.endswith(".xctestplan") and Path(x).stem == plan):
        try:
            docs = [json.loads(subprocess.run([land_tool.GIT, "-C", str(repo), "show", f"{rev}:{f}"], capture_output=True, text=True).stdout or "") for rev in (base, head)]
        except ValueError:
            continue
        if docs[0].get("testTargets") == docs[1].get("testTargets"):
            out.append(f)
    return out
