"""Training a reader, from the API (#5398): start, follow and stop a `train-a-model` job.

Thin over `fichero_server.training.job`. Starting and stopping are audited actions (`training.start`,
`training.cancel`), so the app, the CLI, MCP and an agent do it the one way; neither can be undone
(a Job that ran has run). Following one reads the job row: its phase, the Job's id on Hugging Face,
the training set's counts, the price per hour, the last log lines, and the reader it landed.
"""
from __future__ import annotations

import asyncio
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from fichero_server.actions.registry import ActionContext, ChangeSpec, action, registry, started_by_for
from fichero_server.api.main import (
    get_library_database,
    get_library_database_for_write,
    optional_library_path,
    readable_documents,
)
from fichero_server.api.auth import action_context
from fichero_server.api.errors import ErrorDetail
from fichero_server.db import Database
from fichero_server.models.compute_requests import (
    GatherReasonsRequest,
    ReasonsABRequest,
    TrainKrakenHereRequest,
    TrainKrakenRequest,
    TrainVisionLoraRequest,
)


# The training subsystem is imported when a request needs it, not at app start (#3950): the routes and
# their actions are known at start; the work and its exceptions load on first use.
def _training_job() -> Any:
    from fichero_server.training import job

    return job


def _reasons_job() -> Any:
    from fichero_server.training import reasons_job

    return reasons_job


def _no_token() -> type[Exception]:
    from fichero_server.training.hf_jobs import NoHuggingFaceToken

    return NoHuggingFaceToken


def _empty_set() -> type[Exception]:
    from fichero_server.training.kraken_set import EmptyTrainingSet

    return EmptyTrainingSet

router = APIRouter(prefix="/training")


def _every_page_readable(db: Database, scope_ids: list[str], ctx: ActionContext) -> None:
    """A training set or a reasons job reads every page UNDER its scope (`pages_in_scope`); the action
    layer checked only the ids named. Refuse when one of those pages is one this caller may not read."""
    if ctx.is_bootstrap:
        return
    from fichero_server.security import authz
    from fichero_server.training.kraken_set import pages_in_scope

    authz.assert_can_read_every(ctx.actor, ctx.library_path, [p.id for p in pages_in_scope(db, scope_ids)],
                                bootstrap=False)


class TrainingStarted(BaseModel):
    job_id: str
    flavor: str
    timeout: str
    price_per_hour_usd: float | None = None
    batch_size: int | None = None  # Kraken: the lines a step it trains at, asked or sized to the GPU (#5527)


class TrainingStartedHere(BaseModel):
    job_id: str


class TrainingJobStatus(BaseModel):
    """A training job's row, in words and numbers."""

    job_id: str
    state: str
    reason: str | None = None
    phase: str | None = None
    card: str | None = None
    flavor: str | None = None
    far_id: str | None = None
    price_per_hour_usd: float | None = None
    batch_size: int | None = None
    reader_id: str | None = None
    model_id: str | None = None
    training_set: dict[str, Any] | None = None
    last_lines: list[str] = []
    history: list[dict[str, Any]] = []
    request: dict[str, Any] | None = None
    measured: dict[str, Any] | None = None
    held_out_score: dict[str, Any] | None = Field(
        None, description="The landed reader's score on the held-out pages: `state` scoring (with the evaluation job's "
        "id) or not measured (with why); the score itself lands on the model's card.")


class CancelTrainingParams(BaseModel):
    job_id: str


