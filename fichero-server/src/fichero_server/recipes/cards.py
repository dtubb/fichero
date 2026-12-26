"""Model cards for the recipe rules, read from the shipped seed (`recipes/seed/cards.yaml`).

`source.model.card-id` (`ai/local-runtimes.md` section 1): every card has one id,
`<runtime>:<source>@<version>`. The seed holds only facts the models' own published cards state;
an unstated fact is empty ("any" or unknown), never guessed. Cards a person or a language model
adds later (the finder) join the same list once a person has confirmed their facts.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from fichero_server.recipes.assemble import Card, Measurement

SEED = Path(__file__).parent / "seed" / "cards.yaml"
CARD_ID = re.compile(r"^[a-z]+:[^@\s]+@[^@\s]+$")
#: Licences that may be used without a deliberate choice (`source.model.licence-class`).
OPEN_LICENCES = frozenset({"Apache-2.0", "MIT", "CC-BY-4.0", "GPL-3.0", "BSD-3-Clause", "system",
                           "CC0-1.0", "CC-BY-SA-4.0"})
_OPEN_FOLDED = frozenset(name.lower() for name in OPEN_LICENCES)


def is_open_licence(name: str | None) -> bool:
    """Whether a licence as a record states it (Kraken's repository and the Hub write `cc-by-4.0`,
    `apache-2.0`) is one of the open licences, ignoring case."""
    return (name or "").strip().lower() in _OPEN_FOLDED


def mlx_model_for(pin: dict) -> str | None:
    """The model a Hugging Face pin runs as on this Mac's MLX server, or None: an `mlx-community` build,
    or any repository the MLX store knows (its catalogue, a model Fichero trained, or one found in the
    store, #5519). The one test the Start plan and the bake-off share."""
    if set(pin) != {"hf", "revision"}:
        return None
    repo = str(pin["hf"])
    if repo.startswith("mlx-community/"):
        return repo
    from fichero_server.llm.mlx_model_store import get_mlx_model_store

    return repo if get_mlx_model_store().canonical_id(repo) is not None else None


def lines_per_request_for(model: str) -> int | None:
    """The `lines_per_request` a seed card states for this model id (a Hugging Face pin), or None."""
    return next((c.lines_per_request for c in all_seed_cards()
                 if c.pin.get("hf") == model and c.lines_per_request), None)


def prefill_tokens_for(model: str) -> int | None:
    """The `prefill_tokens` a seed card states for this model id (a Hugging Face pin): how many prompt tokens it
    takes in before the engine's first-token wait runs out (#5648). None: no budget stated, nothing is capped."""
    import yaml

    rows = yaml.safe_load(SEED.read_text(encoding="utf-8"))["cards"]
    return next((int(r["prefill_tokens"]) for r in rows
                 if (r.get("pin") or {}).get("hf") == model and r.get("prefill_tokens")), None)


def _set(value) -> frozenset[str] | None:
    return None if value in (None, "any") else frozenset(value)


def kraken_reader_for(pin: dict) -> str | None:
    """The model id under which this Mac fetches and runs the Kraken reader a Zenodo pin names: the
    catalogue's id, or `kraken-zenodo-<n>` for any other reader in Kraken's repository (fetched
    through the same download job, which checks the record is a Kraken recognition model); a `trained` pin is
    the id of a reader Fichero trained, already on this Mac."""
    from fichero_server.llm.kraken_runtime import KRAKEN_RECOGNITION_MODELS, reader_id_for_doi

    if pin.get("trained"):  # a reader Fichero trained and adopted for this project (#5700)
        return str(pin["trained"])
    if pin.get("trocr"):  # a TrOCR model from Hugging Face, reading the lines Kraken found (#5981)
        from fichero_server.llm.trocr_runtime import reader_id_for_trocr

        return reader_id_for_trocr(str(pin["trocr"]))
    if pin.get("kraken_hf"):  # a Kraken reader hosted on Hugging Face
        from fichero_server.llm.kraken_runtime import reader_id_for_hub

        return reader_id_for_hub(str(pin["kraken_hf"]))
    if not pin.get("zenodo"):
        return None
    return next((rid for rid, row in KRAKEN_RECOGNITION_MODELS.items()
                 if row.get("doi") == pin["zenodo"]), None) or reader_id_for_doi(pin["zenodo"])


def reader_peak_bytes(model_path: str) -> int | None:
    """The measured peak memory of the shipped Kraken reader installed at `model_path` (its card's `memory_gb`), or
    None when no shipped card names that file."""
    from fichero_server.llm.kraken_runtime import recognition_model_path

    for card in all_seed_cards():
        reader_id = kraken_reader_for(card.pin) if card.pin.get("zenodo") else None
        if reader_id and recognition_model_path(reader_id) == model_path:
            return int(card.memory_gb * 1024**3)
    return None


def seed_cards() -> tuple[Card, ...]:
    """The cards the rules choose from: only those whose runtime is in this build."""
    return tuple(c for c in all_seed_cards() if c.runs_here)


#: What a person may correct on a card (`models.card.editable`): field -> how its value is read.
EDITABLE_FIELDS = {"short_name": "text", "note": "text", "licence": "text", "languages": "set", "scripts": "set",
                   "handwriting_scripts": "set", "material": "set", "cer_published": "number", "memory_gb": "number"}
EDITS_FILE = "card_edits.json"


def _edits_path() -> Path:
    from fichero_server.recipes.discovery import _store_root

    return _store_root() / EDITS_FILE


def card_edits() -> dict[str, dict]:
    """The person's corrections, {card id: {field: value}}; none where nothing was edited."""
    import json

    try:
        data = json.loads(_edits_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_edits(edits: dict[str, dict]) -> None:
    import json

    path = _edits_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{EDITS_FILE}.tmp")
    tmp.write_text(json.dumps(edits, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


MAX_TEXT, MAX_WORDS = 2000, 50


def _check_size(name: str, value) -> None:
    """A correction is a few words, never a document."""
    if isinstance(value, str) and len(value) > MAX_TEXT or isinstance(value, list) and (
            len(value) > MAX_WORDS or any(isinstance(v, str) and len(v) > MAX_TEXT for v in value)):
        raise ValueError(f"{name!r} is too long: at most {MAX_TEXT} characters, and {MAX_WORDS} words in a list")


def checked_edit(card_id: str, fields: dict) -> dict:
    """The corrections `fields` as they are kept. KeyError for a card the seed does not hold, ValueError (in words) for a
    field that is not editable or a value of the wrong kind."""
    if all(c.id != card_id for c in published_seed_cards()):
        raise KeyError(card_id)
    clean: dict = {}
    for name, value in fields.items():
        _check_size(name, value)
        kind = EDITABLE_FIELDS.get(name)
        if kind is None:
            raise ValueError(f"{name!r} is not a field of a card that can be edited; choose from {', '.join(EDITABLE_FIELDS)}")
        if kind == "text" and isinstance(value, str):
            clean[name] = value
        elif kind == "set" and (value is None or isinstance(value, list) and all(isinstance(v, str) for v in value)):
            clean[name] = value  # null: any
        elif kind == "number" and (value is None or isinstance(value, (int, float)) and not isinstance(value, bool)):
            clean[name] = value
        else:
            raise ValueError(f"{name!r} takes {'a list of words' if kind == 'set' else 'a number' if kind == 'number' else 'text'}")
    return clean


def set_card_edit(card_id: str, fields: dict) -> dict:
    """Keep the person's corrections to a published card, beside it, over the ones already kept."""
    clean = checked_edit(card_id, fields)
    edits = card_edits()
    edits[card_id] = {**edits.get(card_id, {}), **clean}
    _write_edits(edits)
    return edits[card_id]


def replace_card_edit(card_id: str, edit: dict) -> None:
    """Keep exactly `edit` as the person's corrections to the card; an empty one lets them all go."""
    if edit:
        edits = card_edits()
        edits[card_id] = checked_edit(card_id, edit)
        _write_edits(edits)
    else:
        revert_card_edit(card_id)


def revert_card_edit(card_id: str) -> None:
    """Let the person's corrections to a card go: the published card is the one read again."""
    edits = card_edits()
    if edits.pop(card_id, None) is not None:
        _write_edits(edits)


def _edited(card: Card, edit: dict) -> Card:
    from dataclasses import replace

    def as_set(value):
        return None if value is None else frozenset(value)

    changes: dict = {}
    for name, value in edit.items():
        if name == "scripts":
            changes["scripts"] = as_set(value)
        elif name in ("languages", "handwriting_scripts"):
            changes[name] = as_set(value)
        elif name == "material":
            changes[name] = frozenset(value or ())
        elif name == "cer_published":
            changes[name] = value
        elif name == "memory_gb":
            changes[name] = float(value or 0)
        elif name == "licence":
            changes["licence"], changes["open_licence"] = value, is_open_licence(value)
        else:
            changes[name] = value
    return replace(card, **changes)


def published_card(card_id: str) -> Card | None:
    """The card as published, with none of the person's corrections."""
    return next((c for c in published_seed_cards() if c.id == card_id), None)


def _edits_stamp() -> tuple:
    """Which edits file the cached list was built from: its path, inode, size and time (a write replaces the file)."""
    path = _edits_path()
    try:
        st = path.stat()
    except OSError:
        return (str(path), None)
    return (str(path), st.st_ino, st.st_size, st.st_mtime_ns)


@lru_cache(maxsize=4)
def _applied(stamp: tuple) -> tuple[Card, ...]:
    edits = card_edits()
    return tuple(_edited(c, edits[c.id]) if c.id in edits else c for c in published_seed_cards())


def all_seed_cards() -> tuple[Card, ...]:
    """Every seed card with the person's corrections applied (`models.card.editable`): the runner and the recipe
    designer read this one list, so an edit reaches both. Rebuilt only when the edits file changed."""
    return _applied(_edits_stamp())


@lru_cache(maxsize=1)
def published_seed_cards() -> tuple[Card, ...]:
    """Every seed card as published, those whose runtime is not in this build yet included (`runs_here` False): the
    bake-off names Tesseract for print even before it is bundled, and says why it is not scored."""
    import yaml

    rows = yaml.safe_load(SEED.read_text(encoding="utf-8"))["cards"]
    cards = []
    for row in rows:
        if not CARD_ID.match(row["id"]):
            raise ValueError(f"card id {row['id']!r} is not <runtime>:<source>@<version>")
        cards.append(Card(
            runs_here=row.get("runs_here") is not False,
            id=row["id"],
            pin=dict(row["pin"]),
            jobs=frozenset(row["jobs"]),
            scripts=_set(row.get("scripts")),
            languages=_set(row.get("languages")),
            material=frozenset(row.get("material") or ()),
            runs_on=row.get("runs_on", "this-mac"),
            open_licence=row.get("licence") in OPEN_LICENCES,
            size_gb=float(row.get("size_gb") or 0),
            memory_gb=float(row.get("memory_gb") or 0),
            trainable=bool(row.get("trainable")),
            cer_published=row.get("cer_published"),
            measured=tuple(Measurement(m["script"], m.get("material"), float(m["cer"]), str(m["date"]), int(m["pages"]))
                           for m in row.get("measured") or ()),
            licence=str(row.get("licence") or ""),
            note=str(row.get("note") or ""),
            short_name=str(row.get("short_name") or ""),
            period=tuple(row["period"]) if row.get("period") else None,
            handwriting_scripts=_set(row.get("handwriting_scripts")),
            compare_on=frozenset(row.get("compare_on") or ()),
            offered_only=bool(row.get("offered_only")),
            cost=str(row.get("cost") or ""),
            source_url=str(row.get("source_url") or ""),
            lines_per_request=int(row["lines_per_request"]) if row.get("lines_per_request") else None,
        ))
    return tuple(cards)
