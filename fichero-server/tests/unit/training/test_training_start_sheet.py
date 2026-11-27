"""Step 1.5 (#5440, #5894): one start sheet from the recipe lists this Mac, Hugging Face and the cluster with their cost,
time and the set's size, and refuses a place the app does not allow; the bake-off's lines become a set the trainer reads,
each with its check level, and only a private dataset takes them. Nothing is trained, run or sent."""
from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from fichero_server.training import bakeoff_lines as bl

class _LateModule:
    """A module the step builds, read on first use, so a base without it fails by assertion."""

    def __init__(self, name: str) -> None:
        self._name = name

    def __getattr__(self, attr: str):
        try:
            module = importlib.import_module(self._name)
        except ImportError as exc:
            raise AssertionError(f"{self._name} does not exist yet: {exc}") from exc
        return getattr(module, attr)


start_sheet = _LateModule("fichero_server.training.start_sheet")

FIGURES = {"this-mac": {"cost_usd": 0.0, "minutes": 95}, "huggingface": {"cost_usd": 1.2, "minutes": 20},
           "acenet": {"cost_usd": 0.0, "minutes": 40}}


def _sheet(**kw):
    return start_sheet.build(recipe="kraken-recognition", base_model="kraken-mccatmus", pages=8, lines=210, figures=FIGURES, **kw)


def test_the_sheet_lists_every_place_with_its_figures_and_the_sets_size():
    sheet = _sheet()
    assert [p["place"] for p in sheet["places"]] == ["this-mac", "huggingface", "acenet"]
    hf = sheet["places"][1]
    assert hf["cost_usd"] == 1.2 and hf["minutes"] == 20 and hf["allowed"] is True and hf["refusal"] is None
    assert sheet["set"] == {"pages": 8, "lines": 210}
    assert sheet["recipe"] == "kraken-recognition" and sheet["base_model"] == "kraken-mccatmus"


def test_a_place_with_no_figure_says_so_instead_of_a_guess():
    sheet = start_sheet.build(recipe="r", base_model="b", pages=1, lines=1, figures={})
    assert sheet["places"][0]["cost_usd"] is None and sheet["places"][0]["minutes"] is None


def test_a_place_the_app_does_not_allow_is_refused_in_words(monkeypatch):
    from fichero_server.recipes import places

    monkeypatch.setattr(places, "get_places", lambda: ["this-mac"])
    sheet = _sheet()
    hf = sheet["places"][1]
    assert hf["allowed"] is False and "Hugging Face" in hf["refusal"]
    with pytest.raises(start_sheet.PlaceRefused, match="Hugging Face"):
        start_sheet.start(sheet, place="huggingface")
    assert start_sheet.start(sheet, place="this-mac") == {"recipe": "kraken-recognition", "base_model": "kraken-mccatmus",
                                                          "place": "this-mac"}


def test_a_place_not_on_the_sheet_is_refused():
    with pytest.raises(start_sheet.PlaceRefused, match="mars"):
        start_sheet.start(_sheet(), place="mars")


def _finished(place: str, price: float | None, *, minutes: tuple[int, int, int]) -> tuple[str, str]:
    """A finished training job's row as `execution.jobs.finished_details` returns it: preparing at 10:00, then running,
    fetching and done so many minutes later."""
    start, fetch, done = minutes
    history = [{"phase": "waiting", "at": "2026-11-01T09:00:00+00:00"}, {"phase": "preparing", "at": "2026-11-01T10:00:00+00:00"},
               {"phase": "running", "at": f"2026-11-01T10:{start:02d}:00+00:00"},
               {"phase": "fetching", "at": f"2026-11-01T10:{fetch:02d}:00+00:00"},
               {"phase": "done", "at": f"2026-11-01T10:{done:02d}:00+00:00"}]
    return f"training:{place}", json.dumps({"yes": {"to": place}, "price_per_hour_usd": price, "history": history})


def test_a_places_figures_are_the_projects_newest_finished_training_there(monkeypatch):
    from fichero_server.execution import jobs

    rows = [_finished("huggingface-jobs", 1.2, minutes=(5, 35, 40)), _finished("huggingface-jobs", 9.0, minutes=(1, 2, 3)),
            _finished("acenet", None, minutes=(10, 50, 55))]
    monkeypatch.setattr(jobs, "finished_details", lambda db, kind, limit: rows if kind == "train-a-model" else [])
    figures = start_sheet.measured_figures(object())
    assert figures == {"huggingface": {"minutes": 40.0, "cost_usd": 0.6},  # 30 minutes running at $1.20 an hour
                       "acenet": {"minutes": 55.0, "cost_usd": None}}  # no price by the hour: no cost, not $0
    sheet = start_sheet.build(recipe="r", base_model="b", pages=1, lines=1, figures=figures)
    assert [(p["place"], p["minutes"], p["cost_usd"]) for p in sheet["places"]] == [
        ("this-mac", None, None), ("huggingface", 40.0, 0.6), ("acenet", 55.0, None)]


def test_a_staged_line_without_a_check_level_is_refused_not_written_blank(tmp_path):
    lines, pages = _lines_and_pages(tmp_path)
    staged = bl.stage_dataset(bl.winning_lines(lines, winner="mlx:m"), pages, tmp_path / "stage", person_keys=set())
    pairs = staged.path / "pairs.jsonl"
    rows = [json.loads(x) for x in pairs.read_text().splitlines()]
    pairs.write_text("".join(json.dumps({k: v for k, v in r.items() if k != "check_level"}) + "\n" for r in rows))
    with pytest.raises(KeyError, match="check_level"):
        bl.as_trainer_set(staged, tmp_path / "set", language=None)


def _lines_and_pages(tmp_path: Path):
    poly = [[10, 10], [390, 10], [390, 40], [10, 40]]
    rows = [{"page": "p0.png", "id": "0", "polygon": poly, "kraken": "hola", "vision": "hola", "mlx:m": "hola", "agreement": "agree"}]
    lines = tmp_path / "lines.json"
    lines.write_text(json.dumps({"arms": ["kraken", "vision", "mlx:m"], "lines": rows}))
    pages = tmp_path / "pages"
    pages.mkdir()
    im = Image.new("RGB", (400, 200), "white")
    ImageDraw.Draw(im).text((10, 10), "page", fill="black")
    im.save(pages / "p0.png")
    return lines, pages


def test_a_staged_line_carries_its_check_level(tmp_path):
    lines, pages = _lines_and_pages(tmp_path)
    staged = bl.stage_dataset(bl.winning_lines(lines, winner="mlx:m"), pages, tmp_path / "stage", person_keys=set())
    [row] = [json.loads(x) for x in (staged.path / "pairs.jsonl").read_text().splitlines()]
    assert row["check_level"] == "3 readers agree, no person checked it"


def test_the_bakeoffs_lines_land_as_a_set_the_trainer_reads(tmp_path):
    from fichero_server.training import hf_vision_lora_train as trainer

    lines, pages = _lines_and_pages(tmp_path)
    staged = bl.stage_dataset(bl.winning_lines(lines, winner="mlx:m"), pages, tmp_path / "stage", person_keys=set())
    folder = bl.as_trainer_set(staged, tmp_path / "set", language=None)
    pairs = trainer.select(trainer.load_pairs(str(folder)))
    assert len(pairs) == 1 and json.loads(pairs[0]["answer"]) == ["hola"]
    assert (folder / "lines" / "00001.jpg").is_file()
    row = json.loads((folder / "pairs.jsonl").read_text().splitlines()[0])
    assert row["check_level"] == "3 readers agree, no person checked it" and row["checked_by_person"] is False
