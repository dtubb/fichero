"""Per-runtime run settings the Models and Compute window edits (`models.settings.run-knobs`, #6588).

Kept in the app settings under `models.run_settings` as {runtime: {knob: value}}; a knob not set is None and the engine's own
rule applies. Only knobs the engine reads are listed: Kraken's pages at once, threads a page, lines per batch and device.
A value outside its range is refused (ValueError), never clamped. `cost` says what a setting asks of this Mac: its memory
from the engine's own per-page figure, its time "—" until a measurement exists.
"""
from __future__ import annotations

import json
import time
from typing import Any

SETTING_KEY = "models.run_settings"
#: runtime -> knob -> (kind, low, high or the allowed words)
KNOBS: dict[str, dict[str, tuple[Any, ...]]] = {
    "kraken": {"pages_at_once": ("int", 1, 16), "threads": ("int", 1, 64), "batch_size": ("int", 1, 64),
               "device": ("choice", ("auto", "cpu", "gpu"))},
    "trocr": {"batch_size": ("int", 1, 64)},
}


#: (app db, read at monotonic seconds, data): Kraken reads a knob per page, so the stored JSON is kept for a few seconds
#: (another process may save it) and dropped at once by a save in this one.
_CACHE_SECONDS = 5.0
_cache: tuple[Any, float, dict[str, dict[str, Any]]] | None = None


def _stored() -> dict[str, dict[str, Any]]:
    global _cache
    from fichero_server.db.app import get_app_db

    db = get_app_db()
    now = time.monotonic()
    if _cache and _cache[0] is db and now - _cache[1] < _CACHE_SECONDS:
        return _cache[2]
    raw = db.get_setting(SETTING_KEY)
    data = json.loads(raw) if raw else {}
    data = data if isinstance(data, dict) else {}
    _cache = (db, now, data)
    return data


def run_settings(runtime: str) -> dict[str, Any]:
    """The knobs the person set for `runtime`; every knob of the runtime is a key, None where unset. Unknown runtime: KeyError."""
    saved = _stored().get(runtime) or {}
    return {knob: saved.get(knob) for knob in KNOBS[runtime]}


def validate(runtime: str, values: dict[str, Any]) -> dict[str, Any]:
    """`values` checked against the runtime's knobs; ValueError naming the knob and its range. None un-sets a knob."""
    known = KNOBS[runtime]
    out: dict[str, Any] = {}
    for knob, value in values.items():
        if knob not in known:
            raise ValueError(f"{runtime} has no setting {knob!r}; it has {sorted(known)}")
        if value is None:
            out[knob] = None
            continue
        spec = known[knob]
        if spec[0] == "int":
            if isinstance(value, bool) or not isinstance(value, int) or not spec[1] <= value <= spec[2]:
                raise ValueError(f"{knob} must be a whole number from {spec[1]} to {spec[2]}, not {value!r}")
        elif value not in spec[1]:
            raise ValueError(f"{knob} must be one of {list(spec[1])}, not {value!r}")
        out[knob] = value
    return out


def save_run_settings(runtime: str, values: dict[str, Any]) -> dict[str, Any]:
    """Merge `values` into the runtime's saved knobs and return all of them."""
    changed = validate(runtime, values)
    from fichero_server.db.app import get_app_db

    global _cache
    data = dict(_stored())
    data[runtime] = {**run_settings(runtime), **changed}
    get_app_db().set_setting(SETTING_KEY, json.dumps(data))
    _cache = None
    return run_settings(runtime)


def cost(runtime: str, values: dict[str, Any]) -> dict[str, Any]:
    """What `values` ask of this Mac: `memory_bytes` is the model's own need plus each page read at once beyond it (the
    engine's per-page figure, the pages_at_once set or the engine's own number now); `seconds_per_page` is None, not
    measured here."""
    if runtime == "trocr":
        return {"memory_bytes": None, "seconds_per_page": None}
    if runtime != "kraken":
        raise KeyError(runtime)
    from fichero_server.llm import kraken_runtime

    pages = values.get("pages_at_once") or kraken_runtime.pages_at_once(False)
    return {"memory_bytes": kraken_runtime.kraken_need_bytes() + max(0, pages - 1) * kraken_runtime._PAGE_BYTES,
            "seconds_per_page": None}


def defaults(runtime: str) -> dict[str, dict[str, Any]]:
    """What Auto means for each knob on this Mac now, and why: {knob: {"value", "reason"}}. The engine's own rule, never a
    saved value."""
    if runtime == "trocr":
        return {"batch_size": {"value": 1, "reason": "one line at a time: a batch pads every line to the widest in it"}}
    if runtime != "kraken":
        raise KeyError(runtime)
    from fichero_server.core.compute_preferences import DEFAULTS
    from fichero_server.core.cores import cores_available
    from fichero_server.llm import kraken_runtime

    pages, held = kraken_runtime.pages_at_once_and_why(True)
    cores, _ = cores_available()
    return {
        "pages_at_once": {"value": pages, "reason": held or "the performance cores, held down by the free memory"},
        "threads": {"value": kraken_runtime.threads_each(cores, pages),
                    "reason": f"the {cores} cores shared by the pages read at once"},
        "batch_size": {"value": 1, "reason": "one line at a time: a batch pads every line to the widest in it"},
        "device": {"value": DEFAULTS["device"], "reason": "the compute preference (Auto reads on the CPU)"},
    }


