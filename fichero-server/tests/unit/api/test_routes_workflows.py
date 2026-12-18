"""Tests for workflow route endpoints.

Workflows are LangGraph node-graphs persisted to the library database.
Routes handle CRUD plus tool/node discovery for the visual node editor.
Tests use real in-memory DB fixtures; no LLM or graph execution.
"""

import pytest
from unittest.mock import patch

from fichero_server.models import Workflow
from fichero_server.api.routes.workflow.workflows import create_workflow_impl
from fichero_server.workflows.types import EdgeDef, NodeDef, WorkflowDef


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _workflow_payload(name: str = "Test Workflow") -> dict:
    """Minimal valid WorkflowDef payload."""
    return {
        "name": name,
        "description": "A test workflow",
        "nodes": [],
        "edges": [],
    }


def _make_workflow(db, name: str = "Test Workflow", **kwargs) -> Workflow:
    wf = Workflow(
        name=name,
        description="A test workflow",
        format="nodes",
        steps=[],
        **kwargs,
    )
    db.save(wf)
    return wf


# ---------------------------------------------------------------------------
# GET /api/workflows — list
# ---------------------------------------------------------------------------


class TestListWorkflows:
    def test_route_map_edge_survives_database_round_trip(self, client, db):
        definition = WorkflowDef(
            name="Routed",
            nodes=[NodeDef(id="classify", tool="classify"), NodeDef(id="transcribe", tool="transcribe")],
            edges=[EdgeDef(
                id="edge-route", source="classify", target="",
                route_key="$.nodes.classify.script_type", route_map={"typescript": "transcribe"},
            )],
        )
        workflow = create_workflow_impl(db, definition)

        response = client.get("/api/workflows")

        assert response.status_code == 200
        routed = next(item for item in response.json()["items"] if item["id"] == workflow.id)
        assert routed["edges"][0]["route_key"] == "$.nodes.classify.script_type"
        assert routed["edges"][0]["route_map"] == {"typescript": "transcribe"}

    def test_empty_list(self, client):
        r = client.get("/api/workflows")
        assert r.status_code == 200
        assert r.json()["items"] == []

    def test_returns_saved_workflows(self, client, db):
        _make_workflow(db, "Workflow A")
        _make_workflow(db, "Workflow B")
        r = client.get("/api/workflows")
        assert r.status_code == 200
        assert len(r.json()["items"]) == 2
        assert all("format" in item for item in r.json()["items"])

    def test_unfiltered_list_includes_non_root_folder_paths(self, client, db):
        # Regression for #723: list endpoint must return workflows in any
        # folder when caller omits folder_path. Pre-fix it filtered to "/"
        # by default, hiding default templates seeded under /Transcribe and
        # /Catalogue.
        root = Workflow(name="Root", format="nodes", steps=[], folder_path="/")
        catalogue = Workflow(
            name="Catalogue", format="nodes", steps=[], folder_path="/Catalogue"
        )
        db.save(root)
        db.save(catalogue)
        r = client.get("/api/workflows")
        assert r.status_code == 200
        names = {w["name"] for w in r.json()["items"]}
        assert {"Root", "Catalogue"} <= names

    def test_explicit_folder_path_still_filters(self, client, db):
        db.save(Workflow(name="Root", format="nodes", steps=[], folder_path="/"))
        db.save(
            Workflow(name="Cat", format="nodes", steps=[], folder_path="/Catalogue")
        )
        r = client.get("/api/workflows", params={"folder_path": "/Catalogue"})
        assert r.status_code == 200
        names = {w["name"] for w in r.json()["items"]}
        assert names == {"Cat"}

    def test_list_uses_database_workflow_reader_for_folder_filter(self, client, db, monkeypatch):
        db.save(Workflow(name="Root", format="nodes", steps=[], folder_path="/"))
        catalogue = Workflow(name="Cat", format="nodes", steps=[], folder_path="/Catalogue")
        db.save(catalogue)
        calls = []
        real_workflow_rows_for_list = db.workflow_rows_for_list

        def recording_workflow_rows_for_list(folder_path=None):
            calls.append(folder_path)
            return real_workflow_rows_for_list(folder_path)

        monkeypatch.setattr(db, "workflow_rows_for_list", recording_workflow_rows_for_list)

        response = client.get("/api/workflows", params={"folder_path": "/Catalogue"})

        assert response.status_code == 200
        assert [item["id"] for item in response.json()["items"]] == [catalogue.id]
        assert calls == ["/Catalogue"]

    def test_list_marks_system_preset_untested_unless_config_opted_in(self, client, db):
        _make_workflow(
            db,
            "Shipped Preset",
            is_system=True,
            config={"preset_version": 2},
        )
        _make_workflow(
            db,
            "Trusted Preset",
            is_system=True,
            config={"tested": True},
        )
        _make_workflow(db, "User Workflow", is_system=False, config={"tested": True})

        response = client.get("/api/workflows")

        assert response.status_code == 200
        by_name = {item["name"]: item for item in response.json()["items"]}
        assert by_name["Shipped Preset"]["untested"] is True
        assert by_name["Trusted Preset"]["untested"] is False
        assert by_name["User Workflow"]["untested"] is False

    def test_list_marks_sub_workflow_components_not_directly_runnable(self, client, db):
        _make_workflow(
            db,
            "Internal Child",
            is_system=True,
            config={"input_contract": [{"id": "files", "required": True}]},
        )
        _make_workflow(db, "Direct Workflow", is_system=True, config={})

        response = client.get("/api/workflows")

        assert response.status_code == 200
        by_name = {item["name"]: item for item in response.json()["items"]}
        assert by_name["Internal Child"]["direct_runnable"] is False
        assert by_name["Direct Workflow"]["direct_runnable"] is True

    def test_list_reports_vision_need_that_lives_only_in_a_child(self, client, db):
        """#3804: the parent has no vision node of its own — its whole model
        requirement is inside the component it delegates to. The app derived
        this from the parent's node list and answered "no", which is how a run
        that cannot start without vision was offered as if it could."""
        child = _make_workflow(
            db,
            "Vision Component",
            is_system=True,
            config={"internal": True},
            nodes=[{"id": "vision", "tool": "transcribe"}],
        )
        _make_workflow(
            db,
            "Delegating Parent",
            is_system=True,
            nodes=[
                {
                    "id": "delegate",
                    "tool": "sub_workflow",
                    "config": {
                        "workflow_ref": child.id,
                        "input_contract": [{"id": "files", "data_type": "files"}],
                        "output_contract": [],
                    },
                }
            ],
        )
        _make_workflow(
            db,
            "Text Only",
            is_system=True,
            nodes=[{"id": "text", "tool": "summarize_file"}],
        )

        response = client.get("/api/workflows")

        assert response.status_code == 200
        by_name = {item["name"]: item for item in response.json()["items"]}
        assert by_name["Delegating Parent"]["requires_vision"] is True
        assert by_name["Vision Component"]["requires_vision"] is True
        assert by_name["Text Only"]["requires_vision"] is False

    def test_list_marks_internal_flagged_presets_not_directly_runnable(self, client, db):
        """#4324: config.internal excludes a component from Run menus by flag,
        regardless of folder placement or whether it declares a contract."""
        _make_workflow(
            db,
            "Flagged Component",
            is_system=True,
            config={"internal": True},
        )
        _make_workflow(db, "Plain Preset", is_system=True, config={})

        response = client.get("/api/workflows")

        assert response.status_code == 200
        by_name = {item["name"]: item for item in response.json()["items"]}
        assert by_name["Flagged Component"]["direct_runnable"] is False
        assert by_name["Plain Preset"]["direct_runnable"] is True
