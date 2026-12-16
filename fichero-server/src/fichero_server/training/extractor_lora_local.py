"""Teach a small language model to answer the names prompt, as a LoRA job on this Mac (`kg.teach.extractor-lora-on-this-mac`, #6795).

The set is `knowledge/names_set` read through `knowledge/names_writers`: the chat lines of `chat.jsonl` (the page is
the question, the names the answer) are split into `train.jsonl` and `valid.jsonl` for `mlx_lm.lora`, which runs as a
child of the engine under the MLX runtime's own Python (the runtime `training/mlx_landing` converts with). Like
`training/spacy_names_local` it is one heavy job on the local model lane, held or stopped through `training/local.Gentle`.

Its answers are grounded before they are scored: a name the page does not write is dropped and counted
(`ground_answer`), and `score_names` receives the count as `not_on_page`.

The adapter lands in the model store under `extractor-lora/<name>` with `card.json` naming the set, the base, the seed
and the trainer's settings. It is never a step's model by landing.
"""
from __future__ import annotations

import gc
import json
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from fichero_server.execution import jobs
from fichero_server.training import job as remote_job

KIND = "train-extractor-on-this-mac"
MODEL = "mlx-lm:train"
#: Below this many training pages the offer is refused: an adapter taught less than this is noise.
MIN_TRAIN_PAGES = 30
CARD = "card.json"
POLL_SECONDS = 2.0
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")


class TrainExtractorHereRequest(BaseModel):
    """Teach a small language model the names prompt from the pages a person checked for names."""

    name: str = Field(description="what to call the adapter")
    base: str = Field(description="the Hugging Face id of the small model the adapter is taught on")
    language: str = Field(default="xx")
    seed: int = Field(default=0)
    iters: int = Field(default=600, ge=1, le=20000)
    learning_rate: float = Field(default=1e-5, gt=0, lt=1)


def start(db: Any, request: TrainExtractorHereRequest, *, started_by: str) -> dict[str, Any]:
    """Queue the training; an unusable name, too few training pages, or no validation page with a name is refused
    now, in words."""
    from fichero_server.knowledge.names_set import build_names_set

    if not _NAME.match(request.name):
        raise ValueError(f"{request.name!r} cannot name an adapter: use letters, digits, '.', '_' and '-'")
    rows, _manifest = build_names_set(db)
    pages = sum(1 for r in rows if r["split"] == "train")
    if pages < MIN_TRAIN_PAGES:
        raise ValueError(f"the names set has {pages} pages to train on and a language model needs at least "
                         f"{MIN_TRAIN_PAGES}: check more pages for names first")
    if not any(r["split"] == "validation" and r["spans"] for r in rows):
        raise ValueError("the names set has no validation page with a name on it, so training would have no "
                         "loss to stop on: check pages in more folders")
    detail = {"card": "extractor-lora-here", "request": request.model_dump(), "phase": "waiting",
              "history": [{"phase": "waiting", "at": remote_job._now()}]}
    return {"job_id": jobs.enqueue(db, KIND, f"training:{uuid.uuid4()}", started_by=started_by,
                                   detail=json.dumps(detail))}


def write_mlx_lines(directory: Path) -> dict[str, int]:
    """Split `chat.jsonl` into the `train.jsonl` and `valid.jsonl` `mlx_lm.lora` reads from `directory/mlx`; the
    held-out pages are not written. Returns the number of lines in each."""
    out = directory / "mlx"
    out.mkdir(exist_ok=True)
    lines = [json.loads(x) for x in (directory / "chat.jsonl").read_text(encoding="utf-8").splitlines()]
    counts = {}
    for split, file in (("train", "train.jsonl"), ("validation", "valid.jsonl")):
        mine = [{"messages": x["messages"]} for x in lines if x["split"] == split]
        (out / file).write_text("".join(json.dumps(m, ensure_ascii=False) + "\n" for m in mine), encoding="utf-8")
        counts[split] = len(mine)
    return counts


def ground_answer(text: str, answer: str) -> tuple[list[tuple[int, int, str]], list[str]]:
    """The spans a model's answer names on its page, and the answered strings the page does not write.

    The answer is the JSON list `names_writers` teaches: `[{"text": ..., "kind": ...}]`. Each name is placed at every
    place the page writes it. An answer that is not that list names nothing: its raw text is returned as the one
    string not on the page."""
    try:
        names = json.loads(answer)
        if not isinstance(names, list) or not all(isinstance(n, dict) and isinstance(n.get("text"), str)
                                                 and isinstance(n.get("kind"), str) for n in names):
            raise ValueError
    except ValueError:
        return [], [answer]
    spans: list[tuple[int, int, str]] = []
    gone: list[str] = []
    for n in names:
        found = [m.start() for m in re.finditer(re.escape(n["text"]), text)] if n["text"] else []
        if not found:
            gone.append(n["text"])
        spans.extend((s, s + len(n["text"]), n["kind"]) for s in found)
    return sorted(set(spans)), gone