@action("training.start", TrainKrakenRequest, domains=["job"], undoable=False)
def _action_start(db: Database, params: TrainKrakenRequest, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    _every_page_readable(db, params.scope_ids, ctx)
    started = _training_job().start(db, params, started_by=started_by_for(ctx))
    return started, ChangeSpec(domains=["job"], target_ids=[started["job_id"]],
                               after={"job_id": started["job_id"], "kind": _training_job().KIND},
                               emit_type="job.created")


@action("training.start_vision_lora", TrainVisionLoraRequest, domains=["job"], undoable=False)
def _action_start_vision_lora(db: Database, params: TrainVisionLoraRequest, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    _every_page_readable(db, params.scope_ids, ctx)
    started = _training_job().start(db, params, started_by=started_by_for(ctx))
    return started, ChangeSpec(domains=["job"], target_ids=[started["job_id"]],
                               after={"job_id": started["job_id"], "kind": _training_job().KIND, "card": "vision-lora"},
                               emit_type="job.created")


@action("training.start_here", TrainKrakenHereRequest, domains=["job"], undoable=False)
def _action_start_here(db: Database, params: TrainKrakenHereRequest, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.training import local as local_training  # the engine starts without it (#3950)

    _every_page_readable(db, params.scope_ids, ctx)
    started = local_training.start(db, params, started_by=started_by_for(ctx))
    return started, ChangeSpec(domains=["job"], target_ids=[started["job_id"]],
                               after={"job_id": started["job_id"], "kind": local_training.KIND},
                               emit_type="job.created")


from fichero_server.training.yolo_local import TrainRegionsHereRequest  # noqa: E402


@action("training.start_regions_here", TrainRegionsHereRequest, domains=["job"], undoable=False)
def _action_start_regions_here(db: Database, params: TrainRegionsHereRequest, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.training import yolo_local

    _every_page_readable(db, params.scope_ids, ctx)
    started = yolo_local.start(db, params, started_by=started_by_for(ctx))
    return started, ChangeSpec(domains=["job"], target_ids=[started["job_id"]],
                               after={"job_id": started["job_id"], "kind": yolo_local.KIND},
                               emit_type="job.created")


import fichero_server.actions.names_training  # noqa: E402,F401  (registers training.start_names_here)


@action("training.cancel", CancelTrainingParams, domains=["job"], undoable=False)
def _action_cancel(db: Database, params: CancelTrainingParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    state = _training_job().request_cancel(db, params.job_id)
    return {"job_id": params.job_id, "state": state}, ChangeSpec(
        domains=["job"], target_ids=[params.job_id], after={"job_id": params.job_id, "state": state},
        emit_type="job.updated")


@router.post("/kraken", response_model=TrainingStarted, summary="Train a Kraken reader on Hugging Face Jobs")
async def start_kraken_training(
    request: TrainKrakenRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> TrainingStarted:
    """Queue a `train-a-model` job: the pages in scope whose lines the teacher read go to a private
    bucket of the person's Hugging Face account, Fichero's trainer fine-tunes the base reader there,
    and the trained reader comes home as a reader card. Refused (and nothing queued) without the
    person's yes for the pages to leave, without a Hugging Face token, or with a base reader that is
    not installed."""
    try:
        result = registry.invoke(db, "training.start", request.model_dump(), ctx)
    except _training_job().PagesMayNotLeave as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except _no_token() as exc:
        raise HTTPException(status_code=412, detail=str(exc)) from exc
    except (_empty_set(), ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return TrainingStarted(**result.result)


@router.post("/kraken/here", response_model=TrainingStartedHere, summary="Train a Kraken reader on this Mac, gently")
async def start_kraken_training_here(
    request: TrainKrakenHereRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> TrainingStartedHere:
    """Queue a `train-on-this-mac` job: the same training set and settings as the Hugging Face card,
    trained here on the local-model lane. Nothing leaves this Mac. It holds while the Mac is in use,
    hot or on battery, lets memory go and comes back when memory is tight or other work is waiting,
    resumes from its last finished epoch, and records the memory and time it took. Follow and stop it
    with `/training/jobs/{job_id}`. Refused with a base reader that is not installed."""
    try:
        result = registry.invoke(db, "training.start_here", request.model_dump(), ctx)
    except (ValueError, RuntimeError, LookupError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return TrainingStartedHere(**result.result)


@router.post("/regions/here", response_model=TrainingStartedHere,
             summary="Fine-tune a layout model on the regions a person corrected, on this Mac")
async def start_regions_training_here(
    request: TrainRegionsHereRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> TrainingStartedHere:
    """Queue a `train-regions-on-this-mac` job (`prep.yolo.fine-tune-from-corrected-regions`, #5525): the
    regions a person drew or corrected in these folders or pages become YOLO labels, and the base layout model is
    fine-tuned on them on this Mac's GPU, on the local-model lane, gently (it holds while the Mac is in use and
    resumes from its last epoch). The model lands in this project with its region-overlap score on the held-out
    pages, and a recipe's find-regions step can use it (`{"yolo": "<its id>"}`). Refused when the base model is
    not downloaded or no page in scope has a person's regions."""
    try:
        result = registry.invoke(db, "training.start_regions_here", request.model_dump(), ctx)
    except (ValueError, RuntimeError, LookupError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return TrainingStartedHere(**result.result)


@router.post("/vision-lora", response_model=TrainingStarted,
             summary="Train a vision model with LoRA on Hugging Face Jobs, landed here as MLX")
async def start_vision_lora_training(
    request: TrainVisionLoraRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> TrainingStarted:
    """Queue a `train-a-model` job on the vision-model card: the same training set as the Kraken
    card, cut into line pictures with the line reader's own instruction and the teacher's answers; a
    LoRA on the bf16 base (Qwen2.5-VL 7B by default) on the cheapest GPU that fits; the merged model
    converted to 4-bit MLX on this Mac and landed as `fichero-trained/<name>`, the adapter kept beside
    it. The same refusals as the Kraken card."""
    try:
        result = registry.invoke(db, "training.start_vision_lora", request.model_dump(), ctx)
    except _training_job().PagesMayNotLeave as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except _no_token() as exc:
        raise HTTPException(status_code=412, detail=str(exc)) from exc
    except (_empty_set(), ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return TrainingStarted(**result.result)


@router.get("/jobs/{job_id}", response_model=TrainingJobStatus, summary="A training job's phase and outcome",
            responses={404: {"model": ErrorDetail, "description": "No training job with this id."}})
async def training_job_status(job_id: str, db: Database = Depends(get_library_database)) -> TrainingJobStatus:
    try:
        row = _training_job().status(db, job_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return TrainingJobStatus(**{k: v for k, v in row.items() if k in TrainingJobStatus.model_fields})


class TrainingSetPreview(BaseModel):
    """What a training set from these pages holds, and what it leaves out and why."""

    teacher: str
    pages: int
    lines: int
    lines_read_by_a_model: int
    lines_checked_by_a_person: int
    lines_left_out: int
    left_out: dict[str, int]
    left_out_lines: list[dict[str, str]]
    lines_with_a_verdict: int
    check_ran: bool
    flags_checked: list[str]
    held_out: list[dict[str, str]]
    missing: list[dict[str, str]]


@router.get("/set", response_model=TrainingSetPreview,
            summary="What a training set from these pages would hold, and the flagged lines it leaves out")
async def preview_training_set(
    request: Request,
    teacher: str = Query(..., description="The model whose line readings are the lessons."),
    scope_ids: list[str] = Query(..., description="Folders or pages whose teacher-read lines are the lessons."),
    held_out_ids: list[str] = Query([], description="Pages kept home as the test."),
    x_fichero_library_path: str | None = Depends(optional_library_path),
    db: Database = Depends(get_library_database),
) -> TrainingSetPreview:
    """Counted exactly as a training job builds its set, nothing written or sent
    (`compute.tune.set-excludes-flagged-lines`): the pages and lines that would teach, the lines left
    out by flag (an empty or `null` reading, a reading whose standing check verdict rejects it: a person's verdict outranks a model's, otherwise the newest) with
    each line's segment, whether the check had run on the set's lines, the held-out pages and the
    pages missing with why."""
    from fichero_server.training.kraken_set import build_training_set, pages_in_scope

    # ACCESS CONTROL (#5180): the read check sees single ids, never a list. The scope is filtered to
    # what this caller may read, then expanded to its pages and filtered again -- a folder they may
    # read can hold a page denied on its own -- and the held-out pages likewise, so a preview never
    # counts or names a page the caller may not read. The owner's scope is unchanged.
    if not getattr(request.state, "bootstrap_auth", False):
        scope_ids = readable_documents(request, x_fichero_library_path, scope_ids)
        scope_ids = readable_documents(request, x_fichero_library_path, [p.id for p in pages_in_scope(db, scope_ids)])
        held_out_ids = readable_documents(request, x_fichero_library_path, held_out_ids)
    # #9372: the build is synchronous DuckDB work; on the event loop a ~90-page preview stopped /api/health.
    made = await asyncio.to_thread(
        build_training_set, db, scope_ids=scope_ids, teacher=teacher, held_out_ids=held_out_ids, out_dir=None)
    return TrainingSetPreview(**{k: v for k, v in made.summary().items() if k in TrainingSetPreview.model_fields})


@router.post("/jobs/{job_id}/cancel", summary="Stop a training job (cancels its Job on Hugging Face)",
             responses={404: {"model": ErrorDetail, "description": "No training job with this id."}})
async def cancel_training_job(
    job_id: str,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> dict[str, str]:
    try:
        return registry.invoke(db, "training.cancel", {"job_id": job_id}, ctx).result
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


class ModelRunsOn(BaseModel):
    """One build of the model and what runs it; `here` when that build is on this engine's disk."""

    build: str
    runs_on: str | None = None
    here: bool


class ModelHeldOutScores(BaseModel):
    """The newest evaluation on the card: CER over the held-out pages under each normalisation policy."""

    measured_at: str | None = None
    job_id: str | None = None
    checked: str | None = None
    pages: int
    cer: dict[str, float | None]


class TrainedModelNode(BaseModel):
    """A model Fichero trained or fine-tuned, as the training node shows it, read from its card (#5439).

    None where the card carries no such fact: `licence` for a Kraken reader (its card names none),
    `base` for a reader trained from nothing, `scores` before any evaluation."""

    id: str
    name: str
    kind: str = Field(description="kraken-reader or vision-lora")
    summary: str | None = None
    base: str | None = None
    teacher: str | None = None
    job_id: str | None = None
    trained_at: str | None = None
    trained_where: str | None = Field(None, description="The card's target: huggingface-jobs or this-mac.")
    training_set: dict[str, Any] | None = None
    scores: ModelHeldOutScores | None = None
    evaluations: int = 0
    size_bytes: int | None = None
    runs_on: list[ModelRunsOn] = []
    licence: str | None = None
    licence_note: str | None = None
    may_publish: bool = Field(description="True only when the card says not_for_release: false.")
    release_note: str | None = None
    lives: str = Field("global", description="Where the model lives (#5539): project (inside this project's "
                                             "package), global (the engine's store), or both (made global).")


class TrainedModelNodes(BaseModel):
    models: list[TrainedModelNode]


class TrainedModelInspector(TrainedModelNode):
    """One trained model's Inspector: the node's facts, its whole card and every evaluation, oldest first."""

    card: dict[str, Any]
    evaluation_history: list[dict[str, Any]]


def _model_nodes() -> Any:
    from fichero_server.training import model_nodes

    return model_nodes


@router.get("/models", response_model=TrainedModelNodes,
            summary="The models Fichero trained or fine-tuned, as the training node lists them")
async def list_trained_models(db: Database = Depends(get_library_database)) -> TrainedModelNodes:
    """The models trained in this library's project only (#5483), newest first, each read from its card
    (`source.model.node-in-sidebar`): provenance (base, teacher, training set, job, when, where), the
    newest held-out scores per normalisation policy, size (the weights' bytes on this Mac, null when they
    are not here), where it runs, licence and whether it may be published. A downloaded or imported model
    is not listed: it lives in Settings; so does a reader whose card predates the project being recorded."""
    return TrainedModelNodes(models=[TrainedModelNode(**n) for n in _model_nodes().model_nodes(db)])


@router.get("/model", response_model=TrainedModelInspector, summary="One trained model's Inspector facts")
async def trained_model_inspector(
    model: str = Query(..., description="The model id: kraken-trained-<job> or fichero-trained/<name>."),
    db: Database = Depends(get_library_database),
) -> TrainedModelInspector:
    """`source.model.node-inspector`: the node's facts plus its whole card and every evaluation on it. 404
    for a model Fichero did not train in this library's project (no training card, or another project's)."""
    node = _model_nodes().model_node(db, model)
    if node is None:
        raise HTTPException(status_code=404, detail=f"{model} is not a model trained in this project")
    return TrainedModelInspector(**node)


class TrainingTree(BaseModel):
    """`training-window.tree.one-read`: the project's recipe steps in run order, then each workflow that stands alone, every
    row with its state, its contract and, when it cannot be trained, its reason; one bounded page."""

    rows: list[dict[str, Any]]
    total: int
    offset: int
    limit: int
    next_offset: int | None = Field(None, description="Where the next page starts; null on the last.")
    truth: dict[str, Any] = Field(description="The editors' ground truth counted (`editors_only`), and beside it the answers "
                                  "other people gave, who and how many: kept, in no training set and no held-out set.")


@router.get("/tree", response_model=TrainingTree, summary="The project's training tree: each row's state and the editors' truth")
async def training_tree(offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=100),
                        db: Database = Depends(get_library_database)) -> TrainingTree:
    from pathlib import Path

    from fichero_server.training.tree import training_tree as read_tree

    return TrainingTree(**read_tree(db, Path(db.path).parent, offset=offset, limit=limit))


class StepTrend(BaseModel):
    """`training-window.trend.from-kept-evaluations`: a step's kept evaluations in time order, one line per held-out set, with the
    switches of the step's model."""

    step: str
    policy: str = Field(description="The counting policy the error is measured under.")
    lines: list[dict[str, Any]] = Field(description="One per held-out set, in the order each began; a line after the first says "
                                        "in `new_because` that it was measured on different pages. Each point: model, date, "
                                        "error per step, range (null when too few pages to measure one), pages.")
    points: int
    switches: list[dict[str, Any]] = Field(description="Where the step's model was switched or switched back, oldest first.")


class StepSwitches(BaseModel):
    """`training-window.switch.never-silent-always-undoable`: every switch of a step's model, newest first."""

    step: str
    switches: list[dict[str, Any]] = Field(description="Who or what made each (`by`), when, why, both scores (null where the "
                                           "replaced model was not measured) and the model it replaced (`from`).")
    can_switch_back: bool


@router.get("/steps/{step_id}/trend", response_model=StepTrend, summary="A step's trend: its kept evaluations on the same held-out set")
async def step_trend(step_id: str, db: Database = Depends(get_library_database)) -> StepTrend:
    """404 when the recipe has no such step."""
    from pathlib import Path

    from fichero_server.training import trend

    try:
        return StepTrend(**trend.step_trend(Path(db.path).parent, step_id))
    except trend.NoSuchStep as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


def _switch_rows(db: Database, step_id: str) -> StepSwitches:
    from pathlib import Path

    from fichero_server.training import switches

    rows = switches.switch_history(Path(db.path).parent, step_id)
    return StepSwitches(step=step_id, switches=rows, can_switch_back=bool(rows) and rows[0]["kind"] == switches.SWITCH)


@router.get("/steps/{step_id}/switches", response_model=StepSwitches, summary="A step's switch history, newest first")
async def step_switches(step_id: str, db: Database = Depends(get_library_database)) -> StepSwitches:
    return _switch_rows(db, step_id)


@router.post("/steps/{step_id}/switch-back", response_model=StepSwitches,
             summary="Switch Back: restore the model the step's last switch replaced")
async def step_switch_back(step_id: str, db: Database = Depends(get_library_database_for_write),
                           ctx: ActionContext = Depends(action_context)) -> StepSwitches:
    """409 when the step has no switch to undo. The trained model is kept; the switch back is a line in the history."""
    from fichero_server.training import switches

    try:
        switches.switch_back(db, step_id=step_id, ctx=ctx)
    except switches.NothingToSwitchBack as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _switch_rows(db, step_id)


class StartSheetPlace(BaseModel):
    """One place a training run could go, with what this project's newest finished training there took."""

    place: Literal["this-mac", "huggingface", "acenet"]
    label: str = Field(description="The person's word for the place.")
    cost_usd: float | None = Field(None, description="Measured: the running phase at the hardware's price. Null: never trained there, or no price by the hour.")
    minutes: float | None = Field(None, description="Measured: from preparing the set to the model landed. Null: never trained there.")
    allowed: bool = Field(description="Whether the app's places allow pages to go there.")
    refusal: str | None = Field(None, description="Why not, in words, when not allowed.")


class StartSheetSet(BaseModel):
    pages: int
    lines: int


class StartSheet(BaseModel):
    """`compute.tune.start-sheet`: the recipe, the base model, the set's size and every place the run could go."""

    recipe: str
    base_model: str
    set: StartSheetSet
    places: list[StartSheetPlace]


@router.get("/start-sheet", response_model=StartSheet, summary="The start sheet: every place a training run could go")
async def training_start_sheet(
    recipe: str = Query(..., min_length=1, max_length=200),
    base_model: str = Query(..., min_length=1, max_length=200),
    pages: int = Query(0, ge=0),
    lines: int = Query(0, ge=0),
    db: Database = Depends(get_library_database),
) -> StartSheet:
    """This Mac, Hugging Face and the cluster, each with the time and cost of this project's newest finished training
    there (null where it never trained there) and whether the app's places allow it, with the refusal in words when
    not. Nothing is started."""
    from fichero_server.training import start_sheet

    return StartSheet(**start_sheet.build(recipe=recipe, base_model=base_model, pages=pages, lines=lines,
                                          figures=start_sheet.measured_figures(db)))


class CycleScoreOf(BaseModel):
    """One model's error per step on the project's held-out pages, with its range (the noise band either side)."""

    model: str
    error_per_step: float
    range: list[float] = Field(min_length=2, max_length=2)


class CycleScore(BaseModel):
    """The landed model's score beside its base's (`compute.tune.scored-against-your-own-pages`)."""

    policy: str
    reader: str
    error_per_step: float
    range: list[float] = Field(min_length=2, max_length=2)
    base: CycleScoreOf


class CycleFacts(BaseModel):
    """The cycle's six facts, in order. Null where the card holds no such fact."""

    teacher: str | None = None
    set: dict[str, Any] | None = Field(None, description="The training set's counts, as the card wrote them.")
    place: str | None = None
    cost: float | None = None
    score: CycleScore | None = None
    switch: Literal["offered", "not offered"]


class OfferedModelRow(BaseModel):
    model: str
    role: Literal["current", "trained"]
    error_per_step: float


class ModelOffer(BaseModel):
    """A trained model that beat the step's reader past the noise band, offered with the A/B table."""

    step: str
    model: str
    words: str
    noise_band: float
    pages: int
    policy: str
    table: list[OfferedModelRow]


class TrainedModelCycle(BaseModel):
    model: str
    facts: CycleFacts
    offer: ModelOffer | None = None


@router.get("/cycle", response_model=TrainedModelCycle,
            summary="A trained model's cycle: teacher, set, place, cost, score and the switch")
async def trained_model_cycle(
    model: str = Query(..., min_length=1, max_length=200,
                       description="The model id: kraken-trained-<job> or fichero-trained/<name>."),
    db: Database = Depends(get_library_database),
) -> TrainedModelCycle:
    """`compute.tune.loop-is-one-visible-cycle`: the six facts from the model's node and the offer waiting for it. 404
    for a model this project did not train."""
    from fichero_server.training import cycle

    section = cycle.cycle_section(db, model)
    if section is None:
        raise HTTPException(status_code=404, detail=f"{model} is not a model trained in this project")
    return TrainedModelCycle(**section)


class TakeOfferParams(BaseModel):
    step_id: str = Field(min_length=1, max_length=200, description="The recipe step the model was offered for.")
    model: str = Field(min_length=1, max_length=200, description="The offered model's id.")


class OfferTaken(BaseModel):
    step: str
    model: str
    version: int = Field(description="The recipe's version after the take.")


@router.post("/offers/take", response_model=OfferTaken,
             summary="Take an offered model: the recipe step's card changes and its version goes up by one")
async def take_trained_model_offer(
    params: TakeOfferParams,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> OfferTaken:
    """404 when no such offer is open (taken already, or its step left the recipe)."""
    from fichero_server.training import cycle

    try:
        return OfferTaken(**cycle.take_offer(db, step_id=params.step_id, model=params.model, ctx=ctx))
    except cycle.NoSuchOffer as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


class MakeModelGlobalParams(BaseModel):
    model: str = Field(description="The project's model: kraken-trained-<job> or fichero-trained/<name>.")


class ModelMadeGlobal(BaseModel):
    """A project's model copied into the engine's global store: every project can now use it."""

    model_id: str
    global_path: str = Field(description="Where the global copy lives on this engine.")
    may_publish: bool = Field(description="Copied from the card: a model not for release stays so.")


@action("training.make_model_global", MakeModelGlobalParams, domains=["model"], undoable=False)
def _action_make_global(db: Database, params: MakeModelGlobalParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from pathlib import Path

    from fichero_server.training.project_models import make_global

    made = make_global(Path(db.path).parent, params.model)
    return made, ChangeSpec(domains=["model"], target_ids=[params.model], after=made)


@router.post("/models/make-global", response_model=ModelMadeGlobal,
             summary="Make a project's trained model global (usable in every project)")
async def make_trained_model_global(
    params: MakeModelGlobalParams,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> ModelMadeGlobal:
    """Make Global (#5539): copy a model trained in this project (its card and weights, from the
    project's `models/` folder) into the engine's global model store, so every project's discovery and
    bake-off can offer it. The project keeps its own copy; the card goes unchanged, `not_for_release`
    included. One audited action (`training.make_model_global`). 404 when the project holds no such
    model; 409 when the global store already has one by that id (never overwritten)."""
    from fichero_server.training.project_models import NotInProject

    try:
        return ModelMadeGlobal(**registry.invoke(db, "training.make_model_global", params.model_dump(), ctx).result)
    except NotInProject as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


class ReasonsJobParams(BaseModel):
    job_id: str


@action("training.gather_reasons", GatherReasonsRequest, domains=["job"], undoable=False)
def _action_gather_reasons(db: Database, params: GatherReasonsRequest, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    _every_page_readable(db, params.scope_ids, ctx)
    started = _reasons_job().start(db, params, started_by=started_by_for(ctx))
    return started, ChangeSpec(domains=["job"], target_ids=[started["job_id"]],
                               after={"job_id": started["job_id"], "kind": _reasons_job().KIND}, emit_type="job.created")


@action("training.cancel_reasons", ReasonsJobParams, domains=["job"], undoable=False)
def _action_cancel_reasons(db: Database, params: ReasonsJobParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    state = _reasons_job().request_cancel(db, params.job_id)
    return {"job_id": params.job_id, "state": state}, ChangeSpec(
        domains=["job"], target_ids=[params.job_id], after={"job_id": params.job_id, "state": state},
        emit_type="job.updated")


@router.post("/reasons", summary="Ask a palaeographer for its reasons (or review) on each checked line")
async def start_gathering_reasons(
    request: GatherReasonsRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> dict[str, str]:
    """Queue a `gather-reasons` job (#4642): the teacher (a reasoning vision model) reads every line of
    the checked pass in scope, held-out pages left out, and gives the letterforms, abbreviations and
    uncertain readings behind each reading. Each call is an episode in the ledger; the vision card's
    `why` and `thinking` arms are made from them (the `review` arm from the check job's readings card,
    `POST /api/check/runs`). A hosted teacher goes through the egress gate like any model call."""
    try:
        return registry.invoke(db, "training.gather_reasons", request.model_dump(), ctx).result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/reasons/{job_id}", summary="A reasons job's counts in words and numbers")
async def reasons_job_status(job_id: str, db: Database = Depends(get_library_database)) -> dict[str, Any]:
    try:
        return _reasons_job().status(db, job_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/reasons/{job_id}/cancel", summary="Stop a reasons job (no further lines are asked about)")
async def cancel_reasons_job(
    job_id: str,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> dict[str, str]:
    try:
        return registry.invoke(db, "training.cancel_reasons", {"job_id": job_id}, ctx).result
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@action("training.measure_reasons_ab", ReasonsABRequest, domains=["job"], undoable=False)
def _action_measure_ab(db: Database, params: ReasonsABRequest, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    started = _reasons_job().start_ab(db, params, started_by=started_by_for(ctx))
    return started, ChangeSpec(domains=["job"], target_ids=[started["job_id"]],
                               after={"job_id": started["job_id"], "kind": _reasons_job().KIND_AB}, emit_type="job.created")


@router.post("/reasons-ab", summary="Measure answer-only against reasoning students on held-out checked pages")
async def start_reasons_ab(
    request: ReasonsABRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> dict[str, str]:
    """Queue a `reasons-ab` job (#4642, `distill.reasoning.ab-decides`): every contender reads the held-out
    checked lines as it was trained (a reasoning student also with its reasoning off); one CER and WER
    each, seconds a line, and for a `why` student whether its errors fall where it said it was unsure. A
    reasoning student is adopted only beyond `noise_band`; the result is written on every Fichero-trained
    contender's card either way. Through `training.measure_reasons_ab`; 422 without held-out pages."""
    try:
        return registry.invoke(db, "training.measure_reasons_ab", request.model_dump(), ctx).result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/reasons-ab/{job_id}", summary="The reasons A/B's scores and verdicts")
async def reasons_ab_status(job_id: str, db: Database = Depends(get_library_database)) -> dict[str, Any]:
    try:
        return _reasons_job().status(db, job_id, _reasons_job().KIND_AB)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
