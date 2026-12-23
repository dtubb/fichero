"""`fichero recipes start-project`: the `--steps` names it refuses when they are not steps of the recipe (#8472)."""

from __future__ import annotations

import functools
from typing import Any, Callable

import typer

from fichero_cli import FicheroError
from fichero_cli.openapi_surface_generated import _list_values


def refuse_unknown_steps(root: typer.Typer, get_client: Callable[[Any], Any], report_error: Callable[[Any, FicheroError], None]) -> None:
    """Wrap the generated `recipes start-project` command: every `--steps` name must be a step of the project's recipe.
    An unknown one stops the run before it starts, and the valid names are listed."""
    group = next(g.typer_instance for g in root.registered_groups if g.name == "recipes")
    command = next(c for c in group.registered_commands if c.name == "start-project")
    generated = command.callback

    @functools.wraps(generated)  # typer reads the option list from the signature this keeps
    def checked(**kwargs: Any) -> None:
        ctx = kwargs["ctx"]
        wanted = _list_values(kwargs.get("steps")) or []
        if wanted:
            try:
                with get_client(ctx) as client:
                    recipe = client.request("GET", "/api/recipes/project")
            except FicheroError as exc:
                report_error(ctx, exc)
                raise typer.Exit(code=1) from exc
            known = [s.get("id") for s in (recipe or {}).get("steps") or [] if isinstance(s, dict)]
            unknown = [s for s in wanted if s not in known]
            if unknown:
                typer.secho(
                    f"Unknown step{'s' if len(unknown) > 1 else ''}: {', '.join(unknown)}. "
                    f"The steps of this project's recipe are: {', '.join(known) or '(none)'}.",
                    fg=typer.colors.RED,
                    err=True,
                )
                raise typer.Exit(code=2)
        return generated(**kwargs)

    command.callback = checked
