"""Train a spaCy names tagger on this Mac from the names set (`kg.teach.spacy-trained-on-this-mac`, #5536).

`training/yolo_local.py` is the shape and `training/local.Gentle` is reused as is: one heavy job on the local model
lane, in the engine's own process, holding while the Mac is in use and stopping (to start over later) when memory is
tight, someone waits, or the person cancels. The set is `knowledge/names_set` read through
`knowledge/names_writers`; the tagger starts from the language's stock pipeline when one is installed and from an
empty one otherwise, with the project's kinds as labels. It stops on the validation pages, not a fixed count of
passes: when the F-score has not risen for `patience` passes. It runs on CPU and needs no accelerator.

The best pipeline lands in the model store as the folder `llm/local_models.spacy_pipeline_path(name)` reads, so a
step can be pinned to it (`knowledge/spacy_ner._stored_path`), with `card.json` naming the set, the base, the seed
and the scores. It is never a step's model by landing: a person takes it after the gate passes it.
"""
from __future__ import annotations

import gc
import json
import random
import re
import shutil
import time
import uuid
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from fichero_server.execution import jobs
from fichero_server.training import job as remote_job

KIND = "train-names-on-this-mac"
MODEL = "spacy:train"
#: Below this many words in the training pages the offer is refused: a tagger taught less than this is noise.
MIN_TRAIN_WORDS = 5000
CARD = "card.json"
#: The language's stock pipeline, when installed (`llm/local_models`); any other language starts empty.
STOCK = {"en": "en_core_web_sm", "es": "es_core_news_sm", "fr": "fr_core_news_sm", "de": "de_core_news_sm",
         "pt": "pt_core_news_sm"}
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")


class TrainNamesHereRequest(BaseModel):
    """Train a spaCy names tagger on the pages a person checked for names."""

    name: str = Field(description="what to call the trained pipeline (the name a step is pinned to)")
    language: str = Field(default="xx", description="the pages' language code; `xx` when mixed or not known")
    seed: int = Field(default=0)
    max_passes: int = Field(default=40, ge=1, le=500)
    patience: int = Field(default=5, ge=1, le=50)


def _words(rows: list[dict], split: str) -> int:
    return sum(len(r["text"].split()) for r in rows if r["split"] == split)


def start(db: Any, request: TrainNamesHereRequest, *, started_by: str) -> dict[str, Any]:
    """Queue the training; a name that is not a folder name, a set with no validation pages, or one under
    `MIN_TRAIN_WORDS` is refused now, in words."""
    from fichero_server.knowledge.names_set import build_names_set

    if not _NAME.match(request.name):
        raise ValueError(f"{request.name!r} cannot name a pipeline: use letters, digits, '.', '_' and '-'")
    rows, _manifest = build_names_set(db)
    words = _words(rows, "train")
    if words < MIN_TRAIN_WORDS:
        raise ValueError(f"the names set has {words} words to train on and a tagger needs at least "
                         f"{MIN_TRAIN_WORDS}: check more pages for names first")
    if not any(r["split"] == "validation" and r["spans"] for r in rows):
        raise ValueError("the names set has no validation page with a name on it, so training would have no "
                         "score to stop on: check pages in more folders")
    detail = {"card": "spacy-names-here", "request": request.model_dump(), "phase": "waiting",
              "history": [{"phase": "waiting", "at": remote_job._now()}]}
    return {"job_id": jobs.enqueue(db, KIND, f"training:{uuid.uuid4()}", started_by=started_by,
                                   detail=json.dumps(detail))}


def _load(directory: Path, split: str, nlp: Any) -> list[Any]:
    from spacy.tokens import DocBin

    from spacy.training import Example

    docs = DocBin().from_bytes((directory / "spacy" / f"{split}.spacy").read_bytes()).get_docs(nlp.vocab)
    return [Example(nlp.make_doc(d.text), d) for d in docs]


def _base(request: TrainNamesHereRequest) -> tuple[Any, str]:
    import spacy
    from spacy.util import is_package

    stock = STOCK.get(request.language)
    if stock and is_package(stock):
        return spacy.util.load_model(stock), stock
    return spacy.blank(request.language), f"blank:{request.language}"


def train(directory: Path, out: Path, request: TrainNamesHereRequest, gentle: Any) -> tuple[Path, dict[str, Any]]:
    """spaCy's update loop in this process: the gentle checks at every batch, the validation F-score at every pass,
    the best pipeline kept on disk. Returns its folder and the scores."""
    import spacy
    from spacy.util import compounding, minibatch

    spacy.util.fix_random_seed(request.seed)
    nlp, base = _base(request)
    ner = nlp.get_pipe("ner") if "ner" in nlp.pipe_names else nlp.add_pipe("ner")
    train_set, valid = _load(directory, "train", nlp), _load(directory, "validation", nlp)
    for example in train_set:
        for ent in example.reference.ents:
            ner.add_label(ent.label_)
    others = [p for p in nlp.pipe_names if p != "ner"]
    rng = random.Random(request.seed)
    best_dir, best, since = out / "best", -1.0, 0
    out.mkdir(parents=True, exist_ok=True)
    with nlp.select_pipes(disable=others):
        optimizer = nlp.initialize(lambda: train_set) if base.startswith("blank:") else nlp.resume_training()
        for epoch in range(request.max_passes):
            rng.shuffle(train_set)
            for batch in minibatch(train_set, size=compounding(4.0, 32.0, 1.001)):
                gentle.on_batch()
                nlp.update(batch, sgd=optimizer, drop=0.2)
            score = float(nlp.evaluate(valid)["ents_f"] or 0.0)
            gentle.on_epoch_end(epoch)
            if score > best:
                best, since = score, 0
                shutil.rmtree(best_dir, ignore_errors=True)
                nlp.to_disk(best_dir)
            else:
                since += 1
                if since >= request.patience:
                    break
    return best_dir, {"base": base, "validation_f": round(best, 4), "passes": gentle.epoch,
                      "labels": sorted(ner.labels)}


