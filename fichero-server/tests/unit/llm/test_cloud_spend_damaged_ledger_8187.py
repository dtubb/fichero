"""A damaged or unreadable spend ledger pauses paid calls; it never reads as nothing spent (#8187,
`recipes-run-by-themselves.md` cloud spend cap). A project with no ledger yet is new, and spends from zero."""

from __future__ import annotations

import asyncio
import contextlib
import json
from pathlib import Path

import pytest

from fichero_server import llm
from fichero_server.llm import LLMConfig, spend, usage

PRICED = LLMConfig(provider="openai", model="gpt-test", api_key="k", max_tokens=1000)
IN_RATE, OUT_RATE = 1e-6, 1e-5


@pytest.fixture(autouse=True)
def _fake_price_list(monkeypatch):
    monkeypatch.setattr(usage, "_registry_entry", lambda model, provider="": (
        {"input_cost_per_token": IN_RATE, "output_cost_per_token": OUT_RATE} if model == "gpt-test" else None))
    spend._RESERVED.clear()

    @contextlib.asynccontextmanager
    async def slot(config, *, library=None, subject=None):
        yield
    monkeypatch.setattr(llm, "_model_call_slot", slot)


def _project(tmp_path: Path, cap=10) -> str:
    folder = tmp_path / "P.fichero" / "recipe"
    folder.mkdir(parents=True)
    (folder / "setup.yaml").write_text(f"cloud_allowed: true\ncloud_spend_cap_usd: {cap}\n")
    return str(tmp_path / "P.fichero")


def _ledger_path(library: str) -> Path:
    return Path(library) / "recipe" / spend.LEDGER


async def _two_calls(library: str, sent: list):
    async def one():
        async with llm.model_call_slot(PRICED, library=library):
            sent.append(1)
    return await asyncio.gather(one(), one(), return_exceptions=True)


@pytest.mark.parametrize("damage", ["{not json", "[]", '"text"', ""])
def test_a_corrupt_ledger_at_ninety_percent_of_the_cap_sends_neither_of_two_concurrent_calls(tmp_path, damage):
    library = _project(tmp_path)
    spend._book(library, 9.0)
    _ledger_path(library).write_text(damage, encoding="utf-8")
    sent: list = []
    results = asyncio.run(_two_calls(library, sent))
    assert sent == []
    assert all(isinstance(r, spend.CloudSpendRefusedError) for r in results)
    assert "ledger" in str(results[0]) and "repair" in str(results[0]).lower()


def test_an_unreadable_ledger_file_pauses_paid_calls(tmp_path):
    library = _project(tmp_path)
    spend._book(library, 9.0)
    path = _ledger_path(library)
    path.chmod(0)
    try:
        sent: list = []
        asyncio.run(_two_calls(library, sent))
        assert sent == []
    finally:
        path.chmod(0o644)


def test_a_project_with_no_ledger_yet_spends_from_zero(tmp_path):
    library = _project(tmp_path)
    assert spend.ledger_damage(library) is None
    sent: list = []
    asyncio.run(_two_calls(library, sent))
    assert len(sent) == 2


def test_a_damaged_ledger_is_not_overwritten_by_a_booking(tmp_path):
    library = _project(tmp_path)
    _ledger_path(library).write_text("{not json", encoding="utf-8")
    spend._book(library, 1.0)
    assert _ledger_path(library).read_text(encoding="utf-8") == "{not json"


def test_repairing_the_ledger_with_what_was_spent_lets_calls_go_on_under_the_cap(tmp_path):
    library = _project(tmp_path)
    _ledger_path(library).write_text("{not json", encoding="utf-8")
    assert spend.ledger_damage(library)
    spend.repair_ledger(library, month_usd=9.0, total_usd=9.0)
    assert spend.ledger_damage(library) is None
    assert spend.booked_usd(library) == pytest.approx(9.0)
    assert spend.total_booked_usd(library) == pytest.approx(9.0)
    sent: list = []
    asyncio.run(_two_calls(library, sent))
    assert len(sent) == 2
    assert json.loads(_ledger_path(library).read_text())["usd"] > 9.0  # the two calls booked on top of what was repaired
