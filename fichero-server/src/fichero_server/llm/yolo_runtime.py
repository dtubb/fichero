"""YOLO layout models: find a page's regions (`prep.yolo.regions-card`, #5525).

Ultralytics ships inside the app (pyproject); the WEIGHTS are data, downloaded on request into the model store
and never bundled (the stock model is AGPL-3.0, like Fichero). Ultralytics is kept quiet in the sandbox
(`prep.yolo.quiet-in-the-sandbox`): its settings live under the model store, not `/tmp`, and nothing is synced or
checked online.

Measured 2026-10-10: the stock DocLayNet model runs (0.1 s a page warm on the GPU, 6 s for its first load), but on
handwritten manuscript photographs it finds little (one "Picture" at 26-28%). It is the starting point that a
project's corrected regions fine-tune (`prep.yolo.fine-tune-from-corrected-regions`).
"""

from __future__ import annotations

import logging
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path

#: The layout models this Mac can fetch: id -> (Hugging Face repository, file, what it was trained on, the file's
#: size in bytes as the Hub lists it, so a model not yet downloaded says its size, #5654).
YOLO_MODELS: dict[str, tuple[str, str, str, int]] = {
    "yolo-doclaynet-11n": ("hantian/yolo-doclaynet", "yolov11n-doclaynet.pt",
                           "DocLayNet (printed and born-digital pages), YOLO11 nano, AGPL-3.0", 5_558_611),
}
DEFAULT_MODEL = "yolo-doclaynet-11n"
#: The `.pt` is a pickle, so it is fetched at one commit and loaded only when its sha256 matches (#6697).
YOLO_REVISIONS: dict[str, str] = {"yolo-doclaynet-11n": "49b97586dbd3bdae169e8f5e165710d0facf5f1e"}
YOLO_SHA256: dict[str, str] = {"yolo-doclaynet-11n": "e34e0e60bcfa560e19a8d896d4e850c66cd9191862dbdaddfac054b813ee75dd"}

_LOCK = threading.Lock()
_LOADED: dict[str, object] = {}
#: The device each loaded model detects on, measured on its first page (`runtime.pytorch.device-chosen`, #5370).
_DEVICES: dict[str, str] = {}

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Region:
    #: The model's own label (DocLayNet: Text, Title, Section-header, Table, Picture, Page-header, ...): each is
    #: saved as a region segment with this as its `kind_raw` (`source.segment.open-kinds`).
    kind_raw: str
    #: [x, y, width, height], each 0..1 of the image.
    rect: list[float]
    confidence: float


def _models_path() -> Path:
    """The YOLO weights' folder in the one shared models folder (`check_model_download_location`)."""
    from fichero_server.db.paths import model_store_root

    return model_store_root() / "models" / "yolo"


def model_path(model_id: str) -> Path | None:
    """The weights of a known model: downloaded to the store, or trained in an open project; else None."""
    from fichero_server.training.yolo_local import TRAINED_PREFIX

    if model_id.startswith(TRAINED_PREFIX):
        from fichero_server.training.project_models import _open_projects, model_folder

        for package in _open_projects():
            trained = model_folder(package, model_id) / "model.pt"
            if trained.is_file():
                return trained
        return None
    spec = YOLO_MODELS.get(model_id)
    if spec is None:
        return None
    path = _models_path() / spec[1]
    return path if path.is_file() and path.stat().st_size > 0 else None


def is_installed(model_id: str) -> bool:
    return model_path(model_id) is not None


def download(model_id: str) -> Path:
    """Fetch a model's weights into the store (the `download-model` job runs this)."""
    spec = YOLO_MODELS.get(model_id)
    if spec is None:
        raise ValueError(f"no download for yolo:{model_id}")
    from huggingface_hub import hf_hub_download

    models_path = _models_path()
    models_path.mkdir(parents=True, exist_ok=True)
    revision = YOLO_REVISIONS[model_id]
    return Path(hf_hub_download(repo_id=spec[0], filename=spec[1], revision=revision, local_dir=str(_models_path())))


def _quiet() -> None:
    """Ultralytics' settings under the store and offline: no `/tmp` folder, no sync, no online checks."""
    home = _models_path()
    home.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("YOLO_CONFIG_DIR", str(home))
    os.environ.setdefault("YOLO_OFFLINE", "1")
    from ultralytics import settings

    # Ultralytics 8.4's own keys: no sync, no experiment loggers, and its folders under the store (never the
    # engine's working folder, which a sandboxed app cannot write).
    settings.update({"sync": False, "clearml": False, "comet": False, "dvc": False, "mlflow": False,
                     "raytune": False, "tensorboard": False, "wandb": False,
                     "datasets_dir": str(home / "datasets"), "weights_dir": str(home / "weights"),
                     "runs_dir": str(home / "runs")})


