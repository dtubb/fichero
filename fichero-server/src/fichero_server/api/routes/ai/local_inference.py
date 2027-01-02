"""Typed API surface for app-managed local inference providers."""

from __future__ import annotations

import asyncio
import logging
import os
import shlex
import threading
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, Field

from fichero_server.api.routes.auth.accounts import _require_owner_for_writes
from fichero_server.llm.local_inference import (
    ExternalLocalInferenceProcess,
    LocalInferenceCapabilities,
    LocalModelHardwareError,
    LocalModelNotInstalledError,
    LocalInferenceRuntimeMissingError,
    LocalInferenceServiceManager,
    LocalInferenceServiceStatus,
    LocalInferenceValidationError,
    LocalModelCatalogEntry,
    LocalProviderProfile,
    ManagedLocalInferenceProcess,
)
from fichero_server.llm.local_model_facts import get_local_inference_capabilities

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/local-inference", dependencies=[Depends(_require_owner_for_writes)])  # the Mac's runtime is the owner's

DEFAULT_OMLX_PROFILE_ID = "app-omlx"
DEFAULT_OMLX_BASE_URL = "http://localhost:8000/v1"

_MANAGERS: dict[str, LocalInferenceServiceManager] = {}


class LocalInferenceProfileListResponse(BaseModel):
    """Envelope for app-managed local inference provider profiles."""

    items: list[LocalProviderProfile]
    count: int


class LocalInferenceCatalogResponse(BaseModel):
    """Envelope for local model catalog entries."""

    items: list[LocalModelCatalogEntry]
    count: int


class LocalInferenceStartRequest(BaseModel):
    """Request body for starting or warming a local inference profile."""

    timeout_seconds: float | None = Field(default=None, ge=0)


class LocalInferenceValidationResponse(BaseModel):
    """Result of profile validation."""

    valid: bool
    profile: LocalProviderProfile


class LocalInferenceRuntimeJobResponse(BaseModel):
    job_id: str
    state: str
    current: int
    total: int
    percent: float
    message: str
    error: str | None = None


class LocalInferenceRuntimeStatusResponse(BaseModel):
    provisioned: bool
    #: Audio is reported separately from `provisioned`: a runtime with mlx-lm
    #: and mlx-vlm can serve every text and vision model in the catalog even
    #: with no transcriber installed, so it is not "unprovisioned" -- it just
    #: cannot do audio, and says so.
    audio_ready: bool = False
    mlx_lm_version: str | None = None
    mlx_vlm_version: str | None = None
    mlx_whisper_version: str | None = None
    disk_usage_bytes: int = Field(default=0, ge=0)
    python_path: str | None = None
    runtime_dir: str
    job: LocalInferenceRuntimeJobResponse | None = None


class LocalInferenceCapabilitiesResponse(BaseModel):
    system: str
    machine: str
    is_apple_silicon: bool
    subprocess_capable: bool
    physical_memory_bytes: int | None = None
    macos_version: str | None = None


class LocalInferenceModelDownloadJobResponse(BaseModel):
    job_id: str
    model_id: str
    state: str
    current: int
    total: int
    percent: float
    message: str
    error: str | None = None


class LocalInferenceModelDeleteResponse(BaseModel):
    status: str
    freed_bytes: int


