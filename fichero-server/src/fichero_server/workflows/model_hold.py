"""Load and unload one model of the Models tree (`models.manage.load-and-unload`, #6588).

A row is addressed by its id in `GET /api/activity/models`. What the engine can hold or let go of by itself: Kraken's resident
readers, the search embedder and the YOLO layout model. A refusal is a `ModelHoldError` with the words the window shows."""
from __future__ import annotations

import sys
from typing import Any


class ModelHoldError(Exception):
    """A load or unload that cannot be done, in the person's words; `status` is the HTTP answer it becomes."""

    def __init__(self, status: int, words: str) -> None:
        super().__init__(words)
        self.status = status
        self.words = words


def find_row(rows: list[dict[str, Any]], model_id: str) -> dict[str, Any]:
    for row in rows:
        if row["id"] == model_id:
            return row
    raise ModelHoldError(404, f"No model {model_id!r} in the Models list.")


def unload(row: dict[str, Any]) -> list[str]:
    """Let go of this one model; the names freed. Refused when it is not loaded, a page is reading with it, or the engine
    does not hold it."""
    if not row["loaded"]:
        raise ModelHoldError(409, f"{row['name']} is not loaded.")
    provider = row["provider"]
    if provider == "Kraken":
        from fichero_server.execution import jobs as job_queue

        runtime = sys.modules.get("fichero_server.llm.kraken_runtime")
        if runtime is None or job_queue._kraken_pages_in_flight() or not runtime._INFERENCE_LOCK.acquire(blocking=False):
            raise ModelHoldError(409, f"{row['name']} is reading a page now; unload it when the page is done.")
        try:
            runtime.release_resident_models("unloaded from the Models window")
        finally:
            runtime._INFERENCE_LOCK.release()
        return [row["name"]]
    if provider == "Embeddings":
        embeddings = sys.modules.get("fichero_server.db.embeddings")
        freed = [] if embeddings is None else embeddings.release_model(row["name"], reason="unloaded from the Models window")
        if not freed:
            raise ModelHoldError(409, f"{row['name']} is embedding now; unload it when that is done.")
        return freed
    if provider == "YOLO layout":
        yolo = sys.modules.get("fichero_server.llm.yolo_runtime")
        if yolo is None or yolo._LOADED.pop(row["name"], None) is None:
            raise ModelHoldError(409, f"{row['name']} is not loaded.")
        return [row["name"]]
    raise ModelHoldError(422, f"The engine cannot unload {row['name']} on its own: {provider} holds it.")


def load(row: dict[str, Any]) -> str:
    """Bring this one model into memory now; the name loaded. Refused when it does not fit this Mac, is loaded already, or the
    engine cannot load it by itself."""
    if row["loaded"]:
        raise ModelHoldError(409, f"{row['name']} is loaded already.")
    if row["place"] != "this-mac":
        raise ModelHoldError(422, f"{row['name']} runs at {row['provider']}, not on this Mac: there is nothing to load.")
    if row["fits_here"] == "no":
        raise ModelHoldError(409, row["fits_note"] or f"{row['name']} does not fit this Mac's memory.")
    if row["provider"] == "Embeddings":
        from fichero_server.db import embeddings

        embeddings.load_default_embedder()
        return row["name"]
    raise ModelHoldError(422, f"The engine loads {row['provider']} models when a step uses them; it cannot load {row['name']} ahead.")
