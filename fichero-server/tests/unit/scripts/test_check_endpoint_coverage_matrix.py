"""What the endpoint coverage matrix counts as "the app reaches this endpoint".

The guard answered that question by looking for the endpoint's path string in Swift file text,
and every one of these tests exists because that answer was wrong in a specific way. It
reported 490 gaps of 742 operations; the honest figure is 236. The four defects, each with a
test below that fails if it comes back:

  1. A call through the generated client spells the OPERATION NAME, never the path — and the
     house rule forbids hand-rolled URLs, so that is how most calls look. Ten hand-written
     witness-table entries had accumulated patching this one endpoint at a time.
  2. File text includes comments, so a `///` line naming a path counted as calling it.
  3. `normalize_text` collapses `{...}` for OpenAPI paths. Run over Swift it eats every
     innermost brace block, so a single-statement function body vanished along with the call
     inside it.
  4. A substring test made a short path match a longer sibling and ordinary prose.

See #5108 and the module docstrings in scripts/matrix_guardrail_common.py.
"""
from __future__ import annotations

import functools
import importlib.util
import sys
from pathlib import Path


_SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "check_endpoint_coverage_matrix.py"
sys.path.insert(0, str(_SCRIPT.parent))
_SPEC = importlib.util.spec_from_file_location("check_endpoint_coverage_matrix", _SCRIPT)
assert _SPEC and _SPEC.loader
check_endpoint_coverage_matrix = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = check_endpoint_coverage_matrix
_SPEC.loader.exec_module(check_endpoint_coverage_matrix)  # type: ignore[attr-defined]

sys.path.insert(0, str(_SCRIPT.parent))
from _scan_files import scan_rglob  # noqa: E402
from matrix_guardrail_common import (  # noqa: E402
    expand_swift_path_components,
    normalize_path,
    normalize_source,
    normalize_text,
    dialled_paths,
    path_is_dialled,
    source_identifiers,
    strip_swift_comments,
    swift_operation_name,
)


@functools.lru_cache(maxsize=1)
def _rows() -> dict:
    """One scan for the whole module — it reads every Swift file in the app target."""
    return {row.endpoint: row for row in check_endpoint_coverage_matrix.scan()}


class TestAGeneratedClientCallCounts:
    """Defect 1. The operation name is the primary witness, not a special case."""

    def test_the_operation_name_is_derived_from_the_operation_id(self):
        assert swift_operation_name("list_citation_usages_api_citation_usages_get") == (
            "listCitationUsagesApiCitationUsagesGet"
        )

    def test_endpoints_reached_only_through_the_generated_client_are_not_gaps(self):
        """These four have no path string in Swift at all; they used to need witness entries."""
        rows = _rows()
        for endpoint in (
            "GET /api/citation-usages",
            "GET /api/libraries/{lib}/entity-types",
            "POST /api/libraries/{lib}/entity-types",
            "DELETE /api/libraries/{lib}/entity-types/{entity_type_key}",
        ):
            assert rows[endpoint].store is True, endpoint
            assert rows[endpoint].gap is False, endpoint

    def test_the_background_pause_is_wrapped_by_a_store(self):
        """`data.store-wraps-app-endpoints`: Pause Background Work is reached through ActivityStore."""
        row = _rows()["PUT /api/activity/jobs/paused"]
        assert row.store is True
        assert row.gap is False

    def test_the_witness_table_is_gone(self):
        """Its ten entries all became redundant the day operation names were matched.

        A table of hand-added exceptions is how a broken measure survives: each entry looks
        like a small correction, and nobody asks why corrections keep being needed.
        """
        assert not hasattr(check_endpoint_coverage_matrix, "SWIFT_OPERATION_WITNESSES")


class TestProseIsNotACall:
    """Defect 2. A doc comment naming an endpoint is a claim, and claims are not evidence."""

    def test_a_doc_comment_naming_a_path_is_stripped(self):
        assert strip_swift_comments('/// Backed by `/api/links`.\nlet x = 1') == "let x = 1"

    def test_a_block_comment_is_stripped(self):
        assert "/api/links" not in strip_swift_comments('/* calls /api/links */\nlet x = 1')

    def test_a_trailing_comment_leaves_the_code_beside_it(self):
        """Dropping the tail would mean parsing string literals to find the comment's start."""
        assert "endpointData" in strip_swift_comments('endpointData(p) // see /api/x')

    def test_the_health_endpoint_is_reached_even_though_swift_only_names_it_in_prose(self):
        """The regression this pair guards: fixing 2 without fixing 1 turns a real call into a gap.

        `/api/health` appears in Swift only inside log messages and comments, and is called
        three times as `healthCheckApiHealthGet`. Comment-stripping alone reported it unreached.
        """
        rows = _rows()
        assert rows["GET /api/health"].store is True