def _configured_omlx_profile(model_id: str | None = None) -> LocalProviderProfile:
    """The app-managed oMLX profile serving `model_id`, or the default local model when None.

    The default is Settings › AI's local model, else the vision model chosen for this Mac
    (`local_model_choice.default_local_model`); `FICHERO_OMLX_MODEL` overrides it for development
    only (#5520: it used to be the ONLY way to change the model)."""
    from fichero_server.llm.local_model_choice import default_local_model

    capabilities = get_local_inference_capabilities()
    base_url = (
        os.environ.get("FICHERO_OMLX_BASE_URL")
        or os.environ.get("FICHERO_OMLX_API_BASE")
        or DEFAULT_OMLX_BASE_URL
    )
    model_id = model_id or default_local_model().model_id
    healthcheck_path = os.environ.get("FICHERO_OMLX_HEALTHCHECK_PATH") or "/health"
    command = shlex.split(os.environ["FICHERO_OMLX_COMMAND"]) if os.environ.get("FICHERO_OMLX_COMMAND") else []
    return LocalProviderProfile(
        id=DEFAULT_OMLX_PROFILE_ID,
        name="App-managed oMLX",
        provider_type="omlx",
        model_id=model_id,
        base_url=base_url,
        local_only=True,
        allows_paid_fallbacks=False,
        managed_by_app=True,
        healthcheck_path=healthcheck_path,
        timeout_seconds=float(os.environ.get("FICHERO_OMLX_TIMEOUT_SECONDS", "5.0")),
        max_concurrency=int(os.environ.get("FICHERO_OMLX_MAX_CONCURRENCY", "1")),
        visible_in_ui=True,
        supported=capabilities.subprocess_capable,
        unsupported_reason=None if capabilities.subprocess_capable else "not available on this device",
        python_executable=os.environ.get("FICHERO_OMLX_PYTHON"),
        command=command,
    )


def _local_profiles() -> list[LocalProviderProfile]:
    return [_configured_omlx_profile()]


def _local_catalog_entries() -> list[LocalModelCatalogEntry]:
    # MLX speaks this shape natively; spaCy/Kraken/Whisper are folded in through
    # the coordinator so Settings renders one catalog for every local runtime
    # (Shape A). Each entry is tagged with its provider_type for the UI filter.
    from fichero_server.llm.local_model_catalog import catalog_entries as _extra

    return get_mlx_model_store().list_catalog_entries() + _extra()


def installed_local_model_entries(provider_type: str) -> list[LocalModelCatalogEntry]:
    """The INSTALLED models of one on-device runtime, as Settings lists them.

    Settings' provider rows for MLX/spaCy/Kraken/Whisper read the local
    catalog; the workflow bar and the toolbar model chip read
    ``/api/chat/providers``, which knew only ``app_db`` model rows — and the
    always-present runtimes have none, so those surfaces saw a single
    catalog default (``local-model`` for MLX, which is not a model at all)
    while Settings showed every downloaded model. Same defect class as #4560,
    one endpoint over. This is the one seam both read, so they cannot drift.

    Best-effort: a runtime whose status probe throws (Kraken venv missing,
    HF cache unreadable) yields ``[]`` with a warning rather than failing the
    whole provider list — the caller falls back to the catalog default.
    """
    import logging

    try:
        return [
            entry
            for entry in _local_catalog_entries()
            # `use_enum_values` stores the raw value; tolerate an enum too.
            if entry.installed
            and getattr(entry.provider_type, "value", entry.provider_type) == provider_type
        ]
    except Exception as exc:  # pragma: no cover - probe failures are environmental
        logging.getLogger(__name__).warning(
            "Installed local models for %s could not be listed: %s", provider_type, exc
        )
        return []


def _new_manager(profile: LocalProviderProfile) -> LocalInferenceServiceManager:
    from fichero_server.llm.mlx_in_process import InProcessLocalInferenceProcess, runs_in_process

    if not profile.managed_by_app:
        process = ExternalLocalInferenceProcess()
    elif runs_in_process() and not profile.command:
        # The app's engine: MLX is bundled and runs here (#4973); a dev engine starts its own Python.
        process = InProcessLocalInferenceProcess(profile)
    else:
        process = ManagedLocalInferenceProcess(profile)
    manager = LocalInferenceServiceManager(profile, process)
    _MANAGERS[profile.id] = manager
    return manager


def _manager_for_profile(profile_id: str) -> LocalInferenceServiceManager:
    """The one manager for this profile's port. A manager whose server is up is kept, whatever
    model it serves (its status says which): replacing it would orphan the process on the port.
    A stopped one is rebuilt when the default model has changed since."""
    profile = _profile_by_id(profile_id)
    existing = _MANAGERS.get(profile_id)
    if existing is not None and (existing.profile == profile or existing.process.is_running()):
        return existing
    return _new_manager(profile)


