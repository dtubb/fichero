"""The review stage: one call per page, keep / fix / reject with a reason, a fix under the proposal's checks (#7824)."""

from __future__ import annotations

import asyncio

from fichero_server.knowledge import statement_review as sr
from fichero_server.knowledge.svo_quality import claim_rejection
from fichero_server.llm import LLMConfig
from fichero_server.workflows.tools.extract_svo_only import review_config

PAGE = "Juan Asprilla vendio la mina a Pedro. Ana compro un huerto."
CLAIMS = [
    {"subject": "Juan Asprilla", "verb": "vendio", "object": "la mina", "source_text": "Juan Asprilla vendio la mina a Pedro."},
    {"subject": "Ana", "verb": "compro", "object": "un huerto", "source_text": "Ana compro un huerto."},
    {"subject": "Ana", "verb": "vendio", "object": "la mina", "source_text": "Ana vendio la mina."},
]
CONFIG = LLMConfig(provider="omlx", model="local-test")


def _check(claim):
    return claim_rejection(claim["subject"], claim["verb"], claim["object"], PAGE)


def _run(verdicts, claims=CLAIMS):
    calls = []

    async def ask(**kwargs):
        calls.append(kwargs)
        return sr.Verdicts(items=[sr.Verdict(**v) for v in verdicts])

    out = asyncio.run(sr.review_page(PAGE, claims, CONFIG, proposed_by="spacy:es", check=_check, ask=ask, store={}))
    return out, calls


def test_one_call_for_the_whole_page_and_each_statement_gets_its_verdict():
    (standing, rejected), calls = _run([
        {"index": 0, "verdict": "keep", "reason": "the page says it"},
        {"index": 1, "verdict": "keep", "reason": "the page says it"},
        {"index": 2, "verdict": "reject", "reason": "Ana did not sell the mine"},
    ])
    assert len(calls) == 1 and all(c["subject"] in calls[0]["prompt"] for c in CLAIMS)
    assert [c["subject"] for c in standing] == ["Juan Asprilla", "Ana"]
    assert rejected[0]["review"]["verdict"] == "reject" and rejected[0]["review"]["reason"] == "Ana did not sell the mine"


def test_a_fix_on_the_page_replaces_the_statement_and_keeps_the_before():
    (standing, _), _ = _run([{"index": 2, "verdict": "fix", "reason": "Juan sold it", "subject": "Juan Asprilla",
                              "verb": "vendio", "object": "la mina", "source_text": "Juan Asprilla vendio la mina a Pedro."}])
    fixed = standing[2]
    assert fixed["subject"] == "Juan Asprilla" and fixed["review"]["verdict"] == "fix"
    assert fixed["review"]["before"]["subject"] == "Ana"


def test_a_fix_that_is_not_on_the_page_is_refused_and_the_original_stands_unreviewed():
    (standing, rejected), _ = _run([{"index": 2, "verdict": "fix", "reason": "x", "subject": "Ana",
                                     "verb": "hipoteco", "object": "el castillo"}])
    assert rejected == [] and standing[2]["verb"] == "vendio"
    assert standing[2]["review"]["verdict"] == "unreviewed" and "refused" in standing[2]["review"]["reason"]


def test_a_statement_without_a_verdict_stands_unreviewed():
    (standing, _), _ = _run([])
    assert {c["review"]["verdict"] for c in standing} == {"unreviewed"}


def test_the_same_page_and_statements_are_not_asked_twice():
    calls = []

    async def ask(**kwargs):
        calls.append(1)
        return sr.Verdicts(items=[])

    saved: dict = {}  # what the page's document keeps: a second process starts from it, not from memory
    for _ in range(2):
        asyncio.run(sr.review_page(PAGE, CLAIMS, CONFIG, proposed_by="spacy:es", check=_check, ask=ask, store=saved))
    assert len(calls) == 1 and len(saved) == 1
    assert not hasattr(sr, "_ASKED")


def test_a_model_that_comes_back_is_not_asked_again():
    calls = []

    async def ask(**kwargs):
        calls.append(kwargs["config"].model)
        return sr.Verdicts(items=[])

    other = CONFIG.model_copy(update={"model": "other-model"})
    saved: dict = {}
    for config in (CONFIG, other, CONFIG):
        asyncio.run(sr.review_page(PAGE, CLAIMS, config, proposed_by="spacy:es", check=_check, ask=ask, store=saved))
    assert len(calls) == 2 and len(saved) == 2


def test_an_unreachable_reviewer_leaves_every_statement_standing():
    async def ask(**kwargs):
        raise RuntimeError("no server")

    standing, rejected = asyncio.run(sr.review_page(PAGE, CLAIMS, CONFIG, proposed_by="p", check=_check, ask=ask))
    assert len(standing) == 3 and rejected == []
    assert {c["review"]["verdict"] for c in standing} == {"unreviewed"}


def test_review_is_off_unless_chosen_and_a_cloud_model_is_never_the_default():
    assert review_config({}) is None
    assert review_config({"review": True}).provider == "omlx"
    chosen = review_config({"review_provider": "openai", "review_model": "gpt-4o-mini"})
    assert (chosen.provider, chosen.model) == ("openai", "gpt-4o-mini")