class TestSourceNormalisationKeepsTheCode:
    """Defect 3. The OpenAPI template collapse eats Swift function bodies."""

    def test_normalize_text_destroys_a_single_statement_body(self):
        """Pinning the defect itself, so the reason normalize_source exists stays legible."""
        body = 'func f() -> Data { try await endpointData(path: "/api/kg/pykeen/reviews") }'
        assert normalize_text(body) == "func f() -> Data {}"

    def test_normalize_source_keeps_the_call_inside_that_body(self):
        body = 'func f() -> Data { try await endpointData(path: "/api/kg/pykeen/reviews") }'
        assert "/kg/pykeen/reviews" in normalize_source(body)

    def test_interpolation_still_normalises_to_the_openapi_shape(self):
        """The two sides have to meet: Swift `\\(id)` and OpenAPI `{document_id}` both become {}."""
        assert normalize_source('p("/api/documents/\\(id)/pages")').endswith(
            '/documents/{}/pages")'
        )
        assert normalize_path("/api/documents/{document_id}/pages") == "/documents/{}/pages"

    def test_the_pykeen_review_endpoints_are_reached(self):
        """Two functions call these; the brace collapse hid both."""
        rows = _rows()
        assert rows["GET /api/kg/pykeen/reviews"].store is True
        assert rows["POST /api/kg/pykeen/reviews"].store is True


class TestTheLookupIsWholeTokens:
    """How the two witnesses are tested, and why it is a set and not 742 regex scans.

    Per-endpoint regex over a 10 MB blob made this the guardrail suite's slowest script — it
    ran for over ten minutes without finishing while the backend suite was also running, and
    `verify_all.sh` globs every `scripts/check_*.py`. Extracting whole tokens once gives the
    identical verdict (236 gaps) in under a second, and removes the boundary question rather
    than answering it more carefully.
    """

    def test_paths_are_extracted_as_whole_string_literals(self):
        blob = 'get("/links") get("/links/types") get("/search?q={}")'
        paths = dialled_paths(blob)
        assert "/links" in paths
        assert "/links/types" in paths
        assert "/search" in paths, "a query string must not hide the path"

    def test_prose_contributes_no_paths(self):
        """"inline code/links" used to answer for POST /api/links."""
        assert dialled_paths("bold/italic/inline code/links)") == frozenset()

    def test_a_reassembled_component_array_is_emitted_quoted(self):
        """Unquoted it would be invisible to the literal reader, and the SSE streams would
        read as unreached — which is exactly what happened on the first attempt."""
        expanded = expand_swift_path_components('streamLines(pathComponents: ["activity", "stream"])')
        assert '"/activity/stream"' in expanded
        assert "/activity/stream" in dialled_paths(expanded)

    def test_an_operation_name_lookup_is_exact(self):
        names = source_identifiers("client.api.listClaimsForDocument(x)")
        assert "listClaimsForDocument" in names
        assert "listClaims" not in names, "a prefix must not answer for a longer method"


class TestAPathMatchHasBothEnds:
    """The boundary rule `path_is_dialled` still backs guards that scan text directly."""

    """Defect 4. `normalize_text` strips `/api/`, which makes short paths match everything."""

    def test_an_exact_dial_matches(self):
        assert path_is_dialled("/links", 'get("/links")')
        assert path_is_dialled("/links", "get('/links?limit=5')")

    def test_a_longer_sibling_does_not_match(self):
        assert not path_is_dialled("/links", 'get("/links/types")')

    def test_a_shorter_path_is_not_matched_by_the_longer_one_containing_it(self):
        """`/links` is a suffix of `/claims/{}/links`, and `}` is legal inside a path."""
        assert not path_is_dialled("/links", "Backed by `/claims/{}/links`.")
        assert path_is_dialled("/claims/{}/links", 'p("/claims/{}/links")')

    def test_prose_does_not_match(self):
        """"bold/italic/inline code/links" was reporting POST /api/links as wired."""
        assert not path_is_dialled("/links", "bold/italic/inline code/links)")


