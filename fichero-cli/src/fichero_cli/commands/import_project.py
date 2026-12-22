"""`fichero import-project`: merge a cluster run's output into a library (#1651)."""
from __future__ import annotations

from pathlib import Path

import typer

from fichero_cli.client import FicheroClient


def import_project_command(
    ctx: typer.Context,
    source: Path = typer.Argument(
        ..., help="A cluster project folder, its out/library.duckdb, or an IIIF + W3C folder."
    ),
    library: Path = typer.Option(..., "--library", help="The Fichero library to merge into."),
    project: str = typer.Option(None, "--project", help="Name stamped on each row (default: the project folder's name)."),
    model: str = typer.Option(
        None, "--model", help="Model stamped on each row (default: `model` in the project's model.json)."
    ),
) -> None:
    """Merge a cluster run's output (DuckDB or IIIF + W3C) into a library; a second run adds nothing."""
    from fichero_server.importers.project_merge import import_project_via_http

    try:
        with FicheroClient(
            base_url=ctx.obj["base_url"], library_path=str(library), token=ctx.obj["token"]
        ) as client:
            summary = import_project_via_http(
                source=source, library_path=library, client=client, project=project, model=model
            )
    except Exception as exc:
        typer.secho(f"Project import failed: {exc}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from exc
    for key, value in summary.to_dict().items():
        if isinstance(value, (int, str)):
            typer.echo(f"{key}: {value}")
