"""Load or release ONE embedding model by hand, for the Models window (`models.manage.load-and-unload`, #6588).

Split from `embeddings.py`, which keeps the cache and the in-use counts these read.
"""
from __future__ import annotations

import gc
import logging
import sys

logger = logging.getLogger(__name__)


def release_model(model_name: str, reason: str = "unloaded") -> list[str]:
    """Release the one embedding model `model_name` unless an embed holds it; its name when released, else empty."""
    emb = sys.modules.get("fichero_server.db.embeddings")
    if emb is None:
        return []
    with emb._EMBEDDER_CACHE_LOCK:
        if model_name not in emb._EMBEDDER_CACHE or emb._EMBEDDER_IN_USE.get(model_name):
            return []
        gone = emb._EMBEDDER_CACHE.pop(model_name)
        if hasattr(gone, "close"):
            gone.close()
        emb._EMBEDDER_LAST_USE.pop(model_name, None)
    gc.collect()
    logger.info("model-lane: unload embedder %s (%s)", model_name, reason)
    from fichero_server.core.perf import model_unloaded

    model_unloaded(f"embedder {model_name}")
    return [model_name]


def load_default_embedder() -> str:
    """Load the engine's default embedding model now (the one a search uses) and return its name."""
    from fichero_server.db import embeddings as emb
    from fichero_server.llm.local_models import MODELS_BASE

    space = emb.library_embedding_space()
    cache_dir = MODELS_BASE / "embeddings"
    cache_dir.mkdir(parents=True, exist_ok=True)
    emb._register_fastembed_model_for_space(space)
    emb._get_shared_embedder(space.fastembed_model_name, str(cache_dir))
    return space.fastembed_model_name