#: A model server the engine started is stopped after this long with no request (#5529): it holds its
#: model's weights (an idle `mlx_vlm.server` held ~5.7 GB) and does not let them go by itself.
#: Starting one again takes 30-300 s, so the gap is long enough that a run's steps, each asking for
#: the model in turn, keep it; every request asks again first (`manager_serving`), which re-arms it.
IDLE_STOP_SECONDS = 600.0
_IDLE_TIMERS: dict[str, threading.Timer] = {}


def _stop_when_idle(manager: LocalInferenceServiceManager) -> None:
    """(Re)arm the idle stop of an engine-started server; called each time a request is to use it."""
    if not manager.profile.managed_by_app:
        return  # a server the person runs themselves is theirs to stop
    old = _IDLE_TIMERS.pop(manager.profile.id, None)
    if old is not None:
        old.cancel()
    timer = threading.Timer(IDLE_STOP_SECONDS, _stop_if_still_idle, args=(manager,))
    timer.daemon = True
    _IDLE_TIMERS[manager.profile.id] = timer
    timer.start()


#: Runs holding the served model through one batch: a recipe batch's text steps come after spaCy's, and a
#: spaCy step over 500 pages can outlast the idle stop, which would load the model a second time
#: (`source.recipe.step-major-per-batch`). A hold never blocks the lane's own release.
_HELD: dict[str, frozenset[str]] = {}  # owner -> the served model ids it still has steps for


def hold_served_models(owner: str, models: frozenset[str] | set[str]) -> None:
    if models:
        _HELD[owner] = frozenset(models)


def let_go_served_models(owner: str) -> None:
    _HELD.pop(owner, None)


def served_models_held(model_id: str | None = None) -> bool:
    """Whether a run holds the served model (this one, when named)."""
    return any(model_id is None or model_id in models for models in _HELD.values())


def _stop_if_still_idle(manager: LocalInferenceServiceManager) -> None:
    if served_models_held(manager.profile.model_id):  # a run's batch still has steps to ask this model: look again later
        _stop_when_idle(manager)
        return
    if _MANAGERS.get(manager.profile.id) is manager and manager.process.is_running():
        # On this timer's own loop: the process stop falls back to signals when its handle belongs
        # to the loop that started it (`ManagedLocalInferenceProcess.stop`).
        asyncio.run(manager.stop())


#: How long the lane's release waits for calls still using the served model before it leaves the server loaded, and how often it looks.
SERVED_RELEASE_WAIT_SECONDS = 180.0
_RELEASE_LOOK_AGAIN_SECONDS = 0.5


def release_served_models(reason: str = "") -> bool:
    """Stop every model server the ENGINE started, so its weights leave memory; True when none of them is left running (the lane may
    then load another heavy model), False when one stays because a call is still reading from it
    (`activity.lane.small-mac-one-heavy-model`, ## 844). No new read enters while this waits (`local_inference.begin_release`)."""
    from fichero_server.llm.local_inference import begin_release, end_release

    begin_release()
    try:
        _stopped, kept = _stop_served(reason)
    finally:
        end_release()
    return kept == 0


def stop_served_models(reason: str = "") -> int:
    """`release_served_models`, returning how many servers it stopped. The model lane calls the release before a heavy Kraken load
    on a Mac with 16 GB or less; the next request starts the server again (30 to 300 s). A server the person runs themselves is
    theirs, never stopped here."""
    from fichero_server.llm.local_inference import begin_release, end_release

    begin_release()
    try:
        return _stop_served(reason)[0]
    finally:
        end_release()


