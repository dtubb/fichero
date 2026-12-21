"""The app imports only the route groups its feature tier registers (#8258).

A tier-hidden route group (a prefix in ROUTE_PREFIX_TIERS the active tier does not expose) has no routes at that
tier, so its module, and everything it imports, stays out of `sys.modules`. Every group the tier does expose is still
on the app, so OpenAPI lists it. Each case runs in a fresh interpreter: `sys.modules` is process-global.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

# Hidden groups whose helpers a route the release tier exposes imports at module level. They load with that route;
# moving the helper out of the route module is what removes a name from this table.
SHARED_WITH_EXPOSED_ROUTES = {
    "fichero_server.api.routes.ai.providers": "ai/hpc.py",
    "fichero_server.api.routes.ingest.iiif": "document/documents.py",
    "fichero_server.api.routes.kg.claim_search": "search/core.py",
    "fichero_server.api.routes.kg.entity_curation": "search/core.py",
    "fichero_server.api.routes.workflow.batch": "ingest/image_editing.py",
}

PROBE = r"""
import json, sys
import fichero_server.api.main as m

lazy = [(router, prefix) for router, prefix, _ in m._CORE_ROUTE_SPECS if isinstance(router, m._LazyRouter)]
enabled = m._CUMULATIVE_ROUTE_PREFIX_SET[m.ACTIVE_FEATURE_TIER]
loaded = sorted({router.module for router, _ in lazy if router.module in sys.modules})
hidden = sorted({router.module for router, _ in lazy if router.public_prefix not in enabled})
exposed = sorted({router.module for router, _ in lazy if router.public_prefix in enabled})
included = {id(route.original_router) for route in m.app.routes if hasattr(route, "original_router")}
missing = sorted(
    f"{prefix}{getattr(router, 'prefix', '')}"
    for router, prefix, _ in m.get_route_specs_for_tier(m.ACTIVE_FEATURE_TIER)
    if id(router) not in included
)
wrong_prefix = sorted(
    router.module
    for router, prefix in lazy
    if m._route_spec_public_prefix((router.resolve(), prefix, [])) != router.public_prefix
) if m.ACTIVE_FEATURE_TIER == "dev" else []
print("PROBE" + json.dumps(dict(lazy=len(lazy), loaded=loaded, hidden=hidden, exposed=exposed, missing=missing,
                                 wrong_prefix=wrong_prefix, included=len(included))))
"""


def _probe(tier: str) -> dict:
    done = subprocess.run(
        [sys.executable, "-c", PROBE],
        capture_output=True, text=True, timeout=900,
        env={**os.environ, "FICHERO_FEATURE_TIER": tier},
    )
    assert done.returncode == 0, " | ".join(done.stderr.strip().splitlines()[-4:])
    line = next(line for line in done.stdout.splitlines() if line.startswith("PROBE"))
    return json.loads(line[len("PROBE"):])


def test_a_release_engine_imports_no_tier_hidden_route_group():
    result = _probe("release")
    assert result["lazy"] > 30 and result["hidden"], "the tier-hidden groups are not declared lazily"
    imported = [m for m in result["loaded"] if m in result["hidden"] and m not in SHARED_WITH_EXPOSED_ROUTES]
    assert imported == [], f"a tier-hidden route module was imported: {imported}"
    assert result["missing"] == [], "a router the release tier exposes is not on the app"
    assert len(result["hidden"]) - len(SHARED_WITH_EXPOSED_ROUTES) > 20, "most hidden groups stay unimported"


def test_a_dev_engine_registers_every_route_group():
    result = _probe("dev")
    assert result["hidden"] == [], "nothing is hidden at the dev tier"
    assert sorted(result["loaded"]) == sorted(result["exposed"]), "a route group of the dev tier was not imported"
    assert result["missing"] == [], "a router the dev tier exposes is not on the app"
    assert result["wrong_prefix"] == [], "a lazy group's declared public prefix differs from its router's"