def script_heights() -> dict[str, Any]:
    """The line finder's measured network height and base per script (read-only: #6752). `default` is a script not measured."""
    from fichero_server.llm.kraken_script_defaults import DEFAULT, _BY_SCRIPT

    return {"default": {"height": DEFAULT.height, "base": DEFAULT.base},
            "scripts": {code: {"height": d.height, "base": d.base} for code, d in sorted(_BY_SCRIPT.items())}}


# --- per model, per place (`models.run-settings.per-model`, #6588) --------------------------------------------------------
#: kind of model -> knob -> (kind, low, high or the allowed words). A model's kind is its runtime's, or "cloud" at a cloud place.
MODEL_KNOBS: dict[str, dict[str, tuple[Any, ...]]] = {
    "kraken": {"max_image_side": ("int", 256, 8192), "lines_at_once": ("int", 1, 64), "device": ("choice", ("auto", "cpu", "gpu")),
               "threads": ("int", 1, 64), "precision": ("choice", ("auto", "float32", "float16"))},
    "yolo": {"image_size": ("int", 320, 2048), "pages_at_once": ("int", 1, 16), "device": ("choice", ("auto", "cpu", "gpu")),
             "confidence": ("float", 0.01, 0.99)},
    "mlx": {"quantised_build": ("choice", ("auto", "4bit", "8bit")), "max_image_side": ("int", 256, 8192),
            "context_tokens": ("int", 512, 262144), "output_tokens": ("int", 16, 65536)},
    "cloud": {"calls_at_once": ("int", 1, 32)},
}
MODEL_SETTING_KEY = "models.model_run_settings"
_KIND_OF_PROVIDER = {"Kraken": "kraken", "YOLO layout": "yolo", "MLX": "mlx"}


def kind_of(row: dict[str, Any]) -> str | None:
    """The kind of run settings a model row has, or None when the engine reads none for it."""
    if row["place"] == "cloud":
        return "cloud"
    return _KIND_OF_PROVIDER.get(row["provider"])


def _stored_by_model() -> dict[str, dict[str, Any]]:
    from fichero_server.db.app import get_app_db

    raw = get_app_db().get_setting(MODEL_SETTING_KEY)
    data = json.loads(raw) if raw else {}
    return data if isinstance(data, dict) else {}


def model_settings(kind: str, model_id: str) -> dict[str, Any]:
    """The knobs set for this model (its id carries its place); every knob of its kind is a key, None where it is on Auto."""
    saved = _stored_by_model().get(model_id) or {}
    return {knob: saved.get(knob) for knob in MODEL_KNOBS[kind]}


def validate_model(kind: str, values: dict[str, Any]) -> dict[str, Any]:
    """`values` checked against the kind's knobs: ValueError in words naming the knob and its range. None puts a knob on Auto."""
    known = MODEL_KNOBS[kind]
    out: dict[str, Any] = {}
    for knob, value in values.items():
        if knob not in known:
            raise ValueError(f"A {kind} model has no setting {knob!r}; it has {sorted(known)}")
        spec = known[knob]
        if value is None:
            out[knob] = None
        elif spec[0] == "choice":
            if value not in spec[1]:
                raise ValueError(f"{knob} must be one of {list(spec[1])}, not {value!r}")
            out[knob] = value
        else:
            number = isinstance(value, (int, float)) and not isinstance(value, bool) and (spec[0] == "float" or isinstance(value, int))
            if not number or not spec[1] <= value <= spec[2]:
                word = "a whole number" if spec[0] == "int" else "a number"
                raise ValueError(f"{knob} must be {word} from {spec[1]} to {spec[2]}, not {value!r}")
            out[knob] = value
    return out


def save_model_settings(kind: str, model_id: str, values: dict[str, Any]) -> dict[str, Any]:
    """Merge `values` into the model's saved knobs and return all of them; a model with every knob on Auto keeps no entry."""
    changed = validate_model(kind, values)
    from fichero_server.db.app import get_app_db

    data = dict(_stored_by_model())
    merged = {**model_settings(kind, model_id), **changed}
    kept = {k: v for k, v in merged.items() if v is not None}
    if kept:
        data[model_id] = kept
    else:
        data.pop(model_id, None)
    get_app_db().set_setting(MODEL_SETTING_KEY, json.dumps(data))
    return model_settings(kind, model_id)