class TestCreateWorkflow:
    def test_create_workflow(self, client):
        r = client.post("/api/workflows", json=_workflow_payload("My Workflow"))
        assert r.status_code == 200
        data = r.json()
        assert data["name"] == "My Workflow"
        assert "id" in data
        assert data["format"] == "nodes"

    def test_create_with_empty_nodes(self, client):
        r = client.post("/api/workflows", json=_workflow_payload())
        assert r.status_code == 200
        assert r.json()["nodes"] == []
        assert r.json()["edges"] == []

    def test_create_response_never_flags_user_workflow_untested(self, client):
        response = client.post("/api/workflows", json=_workflow_payload("User Flow"))

        assert response.status_code == 200
        assert response.json()["untested"] is False


# ---------------------------------------------------------------------------
# GET /api/workflows/{workflow_id}
# ---------------------------------------------------------------------------


class TestGetWorkflow:
    def test_get_existing(self, client, db):
        wf = _make_workflow(db)
        r = client.get(f"/api/workflows/{wf.id}")
        assert r.status_code == 200
        assert r.json()["id"] == wf.id

    def test_get_missing_returns_404(self, client):
        r = client.get("/api/workflows/no-such-workflow")
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# PATCH /api/workflows/{workflow_id}
# ---------------------------------------------------------------------------