def lora_command(python: str, request: TrainExtractorHereRequest, data: Path, adapter: Path) -> list[str]:
    return [python, "-m", "mlx_lm.lora", "--train", "--model", request.base, "--data", str(data),
            "--adapter-path", str(adapter), "--iters", str(request.iters), "--seed", str(request.seed),
            "--learning-rate", str(request.learning_rate), "--num-layers", "8",
            "--fine-tune-type", "lora"]


def train(data: Path, adapter: Path, request: TrainExtractorHereRequest, gentle: Any) -> dict[str, Any]:
    """`mlx_lm.lora` as a child, polled: the gentle check runs every `POLL_SECONDS`; a stop ends the child."""
    from fichero_server.llm.mlx_runtime import get_mlx_runtime

    command = lora_command(str(get_mlx_runtime().require_python_path()), request, data, adapter)
    log = adapter.parent / "mlx_lm.log"
    with log.open("wb") as sink:
        child = subprocess.Popen(command, stdout=sink, stderr=subprocess.STDOUT)
        try:
            while child.poll() is None:
                gentle.on_batch()  # raises the stop; a hold blocks here
                time.sleep(POLL_SECONDS)
        except BaseException:
            child.terminate()
            child.wait(timeout=60)
            raise
    if child.returncode != 0 or not (adapter / "adapters.safetensors").is_file():
        tail = log.read_text(encoding="utf-8", errors="replace")[-800:]
        raise RuntimeError(f"mlx_lm.lora ended with exit {child.returncode} and no adapter: {tail}")
    return {"trainer": "mlx_lm.lora", "iters": request.iters, "learning_rate": request.learning_rate, "num_layers": 8}


#: The trainer, a seam a test replaces.
TRAINER = train


def run(db: Any, subject: str) -> str:
    """Write the set, teach the adapter, land it with its card."""
    from fichero_server.knowledge.names_set import write_names_set
    from fichero_server.knowledge.names_writers import write_writers
    from fichero_server.llm import local_models
    from fichero_server.training.local import Gentle, _Stop

    job_id = jobs.current_job_id()
    _state, detail = remote_job._row(db, job_id)
    request = TrainExtractorHereRequest(**detail["request"])
    work = remote_job._work_dir(job_id)
    directory, adapter = work / "set", work / "adapter"
    remote_job._save(db, job_id, detail, phase="preparing", reason="Preparing the checked names")
    shutil.rmtree(work, ignore_errors=True)
    manifest = write_names_set(db, directory)
    manifest["writers"] = write_writers(directory, lang=request.language)
    lines = write_mlx_lines(directory)
    gentle = Gentle(db, job_id, detail)
    gentle.measured.update({"device": "mps"})
    remote_job._save(db, job_id, detail, phase="training", reason="Teaching the language model on this Mac")
    started = time.monotonic()
    try:
        settings = TRAINER(directory / "mlx", adapter, request, gentle)
    except _Stop as stop:
        gentle.record(time.monotonic() - started)
        gc.collect()
        if stop.kind == "cancel":
            remote_job._save(db, job_id, detail, phase="cancelled", reason=stop.reason)
            raise jobs.JobCancelled(stop.reason) from None
        # ponytail: a stopped run starts again from the base; resuming needs mlx_lm's --resume-adapter-file
        reason = f"{stop.reason}; starts again when the Mac is free"
        remote_job._save(db, job_id, detail, phase="waiting", reason=reason)
        raise jobs.JobDeferred(reason) from None
    gentle.record(time.monotonic() - started)
    gc.collect()

    remote_job._save(db, job_id, detail, phase="landing", reason="Adding the adapter to the model store")
    target = local_models.MODELS_BASE / "extractor-lora" / request.name
    shutil.rmtree(target, ignore_errors=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(adapter, target)
    card = {"name": request.name, "kind": "extractor-lora", "base": request.base, "seed": request.seed,
            "set_sha256": manifest["set_sha256"], "set_pages": manifest["pages"],
            "set_per_split": manifest["per_split"], "chat_lines": lines, "settings": settings,
            "target": "this-mac", "measured": dict(gentle.measured)}
    (target / CARD).write_text(json.dumps(card, indent=2), encoding="utf-8")
    detail["adapter"] = request.name
    remote_job._save(db, job_id, detail, phase="done", reason=f"Done: {request.name} is in the model store")
    return request.name


def register_job_kinds() -> None:
    """Called by the scheduler before its first scan (`execution.jobs._KIND_MODULES`)."""
    from fichero_server.core.background_compute import set_utility_qos
    from fichero_server.training.local import request_cancel

    if KIND not in jobs.KINDS:
        jobs.register_kind(KIND, lambda db, subject: run(db, subject), model=MODEL, qos=set_utility_qos,
                           name="Teach a language model names on this Mac", cancel=request_cancel)
