"""source.recipe.every-step-draws-on-the-source (#8276): the parser tier never falls back to Spanish."""
from __future__ import annotations

import pytest

from fichero_server.workflows.tools import extract_svo_only as svo


@pytest.mark.parametrize("model", ["", None, "_core_news_sm"])
def test_a_parser_model_without_a_language_fails_loudly(model):
    with pytest.raises(ValueError, match="language"):
        svo._spacy_page_claims("Juan firmó la escritura.", model)
