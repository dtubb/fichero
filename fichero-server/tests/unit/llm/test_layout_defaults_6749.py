"""#6749: the layout model to start from per kind of document (kraken-scripts-eval 5.4)."""
from __future__ import annotations

import pytest

from fichero_server.llm.layout_defaults import DOCLAYNET_11N, LADAS_11L, MEDIEVAL_11N, layout_defaults


def test_print_keeps_doclaynet_and_historical_print_also_offers_ladas():
    assert layout_defaults("modern-print") == (DOCLAYNET_11N, ())
    assert layout_defaults("historical-print") == (DOCLAYNET_11N, (LADAS_11L,))


@pytest.mark.parametrize("kind", ["manuscript", "non-latin-manuscript"])
def test_manuscripts_start_from_the_medieval_nano_model(kind):
    assert layout_defaults(kind)[0] == MEDIEVAL_11N


def test_registers_have_no_model_and_an_unknown_kind_raises():
    assert layout_defaults("register") == (None, ())
    with pytest.raises(KeyError):
        layout_defaults("newspaper")
