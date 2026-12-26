"""Routes taken out of `recipes.py`, which is over a thousand lines (#6295): the one that changes the project's cloud spend caps in
place (`ai.where.cloud-spend-cap`) and the bake-off's (#4951, `source.try.bakeoff-is-the-same-tool`). Registered under the same
`/api/recipes` prefix and tag, so the contract is as it was. One module, not two: each module is counted by the import budget."""

from __future__ import annotations

from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from fichero_server.actions.registry import ActionContext, ChangeSpec, action as registry_action, registry, started_by_for
from fichero_server.api.auth import action_context
from fichero_server.api.main import editor_or_owner_only, get_library_database, get_library_database_for_write
from fichero_server.api.routes.document.format_import import ErrorDetail as _ErrorDetail
from fichero_server.api.routes.system.recipes import (
    BakeoffRecommendation, Figure, ProjectSetup, _answers, _bakeoff, _library, _whole_setup, known_cards, normalise_answers,
    read_project_setup)
from fichero_server.db import Database
from fichero_server.recipes.cloud_cap import CloudCapChange, CloudCapChanged
from fichero_server.recipes.material_job import MaterialTestRequest

router = APIRouter(prefix="/recipes")


@router.put("/project/cloud-cap", response_model=CloudCapChanged, responses={422: {"model": _ErrorDetail,
                    "description": "the cap is refused, in one sentence"}})