def _stop_served(reason: str) -> tuple[int, int]:
    """(servers stopped, servers kept). A server with a call still reading from it is not stopped until the call ends
    (`SERVED_RELEASE_WAIT_SECONDS`); then it is kept, with the reason logged."""
    import time

    from fichero_server.llm.local_inference import reads_in_flight

    stopped = kept = 0
    for manager in list(_MANAGERS.values()):
        if not manager.profile.managed_by_app or not manager.process.is_running():
            continue
        deadline = time.monotonic() + SERVED_RELEASE_WAIT_SECONDS
        while (busy := reads_in_flight()) and time.monotonic() < deadline:
            time.sleep(_RELEASE_LOOK_AGAIN_SECONDS)
        if busy:
            logger.warning("the served model of %s stays loaded: %d call(s) still using it after %.0f s (%s)",
                           manager.profile.id, busy, SERVED_RELEASE_WAIT_SECONDS, reason)
            kept += 1
            continue
        timer = _IDLE_TIMERS.pop(manager.profile.id, None)
        if timer is not None:
            timer.cancel()
        logger.info("stopping the served model of %s: %s", manager.profile.id, reason)
        asyncio.run(manager.stop())  # the caller is a lane thread with no loop of its own
        stopped += 1
    return stopped, kept


#: The run that loaded each served model (keyed by profile id). While that run is live, another run's switch to a different
#: model waits for it, so a run keeps its model until it ends (#9373).
_SERVED_HOLDER: dict[str, str] = {}


def _requesting_run() -> str | None:
    from fichero_server.workflows.node_context import get_current_node

    node = get_current_node()
    return (node.run_id or None) if node else None


def _holder_still_running(profile_id: str, requester: str | None) -> str | None:
    """The other run that holds the served model, while it is still live; None when nobody else holds it."""
    from fichero_server.execution import jobs

    holder = _SERVED_HOLDER.get(profile_id)
    if holder is None or holder == requester:
        return None
    return holder if holder in jobs.live_run_ids() else None


def _claim_served(profile: LocalProviderProfile, requester: str | None) -> None:
    """The requesting run holds the served model unless another live run already does. Its row says so (Activity, #9373)."""
    from fichero_server.execution import jobs

    if requester is not None and _holder_still_running(profile.id, requester) is None:
        _SERVED_HOLDER[profile.id] = requester
        jobs.note_call_reason(f"Holds the local model server ({profile.model_id})")


async def _wait_for_reads_before_switch(existing: LocalInferenceServiceManager, requester: str | None) -> None:
    """A switch stops the served model only after the calls still reading from it end, and after the run holding it ends
    (#9373: the 8B was stopped under another run's read). Past `SERVED_RELEASE_WAIT_SECONDS` the switch is refused with the
    reason, and the server keeps running."""
    import time

    from fichero_server.execution import jobs
    from fichero_server.llm import LocalModelUnavailableError
    from fichero_server.llm.local_inference import reads_in_flight

    model = existing.profile.model_id
    deadline = time.monotonic() + SERVED_RELEASE_WAIT_SECONDS
    while True:
        busy = reads_in_flight()
        holder = _holder_still_running(existing.profile.id, requester)
        if (not busy and holder is None) or time.monotonic() >= deadline:
            break
        if holder is not None:
            jobs.note_call_reason(f"Waiting for the local model server: {holder} holds {model}")
        await asyncio.sleep(_RELEASE_LOOK_AGAIN_SECONDS)
    if holder is not None:
        raise LocalModelUnavailableError(
            f"{model} is held by run {holder}, which is still running: the switch to another local model is refused "
            f"and {model} keeps running. Try again when that run ends.")
    if busy:
        raise LocalModelUnavailableError(
            f"{model} is still serving another run: {busy} call(s) still reading from it after "
            f"{SERVED_RELEASE_WAIT_SECONDS:.0f} s, so the switch is refused and the model keeps running. Try again when "
            "those runs end.")


async def manager_serving(model_id: str) -> LocalInferenceServiceManager:
    """The manager whose server serves `model_id`, switching models if another is loaded (#5520).

    One server, one port, one model in memory: a step that asks for a different installed model
    stops (unloads) the one running and gets a manager for the one it asked for, which starts on
    demand. The caller has already checked this Mac can serve it (`local_model_problem`), so a
    refusal never costs the running server."""
    profile = _configured_omlx_profile(model_id)
    requester = _requesting_run()
    existing = _MANAGERS.get(profile.id)
    if existing is not None and existing.profile == profile:
        _stop_when_idle(existing)
        _claim_served(profile, requester)
        return existing
    if existing is not None:
        await _wait_for_reads_before_switch(existing, requester)
        await existing.stop()
        # Another caller may have switched while this one waited for the stop (#5534): use its
        # manager rather than start a second server on the same port.
        current = _MANAGERS.get(profile.id)
        if current is not None and current is not existing and current.profile == profile:
            _stop_when_idle(current)
            _claim_served(profile, requester)
            return current
    manager = _new_manager(profile)
    _stop_when_idle(manager)
    _claim_served(profile, requester)
    return manager