def _sha256(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _trusted_file() -> Path:
    """This Mac's record of the trained models it landed (never inside a project, so a received project cannot carry it)."""
    return _models_path() / "trusted-trained.json"


def _trusted() -> dict[str, str]:
    import json

    try:
        return json.loads(_trusted_file().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def trust_trained(model_id: str, path: Path) -> None:
    """Record the sha256 of a model this Mac just trained; only a file that still matches is unpickled (#5983)."""
    from fichero_server.core.atomic_json import write_json_atomic

    write_json_atomic(_trusted_file(), {**_trusted(), model_id: _sha256(path)})


def _verify_pinned(model_id: str, path: Path) -> None:
    """The file must hash to the sha256 before ultralytics unpickles it: the pinned one for a catalogue model, the one
    recorded at landing for a trained model (a project received from someone else has none, so its model is refused)."""
    want = YOLO_SHA256.get(model_id) or _trusted().get(model_id)
    if want is None:
        from fichero_server.llm.failure import ModelBrokenError

        raise ModelBrokenError(model_id, f"{model_id}: this Mac did not train this model; not loaded")
    if _sha256(path) != want:
        from fichero_server.llm.failure import ModelBrokenError

        raise ModelBrokenError(model_id, f"{model_id}: the weights' sha256 does not match the pinned one; not loaded")


def _model(model_id: str):
    path = model_path(model_id)
    if path is None:
        from fichero_server.llm.local_inference import LocalModelNotInstalledError

        # Typed, so every caller classifies it the same way: "model not ready", with the download offered (`model_missing`).
        raise LocalModelNotInstalledError(f"The layout model {model_id} is not downloaded to this Mac")
    with _LOCK:
        if model_id not in _LOADED:
            _verify_pinned(model_id, path)
            _quiet()
            from ultralytics import YOLO

            _LOADED[model_id] = YOLO(str(path))
        return _LOADED[model_id]


def _mps_available() -> bool:
    import torch

    return torch.backends.mps.is_available()


def _device() -> str:
    return "mps" if _mps_available() else "cpu"


def _measured_device(model_id: str, model, predict) -> str:
    """The device this model detects faster on: with MPS available, one warm-up and one timed `predict` on each of
    MPS and the CPU, on the first page, kept per model; without MPS, the CPU, unmeasured. Called under `_LOCK`."""
    if model_id in _DEVICES:
        return _DEVICES[model_id]
    if not _mps_available():
        _DEVICES[model_id] = "cpu"
        return "cpu"
    seconds = {}
    for device in ("mps", "cpu"):
        predict(model, device)  # warm-up: the first call on a device pays its setup
        start = time.perf_counter()
        predict(model, device)
        seconds[device] = time.perf_counter() - start
    chosen = min(seconds, key=seconds.get)
    logger.info("YOLO %s detects on %s (a page: MPS %.3f s, CPU %.3f s)", model_id, chosen, seconds["mps"], seconds["cpu"])
    _DEVICES[model_id] = chosen
    return chosen


def regions_from(names: dict[int, str], boxes: list[tuple[int, float, list[float]]],
                 width: int, height: int) -> list[Region]:
    """A model's boxes ((class, confidence, [x1, y1, x2, y2] in pixels)) as Fichero regions, in reading order
    (top to bottom, then left to right)."""
    out = []
    for cls, conf, (x1, y1, x2, y2) in boxes:
        label = names.get(int(cls), str(cls))
        out.append(Region(kind_raw=label,
                          rect=[x1 / width, y1 / height, (x2 - x1) / width, (y2 - y1) / height],
                          confidence=round(float(conf), 3)))
    return sorted(out, key=lambda r: (round(r.rect[1], 2), r.rect[0]))


def detect_regions(image_path: str | Path, model_id: str = DEFAULT_MODEL, *, confidence: float = 0.25) -> list[Region]:
    """The regions a layout model finds on one page image."""
    model = _model(model_id)

    def predict(model, device):
        return model.predict(str(image_path), imgsz=1024, conf=confidence, device=device, verbose=False)[0]

    with _LOCK:  # one page at a time through a loaded model
        result = predict(model, _measured_device(model_id, model, predict))
    height, width = result.orig_shape
    boxes = [(int(b.cls), float(b.conf), b.xyxy[0].tolist()) for b in result.boxes]
    return regions_from(result.names, boxes, width, height)
