"""The cap a refusal offers is a sensible step, never a raise of a fraction of a cent (`ai.cloud.one-typed-refusal`).

Spec: docs/contributor_manual/specs/ (cloud spend caps). A call worth 0.2 cents over a cap offers the cap plus one dollar;
a bigger estimate offers its whole-dollar roof; the refusal's words name the new cap.
"""
from __future__ import annotations

from fichero_server.llm import refusal, spend


def test_a_tiny_overrun_offers_one_dollar_more():
    assert spend.raised_cap_usd(5.0, 4.9985, 0.002) == 6.0


def test_a_bigger_estimate_is_rounded_up_to_whole_dollars():
    assert spend.raised_cap_usd(5.0, 4.0, 2.3) == 8.0
    assert spend.raised_cap_usd(5.0, 4.0, 12.35) == 18.0


def test_the_refusal_offers_it_and_its_words_say_the_new_cap():
    r = refusal.for_cap(kind="cap-monthly", scope="app", project="p", cap_usd=5.0, spent_usd=4.9985, estimate_usd=0.002,
                        words="This call could cost up to $0.00 and the cap is reached.")
    assert next(f.usd for f in r.fixes if f.kind == "raise-to") == 6.0
    assert "$6" in r.words
