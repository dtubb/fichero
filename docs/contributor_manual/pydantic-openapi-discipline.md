(AI generated. Not reviewed.)

# Pydantic + OpenAPI Discipline

Three failure modes that bite *silently*, with no exception and no test failure, just data that vanishes or rows that hide. Load-bearing, not style:

1. **Declare every field on the Pydantic model.** `extra="allow"` lets unknown fields write at runtime, but `model_dump()` only serializes declared fields, so the next read drops them. Add the DB column + the model field + the OpenAPI-typed schema field in the same commit. (`feedback_pydantic_field_must_be_declared.md`)
2. **Swift wrappers set OpenAPI-typed fields, not `additionalProperties`.** Declared fields dumped into `additionalProperties` round-trip on the wire, but the backend Pydantic model ignores them, so the write is lost. (`docs/contributor_manual/architecture/fichero/api_client.md`)
3. **Endpoint defaults matched by strict equality against seed data are foot-guns.** A `folder_path: str = "/"` default silently stops returning rows the moment seed JSON shape changes. Default `Optional[T] = None`, filter only when the caller passes a value, add a regression test. (#722 → #723)

When seed-data shape changes, the shape change and every filter that reads it ship together.

4. **A closed set of values is an enum in the schema, never a bare `str`.** A `str`
   field generates a Swift `String`, so both sides write literals into it and nothing
   in the toolchain can object. `artifact_type` was declared `artifact_type: str`; the
   server wrote `"text_geometry"`, the client queried `"transcription"`, and two green
   commits produced one dead feature (#4418). Declared as an enum, the generated client
   turns that mismatch into a **compile error**. The same applies to any status, kind,
   mode, or event-type vocabulary — including `ChangeEvent.type` (#4427).

   **The one carve-out: a genuinely OPEN vocabulary.** When a library can define a value
   the engine never shipped — reading kinds, segment kinds — a closed JSON Schema enum
   cannot express it, and forcing one would forbid the extensibility the design asks for.
   Such a field is a `str` on the wire ONLY when the server validates it against the
   vocabulary and refuses an unknown value with a typed error that **names the valid
   list**. That refusal is what replaces the compile error; without it you have the #4418
   defect with extra steps. `UnknownReadingKind` (`models/readings.py`, 2026-09-26) is the
   reference implementation. A table existing is NOT by itself a reason to widen a type —
   a fixed set that merely lives in a table for seeding and display stays an enum.
6. **A type that mirrors the contract carries every field the contract declares.**
   A hand-written value type that maps a generated one must be TOTAL. Mapping a subset
   makes the app's model say a thing is narrower than it is, and every surface built on
   that type inherits the narrower reality and has to widen the model before it can do
   anything — a cost paid by whoever comes next, which is why it is not the mapper's to
   impose. Prove totality with a round-trip test per field, not with a renderer.
   Whether anything DRAWS a field is a separate question, answered by that surface's spec.
   So an undrawn field needs a comment saying why nothing draws it yet — otherwise the
   next reader sees dead weight, deletes it, and the subset comes back.
   Two caveats, without which this gets misapplied: **faithful is not hand-duplicated** —
   where a generated type exists the value type is a thin total mapping of it, never a
   second declaration of the same shape kept in step by hand (rule 0 wearing another hat);
   and **totality covers fields the contract DECLARES**, not `extra="allow"` extras, which
   would be an unbounded obligation rather than a finite one.
   (2026-09-26: `SourceAnchorValue` dropped `shapes`/`media_ref` because nothing drew them.
   Sound reasoning about RENDERERS, applied to a TYPE — #5050.)
5. **A structured payload is a typed field, never `dict[str, Any]`.**
   `ExecuteWorkflowRequest` has no selection field: `selected_doc_ids` rides untyped
   inside `inputs`, which is why nothing could reject a client that sent a whole folder
   when the user picked one file (#4396). If it has a shape, declare the shape.

Prefer *impossible* over *checked* over *documented*. A generated type cannot drift; a
guardrail can fail open (#4382); a convention can be forgotten.

**Timestamps are aware UTC.** Write `fichero_server.core.timeutil.utc_now()`, never
`datetime.now()` / `datetime.utcnow()` — a naive local value serializes without an
offset and every ISO-8601 decoder reads it as UTC, which rendered a just-finished
run as "3 hours ago" (#4347). `scripts/check_naive_datetimes.py` fails the gate on
the naive forms. DuckDB `TIMESTAMP` columns are naive and DuckDB shifts an aware
value into the *session* timezone on bind, so open connections with
`fichero_server.core.duckdb_session.connect_utc` (pins `TimeZone='UTC'`) and pass
naive values read back out through `ensure_utc()` — a naive stored value **is** UTC.

Moved here from `AGENTS.md`, which keeps the one-line form of each rule.