class TestPatchWorkflow:
    def test_rename_workflow(self, client, db):
        wf = _make_workflow(db, "Old Name")
        r = client.patch(f"/api/workflows/{wf.id}", json={"name": "New Name"})
        assert r.status_code == 200
        assert r.json()["name"] == "New Name"

    def test_move_to_folder(self, client, db):
        wf = _make_workflow(db)
        r = client.patch(f"/api/workflows/{wf.id}", json={"folder_path": "/my-folder"})
        assert r.status_code == 200
        assert r.json()["folder_path"] == "/my-folder"

    def test_updates_format(self, client, db):
        wf = _make_workflow(db)
        r = client.patch(f"/api/workflows/{wf.id}", json={"format": "table"})
        assert r.status_code == 200
        assert r.json()["format"] == "table"

    def test_patch_missing_returns_404(self, client):
        r = client.patch("/api/workflows/no-such-id", json={"name": "X"})
        assert r.status_code == 404


class TestUpdateWorkflow:
    def test_put_updates_without_stdout_debug_prints(self, client, db):
        wf = Workflow(
            name="Old Workflow",
            description="Before",
            format="nodes",
            nodes=[{"id": "source", "tool": "files"}],
            edges=[],
            steps=[],
        )
        db.save(wf)

        payload = {
            "id": wf.id,
            "name": "Updated Workflow",
            "description": "After",
            "format": "nodes",
            "nodes": [{"id": "source", "tool": "files"}],
            "edges": [],
        }

        with patch("builtins.print") as print_spy:
            r = client.put(f"/api/workflows/{wf.id}", json=payload)

        assert r.status_code == 200
        assert r.json()["name"] == "Updated Workflow"
        print_spy.assert_not_called()

    def test_put_on_system_workflow_returns_403_with_typed_detail(self, client, db):
        """Locked Default Workflows refuse in-place edits with a clear 403.

        #4514: the editor auto-saved a selected read-only system preset and
        surfaced the refusal as "Unexpected response from server". The
        SERVER half is correct — is_system rows are read-only by design —
        and this pins the contract the client maps to its typed message:
        status 403 plus a detail that names the duplicate-to-edit path.
        """
        wf = _make_workflow(db, "Split Chapters", is_system=True)

        payload = {
            "id": wf.id,
            "name": "Hacked Name",
            "description": "should not land",
            "format": "nodes",
            "nodes": [],
            "edges": [],
        }
        r = client.put(f"/api/workflows/{wf.id}", json=payload)

        assert r.status_code == 403
        assert "read-only" in r.json()["detail"]
        assert "duplicate" in r.json()["detail"]
        # And the row is untouched.
        assert client.get(f"/api/workflows/{wf.id}").json()["name"] == "Split Chapters"

    def test_patch_on_system_workflow_returns_403(self, client, db):
        wf = _make_workflow(db, "Split Chapters", is_system=True)
        r = client.patch(f"/api/workflows/{wf.id}", json={"name": "Renamed"})
        assert r.status_code == 403
        assert "read-only" in r.json()["detail"]