def engine_started_servers() -> list:
    """The processes of the model servers this engine started (running or not): what a request that
    failed mid-read looks at to tell whether its server died (#5537)."""
    return [m.process for m in list(_MANAGERS.values()) if m.profile.managed_by_app]


def model_server_pids() -> list[int]:
    """The process ids of the model servers this engine started that are running now (#5537: the
    run's peak memory counts them)."""
    pids = []
    for manager in list(_MANAGERS.values()):
        process = getattr(manager.process, "_process", None)
        if manager.profile.managed_by_app and process is not None and process.returncode is None:
            pids.append(process.pid)
    return pids


async def shutdown_managed_local_inference_services() -> None:
    """Stop every server the engine started, as the engine ends (a server the engine never got to
    stop, killed or crashed, ends itself: `local_inference.DIES_WITH_ITS_ENGINE`)."""
    for timer in list(_IDLE_TIMERS.values()):
        timer.cancel()
    _IDLE_TIMERS.clear()
    for manager in list(_MANAGERS.values()):
        if manager.profile.managed_by_app:
            # A page reading on it says the engine was shutting down, not that its server died (#5606).
            manager.process.stopped_for_shutdown = True
            await manager.stop()


def _profile_by_id(profile_id: str) -> LocalProviderProfile:
    for profile in _local_profiles():
        if profile.id == profile_id:
            return profile
    raise HTTPException(status_code=404, detail=f"Local inference profile not found: {profile_id}")


def _runtime_status_response() -> LocalInferenceRuntimeStatusResponse:
    payload = get_mlx_runtime().status()
    job = payload.get("job")
    return LocalInferenceRuntimeStatusResponse(
        provisioned=bool(payload["provisioned"]),
        audio_ready=bool(payload.get("audio_ready")),
        mlx_lm_version=payload.get("mlx_lm_version"),
        mlx_vlm_version=payload.get("mlx_vlm_version"),
        mlx_whisper_version=payload.get("mlx_whisper_version"),
        disk_usage_bytes=int(payload.get("disk_usage_bytes", 0)),
        python_path=payload.get("python_path"),
        runtime_dir=str(payload["runtime_dir"]),
        job=LocalInferenceRuntimeJobResponse(**job) if isinstance(job, dict) else None,
    )


def _capabilities_response() -> LocalInferenceCapabilitiesResponse:
    payload: LocalInferenceCapabilities = get_local_inference_capabilities()
    return LocalInferenceCapabilitiesResponse(**payload.model_dump())


@router.get("/profiles", response_model=LocalInferenceProfileListResponse)
async def list_local_inference_profiles() -> LocalInferenceProfileListResponse:
    """List app-managed local inference profiles available to the app."""
    profiles = _local_profiles()
    return LocalInferenceProfileListResponse(items=profiles, count=len(profiles))


@router.get("/catalog", response_model=LocalInferenceCatalogResponse)
async def list_local_inference_catalog() -> LocalInferenceCatalogResponse:
    """List local inference model catalog entries for configured profiles."""
    entries = _local_catalog_entries()
    return LocalInferenceCatalogResponse(items=entries, count=len(entries))


@router.get("/capabilities", response_model=LocalInferenceCapabilitiesResponse)
async def get_local_inference_capabilities_route() -> LocalInferenceCapabilitiesResponse:
    """Return cached machine facts for local-model support gating."""
    return _capabilities_response()


@router.post("/profiles/validate", response_model=LocalInferenceValidationResponse)
async def validate_local_inference_profile(
    profile: LocalProviderProfile,
) -> LocalInferenceValidationResponse:
    """Validate a local provider profile against no-cloud invariants."""
    return LocalInferenceValidationResponse(valid=True, profile=profile)