class TestStreamsDialTheirPathAsComponents:
    """A third witness shape: SSE cannot go through the generated client."""

    def test_a_component_array_is_reassembled(self):
        expanded = expand_swift_path_components('streamLines(pathComponents: ["activity", "stream"])')
        assert "/activity/stream" in expanded

    def test_a_non_string_array_is_left_alone(self):
        assert expand_swift_path_components("let x = [1, 2]") == "let x = [1, 2]"

    def test_the_activity_and_change_streams_are_reached(self):
        rows = _rows()
        assert rows["GET /api/activity/stream"].store is True
        assert rows["GET /api/changes/stream"].store is True


class TestTheCliAxisDoesNotDecideGaps:
    """It compares the schema with a file generated from the schema, so it cannot fail."""

    def test_a_gap_is_store_only(self):
        row = check_endpoint_coverage_matrix.Row(
            endpoint="GET /api/x", store=False, cli=True, handwritten_cli=False
        )
        assert row.gap is True
        reached = check_endpoint_coverage_matrix.Row(
            endpoint="GET /api/y", store=True, cli=False, handwritten_cli=False
        )
        assert reached.gap is False, "a missing CLI entry is not a wiring gap"

    def test_the_generated_surface_is_excluded_from_the_handwritten_sources(self):
        generated = check_endpoint_coverage_matrix.GENERATED_CLI_SURFACE
        assert generated in check_endpoint_coverage_matrix.CLI_SOURCES
        assert generated not in check_endpoint_coverage_matrix.HANDWRITTEN_CLI_SOURCES

    def test_the_two_figures_differ_by_an_order_of_magnitude(self):
        """If these ever converge, the generated surface stopped being the whole cli axis.

        738 of 742 satisfy the generated axis; 116 appear in hand-written CLI code. The gap
        between them is the reason the cli axis is reported and not counted.
        """
        rows = list(_rows().values())
        generated = sum(row.cli for row in rows)
        handwritten = sum(row.handwritten_cli for row in rows)
        assert generated > handwritten * 3


class TestTheBaselineSaysSomething:
    def test_no_reason_is_the_bare_measurement_restated(self):
        """376 of the old 443 entries read "store missing", which is the column, not a reason.

        An unauditable baseline is how 261 false gaps stayed seeded for weeks: nobody could
        tell a deliberate deferral from a measurement artefact by reading it.
        """
        reasons = [entry["why"] for entry in check_endpoint_coverage_matrix.KNOWN_GAPS.values()]
        assert "store missing" not in {reason.strip() for reason in reasons}

    def test_the_baseline_is_smaller_than_the_defective_one_it_replaced(self):
        assert len(check_endpoint_coverage_matrix.KNOWN_GAPS) < 443


class TestTheCatalogueWorkbookRouteHasAnHonestGap:
    def test_the_route_with_no_app_door_is_a_named_known_gap(self):
        reason = check_endpoint_coverage_matrix.KNOWN_GAPS["POST /api/export/catalogue-workbook"]["why"]
        assert "catalogue.export.app-doors" in reason
        assert "POST /api/export/catalogue-workbook" not in {
            endpoint for endpoint, row in _rows().items() if row.gap and endpoint not in check_endpoint_coverage_matrix.KNOWN_GAPS
        }


def _entry(cls: str, **fields) -> dict:
    """A complete ledger entry of class `cls`; pass a field as None to leave it out."""
    base = {"class": cls, "area": "models", "why": "a reason"}
    base.update({
        "app-todo": {"spec": "no spec", "surface": "Models window"},
        "not-for-app": {"user": "the CLI and MCP"},
        "remove": {"replaced_by": "nothing", "issue": 7300},
        "merge": {"target": "GET /api/models", "issue": "to-file"},
    }.get(cls, {}))
    base.update(fields)
    return {key: value for key, value in base.items() if value is not None}


