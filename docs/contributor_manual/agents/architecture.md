# Two-Stack Rule and Architecture

Moved word for word from AGENTS.md (#8491).

Before completing a backend route change: does OpenAPI need updating? Do the Swift generated files need regenerating? Do frontend callers need updating? Plan first for architectural, OpenAPI-schema, feature-flag-tier, or database-schema changes; proceed directly on clear-root-cause fixes, tests, and lint/build fixes.

**Engine bug or rendering bug?** The typed `fichero` CLI mirrors every endpoint reachable from SwiftUI. Reproduce against the CLI first; if it fails the same way, the engine owns it.

---

## Architecture at a Glance

```
SwiftUI app · fichero CLI · fichero-mcp
              |
   Unix domain socket (local) or
   HTTPS on 127.0.0.1:8765 (TLS, pinned fail-closed)
              |
        FastAPI engine  ──→ DuckDB (metadata) + LanceDB (vectors)
                        ──→ LangGraph (workflows)
                        ──→ LangChain (LLM providers)
```

The Swift app is a rendering layer: storage, ingest, search, workflows, the KG and
all validation live in the engine. `litellm` is metadata only — `get_model_info()`
and `cost_per_token()`. It never routes a call.

**Why the split is load-bearing, not stylistic.** Other clients exist (CLI, MCP, and
later web and other people's machines), and they must agree. Two clients with the
same logic drift; two clients rendering the same server state cannot — a workflow's
target set resolved client-side went wrong twice, once too wide (#4396), once
collapsed to one item (#4419). **Clients send what the user pointed at; the server
resolves what that means.**

The corollary is real-time propagation: a change in one client reaches the others
without a refresh via `api/change_stream.py`'s domain-typed vocabulary
(`entity.updated`, `claim.updated`, `document.updated`, `stream.gap`/
`stream.resync_required`) — but a mutation that does not emit is invisible to every
other client (how the KG inspector stopped updating, #4392). **Emit at the write,
not at each caller**, or the next caller forgets. See #4427.

**Where things live.** Pydantic models in `fichero-server/src/fichero_server/models/`;
the OpenAPI schema generated from them; the Swift client generated from that schema;
Swift **services** in `fichero/fichero/Services/` wrapping the generated client; Swift
**stores** (`@Observable`) as the only endpoint accessors, with views observing stores
rather than fetching. `fichero-cli` and `fichero-mcp` are thin — every command or tool
is one or two HTTP calls through `FicheroClient`, and **no backend logic lives in
either**. If a client needs logic, the logic belongs in the engine.

- **Route tiers.** `FICHERO_FEATURE_TIER` (`release` | `beta` | `alpha` | `dev`, default
  `release`) in `api/main.py`, table in `api/feature_tiers_generated.py`.
  **22 route groups are tier-gated** (`scripts/check_agents_route_tier_claim.py` checks it); a
  default (release) engine registers only `/api/ingest` and `/api/search` — `workflows`,
  `kg`, `claims`, `chat`, `mcp` and the rest need `beta`+. The app spawns its engine at
  its own build tier so it never notices, but a hand-started engine at the default tier
  404s the whole workflow/KG surface (#4470) — the 404 now NAMES the tier that would
  expose it. Route registration is a poor usability signal — the UI is flag-gated separately.
- **What ships to a user** is decided by `FeatureManager.resetToV001()` in
  `fichero/fichero/Models/FeatureManager.swift`, re-applied on every `releaseProfileVersion` bump.
- **Databases:** `~/Library/Application Support/Fichero/fichero.duckdb` and `.../lance/`.
  Never query them directly — everything goes through `db.py`.
- **Engine is macOS-only when embedded.** Briefcase declares one platform; iOS and
  iPadOS always talk to a remote engine. See `fichero-server/README.md`.
- **Restaging the embedded engine — use a script, never bare `briefcase`:**

  ```bash
  scripts/preflight-embedded-engine.sh --rebuild   # the restage; Xcode runs the no-arg form itself
  fichero-server/scripts/build_backend_bundle.sh   # full rebuild + Briefcase sign (release path)
  ```

  `briefcase update -r` by hand is **not** a restage — it never re-renders the generated
  app template, so `Info.plist` keeps a stale `CFBundleShortVersionString` (once left three
  drifted version stamps at once, 2026-09-01). Both scripts above recreate the template
  when the stamped version has drifted.
- **The version label is checked at launch, not just at build.** The embed phase stamps
  `FicheroEmbeddedEngineVersion` (bundle copied) and `FicheroExpectedEngineVersion`
  (checkout's `pyproject.toml` at build time) into `Info.plist`; `AppState` compares them
  against `/api/health`'s `backend_version` and shows a banner on mismatch.
  `scripts/check_engine_version_stamp.py` guards that the embed phase writes the stamps.
