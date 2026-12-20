"""The experiment record, its canonical hash and the validator (`mql.exp.record-is-complete`,
`mql.propose.validated-before-review`, #8125; spec `compute/model-quality-loop.md`, section 1).

A record names the cell (step, language, script) and one configuration of three kinds. Its hash covers the cell and
the configuration only, so two Macs hash one record to one value; the place, the estimate and the cap are routing
facts and are not hashed. `refusal` is the code that turns a proposal away before any model reviews it.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

from fichero_server.recipes.cards import is_open_licence

CONFIGURATION, FINE_TUNE, DISTIL = "configuration", "fine-tune", "distil"
KINDS = (CONFIGURATION, FINE_TUNE, DISTIL)
LOCAL_PLACES = frozenset({"local"})


class InvalidExperiment(ValueError):
    """A record that is incomplete; the message names the field."""


@dataclass(frozen=True)
class ExperimentRecord:
    step: str
    language: str
    kind: str
    model: str
    model_revision: str
    model_licence: str
    script: str = ""
    prompt: str = ""
    settings: dict[str, Any] = field(default_factory=dict)
    preprocessing: tuple = ()
    postprocessing: tuple = ()
    trainer: str = ""
    seed: int | None = None
    data_set: str = ""
    data_hash: str = ""
    teacher: dict[str, Any] = field(default_factory=dict)
    teacher_set_hash: str = ""
    # Routing facts: checked, never hashed.
    place: str = "local"
    data_classes: tuple[str, ...] = ()
    estimated_cost: float = 0.0
    cost_cap: float = 0.0

    @property
    def cell(self) -> tuple[str, str, str]:
        return (self.step, self.language, self.script)


_ROUTING = {"place", "data_classes", "estimated_cost", "cost_cap"}
_ALWAYS = ("step", "kind", "model", "model_revision")
_TRAINED = ("trainer", "seed", "data_set", "data_hash")
_TEACHER = ("model", "revision", "prompt", "settings")


def missing_field(record: ExperimentRecord) -> str | None:
    """The first field a record lacks that changes its output, or None."""
    if record.kind not in KINDS:
        return "kind"
    needed = list(_ALWAYS) + ([] if record.kind == CONFIGURATION else list(_TRAINED))
    if record.kind == DISTIL:
        needed += ["teacher_set_hash"]
    for name in needed:
        if getattr(record, name) in ("", None):
            return name
    if record.kind == DISTIL:
        for name in _TEACHER:
            if name not in record.teacher:
                return f"teacher.{name}"
    return None


def require_complete(record: ExperimentRecord) -> None:
    name = missing_field(record)
    if name:
        raise InvalidExperiment(f"The experiment record is missing {name}.")


def record_hash(record: ExperimentRecord) -> str:
    """SHA-256 over the canonical JSON of the cell and the configuration (sorted keys, no spacing)."""
    body = {k: v for k, v in dataclasses.asdict(record).items() if k not in _ROUTING}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def refusal(record: ExperimentRecord, already_run: set[tuple[tuple[str, str, str], str]]) -> str | None:
    """Why a proposal is turned away before review, or None. `already_run` holds (cell, hash) pairs from the log."""
    name = missing_field(record)
    if name:
        return f"incomplete: missing {name}"
    if (record.cell, record_hash(record)) in already_run:
        return "already run on this cell: an identical record has a result in the log"
    if not is_open_licence(record.model_licence):
        return f"licence not open: {record.model_licence or 'none stated'}"
    if record.estimated_cost > record.cost_cap:
        return f"estimate {record.estimated_cost:g} is over the experiment cap {record.cost_cap:g}"
    if "library" in record.data_classes and record.place not in LOCAL_PLACES:
        return f"route: library data stays on this Mac, not {record.place}"
    return None
