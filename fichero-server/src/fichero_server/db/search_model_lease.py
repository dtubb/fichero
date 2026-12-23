"""The search model's lease: the one place a search embed loads the model, and starts its download when it is
missing (#8458). Lives apart from `embeddings.py` so that module stays under its size ratchet."""

from __future__ import annotations

import contextlib
import threading
from typing import Any


# One thread starts the search model's download when it is missing; the rest find that job (#8458).
_SEARCH_MODEL_START = threading.Lock()


@contextlib.contextmanager
def leased_search_model(db: Any):
    """`leased_embedder` for the search model of `db`. When the model is not downloaded, its download starts here,
    once, and the refusal says what that download is doing now (#8458)."""
    from fichero_server.db import embed_process
    from fichero_server.db.embeddings import leased_embedder

    try:
        with leased_embedder(*db._embedder) as embedder:
            yield embedder
    except embed_process.EmbedderUnavailable as exc:
        if not str(exc).startswith(embed_process.NOT_DOWNLOADED):
            raise
        raise _search_model_refusal(db) from exc


def _search_model_refusal(db: Any):
    """The refusal for a missing search model, after its download is queued (a live one is reused). "Being fetched" is
    said only while that job runs (#8458)."""
    from fichero_server.db import embed_process
    from fichero_server.execution import jobs
    from fichero_server.importers.derivatives import _fetch_the_search_model

    with _SEARCH_MODEL_START:
        blocker = _fetch_the_search_model(db)
    state = (jobs.read_job(db, blocker) or {}).get("state")
    if state == "running":
        what = "it is being fetched"
    elif state is not None:
        what = "its download is queued in Activity"
    else:
        what = "no download could be queued"
    return embed_process.EmbedderUnavailable(f"{embed_process.NOT_DOWNLOADED}: {what}, and embedding for search waits for it.")
