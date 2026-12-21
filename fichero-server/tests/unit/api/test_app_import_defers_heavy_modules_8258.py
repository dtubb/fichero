"""Importing the app registers every route of its tier and imports no heavy library (#8258).

A fresh interpreter imports `fichero_server.api.main`: the heavy image, graph and ML libraries load on the first
request that needs them, and every router of the active tier still has all its routes on the app (so OpenAPI lists them).
"""
from __future__ import annotations

import json
import subprocess
import sys
import textwrap

DEFERRED = ["numpy", "PIL", "cv2", "scipy", "torch", "networkx", "rdflib", "kraken", "sklearn", "huggingface_hub"]

PROBE = textwrap.dedent(
    """
    import json, sys
    import fichero_server.api.main as m
    loaded = sorted(name for name in DEFERRED_NAMES if name in sys.modules)
    included = {id(route.original_router) for route in m.app.routes if hasattr(route, "original_router")}
    missing = sorted(
        prefix + (getattr(router, "prefix", "") or "")
        for router, prefix, _ in m.get_route_specs_for_tier(m.ACTIVE_FEATURE_TIER)
        if id(router) not in included
    )
    routers = len(included)
    print("PROBE" + json.dumps({"loaded": loaded, "missing": missing, "routers": routers}))
    """
)


def _probe() -> dict:
    done = subprocess.run(
        [sys.executable, "-c", PROBE.replace("DEFERRED_NAMES", repr(DEFERRED))],
        capture_output=True, text=True, timeout=900,
    )
    assert done.returncode == 0, " | ".join(done.stderr.strip().splitlines()[-4:])
    line = next(line for line in done.stdout.splitlines() if line.startswith("PROBE"))
    return json.loads(line[len("PROBE"):])


def test_every_route_is_registered_and_no_heavy_module_is_imported_at_startup():
    result = _probe()
    assert result["routers"] > 100
    assert result["missing"] == [], "an enabled router is not included on the app"
    assert result["loaded"] == [], "a heavy module is imported at app import: defer it to its first use"