def _held_out(folder: Path, directory: Path) -> dict[str, Any] | None:
    """The landed pipeline read on the held-out pages by the shared names scorer (`knowledge/names_scorer`): strict
    start, end and kind, per kind and over all, a kind under `MIN_CHECKED` checked mentions read "too few to judge",
    with the error table. None when no held-out page has a name."""
    import spacy

    from fichero_server.knowledge.names_scorer import score_names

    nlp = spacy.util.load_model_from_path(folder)
    examples = _load(directory, "held_out", nlp)
    if not any(e.reference.ents for e in examples):
        return None
    checked = {str(i): [(e.start_char, e.end_char, e.label_) for e in x.reference.ents] for i, x in enumerate(examples)}
    texts = {str(i): x.reference.text for i, x in enumerate(examples)}
    predicted = {str(i): [(e.start_char, e.end_char, e.label_) for e in doc.ents]
                 for i, doc in enumerate(nlp.pipe(texts.values()))}
    return score_names(checked, predicted, texts=texts)


def run(db: Any, subject: str) -> str:
    """Write the set, train until the validation score stops rising or the job is stopped, land the pipeline."""
    from fichero_server.knowledge.names_set import write_names_set
    from fichero_server.knowledge.names_writers import write_writers
    from fichero_server.llm import local_models
    from fichero_server.training.local import Gentle, _Stop

    job_id = jobs.current_job_id()
    _state, detail = remote_job._row(db, job_id)
    request = TrainNamesHereRequest(**detail["request"])
    work = remote_job._work_dir(job_id)
    directory, out = work / "set", work / "out"
    remote_job._save(db, job_id, detail, phase="preparing", reason="Preparing the checked names")
    shutil.rmtree(work, ignore_errors=True)
    manifest = write_names_set(db, directory)
    manifest["writers"] = write_writers(directory, lang=request.language)
    gentle = Gentle(db, job_id, detail)
    gentle.measured.update({"device": "cpu"})
    remote_job._save(db, job_id, detail, phase="training", reason="Training on this Mac: pass 1")
    started = time.monotonic()
    try:
        best, scores = TRAINER(directory, out, request, gentle)
    except _Stop as stop:
        gentle.record(time.monotonic() - started)
        gc.collect()
        if stop.kind == "cancel":
            remote_job._save(db, job_id, detail, phase="cancelled", reason=stop.reason)
            raise jobs.JobCancelled(stop.reason) from None
        # ponytail: a stopped pass loop starts again from the stock pipeline; resuming needs the optimizer state kept
        reason = f"{stop.reason}; starts again when the Mac is free"
        remote_job._save(db, job_id, detail, phase="waiting", reason=reason)
        raise jobs.JobDeferred(reason) from None
    gentle.record(time.monotonic() - started)
    gc.collect()

    remote_job._save(db, job_id, detail, phase="landing", reason="Adding the names tagger to the model store")
    scores["held_out"] = _held_out(best, directory)
    target = local_models.MODELS_BASE / "spacy" / f"{request.name}-{local_models.SPACY_PIPELINE_VERSION}"
    shutil.rmtree(target, ignore_errors=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(best, target)
    card = {"name": request.name, "kind": "spacy-ner", "set_sha256": manifest["set_sha256"],
            "set_pages": manifest["pages"], "set_per_split": manifest["per_split"], "base": scores.pop("base"),
            "seed": request.seed, "scores": scores, "target": "this-mac", "measured": dict(gentle.measured)}
    (target / CARD).write_text(json.dumps(card, indent=2), encoding="utf-8")
    local_models.clear_spacy_pipelines()
    detail["pipeline"] = request.name
    remote_job._save(db, job_id, detail, phase="done", reason=f"Done: {request.name} is in the model store")
    return request.name


#: The trainer, a seam a test replaces.
TRAINER = train


def register_job_kinds() -> None:
    """Called by the scheduler before its first scan (`execution.jobs._KIND_MODULES`)."""
    from fichero_server.core.background_compute import set_utility_qos
    from fichero_server.training.local import request_cancel

    if KIND not in jobs.KINDS:
        jobs.register_kind(KIND, lambda db, subject: run(db, subject), model=MODEL, qos=set_utility_qos,
                           name="Train a names tagger on this Mac", cancel=request_cancel)
