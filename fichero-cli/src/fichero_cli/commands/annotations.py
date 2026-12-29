"""The `fichero annotations` verbs that are not generated from the OpenAPI file (#8405)."""
from __future__ import annotations

import json
from pathlib import Path

import typer

from fichero_cli.client import FicheroError

annotations_app = typer.Typer(
    help="List, create, update, delete and export marks (highlights, notes).", no_args_is_help=True
)


@annotations_app.command("update", help="Change a mark's text, colour, tags or rating (PATCH /api/annotations/{id}).")
def annotations_update(
    ctx: typer.Context,
    annotation_id: str = typer.Argument(..., help="The mark's id."),
    text: str | None = typer.Option(None, "--text", help="New body."),
    color: str | None = typer.Option(None, "--color", help="New hex colour, e.g. #FFD60A."),
    tags: list[str] | None = typer.Option(None, "--tags", help="Replace the tags (repeat the flag)."),
    rating: int | None = typer.Option(None, "--rating", min=1, max=5, help="New rating, 1 to 5."),
) -> None:
    from fichero_cli import __main__ as cli

    body = {k: v for k, v in {"text": text, "color": color, "tags": tags, "rating": rating}.items() if v is not None}
    if not body:
        raise typer.BadParameter("name at least one of --text, --color, --tags, --rating")
    cli._invoke(ctx, lambda c: c.request("PATCH", f"/api/annotations/{annotation_id}", json=body))


@annotations_app.command("export", help="Export a document's marks as a W3C Web Annotation page (JSON-LD).")
def annotations_export(
    ctx: typer.Context,
    doc_id: str = typer.Argument(..., help="The document or page id."),
    output: str | None = typer.Option(None, "--output", "-o", help="Write to this file; default: print."),
) -> None:
    from fichero_cli import __main__ as cli

    try:
        with cli._client(ctx) as client:
            page = client.request("GET", f"/api/documents/{doc_id}/annotations.jsonld")
    except FicheroError as exc:
        cli._report_fichero_error(ctx, exc)
    text = json.dumps(page, indent=2, ensure_ascii=False)
    if output:
        target = Path(output).expanduser()
        target.write_text(text + "\n", encoding="utf-8")
        typer.echo(f"wrote {target}")
    else:
        typer.echo(text)