# ---------------------------------------------------------------------------
# DELETE /api/workflows/{workflow_id}
# ---------------------------------------------------------------------------


class TestDeleteWorkflow:
    def test_delete_removes_workflow(self, client, db):
        wf = _make_workflow(db)
        r = client.delete(f"/api/workflows/{wf.id}")
        assert r.status_code == 200
        r2 = client.get(f"/api/workflows/{wf.id}")
        assert r2.status_code == 404

    def test_delete_missing_returns_404(self, client):
        r = client.delete("/api/workflows/no-such-id")
        assert r.status_code == 404

    def test_delete_on_system_workflow_returns_403(self, client, db):
        wf = _make_workflow(db, "Split Chapters", is_system=True)
        r = client.delete(f"/api/workflows/{wf.id}")
        assert r.status_code == 403
        assert "read-only" in r.json()["detail"]
        assert client.get(f"/api/workflows/{wf.id}").status_code == 200


# ---------------------------------------------------------------------------
# POST /api/workflows/{workflow_id}/duplicate
# ---------------------------------------------------------------------------


class TestDuplicateWorkflow:
    def test_duplicate_creates_copy(self, client, db):
        wf = _make_workflow(db, "Original")
        r = client.post(f"/api/workflows/{wf.id}/duplicate")
        assert r.status_code == 200
        copy = r.json()
        assert copy["id"] != wf.id
        assert "Copy" in copy["name"]

    def test_duplicate_preserves_metadata_but_drops_is_system(self, client, db):
        """#11 Phase 1: a duplicate is always a personal, editable, writable
        copy — is_system (and therefore the folded-document mirror's
        read_only/scope=global) never carries over to a duplicate, even of a
        locked default preset. Everything else about the preset (template
        flag, tags, config) still copies across."""
        wf = _make_workflow(
            db,
            "Preset",
            is_system=True,
            is_template=True,
            tags=["preset"],
            config={"preset_version": 3},
        )

        response = client.post(f"/api/workflows/{wf.id}/duplicate")

        assert response.status_code == 200
        payload = response.json()
        # untested is `is_system and not config.tested` (_workflow_untested)
        # — since the duplicate drops is_system, it's no longer flagged as
        # an unreviewed shipped preset; it's the user's own copy now.
        assert payload["untested"] is False

        duplicate = db.get(Workflow, payload["id"])
        assert duplicate is not None
        assert duplicate.is_system is False
        assert duplicate.is_template is True
        assert duplicate.tags == ["preset"]
        assert duplicate.config == {"preset_version": 3}

    def test_duplicate_missing_returns_404(self, client):
        r = client.post("/api/workflows/no-such-id/duplicate")
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# GET /api/workflows/{workflow_id}/export
# ---------------------------------------------------------------------------


class TestExportWorkflow:
    def test_export_returns_workflow_data(self, client, db):
        wf = _make_workflow(db, "Export Me")
        r = client.get(f"/api/workflows/{wf.id}/export")
        assert r.status_code == 200
        data = r.json()
        assert data["name"] == "Export Me"
        assert "nodes" in data
        assert "edges" in data

    def test_export_missing_returns_404(self, client):
        r = client.get("/api/workflows/no-such-id/export")
        assert r.status_code == 404