class TestEveryLedgerEntryHasAClassAndItsFields:
    """Each operation the app does not call says WHY, in one of four classes (the ledger, #4212)."""

    def _failures(self, ledger: dict) -> list[str]:
        no_spec = sum(1 for entry in ledger.values() if isinstance(entry, dict) and entry.get("spec") == "no spec"
                      and entry.get("class") == "app-todo")
        return check_endpoint_coverage_matrix.ledger_failures(ledger, Path("/nonexistent"), no_spec_max=no_spec)

    def test_the_real_ledger_has_no_failures(self):
        guard = check_endpoint_coverage_matrix
        assert guard.ledger_failures(guard.KNOWN_GAPS, guard.ROOT, guard.NO_SPEC_MAX) == []

    def test_a_complete_entry_of_each_class_passes(self):
        ledger = {f"GET /api/{cls}": _entry(cls) for cls in ("app-todo", "not-for-app", "remove", "merge")}
        assert self._failures(ledger) == []

    def test_a_free_text_entry_fails(self):
        assert self._failures({"GET /api/x": "engine first, app later"}) == [
            "GET /api/x: the entry is not an object with a class"
        ]

    def test_an_entry_with_no_class_fails(self):
        assert self._failures({"GET /api/x": _entry("app-todo", **{"class": None})}) == [
            "GET /api/x: no class (one of app-todo, merge, not-for-app, remove)"
        ]

    def test_an_unknown_class_fails(self):
        assert self._failures({"GET /api/x": _entry("later")}) == [
            "GET /api/x: unknown class 'later' (one of app-todo, merge, not-for-app, remove)"
        ]

    def test_a_missing_or_empty_field_fails_for_every_class(self):
        cases = {
            "app-todo": ("area", "why", "spec", "surface"),
            "not-for-app": ("area", "why", "user"),
            "merge": ("area", "why", "target", "issue"),
            "remove": ("area", "why", "replaced_by", "issue"),
        }
        for cls, fields in cases.items():
            for field in fields:
                for missing in (None, ""):
                    assert self._failures({"GET /api/x": _entry(cls, **{field: missing})}) == [
                        f"GET /api/x: {cls} entry has no {field}"
                    ], (cls, field, missing)

    def test_an_app_reach_of_another_shape_fails(self):
        assert self._failures({"GET /api/x": _entry("not-for-app", app_reach="the app, somehow")}) == [
            "GET /api/x: app_reach 'the app, somehow' is neither action:<name> nor webview"
        ]

    def test_the_meta_entry_is_not_an_operation(self):
        assert "_meta" not in check_endpoint_coverage_matrix.KNOWN_GAPS

    def test_an_issue_is_a_number_or_the_pending_to_file(self):
        ledger = {
            "GET /api/a": _entry("remove", issue=7300),
            "GET /api/b": _entry("merge", issue="to-file"),
            "GET /api/c": _entry("remove", issue="#7300"),
            "GET /api/d": _entry("merge", issue=True),
        }
        assert self._failures(ledger) == [
            "GET /api/c: issue '#7300' is neither an issue number nor 'to-file'",
            "GET /api/d: issue True is neither an issue number nor 'to-file'",
        ]

    def test_an_app_todo_spec_must_be_a_file_under_the_root(self, tmp_path):
        (tmp_path / "docs").mkdir()
        (tmp_path / "docs" / "models.md").write_text("x", encoding="utf-8")
        ledger = {
            "GET /api/a": _entry("app-todo", spec="docs/models.md"),
            "GET /api/b": _entry("app-todo", spec="docs/gone.md"),
            "GET /api/c": _entry("not-for-app", spec="docs/gone.md"),
        }
        assert check_endpoint_coverage_matrix.ledger_failures(ledger, tmp_path, no_spec_max=0) == [
            "GET /api/b: app-todo spec docs/gone.md is not a file"
        ]

    def test_more_no_spec_app_todos_than_the_meta_bound_fail(self):
        ledger = {f"GET /api/{n}": _entry("app-todo") for n in range(3)}
        assert check_endpoint_coverage_matrix.ledger_failures(ledger, Path("/nonexistent"), no_spec_max=2) == [
            "3 app-todo entries say 'no spec'; _meta.no_spec_max allows 2 (name a spec)"
        ]

    def test_fewer_no_spec_app_todos_than_the_bound_ask_to_lower_it(self):
        ledger = {"GET /api/a": _entry("app-todo"), "GET /api/b": _entry("not-for-app", spec="no spec")}
        assert check_endpoint_coverage_matrix.ledger_failures(ledger, Path("/nonexistent"), no_spec_max=2) == [
            "1 app-todo entries say 'no spec'; lower _meta.no_spec_max from 2 to 1 (it may only fall)"
        ]


