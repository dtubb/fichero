(AI generated. Not reviewed.)

# Fichero Developer Docs

This section explains how the current Fichero codebase works for contributors. It is grounded in the live SwiftUI client under `fichero/fichero/`, the FastAPI engine under `fichero-server/src/fichero_server/`, and the architecture notes already present in `docs/contributor_manual/architecture/`.

## Table of Contents

- [How Fichero Works](./how-fichero-works.md) — start here: the runtime shape of the
  app, the engine, storage, workflows, KG extraction, and curation.
- [How Fichero Is Built](./how-fichero-is-built.md) — the process: the plan on GitHub, specs, waves and lanes,
  workers, checks, merge trains, the manager, metrics.
- [Architecture Overview](./architecture-overview.md)
- [Node Model](./node-model.md)
- [OpenAPI and Generated Clients](./openapi-and-clients.md)
- [Data Layer, Search, and Knowledge Graph Storage](./data-search-and-kg.md)
- [Workflows, Activity, and Curation](./workflows-activity-and-curation.md)
- [Action Registry](./action-registry.md)
- [Security Model](./security-model.md)
- [CLI as Backend Test Harness](./cli-test-harness.md)
- [Tailscale Private Transport](./remote-backend-tailscale.md)
- [Setup and Contributing](./setup-and-contributing.md)

## Read This First

Fichero is not a single-process desktop app. The default macOS path is a native SwiftUI app over a local `fichero-server` server (Python, FastAPI), while other Apple clients connect to an explicitly configured remote engine host.

The shortest accurate picture is:

```text
SwiftUI app -> UDS (local) / pinned HTTPS -> FastAPI engine -> DuckDB + LanceDB
                                                     -> LangGraph workflows
                                                     -> LLM providers via LangChain integrations
```

That architecture shapes almost every contributor task:

- UI work usually means changing SwiftUI views and hand-written service wrappers.
- data, AI, ingest, and search work usually means changing FastAPI routes and backend modules.
- contract changes require an OpenAPI sync so the Swift side compiles again.

## Contributing

For environment setup, build commands, and branch discipline, see [Setup and Contributing](./setup-and-contributing.md). The key mechanics: commit directly to the milestone branch, register new Swift files with `scripts/add-swift-file.rb`, use conventional commits with issue references, and never push to `main` without a PR.

For audited cross-surface mutations, the starting point is the action registry. The registry-backed routes are the shared path for surfaces such as chat tools, App Intents, and undoable action flows, but the backend still has direct `db.save(...)` routes outside that layer today. See [Action Registry](./action-registry.md) for the current architecture and [Security Model](./security-model.md) for the shared-secret token, multi-user ACL, transport, and audit attribution.

## Core Reference Material In This Repo

- The manager's manual and the hard rules: [../../AGENTS.md](../../AGENTS.md)
- The builder: [../../fichero-builder/README.md](../../fichero-builder/README.md)
- Backend overview: [../architecture/fichero-server/overview.md](architecture/fichero-server/overview.md)
- SwiftUI overview: [../architecture/fichero/overview.md](architecture/fichero/overview.md)
- API client contract notes: [../architecture/fichero/api_client.md](architecture/fichero/api_client.md)
