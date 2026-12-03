"""`audit.wrapping-a-route-preserves-its-openapi-surface` (#4846).

Wrapping a bare route so it calls `registry.invoke` must leave the OpenAPI document byte-identical. Three
traps change it: a new `Depends(action_context)` adds header parameters, a docstring added to an undocumented
route becomes its description, and a removed docstring deletes the description. `assert_openapi_unchanged`
is the reusable before/after assertion; the cases below show it passes the right wrapping and names each trap.
"""

from __future__ import annotations

import json

from fastapi import Depends, FastAPI, Header, Request
import pytest

from fichero_server.api.auth import action_context
from fichero_server.actions.registry import ActionContext


def openapi_unchanged_or_diff(before: FastAPI, after: FastAPI) -> str | None:
    """None when both apps serve the same OpenAPI document, else a line naming what differs."""
    a = json.dumps(before.openapi(), sort_keys=True, indent=1).splitlines()
    b = json.dumps(after.openapi(), sort_keys=True, indent=1).splitlines()
    if a == b:
        return None
    return "\n".join(line for line in (set(a) ^ set(b)))


def assert_openapi_unchanged(before: FastAPI, after: FastAPI) -> None:
    diff = openapi_unchanged_or_diff(before, after)
    assert diff is None, f"wrapping the route changed the OpenAPI document:\n{diff}"


def _app(handler) -> FastAPI:
    app = FastAPI()
    # The real wrap keeps the route function's name; pin the name-derived fields so only the wrapping differs.
    app.post("/api/things", operation_id="make_thing", summary="Make thing")(handler)
    return app


async def _bare(x_fichero_library_path: str | None = Header(default=None),
                x_fichero_origin_window: str | None = Header(default=None, alias="X-Fichero-Origin-Window")):
    """Make a thing."""
    return {}


async def _bare_undocumented(x_fichero_library_path: str | None = Header(default=None)):
    return {}


def test_wrapping_with_the_declared_params_and_the_same_docstring_keeps_the_schema():
    async def wrapped(x_fichero_library_path: str | None = Header(default=None),
                      x_fichero_origin_window: str | None = Header(default=None, alias="X-Fichero-Origin-Window")):
        """Make a thing."""
        ctx = ActionContext(actor="ui", library_path=x_fichero_library_path, origin_window=x_fichero_origin_window)
        return {"actor": ctx.actor}

    assert_openapi_unchanged(_app(_bare), _app(wrapped))


def test_a_new_depends_action_context_is_caught_as_new_header_parameters():
    async def wrapped(request: Request, ctx: ActionContext = Depends(action_context)):
        """Make a thing."""
        return {}

    diff = openapi_unchanged_or_diff(_app(_bare), _app(wrapped))
    assert diff is not None and "X-Fichero-Client" in diff


def test_a_docstring_added_to_an_undocumented_route_is_caught():
    async def wrapped(x_fichero_library_path: str | None = Header(default=None)):
        """Wraps the action."""
        return {}

    diff = openapi_unchanged_or_diff(_app(_bare_undocumented), _app(wrapped))
    assert diff is not None and "Wraps the action." in diff


def test_a_removed_original_docstring_is_caught():
    async def wrapped(x_fichero_library_path: str | None = Header(default=None),
                      x_fichero_origin_window: str | None = Header(default=None, alias="X-Fichero-Origin-Window")):
        return {}

    diff = openapi_unchanged_or_diff(_app(_bare), _app(wrapped))
    assert diff is not None and "Make a thing." in diff


def test_the_assertion_raises_on_a_diff():
    async def wrapped(x_fichero_library_path: str | None = Header(default=None)):
        """Wraps the action."""
        return {}

    with pytest.raises(AssertionError, match="changed the OpenAPI document"):
        assert_openapi_unchanged(_app(_bare_undocumented), _app(wrapped))