class TestAnActionTheAppInvokesReachesItsTypedRoute:
    """The second reach axis: a handler that invokes a registered action the app names is reached (#4212).

    The guard could not see `POST /api/actions/invoke`, so a typed route onto an action the app uses
    (segment merge, rights, Find the Documents accept) read as a gap.
    """

    def test_action_names_are_read_from_swift_code_and_not_from_comments_or_the_verb_tables(self, tmp_path):
        code = tmp_path / "SegmentStore.swift"
        code.write_text('// "hand.create" is next\nCall(action: "segment.merge", name: "Merge")\n', encoding="utf-8")
        table = tmp_path / "ActionVerbRows1.swift"
        table.write_text(
            "// Generated by scripts/check_sdef_current.py from the action registry (#5262). Do not edit.\n"
            'static let rows = ["grant rights": "rights.set"]\n',
            encoding="utf-8",
        )
        assert check_endpoint_coverage_matrix.swift_action_names([code, table]) == {"segment.merge"}

    def test_a_handler_maps_to_the_actions_it_invokes_through_the_registry(self, tmp_path):
        route = tmp_path / "members.py"
        route.write_text(
            "@router.put('/members')\n"
            "async def put_member(body, db=Depends(get_db)):\n"
            "    return registry.invoke(db, 'acl.set', body.model_dump(), ctx)\n"
            "def helper(db):\n"
            "    return other.invoke(db, 'not.this', {})\n",
            encoding="utf-8",
        )
        assert check_endpoint_coverage_matrix.handler_actions([route]) == {"put_member": {"acl.set"}}

    def test_an_operation_is_reached_when_its_handler_invokes_an_action_the_app_names(self):
        openapi = {"paths": {
            "/api/authz/members": {
                "put": {"operationId": "put_member_api_authz_members_put"},
                "delete": {"operationId": "delete_member_api_authz_members_delete"},
            },
            "/api/custom": {"post": {"operationId": "a_custom_operation_id"}},
        }}
        handlers = {"put_member": {"acl.set"}, "delete_member": {"acl.remove"}, "a_custom_operation_id": {"acl.set"}}
        assert check_endpoint_coverage_matrix.action_reached(openapi, handlers, {"acl.set"}) == {
            "PUT /api/authz/members"
        }

    def test_the_segment_merge_route_is_reached_through_its_action(self):
        assert "POST /api/segments/merge" in check_endpoint_coverage_matrix.action_reached_now()


class TestAnAppReachClaimIsChecked:
    """`app_reach: action:<name>` fails when the app stops naming the action (#4212)."""

    LEDGER = {
        "POST /api/hands": {"class": "not-for-app", "app_reach": "action:hand.*"},
        "POST /api/rights": {"class": "not-for-app", "app_reach": "action:rights.set|rights.withdraw"},
        "GET /api/view": {"class": "not-for-app", "app_reach": "webview"},
        "GET /api/cli": {"class": "not-for-app"},
    }

    def test_a_claim_whose_every_name_the_app_uses_is_confirmed(self):
        in_app = {"hand.attribute", "rights.set", "rights.withdraw"}
        assert check_endpoint_coverage_matrix.app_reach_failures(self.LEDGER, in_app) == []

    def test_a_claim_with_a_name_the_app_no_longer_uses_fails(self):
        assert check_endpoint_coverage_matrix.app_reach_failures(self.LEDGER, {"hand.attribute", "rights.set"}) == [
            "POST /api/rights: app_reach names rights.withdraw, which no Swift code invokes"
        ]

    def test_the_real_ledger_claims_are_all_confirmed(self):
        guard = check_endpoint_coverage_matrix
        assert guard.app_reach_failures(guard.KNOWN_GAPS, guard.actions_in_app()) == []


def _run_main(monkeypatch, capsys, ledger: dict, gaps: list[str], *args: str) -> tuple[int, str]:
    """main() over a fake scan whose store gaps are `gaps`, with `ledger` as the ledger."""
    guard = check_endpoint_coverage_matrix
    import report_engine_ux_coverage

    rows = [guard.Row(endpoint, store=False, cli=True, handwritten_cli=False) for endpoint in gaps]
    rows.append(guard.Row("GET /api/reached", store=True, cli=True, handwritten_cli=False))
    monkeypatch.setattr(guard, "scan", lambda: rows)
    monkeypatch.setattr(guard, "require_scan_floor", lambda *a, **k: None)
    monkeypatch.setattr(guard, "action_reached_now", lambda: set())
    monkeypatch.setattr(guard, "actions_in_app", lambda: set())
    monkeypatch.setattr(guard, "load_openapi", lambda: (None, {}))
    monkeypatch.setattr(report_engine_ux_coverage, "unnamed_operations", lambda root, openapi: [])
    monkeypatch.setattr(guard, "SPEC_UNNAMED_BASELINE", set())
    monkeypatch.setattr(guard, "KNOWN_GAPS", ledger)
    monkeypatch.setattr(guard, "NO_SPEC_MAX", 0)
    monkeypatch.setattr(sys, "argv", ["check_endpoint_coverage_matrix.py", *args])
    code = guard.main()
    return code, capsys.readouterr().out


