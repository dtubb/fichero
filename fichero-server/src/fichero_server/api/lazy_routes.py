"""Lazy stand-ins for the route groups a feature tier may hide, so a hidden group's module is never imported (#8258)."""

from __future__ import annotations

import importlib


class LazyRouter:
    """A route group's router, imported only when its tier registers it (#8258).

    A tier-hidden group has no routes at that tier, so its module (and the libraries it pulls in) is never imported.
    `public_prefix` is the group's key in ROUTE_PREFIX_TIERS; a test checks it against the real router's.
    """

    def __init__(self, module: str, attribute: str, public_prefix: str) -> None:
        self.module = module
        self.attribute = attribute
        self.public_prefix = public_prefix

    def resolve(self) -> object:
        return getattr(importlib.import_module(self.module), self.attribute)


class LazyRouteModule:
    """Stands in for a route module whose group a tier may hide: `.router` is a `LazyRouter`, so nothing imports (#8258)."""

    def __init__(self, module: str, **public_prefixes: str) -> None:
        self._module = module
        self._public_prefixes = public_prefixes

    def __getattr__(self, attribute: str) -> LazyRouter:
        if attribute.startswith("_") or attribute not in self._public_prefixes:
            raise AttributeError(attribute)
        return LazyRouter(self._module, attribute, self._public_prefixes[attribute])


# name in api/main.py -> (route module under fichero_server.api.routes, {router attribute: its prefix in ROUTE_PREFIX_TIERS})
_HIDDEN_ROUTE_GROUPS: dict[str, tuple[str, dict[str, str]]] = {
    "activity": ("system.activity", {"router": "/api/activity"}),
    "activity_history": ("system.activity_history", {"router": "/api/activity"}),
    "batch": ("workflow.batch", {"router": "/api/batches"}),
    "chains": ("workflow.chains", {"router": "/api/chains"}),
    "chat": ("system.chat", {"router": "/api/chat"}),
    "claim_curation": ("claim.curation", {"router": "/api/claims", "kg_claims_router": "/api/kg"}),
    "claims": ("claim.claims", {"router": "/api/claims"}),
    "hermeneutics": ("interpretation.hermeneutics", {"router": "/api/hermeneutics"}),
    "iiif": ("ingest.iiif", {"router": "/api/iiif", "source_router": "/api/iiif"}),
    "integrations": ("mcp.integrations", {"router": "/api/integrations"}),
    "kg_claim_analysis": ("kg.claim_analysis", {"router": "/api/kg"}),
    "kg_claim_search": ("kg.claim_search", {"router": "/api/kg"}),
    "kg_comments": ("kg.comments", {"router": "/api/kg"}),
    "kg_curation_rules": ("kg.curation_rules", {"router": "/api/kg"}),
    "kg_entity_curation": ("kg.entity_curation", {"kg_entities_router": "/api/kg", "router": "/api/kg"}),
    "kg_graph": ("kg.graph", {"router": "/api/kg"}),
    "kg_inclusion": ("kg.inclusion", {"router": "/api/kg"}),
    "kg_nlp_draft_purge": ("kg.nlp_draft_purge", {"router": "/api/kg"}),
    "kg_predictions": ("kg.predictions", {"router": "/api/kg"}),
    "kg_pykeen": ("kg.pykeen", {"router": "/api/kg"}),
    "kg_rebuild": ("kg.rebuild", {"router": "/api/kg"}),
    "kg_render": ("kg.render", {"router": "/api/kg", "bio_router": "/api/kg"}),
    "kg_review": ("kg.review", {"router": "/api/kg"}),
    "kg_review_precision": ("kg.review_precision", {"router": "/api/kg"}),
    "kg_search": ("kg.search", {"router": "/api/kg"}),
    "kg_sparql": ("kg.sparql", {"router": "/api/kg"}),
    "kg_triangulation": ("kg.triangulation", {"router": "/api/kg"}),
    "mcp_servers": ("mcp.servers", {"router": "/api/mcp-servers"}),
    "mcp_tools": ("mcp.tools", {"router": "/api/mcp"}),
    "model_comparison": ("ai.model_comparison", {"router": "/api/model-comparison"}),
    "models": ("ai.models", {"router": "/api/models"}),
    "providers": ("ai.providers", {"router": "/api/providers"}),
    "research_agents": ("research.agents", {"router": "/api/research"}),
    "schedules": ("workflow.schedules", {"router": "/api/schedules"}),
    "triggers": ("workflow.triggers", {"router": "/api/triggers"}),
    "workers_routes": ("workers", {"router": "/api/workers"}),
    "workflow_execution": ("workflow_execution", {"router": "/api/workflow-execution"}),
    "workflows": ("workflow.workflows", {"router": "/api/workflows"}),
}


def hidden_route_modules() -> dict[str, LazyRouteModule]:
    return {name: LazyRouteModule(f"fichero_server.api.routes.{module}", **prefixes) for name, (module, prefixes) in _HIDDEN_ROUTE_GROUPS.items()}


def lazy_function(module: str, name: str):
    """A module-level stand-in for a function a route calls: the module behind it loads on the first call (#7225).

    It stays an attribute of the route module, so a test or a caller that replaces it there still can.
    """

    def call(*args, **kwargs):
        return getattr(importlib.import_module(module), name)(*args, **kwargs)

    call.__name__ = call.__qualname__ = name
    return call
