"""The `fichero evaluation` commands that are not generated from the OpenAPI file."""
from __future__ import annotations

import sys

import typer

evaluation_app = typer.Typer(help="Score readings against ground truth.", no_args_is_help=True)


@evaluation_app.command("stress-fetch", help="Fetch the stress corpus cells into a scratch library (public sets, nothing committed).")
def evaluation_stress_fetch_command(
    cells: str = typer.Option(..., "--cells", help="Comma list: cell ids, axis names (script, mix, hand, doc, model) or all."),
    cache: str = typer.Option(..., "--cache", help="Download cache keyed by SHA-256."),
    scratch: str = typer.Option(..., "--scratch", help="Scratch folder that holds the scratch library."),
    rebuild: bool = typer.Option(False, "--rebuild", help="Delete the scratch folder first and rebuild it from the cache."),
) -> None:
    # The fetch runs the engine package's own module (it starts a scratch engine and drives this CLI), not an HTTP call.
    import subprocess

    argv = [sys.executable, "-m", "fichero_server.evaluation.stress_corpus", "fetch", "--cells", cells, "--cache", cache,
            "--scratch", scratch] + (["--rebuild"] if rebuild else [])
    raise typer.Exit(code=subprocess.run(argv).returncode)
