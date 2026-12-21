"""The ratchet's metric direction and lazy hidden scoring (`mql.ratchet.kept-only-if-better-on-hidden`,
`mql.ratchet.hidden-scored-only-after-dev`, #8125)."""
from __future__ import annotations

from fichero_server.training import gate


def _hidden(value, calls):
    def score():
        calls.append(1)
        return value
    return score


def test_f1_rising_past_the_band_is_better_and_falling_is_worse():
    assert gate.verdict(0.80, 0.70, band=0.02, pages=30, higher_is_better=True)["verdict"] == gate.BETTER
    assert gate.verdict(0.60, 0.70, band=0.02, pages=30, higher_is_better=True)["verdict"] == gate.WORSE
    assert gate.verdict(0.71, 0.70, band=0.02, pages=30, higher_is_better=True)["verdict"] == gate.TOO_CLOSE


def test_cer_falling_is_still_better_by_default():
    assert gate.verdict(0.05, 0.10, band=0.01, pages=30)["verdict"] == gate.BETTER


def test_a_dev_failure_never_reads_the_hidden_split_and_the_count_is_unchanged():
    calls: list[int] = []
    out = gate.ratchet(dev=(0.60, 0.70), hidden=_hidden(0.9, calls), hidden_best=0.7, band=0.02, pages=30,
                       higher_is_better=True, hidden_count=3)
    assert calls == [] and not out["kept"] and out["hidden_count"] == 3 and out["verdict"] == gate.WORSE


def test_a_dev_win_scores_hidden_once_and_keeps_only_a_hidden_win():
    calls: list[int] = []
    kept = gate.ratchet(dev=(0.80, 0.70), hidden=_hidden(0.78, calls), hidden_best=0.70, band=0.02, pages=30,
                        higher_is_better=True, hidden_count=3)
    assert calls == [1] and kept["kept"] and kept["hidden_count"] == 4
    close = gate.ratchet(dev=(0.80, 0.70), hidden=_hidden(0.71, calls), hidden_best=0.70, band=0.02, pages=30,
                         higher_is_better=True, hidden_count=0)
    assert not close["kept"] and close["verdict"] == gate.TOO_CLOSE and close["hidden_count"] == 1


def test_an_unmeasured_hidden_split_is_not_kept():
    out = gate.ratchet(dev=(0.05, 0.10), hidden=_hidden(None, []), hidden_best=0.10, band=0.01, pages=30)
    assert not out["kept"] and out["verdict"] == gate.NOT_MEASURED