class TestAStaleEntryFails:
    """An entry whose operation the app reaches now, or that is gone, fails until it is removed (#4212)."""

    def test_a_ledger_that_matches_the_gaps_passes(self, monkeypatch, capsys):
        ledger = {"GET /api/a": _entry("not-for-app")}
        assert _run_main(monkeypatch, capsys, ledger, ["GET /api/a"])[0] == 0

    def test_an_entry_for_a_reached_operation_fails(self, monkeypatch, capsys):
        ledger = {"GET /api/a": _entry("not-for-app"), "GET /api/reached": _entry("not-for-app")}
        code, out = _run_main(monkeypatch, capsys, ledger, ["GET /api/a"])
        assert code == 1
        assert "1 KNOWN_GAPS entries are now clean; remove them:\n      GET /api/reached" in out

    def test_an_entry_for_a_gone_operation_fails(self, monkeypatch, capsys):
        ledger = {"GET /api/a": _entry("not-for-app"), "DELETE /api/gone": _entry("remove")}
        assert _run_main(monkeypatch, capsys, ledger, ["GET /api/a"])[0] == 1


class TestTheOutputSaysWhyByClassAndArea:
    """The default output counts the classes and tabulates them by area; --todo lists the app's work (#4212)."""

    LEDGER = {
        "GET /api/a": _entry("app-todo", area="models", spec="docs/x.md", surface="Models window"),
        "GET /api/b": _entry("app-todo", area="sources", surface="Sources sidebar"),
        "GET /api/c": _entry("remove", area="models"),
        "GET /api/d": _entry("not-for-app", area="sources"),
    }

    def test_the_class_table_counts_each_class_and_each_area(self):
        assert check_endpoint_coverage_matrix.class_table(self.LEDGER) == [
            "  app-todo: 2, merge: 0, not-for-app: 1, remove: 1",
            "  area        app-todo        merge  not-for-app       remove",
            "  models             1            0            0            1",
            "  sources            1            0            1            0",
        ]

    def test_the_default_output_prints_the_table(self, monkeypatch, capsys):
        code, out = _run_main(monkeypatch, capsys, self.LEDGER, list(self.LEDGER))
        assert "why the app does not call them (4 shown):\n  app-todo: 2, merge: 0, not-for-app: 1, remove: 1" in out

    def test_class_and_area_filter_the_table(self, monkeypatch, capsys):
        out = _run_main(monkeypatch, capsys, self.LEDGER, list(self.LEDGER), "--area", "sources")[1]
        assert "(2 shown):\n  app-todo: 1, merge: 0, not-for-app: 1, remove: 0" in out
        out = _run_main(monkeypatch, capsys, self.LEDGER, list(self.LEDGER), "--class", "remove")[1]
        assert "(1 shown):\n  app-todo: 0, merge: 0, not-for-app: 0, remove: 1" in out

    def test_todo_lists_the_app_todos_by_surface_with_their_spec(self, monkeypatch, capsys):
        code, out = _run_main(monkeypatch, capsys, self.LEDGER, list(self.LEDGER), "--todo")
        assert code == 0
        assert out == (
            "App-todo endpoints by surface (2):\n\n"
            "  Models window\n    GET /api/a  (docs/x.md)\n"
            "  Sources sidebar\n    GET /api/b  (no spec)\n"
        )


def test_a_swift_file_in_the_core_package_is_scanned():
    """A route called only from `fichero-core` must stay in view once a store moves there (#8071)."""
    core = Path(__file__).resolve().parents[4] / "fichero" / "fichero-core" / "Sources"
    core_files = sorted(scan_rglob(core, "ModelsCatalogStore.swift"))
    assert core_files and all(path in set(check_endpoint_coverage_matrix.SWIFT_SOURCES) for path in core_files)