@router.get(
    "/profiles/{profile_id}/status",
    response_model=LocalInferenceServiceStatus,
)
async def get_local_inference_status(
    profile_id: Annotated[str, Path(min_length=1)],
) -> LocalInferenceServiceStatus:
    """Return current lifecycle status for an app-managed local provider."""
    manager = _manager_for_profile(profile_id)
    return manager.status()


@router.post(
    "/profiles/{profile_id}/health",
    response_model=LocalInferenceServiceStatus,
)
async def check_local_inference_health(
    profile_id: Annotated[str, Path(min_length=1)],
) -> LocalInferenceServiceStatus:
    """Poll health for an app-managed local provider."""
    manager = _manager_for_profile(profile_id)
    return await manager.health()


@router.post(
    "/profiles/{profile_id}/start",
    response_model=LocalInferenceServiceStatus,
)
async def start_local_inference_profile(
    profile_id: Annotated[str, Path(min_length=1)],
    request: LocalInferenceStartRequest | None = None,
) -> LocalInferenceServiceStatus:
    """Start or warm an app-managed local provider and wait for health."""
    manager = _manager_for_profile(profile_id)
    try:
        return await manager.start(
            timeout_seconds=request.timeout_seconds if request is not None else None
        )
    except LocalInferenceValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except LocalInferenceRuntimeMissingError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except LocalModelHardwareError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except LocalModelNotInstalledError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post(
    "/profiles/{profile_id}/stop",
    response_model=LocalInferenceServiceStatus,
)
async def stop_local_inference_profile(
    profile_id: Annotated[str, Path(min_length=1)],
) -> LocalInferenceServiceStatus:
    """Mark an app-managed local provider stopped."""
    manager = _manager_for_profile(profile_id)
    return await manager.stop()


@router.get("/runtime", response_model=LocalInferenceRuntimeStatusResponse)
async def get_local_inference_runtime_status() -> LocalInferenceRuntimeStatusResponse:
    """Return MLX runtime provisioning status for the managed oMLX sidecar."""
    return _runtime_status_response()


@router.post("/runtime/provision", response_model=LocalInferenceRuntimeStatusResponse)
async def provision_local_inference_runtime() -> LocalInferenceRuntimeStatusResponse:
    """Start or reuse the coalesced MLX runtime provisioning job."""
    await get_mlx_runtime().start_provision()
    return _runtime_status_response()


@router.delete("/runtime", response_model=LocalInferenceRuntimeStatusResponse)
async def remove_local_inference_runtime() -> LocalInferenceRuntimeStatusResponse:
    """Remove the dedicated MLX runtime venv when it is not provisioning."""
    try:
        get_mlx_runtime().remove()
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _runtime_status_response()


# A model downloads through ONE path: `POST /api/local-models/download/{runtime}/{model}` (the `model.download`
# action), a `download-model` job Activity lists (#5620, `source.find.one-download-path`). The download, poll
# and cancel routes that were here were a second path, outside Activity, and are gone.


@router.delete(
    "/models/{model_id:path}",
    response_model=LocalInferenceModelDeleteResponse,
)
def delete_local_inference_model(
    model_id: Annotated[str, Path(min_length=1)],
) -> LocalInferenceModelDeleteResponse:
    """Delete one local model — MLX snapshot, Whisper weights, or Kraken venv.

    spaCy models are pip packages, so their delete refuses with how to remove
    them (a 409) rather than pretending this app can.
    """
    from fichero_server.llm.local_model_catalog import (
        get_local_model_coordinator,
        owns,
    )

    try:
        if owns(model_id):
            freed = get_local_model_coordinator().delete(model_id)
        else:
            freed = get_mlx_model_store().delete(model_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return LocalInferenceModelDeleteResponse(status="ok", freed_bytes=freed)


def get_mlx_model_store():
    from fichero_server.llm.mlx_model_store import get_mlx_model_store as _get  # lazy: the app import budget (#5798)

    return _get()


def get_mlx_runtime():
    from fichero_server.llm.mlx_runtime import get_mlx_runtime as _get  # lazy: the app import budget (#5798)

    return _get()