class TestImportWorkflow:
    def test_import_workflow_success(self, client):
        r = client.post(
            "/api/workflows/import",
            params={
                "name": "Imported",
                "description": "Imported from JSON",
            },
            json={
                "name": "Original Name",
                "nodes": [],
                "edges": [],
            },
        )
        assert r.status_code == 200
        data = r.json()
        assert data["name"] == "Imported"
        assert data["description"] == "Imported from JSON"
        assert data["format"] == "nodes"
        assert data["nodes"] == []
        assert data["edges"] == []

    def test_import_response_never_flags_user_workflow_untested(self, client):
        response = client.post(
            "/api/workflows/import",
            json={
                "name": "Imported Name",
                "nodes": [],
                "edges": [],
            },
        )

        assert response.status_code == 200
        assert response.json()["untested"] is False

    def test_import_missing_nodes_or_edges_returns_400(self, client):
        r = client.post(
            "/api/workflows/import",
            json={"name": "Bad Import", "nodes": []},
        )
        assert r.status_code == 400
        assert "missing nodes or edges" in r.json()["detail"]

    def test_import_rejects_malformed_node_payload(self, client):
        r = client.post(
            "/api/workflows/import",
            json={
                "name": "Bad Import",
                "nodes": [{"id": "n1", "tool": "files", "input_mappings": "nope"}],
                "edges": [],
            },
        )
        assert r.status_code == 400
        assert "node[0] failed validation" in r.json()["detail"]

    def test_list_skips_preexisting_poisoned_workflow_row(self, client, db, caplog):
        good = Workflow(
            name="Good Workflow",
            description="",
            format="nodes",
            nodes=[],
            edges=[],
            steps=[],
            sort_order=0,
        )
        bad = Workflow.model_construct(
            name="Poisoned Workflow",
            description="",
            format="nodes",
            nodes=[{"id": "n1", "tool": "files", "input_mappings": "nope"}],
            edges=[],
            steps=[],
            sort_order=1,
        )
        db.save(good)
        db.save(bad)

        with caplog.at_level("WARNING"):
            r = client.get("/api/workflows")

        assert r.status_code == 200
        data = r.json()
        assert data["count"] == 1
        assert [item["name"] for item in data["items"]] == ["Good Workflow"]
        assert "Skipping invalid workflow" in caplog.text


