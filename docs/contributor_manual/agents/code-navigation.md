# Code Navigation

Moved word for word from AGENTS.md (#8491).

jcodemunch is an AST index with large token savings over Read/Grep/Glob (fallback per
MCP Tools above). Typical routing:

| Question | tool |
|---|---|
| Where is a symbol defined? | `search_symbols` |
| What's in a file before I edit? | `get_file_outline` |
| One symbol's source | `get_symbol_source` |
| What breaks if I change X? | `get_blast_radius` |
| Who imports / references this? | `find_importers` / `find_references` |
| Repo overview / file tree | `get_repo_outline` / `get_file_tree` |
| String/comment/config search | `search_text` |

**LSP plugins (pyright-lsp, swift-lsp) complement jcodemunch:** use jcodemunch to find and read code, and the `LSP` tool for exact `goToDefinition`, `findReferences`, `hover` and call hierarchy on a known position. `pyright-langserver` must be on PATH (`npm install -g pyright`); the Swift server needs no setup. Pyright reports many pre-existing type errors in the engine; ignore ones in lines you did not touch.

Start a session with `plan_turn { repo: ".", query: "<task>" }` for confidence + recommended files. **Top god nodes** (run `get_blast_radius` before touching): `Database`, `KnowledgeClaim`, `KnowledgeEntity`, `Document`, `LLMConfig`, `EntityType`, `DocType`, `Artifact`, `WorkflowDef`.
