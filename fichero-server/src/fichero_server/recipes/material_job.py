"""The "Test on these pages" job (`source.try.test-on-your-material`, piece 3e, #2116, #8572).

`prepare` is everything that comes BEFORE a paid call and refuses in words: pages with no corrected reading, no candidate, a run
with no cap, an estimate over it, an unpriced model not accepted, a model that is never sent. `start` enqueues the job only once
`prepare` has passed; `run` reads the pages with each candidate (the cloud readers, through the bake-off's own page reader
`training.evaluation.read_with_vision`), scores them (`material_test.run_test`), keeps each as the model's measurement
(`material_measurements`) and puts the outcome, with the skipped models and their reasons, on the job. Open-weight models on
the Hugging Face router and on HF Jobs are the next pieces: until then a model without a cloud reader is passed over, said.
"""
from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from fichero_server.execution import jobs
from fichero_server.recipes import material_measurements, material_test
from fichero_server.recipes.assemble import Answers, Card
from fichero_server.recipes.coverage_band import with_coverage
from fichero_server.recipes.material_test import NotTestable, Plan, Reading, ReaderFailed, plan_run

KIND = "test-on-your-material"
#: The job a page is read for.
READ_JOB = "read-a-page"
#: Models tried in place of one that is rate limited, beyond the top N.
SPARES = 3


class MaterialTestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pages: list[str] = Field(min_length=1, description="the pages to read: each needs a corrected reading, the right answer it is scored against")
    top_n: int = Field(3, ge=1, le=8, description="how many candidates to test, the best by measurement then coverage band")
    cap_usd: float | None = Field(None, ge=0, description="the most this run may spend, in US$ (0 is a cap); required: a run without one is refused before any call")
    accept_unpriced: list[str] = Field(default_factory=list, description="card ids of paid models with no listed price that the person accepts testing (a Hugging Face model included)")
    accept_all_unpriced: bool = Field(False, description="accept every unpriced paid model among the chosen candidates; the spend cap still holds them at the assumed price")


@dataclass(frozen=True)
class Prepared:
    plan: Plan
    spares: tuple[Card, ...]
    answers: Answers
    material: str
    accepted: tuple[str, ...]             # card ids tested without a listed price
    pages: dict[str, dict[str, Any]]      # page id -> its reference page (lines, photo, frame)


def _has_cloud_reader(card: Card) -> bool:
    return card.runs_on.startswith("cloud:") and bool((card.pin or {}).get("cloud") and (card.pin or {}).get("model"))


def prepare(db: Any, library: Path, a: Answers, cards: list[Card], request: MaterialTestRequest) -> Prepared:
    from fichero_server.training.evaluation import reference_page

    pages: dict[str, dict[str, Any]] = {}
    for page_id in dict.fromkeys(request.pages):
        page, why = reference_page(db, page_id, None)
        if page is None:
            raise NotTestable(f"page {page_id} has no corrected reading to score against: {why}")
        pages[page_id] = page
    material = a.material
    ranked = material_test.pick_candidates(
        material_measurements.overlay(with_coverage([c for c in cards if _has_cloud_reader(c)], a), library, a, material),
        a, READ_JOB, request.top_n + SPARES, material)
    if not ranked:
        raise NotTestable("no model that reads pages with a cloud reader fits this project yet; allow the cloud or add a provider key")
    accepted = (*request.accept_unpriced, *(c.id for c in ranked if request.accept_all_unpriced and c.cost_per_page <= 0))
    plan = plan_run(ranked[:request.top_n], pages=len(pages), cap_usd=request.cap_usd, accept_unpriced=accepted)
    return Prepared(plan, tuple(ranked[request.top_n:]), a, material, accepted, pages)


def _reader(db: Any, prepared: Prepared, language: str | None):
    """Read(card, page id) -> Reading: the page's reference lines read by the card's cloud model, as the bake-off reads them."""
    from fichero_server.llm import ProviderQuotaError
    from fichero_server.models.compute_requests import EvaluationCandidate
    from fichero_server.training.evaluation import read_with_vision

    def read(card: Card, page_id: str) -> Reading:
        pin = card.pin or {}
        if not _has_cloud_reader(card):
            raise ReaderFailed("it has no reader here yet (open-weight models are read through Hugging Face next)")
        page = prepared.pages[page_id]
        candidate = EvaluationCandidate(model=str(pin["model"]), reader="vision", provider=str(pin["cloud"]), granularity="page")
        started = time.monotonic()
        try:
            reads, why = read_with_vision(page["photo"], candidate, page["lines"], language, page.get("frame"))
        except ProviderQuotaError as exc:
            if exc.status_code == 429 or "rate" in (exc.detail or "").lower():
                raise material_test.RateLimited(f"{card.id}: {exc.detail or 429}") from exc
            raise ReaderFailed(f"the provider refused: {exc.detail or exc}") from exc
        if why:
            raise ReaderFailed(why)
        return Reading(lines=reads, cost_usd=card.cost_per_page, seconds=time.monotonic() - started)
    return read


