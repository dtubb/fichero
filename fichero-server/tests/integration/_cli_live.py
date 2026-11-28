"""Shared live-engine fixture for CLI contract tests."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest

os.environ.setdefault("FICHERO_FEATURE_TIER", "dev")
os.environ.setdefault("FICHERO_SKIP_DEFAULT_WORKFLOWS", "1")
os.environ.setdefault("FICHERO_DISABLE_AUTH", "1")

REPO_ROOT = Path(__file__).resolve().parents[3]
VENV_UVICORN = Path(sys.executable).parent / "uvicorn"
_PARAM_FALLBACK = "contract-walk-nonexistent"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


from tests._real_state_guard import embedding_model_cached  # noqa: E402
from tests.integration._engine_wait import _share_real_model_cache, _wait_healthy, wait_for_engine  # noqa: E402,F401  (#5187)


def path_values(summary: dict) -> dict[str, str]:
    return {
        "artifact_id": summary["keys"]["artifact"],
        "claim_id": summary["ids"]["claims"][0],
        "doc_id": summary["keys"]["doc_letter"],
        "document_id": summary["keys"]["doc_letter"],
        "entity_id": summary["keys"]["entity_person"],
        "folder_id": summary["keys"]["collection"],
        "page_doc_id": summary["keys"]["page"],
        "workflow_id": summary["keys"]["workflow"],
    }


def fill_path(template: str, summary: dict) -> str:
    out = template
    while "{" in out:
        start = out.index("{")
        end = out.index("}", start)
        name = out[start + 1 : end]
        value = path_values(summary).get(name, _PARAM_FALLBACK)
        out = out[:start] + value + out[end + 1 :]
    return out


def _root_conftest():
    """tests/conftest.py as pytest loaded it, found by file path (the lookup perf/conftest.py uses)."""
    root_path = (Path(__file__).resolve().parents[1] / "conftest.py").resolve()
    for module in list(sys.modules.values()):
        if getattr(module, "__file__", None) and Path(module.__file__).resolve() == root_path:
            return module
    raise RuntimeError("tests/conftest.py not loaded")


def _reclaim_contents(path: Path) -> None:
    """tests/conftest.py's reclaim_tmp_path_contents.

    The workdir is a ``tmp_path_factory`` NUMBERED dir, so removing it outright
    frees its number for reuse (the e767147e5 stale path-keyed-cache incident) —
    contents are emptied and the dir itself stays.
    """
    _root_conftest().reclaim_tmp_path_contents(path)


def seed_without_fetching_a_model(library: Path) -> dict:
    """Seed `library`. Each name and statement the seed saves is embedded in this process; where the pinned search model
    is not cached, fastembed's load makes `tmp/` in the embedding cache, which is a link to the real one, and the
    real-state guard fails the test (#5530). There the seed embeds with the conftest's word-hash stand-in (the body of
    its `hashed_text_embedder` fixture, which a module-scoped fixture cannot request). With the model cached, the seed
    loads it as before."""
    from tests.integration._seedlib import seed

    if embedding_model_cached():
        return seed(library)
    from fichero_server.db import embed_process, embeddings

    stand_in = _root_conftest()._HashedTextEmbedding
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(embed_process, "load_text_embedding", lambda *_a, **_k: stand_in())
        patch.setattr(embeddings, "_EMBEDDER_CACHE", {})
        embeddings.forget_load_failures()
        return seed(library)


@pytest.fixture(scope="module")
def cli_live_engine(tmp_path_factory):
    if not VENV_UVICORN.exists():
        pytest.skip(f"venv uvicorn not found at {VENV_UVICORN}")

    workdir = tmp_path_factory.mktemp("cli-live")
    model_store = _share_real_model_cache(workdir)
    library = workdir / "library.fichero"
    summary = seed_without_fetching_a_model(library)

    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    env = {
        **os.environ,
        # Keep startup library discovery/recovery inside the temp harness.
        # Otherwise live CLI contracts can walk real ~/Documents libraries and
        # stall on external volumes before /api/health ever responds.
        "HOME": str(workdir),
        "PYTHONPATH": str(REPO_ROOT / "fichero-server" / "src"),
        "FICHERO_DISABLE_AUTH": "1",
        "FICHERO_FEATURE_TIER": "dev",
        "FICHERO_SKIP_DEFAULT_WORKFLOWS": "1",
        "FICHERO_BASE_PATH": str(workdir / "base"),
        "FICHERO_MODEL_STORE_ROOT": str(model_store),
        "FICHERO_PARENT_PID": str(os.getpid()),
    }
    engine_log = workdir / "engine.log"
    log_handle = open(engine_log, "w")
    process = subprocess.Popen(
        [str(VENV_UVICORN), "fichero_server.api.main:app", "--host", "127.0.0.1", "--port", str(port)],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=log_handle,
    )
    try:
        why = _wait_healthy(base_url, process)
        if why:
            tail = engine_log.read_text(errors="replace")[-4000:]
            pytest.fail(
                f"spawned engine never became healthy: {why}.\n"
                f"--- engine stderr (tail) ---\n{tail}"
            )
        yield {
            "base_url": base_url,
            "engine_log": engine_log,
            "library": library,
            "summary": summary,
        }
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
        log_handle.close()
        # #4434: the engine is dead, nothing holds handles into workdir —
        # reclaim the module's whole footprint (seeded library, engine base,
        # any model the engine downloaded into the fake HOME). The model-cache
        # symlink is removed FIRST and explicitly: shutil.rmtree refuses to
        # walk a symlinked dir (so the REAL cache can never be deleted through
        # it), but with ignore_errors=True that refusal is silent and the link
        # would linger.
        models_link = workdir / "Library" / "Application Support" / "Fichero" / "models"
        if models_link.is_symlink():
            models_link.unlink(missing_ok=True)
        _reclaim_contents(workdir)