class TestEstimateWorkflowCost:
    def test_estimate_cost_uses_workflow_model_pricing(self, client, db, monkeypatch):
        wf = Workflow(
            name="Costed Workflow",
            description="",
            format="nodes",
            steps=[],
            provider="openai",
            model="gpt-4o-mini",
        )
        db.save(wf)

        def _fake_cost(model_name: str):
            if "gpt-4o-mini" in model_name:
                return {
                    "input_cost_per_token": 1e-6,
                    "output_cost_per_token": 2e-6,
                }
            return None

        monkeypatch.setattr("fichero_server.api.routes.workflow.workflows.get_model_cost", _fake_cost)

        r = client.post(
            f"/api/workflows/{wf.id}/estimate-cost",
            json={
                "file_count": 3,
                "estimated_input_tokens_per_file": 1000,
                "estimated_output_tokens_per_file": 200,
            },
        )
        assert r.status_code == 200
        data = r.json()
        assert data["provider"] == "openai"
        assert data["model"] == "gpt-4o-mini"
        assert data["estimated_input_tokens"] == 3000
        assert data["estimated_output_tokens"] == 600
        assert data["pricing_available"] is True
        assert data["estimated_cost_usd"] == pytest.approx(0.0042, rel=1e-9)

    def test_estimate_cost_missing_workflow_returns_404(self, client):
        r = client.post(
            "/api/workflows/no-such-id/estimate-cost",
            json={"file_count": 2},
        )
        assert r.status_code == 404

    def test_estimate_cost_unknown_model_is_unpriced_never_zero_charge(
        self, client, db, monkeypatch
    ):
        """A price MISS reports pricing_available False — the client's cue to
        say "unpriced" — and NEVER surfaces as a priced US$0.00.

        Daniel screenshotted "est. ≤ US$0.00" for a real 90-image chain whose
        model was "claude-sonnet-latest": the vendored table keys concrete
        dated ids, a "latest" alias is not one, the lookup missed, and the miss
        rendered as free. The contract the bar depends on: a miss is unpriced,
        not zero.
        """
        wf = Workflow(
            name="Latest-alias Workflow",
            description="",
            format="nodes",
            steps=[],
            provider="anthropic",
            model="claude-sonnet-latest",
        )
        db.save(wf)
        # Not a $-tier alias, so resolution returns the pair unchanged …
        monkeypatch.setattr(
            "fichero_server.api.routes.workflow.workflows.resolve_model_alias",
            lambda p, m: (p, m),
        )
        # … and the registry has no key for a "latest" alias, so it misses.
        monkeypatch.setattr(
            "fichero_server.api.routes.workflow.workflows.get_model_cost",
            lambda *_: None,
        )

        r = client.post(
            f"/api/workflows/{wf.id}/estimate-cost",
            json={"file_count": 90},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["pricing_available"] is False
        # A miss carries no price: no figure at all, never a zero a caller can
        # read as a US$0.00 charge (the CLI printed $0.00 for a paid run, #5391).
        assert data["estimated_cost_usd"] is None
        assert data["input_cost_per_million"] == 0.0
        assert data["output_cost_per_million"] == 0.0

    def test_estimate_cost_prices_the_model_a_step_without_one_will_use(
        self, client, db, monkeypatch
    ):
        """#5391: Transcribe Manuscript names no model; the run falls to the library's vision
        default, but the estimate resolved nothing and reported $0.00 for a paid Gemini run. The
        estimate now asks the RUNNER's resolver what each AI step will call, so they agree."""
        from fichero_server.llm import LLMConfig

        wf = Workflow(name="Transcribe", description="", format="nodes", steps=[], provider="", model="",
                      nodes=[{"id": "t", "tool": "transcribe", "config": {}}], edges=[])
        db.save(wf)
        monkeypatch.setattr(
            "fichero_server.workflows.builder._resolve_node_llm_config",
            lambda node, base: LLMConfig(provider="openrouter", model="google/gemini-3-flash-preview"),
        )
        monkeypatch.setattr(
            "fichero_server.api.routes.workflow.workflows.get_model_cost",
            lambda name: {"input_cost_per_token": 1e-6, "output_cost_per_token": 2e-6} if "gemini" in name else None,
        )
        r = client.post(f"/api/workflows/{wf.id}/estimate-cost", json={
            "file_count": 49, "estimated_input_tokens_per_file": 1000, "estimated_output_tokens_per_file": 500})
        data = r.json()
        assert (data["provider"], data["model"]) == ("openrouter", "google/gemini-3-flash-preview")
        assert data["pricing_available"] is True and data["estimated_cost_usd"] > 0

    def test_estimate_cost_resolves_tier_alias_before_pricing(
        self, client, db, monkeypatch
    ):
        """A step carrying a tier alias ($small) is priced by resolving it to
        the concrete configured model FIRST — the same resolver R-11 and the
        runner walk — rather than looking "$small" up in a table that keys
        concrete ids only.
        """
        wf = Workflow(
            name="Tier-alias Workflow",
            description="",
            format="nodes",
            steps=[],
            provider="",
            model="",
        )
        db.save(wf)
        monkeypatch.setattr(
            "fichero_server.api.routes.workflow.workflows.resolve_model_alias",
            lambda p, m: ("openai", "gpt-4o-mini") if m == "$small" else (p, m),
        )
        monkeypatch.setattr(
            "fichero_server.api.routes.workflow.workflows.get_model_cost",
            lambda name: (
                {"input_cost_per_token": 1e-6, "output_cost_per_token": 2e-6}
                if "gpt-4o-mini" in name
                else None
            ),
        )

        r = client.post(
            f"/api/workflows/{wf.id}/estimate-cost",
            json={
                "file_count": 2,
                "provider": "openai",
                "model": "$small",
                "estimated_input_tokens_per_file": 1000,
                "estimated_output_tokens_per_file": 200,
            },
        )
        assert r.status_code == 200
        data = r.json()
        assert data["pricing_available"] is True
        # 2000 input tokens @ $1/M + 400 output tokens @ $2/M.
        assert data["estimated_cost_usd"] == pytest.approx(0.0028, rel=1e-9)

    def test_estimate_cost_expands_selection_to_resolved_page_count(
        self, client, db, monkeypatch
    ):
        """The estimate prices what the run will TOUCH, not what the client
        selected. A folder or PDF is one id but many units of work; the engine's
        scope resolver expands it, and that leaf count becomes file_count — so a
        90-page folder no longer prices as a single file (Daniel, 2026-09-05).
        """
        wf = Workflow(
            name="Folder Workflow",
            description="",
            format="nodes",
            steps=[],
            provider="openai",
            model="gpt-4o-mini",
        )
        db.save(wf)
        monkeypatch.setattr(
            "fichero_server.api.routes.workflow.workflows.get_model_cost",
            lambda name: (
                {"input_cost_per_token": 1e-6, "output_cost_per_token": 2e-6}
                if "gpt-4o-mini" in name
                else None
            ),
        )
        # The selection is one folder id; the resolver expands it to 90 pages.
        monkeypatch.setattr(
            "fichero_server.workflows.run_scope.resolve_run_scope",
            lambda _db, ids: {"resolved_count": 90, "resolved_ids": []},
        )

        r = client.post(
            f"/api/workflows/{wf.id}/estimate-cost",
            json={
                "file_count": 1,  # the client's naive count …
                "selected_doc_ids": ["folder-1"],  # … which the resolver overrides
                "estimated_input_tokens_per_file": 1000,
                "estimated_output_tokens_per_file": 200,
            },
        )
        assert r.status_code == 200
        data = r.json()
        # Priced over 90 pages, not 1: file_count and the token totals expanded.
        assert data["file_count"] == 90
        assert data["estimated_input_tokens"] == 90_000
        assert data["estimated_output_tokens"] == 18_000
        assert data["pricing_available"] is True

    def test_estimate_cost_unresolvable_selection_falls_back_to_file_count(
        self, client, db, monkeypatch
    ):
        """An id the library does not know resolves to nothing. Rather than
        price zero files, the estimate falls back to the client's file_count.
        """
        wf = Workflow(
            name="Fallback Workflow",
            description="",
            format="nodes",
            steps=[],
            provider="openai",
            model="gpt-4o-mini",
        )
        db.save(wf)
        monkeypatch.setattr(
            "fichero_server.api.routes.workflow.workflows.get_model_cost",
            lambda name: {"input_cost_per_token": 1e-6, "output_cost_per_token": 2e-6},
        )
        monkeypatch.setattr(
            "fichero_server.workflows.run_scope.resolve_run_scope",
            lambda _db, ids: {"resolved_count": 0, "resolved_ids": []},
        )

        r = client.post(
            f"/api/workflows/{wf.id}/estimate-cost",
            json={"file_count": 3, "selected_doc_ids": ["ghost-id"]},
        )
        assert r.status_code == 200
        assert r.json()["file_count"] == 3

    def test_estimate_cost_unconfigured_alias_is_unpriced_not_error(
        self, client, db, monkeypatch
    ):
        """An alias whose tier has no configured default cannot be priced. The
        resolver RAISES; pricing swallows it as "unpriced" rather than 500-ing
        a pre-flight estimate. Still never a priced zero.
        """
        wf = Workflow(
            name="Unconfigured-alias Workflow",
            description="",
            format="nodes",
            steps=[],
            provider="",
            model="",
        )
        db.save(wf)

        def _raise(_provider, _model):
            raise ValueError("no Default small model is configured")

        monkeypatch.setattr(
            "fichero_server.api.routes.workflow.workflows.resolve_model_alias",
            _raise,
        )

        r = client.post(
            f"/api/workflows/{wf.id}/estimate-cost",
            json={"file_count": 5, "provider": "anthropic", "model": "$small"},
        )
        assert r.status_code == 200
        assert r.json()["pricing_available"] is False


# ---------------------------------------------------------------------------
# GET /api/workflows/tools
# ---------------------------------------------------------------------------


class TestListWorkflowTools:
    def test_returns_tools_list(self, client):
        r = client.get("/api/workflows/tools")
        assert r.status_code == 200
        assert isinstance(r.json()["items"], list)

    def test_tools_list_exposes_tested_flag(self, client):
        response = client.get("/api/workflows/tools")

        assert response.status_code == 200
        by_name = {item["name"]: item for item in response.json()["items"]}
        assert by_name["transcribe"]["tested"] is True
        assert by_name["describe"]["tested"] is False

    def test_tools_grouped(self, client):
        r = client.get("/api/workflows/tools/grouped")
        assert r.status_code == 200
        data = r.json()
        assert "items" in data
        assert isinstance(data["items"], list)

    def test_grouped_tools_preserve_tested_flag(self, client):
        response = client.get("/api/workflows/tools/grouped")

        assert response.status_code == 200
        grouped = {
            tool["name"]: tool
            for group in response.json()["items"]
            for tool in group["tools"]
        }
        assert grouped["transcribe"]["tested"] is True
        assert grouped["describe"]["tested"] is False

    def test_get_single_tool_exposes_tested_flag(self, client):
        response = client.get("/api/workflows/tools/transcribe")

        assert response.status_code == 200
        assert response.json()["name"] == "transcribe"
        assert response.json()["tested"] is True

    def test_tools_answers_name_the_kind_of_model(self, client):
        """recipe-tools.card.kind-of-model: the answer names none, text, vision or speech, in both lists and per tool."""
        flat = {t["name"]: t for t in client.get("/api/workflows/tools").json()["items"]}
        grouped = {t["name"]: t for g in client.get("/api/workflows/tools/grouped").json()["items"] for t in g["tools"]}
        assert flat["audio_transcribe"]["model_kind"] == "speech"
        assert flat["ocr_cleanup"]["model_kind"] == "none"
        assert flat["clean_text"]["model_kind"] == "text"
        assert flat["describe"]["model_kind"] == "vision"
        assert grouped["audio_transcribe"]["model_kind"] == "speech"
        assert client.get("/api/workflows/tools/audio_transcribe").json()["model_kind"] == "speech"
        assert all(t["model_kind"] in {"none", "text", "vision", "speech"} for t in flat.values())
        assert all((t["model_kind"] == "none") == (not t["uses_llm"]) for t in flat.values())

    def test_get_single_tool_missing_returns_404(self, client):
        response = client.get("/api/workflows/tools/no-such-tool")

        assert response.status_code == 404
        assert "Tool not found" in response.json()["detail"]

    def test_create_node_from_tool(self, client, monkeypatch):
        calls: list[tuple] = []
        monkeypatch.setattr(
            "fichero_server.api.routes.workflow.workflows.emit_change",
            lambda *a, **k: calls.append((a, k)),
        )

        r = client.post(
            "/api/workflows/tools/transcribe/create-node",
            params={"position_x": 40, "position_y": 80},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["tool"] == "transcribe"
        assert data["position_x"] == 40
        assert data["position_y"] == 80
        assert isinstance(data["input_ports"], list)
        assert isinstance(data["output_ports"], list)
        assert calls == []

    def test_generate_tool_prompt(self, client):
        r = client.post(
            "/api/workflows/tools/rewrite/prompt",
            json={"config": {"style": "formal", "target_language": "French"}},
        )
        assert r.status_code == 200
        prompt = r.json()["prompt"]
        assert "formal, professional tone" in prompt
        assert "Write the output in French." in prompt


class TestWorkflowModes:
    def test_modes_endpoint_is_gone(self, client):
        # /modes served a hardcoded list of EDITOR display modes — a pure UI
        # concern; deleted in the 2026-07-27 endpoint cleanup.
        assert client.get("/api/workflows/modes").status_code == 404