async def change_cloud_cap(
    request: CloudCapChange,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> CloudCapChanged:
    """Set the project's monthly cloud cap (`answers.cloud_spend_cap_usd`) and/or its total cap
    (`answers.cloud_project_cap_usd`), and nothing else in its setup: Set Up's "Raise the cap to N" (#6295). One
    `project.save_setup`, so audited and undoable as one step; the answer names the audit row."""
    from fichero_server.llm import spend

    from fichero_server.recipes.project import read_saved_answers  # lazy: it pulls recipes.recipe, jobs and topics into the app import (#5798)

    library = str(_library(db))
    asked = {key: value for key, value in ((spend.CAP_KEY, request.cap_usd), (spend.PROJECT_CAP_KEY, request.project_cap_usd),
                                 (spend.DAILY_CAP_KEY, request.daily_cap_usd))
             if value is not None}
    setup_changes = bool(asked) or request.clear_project_cap or request.clear_daily_cap
    # Everything is checked before anything is written: a request that would be refused in part changes nothing.
    if request.run_cap_usd is not None and not spend.run_cap(library):
        raise HTTPException(status_code=422, detail="No run is holding a cap of its own, so there is none to change.")
    answers = None
    if setup_changes:
        answers = read_saved_answers(_library(db))
        try:
            # Only the caps are checked and written, over the answers as the file holds them: reading them in today's shape and
            # normalising them all wrote the defaults (`purposes: [not-sure]`, `materials: [handwriting]`) into a project that had
            # answered nothing.
            answers.update({key: normalise_answers(asked, strict=True)[key] for key in asked})
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if request.clear_project_cap:
            answers.pop(spend.PROJECT_CAP_KEY, None)
        if request.clear_daily_cap:
            answers.pop(spend.DAILY_CAP_KEY, None)
    audit_ids: list[str] = []
    try:
        if answers is not None:
            audit_ids.append(registry.invoke(db, "project.save_setup", {"answers": answers}, ctx).audit_id)
        if request.run_cap_usd is not None:
            run_audit = registry.invoke(db, "run.change_cap", {"run_cap_usd": request.run_cap_usd}, ctx).audit_id
            audit_ids.append(run_audit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    from fichero_server.recipes import runner  # lazy: it pulls jobs and the workflow runner into the app import

    runner.resume_capped_runs(db)  # a run paused at a cap now raised goes on, by the one Resume
    held = spend.run_cap(library)
    return CloudCapChanged(cap_usd=spend.cap_usd(library) or 0.0, project_cap_usd=spend.project_cap_usd(library),
                           daily_cap_usd=spend.daily_cap_usd(library),
                           run_cap_usd=float(held["cap_usd"]) if held else None, audit_id=audit_ids[0],
                           run_cap_audit_id=run_audit if request.run_cap_usd is not None else None)


class RunCapParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    run_cap_usd: float = Field(ge=0, description="the cap of the run under way, in US$")


def _invert_run_cap(before: dict | None, after: dict | None, ctx: ActionContext):
    return ("run.change_cap", {"run_cap_usd": (before or {}).get("run_cap_usd", 0.0)})


@registry_action("run.change_cap", RunCapParams, domains=["project"], undoable=True, invert=_invert_run_cap)
def _action_change_run_cap(db: Database, params: RunCapParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    """Change the cap of the run under way: audited, and Undo puts the old figure back. A run holding no cap has none to change."""
    from fichero_server.llm import spend

    library = str(_library(db))
    held = spend.run_cap(library)
    if not held:
        raise ValueError("No run is holding a cap of its own, so there is none to change.")
    before, after = {"run_cap_usd": float(held["cap_usd"])}, {"run_cap_usd": params.run_cap_usd}
    spend.change_run_cap(library, params.run_cap_usd)
    return after, ChangeSpec(domains=["project"], target_ids=[], before=before, after=after, emit_type="project.run_cap_changed")


class CardEditParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(description="the card's id")
    edit: dict = Field(description="the person's corrections as they are to be kept; empty lets them all go")


def _invert_card_edit(before: dict | None, after: dict | None, ctx: ActionContext):
    return ("card.set_edit", {"id": (after or {})["id"], "edit": (before or {}).get("edit", {})})


@registry_action("card.set_edit", CardEditParams, domains=["project"], undoable=True, invert=_invert_card_edit)
def _action_set_card_edit(db: Database, params: CardEditParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    """Keep or revert the person's corrections to a published card (`models.card.editable`): audited, and Undo puts the
    corrections as they were."""
    from fichero_server.recipes import cards

    before = {"id": params.id, "edit": dict(cards.card_edits().get(params.id, {}))}
    cards.replace_card_edit(params.id, params.edit)
    after = {"id": params.id, "edit": dict(params.edit)}
    return after, ChangeSpec(domains=["project"], target_ids=[], before=before, after=after, emit_type="project.card_edited")


# =============================================================================
# The bake-off, slice 1: the readers (#4951, `source.try.bakeoff-is-the-same-tool`). The evaluation job run on
# the project's corrected sample pages; one comparison code path (`recipes/bakeoff.py`).
# =============================================================================


class BakeoffStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    page_ids: list[str] = Field(default_factory=list, description="the sample pages; none: every page with a pass a "
                                "person made")
    step: Literal["read-a-line", "find-lines"] = Field(default="read-a-line", description=(
        "which step's models to compare: the readers (each scored by CER and WER against the checked text), or the "
        "line finders (each scored by how many checked lines it finds) (#5660 item 7)"))
    named: list[str] = Field(default_factory=list, description=(
        "card ids of readers the person named: each is asked a line, a region and a page at a time (#5722), "
        "whatever its score; the two best also are"))


class BakeoffPage(BaseModel):
    document_id: str
    name: str
    lines: int = Field(description="its corrected lines: the lines of the newest pass a person made")


class BakeoffLeftOut(BaseModel):
    document_id: str
    why: str


class BakeoffPageScore(BaseModel):
    document_id: str
    name: str
    lines: int
    cer: Optional[float] = Field(default=None, description="none for a page the reader did not read")
    read: bool = Field(default=True, description="false when the reader returned nothing, or far too little "
                       "against the reference, for this page: not read, never scored as 100% CER (#5531)")
    why: Optional[str] = Field(default=None, description="why the page was not read: the reader's error or what "
                               "it said, else 'returned no text'")
    page_cer: Optional[float] = Field(default=None, description="the page read as a run reads it (the line finder, the "
                                      "reader, the reading order) against the checked text (#6822)")
    matched_cer: Optional[float] = Field(default=None, description="the same chain with each checked line matched to "
                                         "the found line over it, so a bad order is told from bad reading (#6822)")
    whole_page_why: Optional[str] = Field(default=None, description="why the page has no whole-page figures")


class BakeoffRow(BaseModel):
    """One candidate reader in the bake-off table."""

    rank: int = Field(description="its place in the fixed order: accuracy in one-point bands, then local, cheaper, "
                      "faster, lower carbon, trainable, smaller, the card id")
    card: str = Field(description="its model card id: for Use This, never shown")
    name: str = Field(default="", description="the reader by its card's own name (the card's note, as a recipe step "
                      "names its model): what the table shows, never the card id")
    role: Literal["rule rank", "baseline for print", "contender"] = Field(description=(
        "why it takes part: a contender of its kind (at most two of each: Kraken, Apple Vision, an MLX vision model, a "
        "cloud reader; ruled 2026-10-11, no fixed ranking), or the print baseline. 'rule rank' only in a bake-off "
        "kept from before"))
    rule_rank: Optional[int] = Field(default=None, description="its place by the rules before measurement")
    reader: Optional[Literal["kraken", "vision", "tesseract", "trocr"]] = None
    model: Optional[str] = Field(default=None, description="the model id the evaluation reads with")
    runs_on: str
    local: bool
    cer: Optional[float] = Field(default=None, description="its character error rate over the sample pages it read, "
                                 "under `policy`; none unless it was measured")
    policy: Optional[str] = None
    scores: dict[str, Optional[float]] = Field(default_factory=dict, description="CER under every named policy")
    per_page: list[BakeoffPageScore] = Field(default_factory=list)
    measured: bool = Field(default=False, description="it read enough of the pages to be compared (#5531); only a "
                           "measured reader can win or be used")
    pages_read: Optional[int] = Field(default=None, description="the sample pages it read (its CER is over these)")
    pages_total: Optional[int] = Field(default=None, description="the sample pages it was given")
    pages_per_hour: Optional[float] = Field(default=None, description="measured on this Mac in this run")
    seconds: Optional[float] = None
    cost_usd: Figure = Field(description="for the whole volume, before anything runs")
    carbon_g_per_page: Optional[float] = None
    trainable: bool
    size_gb: float
    why: Optional[str] = Field(default=None, description="why it has no score (not on this Mac, not in this build, "
                               "remote, still running, or 'not measured: read N of M pages (why)')")
    wer: Optional[float] = Field(default=None, description="a reader's word error rate over the pages it read (#5660)")
    page_cer: Optional[float] = Field(default=None, description="its character error rate on the page read as a run "
                                      "reads it: the line finder, the reader, the reading order (#6822)")
    matched_cer: Optional[float] = Field(default=None, description="the same with each checked line matched to the "
                                         "found line over it (#6822)")
    answers_asked: Optional[int] = Field(default=None, description="a vision model: the requests it was asked (#6824)")
    answers_unreadable: Optional[int] = Field(default=None, description="of those, the requests that came back as "
                                              "something other than the list asked for (#6824)")
    answers_note: Optional[str] = Field(default=None, description="'14 of 30 answers not readable', beside the CER; "
                                        "none when every answer was readable (#6824)")
    lines_found: Optional[int] = Field(default=None, description="a line finder: the checked lines it found")
    granularity: Optional[Literal["lines", "region", "page"]] = Field(default=None, description=(
        "how a vision model was asked (#5722): a line, a region or the whole page a request; one row for each way it "
        "was asked. None: a reader that reads a line at a time by nature"))
    lines_per_request: Optional[int] = Field(default=None, description="its card's limit on lines in one request")
    lines_checked: Optional[int] = Field(default=None, description="a line finder: the checked lines on the pages")
    extra_lines: Optional[int] = Field(default=None, description="a line finder: its lines that match no checked one")


class BakeoffResult(BaseModel):
    id: str
    job_id: str = Field(description="the evaluation job in Activity")
    step: str
    started_at: str
    state: str = Field(description="the job's state: waiting, running, done, failed, cancelled, or cleared")
    reason: Optional[str] = None
    pages: list[BakeoffPage]
    left_out: list[BakeoffLeftOut]
    lines: int
    rows: list[BakeoffRow]
    winner: Optional[str] = Field(default=None, description="the first measured row's card, only when at least two "
                                  "readers were measured")
    winner_granularity: Optional[Literal["lines", "region", "page"]] = Field(default=None, description=(
        "how the winner was asked, when it is a vision model (#5722)"))
    no_winner_why: Optional[str] = Field(default=None, description="when the job has finished with no winner, why, in "
                                         "words: only one reader could be compared, or no reader read these pages")
    recommendation: Optional[BakeoffRecommendation] = Field(default=None, description=(
        "Set Up's recommendation from the measured rows, frontier models weighed with the local ones (#5922); none "
        "while scoring or with no winner"))


class BakeoffReadiness(BaseModel):
    """Whether the project holds enough corrected lines for a bake-off now: the same count and constants as
    the refusal of a start (`bakeoff.readiness`), so setup can say it before anything is pressed."""

    ready: bool
    lines: int = Field(description="corrected lines on the sample pages (each page's newest pass a person made or "
                             "marked ground truth, else the lines a person corrected)")
    pages: int = Field(description="pages with such lines")
    min_lines: int
    min_pages: int
    more_lines: int = Field(description="how many more corrected lines are needed; 0 when there are enough")
    more_pages: int = Field(description="how many more pages with corrected lines are needed; 0 when there are enough")
    unmarked_import_pages: int = Field(default=0, description="pages of imported transcriptions not marked as ground "
                                                              "truth (#5513): marking them is how they count")
    sentence: Optional[str] = Field(default=None, description="when not ready, what to correct, in words")


class BakeoffContender(BaseModel):
    """A reader that would take part in a bake-off started now, and what reading the sample would cost."""

    card: str
    name: str = ""
    role: str
    runs_on: str
    local: bool
    not_scored: Optional[str] = Field(default=None, description="why it would be listed but not scored")
    run_cost_usd: Figure = Field(description="reading the sample pages: nothing on this Mac, the price list in the "
                                 "cloud")


class BakeoffNextRun(BaseModel):
    """Who would take part in a bake-off started now and what it would cost, said before it starts (ruled
    2026-10-11): at most two readers of each kind, from what the finder found."""

    candidates: list[BakeoffContender]
    pages: int = Field(description="the sample pages it would read")
    run_cost_usd: float = Field(description="the cloud readers' cost on the sample; 0 when every reader is local")
    granularity_run_cost_usd: float = Field(default=0.0, description=(
        "at most what asking the best readers a line, a region and a page at a time adds (#5722); 0 when free"))
    cost_known: bool = Field(description="false when a cloud reader's price is not known: the total is a lower bound")
    sentence: str


class BakeoffList(BaseModel):
    items: list[BakeoffResult]
    readiness: BakeoffReadiness
    next_run: Optional[BakeoffNextRun] = Field(default=None, description=(
        "who would take part in a bake-off started now and what it would cost; null before setup"))


class BakeoffUseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    card: str = Field(description="the candidate's card id")
    scope: Literal["project", "folder"] = Field(default="project", description='Where the choice applies: the whole project, or one folder.')
    folder_id: Optional[str] = Field(default=None, description="the folder, when the scope is a folder")
    granularity: Optional[Literal["lines", "region", "page"]] = Field(default=None, description=(
        "a vision model measured at several granularities is used at this one (#5722); none: its best row's"))


@router.post("/project/bakeoffs", response_model=BakeoffResult, response_model_by_alias=True)
async def start_bakeoff(
    request: Optional[BakeoffStartRequest] = None,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> BakeoffResult:
    """Compare the readers on the project's corrected sample pages: at most two of each kind from what the finder
    found (Kraken, Apple Vision, an MLX vision model from this Mac or Hugging Face, a cloud reader at the person's
    remote endpoints where pages may leave; ruled 2026-10-11, no fixed ranking: the measured best wins; a kind that
    cannot read here is listed with why; `GET` says who and the cost first), and Tesseract for print when it has the
    language,
    each scored by CER and WER by the evaluation job (`evaluation.run`, audited) on the same pages. With
    `step: find-lines`, the line finders instead, each scored by how many checked lines it finds (a
    `compare-line-finders` job). Refused (422) in words, with nothing run, below 100 corrected lines on two pages
    (saying how many more), for a project not set up, or when no candidate can be scored on this Mac."""
    from fichero_server.core.timeutil import utc_now_iso
    from fichero_server.recipes.start import count_pages

    library = _library(db)
    setup = read_project_setup(library)
    if not setup["answers"]:
        raise HTTPException(status_code=422, detail="this project has not been set up: run setup first")
    bakeoff = _bakeoff()
    if request is not None and request.step == "find-lines":
        try:
            record = bakeoff.start_lines(db, library, page_ids=request.page_ids or None,
                                         now=utc_now_iso(timespec="seconds"), started_by=started_by_for(ctx))
            return BakeoffResult(**bakeoff.result(db, library, record["id"]))
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    try:
        a = _answers(setup["answers"])
        record = bakeoff.start(
            db, library, a, known_cards(a, include_not_built=True), page_ids=request.page_ids if request else None,
            volume=a.pages or count_pages(db), now=utc_now_iso(timespec="seconds"),
            named=request.named if request else None,
            run_evaluation=lambda params: registry.invoke(db, "evaluation.run", params, ctx).result["job_id"])
        return BakeoffResult(**bakeoff.result(db, library, record["id"]))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


class MaterialTestStarted(BaseModel):
    job_id: str
    candidates: list[str]
    spares: list[str]
    estimated_cost_usd: float
    cap_usd: float
    pages: int


@router.post("/project/material-tests", response_model=MaterialTestStarted, responses={422: {"model": _ErrorDetail,
                    "description": "refused in one sentence, nothing sent"}})
async def start_material_test(
    request: MaterialTestRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> MaterialTestStarted:
    """Test on these pages (`source.try.test-on-your-material`): the best candidates by measurement then coverage band read the
    given corrected pages, each scored by CER against the correction and kept as its measurement for this language and script.
    Refused (422) in words, before any paid call, for a page with no corrected reading, no cap, an estimate over the cap, or a
    paid model with no listed price that was not accepted."""
    from fichero_server.recipes import material_job
    from fichero_server.recipes.material_test import NotTestable

    library = _library(db)
    setup = read_project_setup(library)
    if not setup["answers"]:
        raise HTTPException(status_code=422, detail="this project has not been set up: run setup first")
    a = _answers(setup["answers"])
    try:
        return MaterialTestStarted(**material_job.start(
            db, library, a, known_cards(a, include_not_built=True), request, started_by=started_by_for(ctx),
            accept=lambda provider, model: registry.invoke(db, "cloud.accept_unpriced", {"provider": provider, "model": model}, ctx)))
    except (NotTestable, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


class MaterialTestStatus(BaseModel):
    job_id: str
    state: str
    reason: Optional[str] = None
    result: Optional[dict[str, Any]] = Field(default=None, description="once it ends: each model's score, cost and seconds a page, and the models skipped with why")


@router.get("/project/material-tests/{job_id}", response_model=MaterialTestStatus)
async def material_test_status(job_id: str, db: Database = Depends(get_library_database)) -> MaterialTestStatus:
    """The run's state and, once it ends, each model's score, cost and seconds a page, and the models skipped with why."""
    from fichero_server.recipes import material_job

    try:
        return MaterialTestStatus(**material_job.status(db, job_id))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/project/bakeoffs", response_model=BakeoffList, response_model_by_alias=True)
async def list_bakeoffs(named: list[str] = Query(default_factory=list, description=(
        "card ids of readers the person wants compared: `next_run` counts them in whatever the cap on readers of "
        "a kind (#5718)")), db: Database = Depends(get_library_database)) -> BakeoffList:
    """Every bake-off kept in the project, newest first, each with its table (`source.try.kept-and-rerunnable`),
    and whether the project has enough corrected lines to run one now (`readiness`, counted as a start is)."""
    from fichero_server.recipes.start import count_pages

    bakeoff, library = _bakeoff(), _library(db)
    pages, _ = bakeoff.ground_truth(db, None)
    answers = read_project_setup(library)["answers"]
    next_run = None
    if answers:
        a = _answers(answers)
        next_run = BakeoffNextRun(**bakeoff.next_run(db, a, known_cards(a, include_not_built=True),
                                                    volume=a.pages or count_pages(db), named=named))
    return BakeoffList(items=[BakeoffResult(**bakeoff.result(db, library, r["id"]))
                              for r in bakeoff.list_records(library)],
                       readiness=BakeoffReadiness(**bakeoff.readiness(pages, bakeoff.unmarked_import_pages(db))),
                       next_run=next_run)


@router.get("/project/bakeoffs/{bakeoff_id}", response_model=BakeoffResult, response_model_by_alias=True)
async def bakeoff_result(bakeoff_id: str, db: Database = Depends(get_library_database)) -> BakeoffResult:
    """A bake-off's pages, its job's state and its table, ranked by the fixed order; the scores are read from
    each model's card, so the table outlives the job row."""
    try:
        return BakeoffResult(**_bakeoff().result(db, _library(db), bakeoff_id))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/project/bakeoffs/{bakeoff_id}/use", response_model=ProjectSetup)
async def use_bakeoff_choice(
    bakeoff_id: str,
    request: BakeoffUseRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> ProjectSetup:
    """Use This: make a scored candidate the reading step's reader for the project or one folder, kept as an
    override on the recipe (for the project, the step's model too), through `project.save_setup` (audited,
    undoable). Refused (422) for a candidate not scored in this bake-off, a folder that is not one, or a
    project with no recipe."""
    from fichero_server.core.timeutil import utc_now_iso
    bakeoff, library = _bakeoff(), _library(db)
    try:
        table = bakeoff.result(db, library, bakeoff_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    card = next((c for c in known_cards(include_not_built=True) if c.id == request.card), None)
    if card is None:
        raise HTTPException(status_code=422, detail="that reader is not one Fichero has a card for")
    if request.scope == "folder" and request.folder_id:  # a folder override runs on that folder's pages (#6135)
        from fichero_server.recipes.runner import folder_scope

        try:
            folder_scope(db, request.folder_id)
        except LookupError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    setup = read_project_setup(library)
    try:
        recipe = bakeoff.use_this(setup["recipe"], table, card, scope=request.scope, folder_id=request.folder_id,
                                  now=utc_now_iso(timespec="seconds"), granularity=request.granularity)
        result = registry.invoke(db, "project.save_setup", {"answers": setup["answers"], "recipe": recipe}, ctx)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _whole_setup(result.result)


# =============================================================================
# The questions About the Material asks from the engine's own list (`designer.material.condition-asked`, #6052).
# =============================================================================


class ConditionQuestion(BaseModel):
    id: str
    name: str = Field(description="the condition's name, as the tick box says it")
    help: str = Field(description="what Fichero does about it, in one line")


class HowOption(BaseModel):
    id: str
    name: str
    consequence: str = Field(description="what choosing it means, in one sentence")
    allowed: bool = Field(description="false: shown greyed with the reason, never hidden")
    reason: Optional[str] = None


class HowQuestions(BaseModel):
    places: list[HowOption] = Field(description="Where should the work run? limited to the places Set Up Fichero allows")
    model_kinds: list[HowOption] = Field(description="Which kind of model? `compare` is the default")
    default_model_kind: str
    matters: list[str] = Field(description="What matters most? one of these")
    proposed_card: Optional[str] = Field(default=None, description="the route card (a to d) the answers sent propose; null when they say nothing")
    default_matters: Optional[str] = Field(default=None, description="what matters most, pre-filled from the places sent (privacy when only this Mac); null: nothing pre-filled")


class QuestionList(BaseModel):
    conditions: list[ConditionQuestion] = Field(description="the condition-of-the-pages tick boxes, in the order they are asked; none is ticked by default")
    how: HowQuestions = Field(description="How do you want to run this: the four questions (`designer.how.*`)")


@router.get("/questions", response_model=QuestionList)
async def questions(places: str = "", matters: str = "", pages: int = 0) -> QuestionList:
    """The one list the app asks About the Material and How from. It invents none (`designer.material.condition-asked`,
    `designer.how.*`). `places`, `matters` and `pages` are the answers so far, comma separated: the answer says the card they propose."""
    from fichero_server.recipes import derived, how as how_module, places as app_places  # lazy: the import budget counts a module per route file
    from fichero_server.recipes.condition import CONDITIONS

    allowed = app_places.get_places()
    said = {"places": [p for p in places.split(",") if p], "matters": matters or None}
    return QuestionList(
        conditions=[ConditionQuestion(id=i, name=n, help=h) for i, n, h in CONDITIONS],
        how=HowQuestions(
            places=[HowOption(**o) for o in how_module.offered_places(allowed)],
            model_kinds=[HowOption(**o) for o in how_module.model_kind_options(
                cloud_allowed=app_places.allows("cloud", allowed), memory_gb=derived.this_mac()["memory_gb"])],
            default_model_kind=how_module.DEFAULT_MODEL_KIND, matters=list(how_module.MATTERS),
            proposed_card=how_module.proposed_card(said, pages), default_matters=how_module.default_matters(said["places"])))


class WhyOfDefault(BaseModel):
    why: str
    because: str = Field(description="the answers that chose it, e.g. 'faded, this mac'")


class RecipeDefaults(BaseModel):
    steps: list[str]
    prepare: list[str] = Field(description="the Prepare Images operations the answers choose")
    model_kind: str
    review: str = Field(description="off, on or unsure-lines")
    cap: str = Field(description="what the cap is proposed from (none, estimate, ...); a figure is shown, never written")
    rows: list[str] = Field(description="the table rows that chose these defaults")
    why: dict[str, WhyOfDefault] = Field(description="by default: the row's sentence and what chose it; a default with no entry says Fichero's usual default")


@router.get("/defaults", response_model=RecipeDefaults)
async def recipe_defaults(materials: str = "", condition: str = "", places: str = "", matters: str = "", pages: int = 0) -> RecipeDefaults:
    """The defaults the answers so far propose, each saying why (`designer.defaults.table`, `designer.defaults.says-why`). Reads, writes nothing."""
    from fichero_server.recipes import defaults  # lazy: the import budget counts a module per route file

    split = lambda text: [t for t in text.split(",") if t]  # noqa: E731
    got = defaults.resolve({"materials": split(materials), "condition": split(condition),
                            "how": {"places": split(places), "matters": matters or None}}, pages)
    return RecipeDefaults(**got)


class Suggestion(BaseModel):
    id: str
    what: str = Field(description="the suggestion, in words")
    why: str = Field(description="the reason, in words")
    from_: str = Field(alias="from", description="the answer or measure that fired it")
    applied: bool = Field(description="whether it is already the project's answer")
    change: str = Field(description="the page or question Change… opens")
    price: Optional[str] = Field(default=None, description="its price in words where it has one")

    model_config = ConfigDict(populate_by_name=True)


class SuggestionList(BaseModel):
    items: list[Suggestion]


@router.get("/suggestions", response_model=SuggestionList, response_model_by_alias=True)
async def suggestions(db: Database = Depends(get_library_database)) -> SuggestionList:
    """The one list of what the project's answers and sample suggest, each with its reason (`wide.suggest.one-list-from-the-engine`).
    The app draws it and reasons about none of it. Reads, writes nothing."""
    import asyncio

    from fichero_server.recipes import suggestions as suggest_module  # lazy: the import budget counts a module per route file
    from fichero_server.recipes.discovery import candidate_installed, step_candidates
    from fichero_server.recipes.prepare_suggest import suggest as sample_says
    from fichero_server.recipes.project import read_saved_answers
    from fichero_server.recipes.start import count_pages

    answers = read_saved_answers(_library(db))
    sample = await asyncio.to_thread(sample_says, db)
    cards = step_candidates(known_cards(include_not_built=False), "read-a-line")
    readers: dict[str, dict[str, list[str]]] = {}
    for script in answers.get("scripts") or []:
        fit = [c for c in cards if c.scripts is None or script in c.scripts]
        readers[script] = {"found": [c.short_name or c.id for c in fit],
                           "installed": [c.short_name or c.id for c in fit if candidate_installed(c)]}
    from fichero_server.recipes.leave_out import sample_findings
    from fichero_server.recipes.prepare_suggest import sample_ids

    findings = await asyncio.to_thread(lambda: sample_findings(db, sample_ids(db.unit_of_work_ids())))
    return SuggestionList(items=[Suggestion(**row) for row in suggest_module.build(answers, count_pages(db), sample, readers, findings)])


class ChainLine(BaseModel):
    job: str
    line: str = Field(description="what feeds this step and what it feeds, in words")
    check_first: bool = Field(description="true for the earliest model steps: their errors carry furthest")


class ChainRisk(BaseModel):
    steps: list[ChainLine]


@router.get("/chain-risk", response_model=ChainRisk)
async def chain_risk(jobs: str) -> ChainRisk:
    """One line per model step of these jobs (comma separated, in the recipe's order): what feeds it and what it feeds, the earliest marked
    check first (`designer.how.chain-risk-on-ready`). From the job registry; the app has no copy."""
    from fichero_server.recipes import chain_risk as chain  # lazy: the import budget counts a module per route file

    return ChainRisk(steps=[ChainLine(**row) for row in chain.lines([j for j in jobs.split(",") if j])])


class TryReading(BaseModel):
    line: str
    text: str


class TryOnPage(BaseModel):
    kind: str = Field(description="always 'try': never the project's own reading, never a run's")
    stage: str
    ran_at: Optional[float] = Field(default=None, description="when the try was kept, epoch seconds")
    model: Optional[str] = None
    readings: list[TryReading]


class TriesOnPage(BaseModel):
    tries: list[TryOnPage]


@router.get("/tries/page/{page_id}", response_model=TriesOnPage)
async def tries_on_page(page_id: str, db: Database = Depends(get_library_database)) -> TriesOnPage:
    """The kept tries that ran on this page, labelled as tries (`wide.try.shown-outside-set-up`): stage, date, model, readings on its lines."""
    from fichero_server.recipes import adopt  # lazy: the import budget counts a module per route file

    return TriesOnPage(tries=[TryOnPage(**t) for t in adopt.tries_on_page(db, page_id)])


class TryAdoptParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stage: str = Field(description="the stage whose kept try Start adopts from")


class TryUnadoptParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reading_ids: list[str]


@registry_action("try.adopt", TryAdoptParams, domains=["representation"], undoable=True,
                 invert=lambda before, after, ctx: ("try.unadopt", {"reading_ids": after["reading_ids"]}) if after and after.get("reading_ids") else None)
def adopt_try(db: Database, params: TryAdoptParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    """Start's first action: adopt a kept try's readings onto the project's own lines where the page and the step's settings are what the try ran
    on (`wide.try.start-reuses-a-matching-try`). Whoever may Start may adopt: it is the same gate as `reading.choose`'s for an agent. One undo."""
    from fichero_server.recipes.adopt import adopt_stage

    got = adopt_stage(db, params.stage, run_id=ctx.run_id or "start")
    return got, ChangeSpec(domains=["representation"], target_ids=got["reading_ids"], before=None, after=got, emit_type="representation.created",
                           document_ids=[])


@registry_action("try.unadopt", TryUnadoptParams, domains=["representation"], undoable=False)
def unadopt_try(db: Database, params: TryUnadoptParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    """The undo of `try.adopt`: each adopted reading is retracted (the row stays), so the page is run again."""
    from fichero_server.api.routes.document.content_representations import RepresentationRetractParams, retract_representation

    for reading_id in params.reading_ids:
        retract_representation(db, RepresentationRetractParams(representation_id=reading_id), ctx)
    return {"retracted": len(params.reading_ids)}, ChangeSpec(domains=["representation"], target_ids=params.reading_ids, before=None,
                                                              after={"retracted": params.reading_ids}, emit_type="representation.retracted", document_ids=[])


class CardEditRequest(BaseModel):
    """The person's corrections to one published card."""

    model_config = ConfigDict(extra="forbid")
    id: str = Field(description="the card's id")
    fields: dict[str, Any] = Field(description="name (short_name), note, languages, scripts, handwriting_scripts, material, "
                                               "licence, cer_published, memory_gb; a list field set to null means any")


class CardEditView(BaseModel):
    id: str
    published: dict[str, Any] = Field(description="the card's editable fields as published")
    edit: dict[str, Any] = Field(description="the person's corrections, empty when none")
    card: dict[str, Any] = Field(description="the card as the runner and the recipe designer read it, edits applied")
    audit_id: Optional[str] = Field(default=None, description="the audit row of an edit or revert just made; Undo reverses it")


def _card_edit_view(card_id: str) -> CardEditView:
    from fichero_server.recipes import cards

    published = cards.published_card(card_id)
    if published is None:
        raise HTTPException(status_code=404, detail=f"{card_id} is not a card Fichero ships")
    edit = cards.card_edits().get(card_id, {})

    def fields(card: Any) -> dict[str, Any]:
        return {name: sorted(v) if isinstance(v := getattr(card, name), frozenset) else v for name in cards.EDITABLE_FIELDS}

    read = next(c for c in cards.all_seed_cards() if c.id == card_id)
    return CardEditView(id=card_id, published=fields(published), edit=edit, card=fields(read))


@router.get("/cards/edit", response_model=CardEditView)
async def get_card_edit(id: str) -> CardEditView:
    """A card beside the person's corrections to it (`models.card.editable`)."""
    return _card_edit_view(id)


@router.put("/cards/edit", response_model=CardEditView, dependencies=[Depends(editor_or_owner_only)])
async def put_card_edit(request: CardEditRequest, db: Database = Depends(get_library_database_for_write),
                        ctx: ActionContext = Depends(action_context)) -> CardEditView:
    """Keep the person's corrections to a card; the published card stays (`card.set_edit`, audited and undoable). 404 for a card
    Fichero does not ship, 422 in words for a field that cannot be edited or a value of the wrong kind."""
    from fichero_server.recipes import cards

    try:
        kept = {**cards.card_edits().get(request.id, {}), **cards.checked_edit(request.id, request.fields)}
        done = registry.invoke(db, "card.set_edit", {"id": request.id, "edit": kept}, ctx)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"{request.id} is not a card Fichero ships") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _card_edit_view(request.id).model_copy(update={"audit_id": done.audit_id})


@router.delete("/cards/edit", response_model=CardEditView, dependencies=[Depends(editor_or_owner_only)])
async def revert_card_edit(id: str, db: Database = Depends(get_library_database_for_write),
                           ctx: ActionContext = Depends(action_context)) -> CardEditView:
    """Revert: let the corrections go, so the published card is the one read again (`card.set_edit` with none kept)."""
    _card_edit_view(id)  # 404 for a card Fichero does not ship
    done = registry.invoke(db, "card.set_edit", {"id": id, "edit": {}}, ctx)
    return _card_edit_view(id).model_copy(update={"audit_id": done.audit_id})


class ProviderModelSearch(BaseModel):
    cards: list[dict[str, Any]] = Field(description="a card per model: provider, price_per_page, usable, usable_words")
    sources: list[dict[str, Any]] = Field(description="a row per provider asked, saying whether it answered and why not")


@router.get("/candidates/provider-models", response_model=ProviderModelSearch)
async def provider_model_candidates(q: str = "") -> ProviderModelSearch:
    """The window's search over the model lists of the cloud providers that are set up (`models.search.includes-provider-catalogs`,
    OpenRouter first): cards with provider, price per page and Usable ("Needs a key at OpenRouter" with no key)."""
    from fichero_server.api.routes.ai.provider_models import live_openrouter_models
    from fichero_server.recipes.provider_search import search_provider_catalogs
    from fichero_server.security.provider_keys import has_api_key

    from fichero_server.recipes import discovery

    found = await search_provider_catalogs(
        q, {"openrouter": ("OpenRouter", live_openrouter_models)}, has_api_key, online=discovery.egress_allowed())
    return ProviderModelSearch(**found)


def _counting_texts(db: Database, rows: list[Any]) -> dict[str, str]:
    from fichero_server.api.routes.document.segment_readings import counting_texts

    return counting_texts(db, rows)


def _job_answers_and_cards(db: Database) -> tuple[Any, list[Any]]:
    a = _answers(read_project_setup(_library(db))["answers"])
    return a, known_cards(a, include_not_built=True)


def _wire_recipe_hooks() -> None:
    """The engine modules take what only the routes layer can read through these hooks (`check_engine_package_layout`)."""
    from fichero_server.recipes import material_job, script_sanity_step

    material_job.LOADER, script_sanity_step.COUNTING_TEXTS = _job_answers_and_cards, _counting_texts


_wire_recipe_hooks()
