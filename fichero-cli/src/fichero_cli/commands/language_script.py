"""`fichero docs set-language-script` (#8460): set a document's language and/or script, by id, folder or name prefix."""
from __future__ import annotations

from typing import Any, Optional

import typer


def docs_set_language_script(
    ctx: typer.Context,
    language: Optional[str] = typer.Option(None, "--language", help="BCP 47 tag (e.g. it) or language name."),
    script: Optional[str] = typer.Option(None, "--script", help="ISO 15924 code (e.g. Latn) or script name."),
    ids: Optional[str] = typer.Option(None, "--ids", help="Comma-separated document ids."),
    folder: Optional[str] = typer.Option(None, "--folder", help="Every document inside this folder, at any depth."),
    name_prefix: Optional[str] = typer.Option(None, "--name-prefix", help="Every document whose name starts with this."),
) -> None:
    """Set a document's language and/or script, one document, a list, a folder or a name prefix (#8460)."""
    # The client helpers live in `__main__` (the tests patch its `FicheroClient`); imported at call time, not at load.
    from fichero_cli import __main__ as cli_main

    if language is None and script is None:
        typer.secho("Nothing to set: pass --language, --script or both.", err=True)
        raise typer.Exit(code=1)
    body: dict[str, Any] = {}
    if ids:
        body["document_ids"] = [part.strip() for part in ids.split(",") if part.strip()]
    if folder:
        body["folder_id"] = folder
    if name_prefix:
        body["name_prefix"] = name_prefix
    if language is not None:
        body["language"] = language
    if script is not None:
        body["script"] = script
    cli_main._invoke(ctx, lambda c: c.request("PATCH", "/api/documents/language-script", json=body))