def run_prepared(db: Any, library: Path, prepared: Prepared, request: MaterialTestRequest, *, read: Any = None,
                 date: str | None = None) -> dict[str, Any]:
    """Read, score and keep: the outcome as the job reports it."""
    from fichero_server.core.timeutil import utc_now_iso

    a = prepared.answers
    language = sorted(a.languages)[0] if a.languages else None
    truth = {pid: [ln["text"] for ln in page["lines"]] for pid, page in prepared.pages.items()}
    outcome = material_test.run_test(
        prepared.plan, list(prepared.pages), read or _reader(db, prepared, language), truth=truth, scripts=sorted(a.scripts),
        spare=prepared.spares, accept_unpriced=prepared.accepted)
    material_measurements.record(library, outcome.results, a, prepared.material, date or utc_now_iso(timespec="seconds")[:10])
    return {"results": [{"card": r.card_id, "score": r.score, "cer": r.cer, "penalty": r.penalty, "penalty_reason": r.penalty_reason,
                         "cost_per_page": r.cost_per_page, "seconds_per_page": r.seconds_per_page, "reference": r.reference,
                         "fallback_for": r.fallback_for, "note": r.note} for r in outcome.results],
            "skipped": [{"card": c, "why": w} for c, w in outcome.skipped],
            "passed_over": [{"card": c, "why": w} for c, w in outcome.passed_over],
            "estimated_cost_usd": prepared.plan.cost_usd, "cap_usd": prepared.plan.cap_usd, "pages": len(prepared.pages)}


def start(db: Any, library: Path, a: Answers, cards: list[Card], request: MaterialTestRequest, *, started_by: str,
          accept: Any = None) -> dict[str, Any]:
    """Refuse in words with nothing sent, else enqueue the job: its id and the plan. `accept(provider, model)` is the one accept
    action (`cloud.accept_unpriced`), called for each accepted card of the run only after the plan passed, so a refused run accepts
    nothing; the spend cap then holds those models at the assumed price instead of refusing them."""
    prepared = prepare(db, library, a, cards, request)
    for card in (*prepared.plan.candidates, *prepared.spares):
        if card.id in prepared.accepted and accept is not None and _has_cloud_reader(card):
            accept(str(card.pin["cloud"]), str(card.pin["model"]))
    register_job_kinds()
    detail = {"request": request.model_dump(), "candidates": [c.id for c in prepared.plan.candidates],
              "spares": [c.id for c in prepared.spares]}
    job_id = jobs.enqueue(db, KIND, f"{KIND}:{uuid.uuid4()}", started_by=started_by, watched=True, detail=json.dumps(detail))
    return {"job_id": job_id, "candidates": detail["candidates"], "spares": detail["spares"],
            "estimated_cost_usd": prepared.plan.cost_usd, "cap_usd": prepared.plan.cap_usd, "pages": len(prepared.pages)}


#: `(db) -> (the project's answers, the cards)`: set by the routes module that reads them (`api/routes/system/recipe_cloud_cap.py`), so the
#: engine layer imports nothing from `api/` (`check_engine_package_layout`).
LOADER: Any = None


def _run(db: Any, subject: str) -> dict[str, Any]:
    if LOADER is None:
        raise RuntimeError("the routes are not loaded: the job cannot read the project's answers")
    job_id = jobs.job_id_for(db, KIND, subject)
    row = jobs.read_job(db, job_id)
    detail = json.loads(row["detail"] or "{}")
    request = MaterialTestRequest(**detail["request"])
    library = Path(db.path).parent
    a, cards = LOADER(db)
    prepared = prepare(db, library, a, cards, request)
    jobs.save_detail(db, job_id, json.dumps(detail), reason="Reading your pages with each model")
    detail["result"] = run_prepared(db, library, prepared, request)
    best = detail["result"]["results"][0]["card"] if detail["result"]["results"] else None
    words = (f"{len(detail['result']['results'])} models tested on {detail['result']['pages']} pages"
             + (f"; best: {best}" if best else "") + (f"; {len(detail['result']['skipped'])} skipped, with their reasons"
                                                         if detail["result"]["skipped"] else ""))
    jobs.save_detail(db, job_id, json.dumps(detail), reason=words)
    return detail["result"]


def status(db: Any, job_id: str) -> dict[str, Any]:
    row = jobs.read_job(db, job_id)
    if row is None or row["kind"] != KIND:
        raise LookupError(f"no Test on these pages run {job_id}")
    return {"job_id": job_id, "state": row["state"], "reason": row["reason"], "result": (json.loads(row["detail"] or "{}")).get("result")}


def register_job_kinds() -> None:
    if KIND not in jobs.KINDS or jobs.KINDS[KIND].run is None:
        jobs.register_kind(KIND, _run, model=None, lane="remote", name="Test on these pages")
