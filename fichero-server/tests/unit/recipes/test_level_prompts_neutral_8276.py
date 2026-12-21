"""source.recipe.every-step-draws-on-the-source (#8276): the reading-level prompts name no one language's spellings."""
from __future__ import annotations

import pytest

from fichero_server.recipes import start

LANGUAGE_SPECIFIC = ("dha", "dicha", "u/v", "i/j", "long s", "Spanish")


@pytest.mark.parametrize("level", sorted(start.LEVEL_PROMPTS))
def test_level_prompt_names_no_language_specific_example(level):
    prompt = start._level_prompt(level)
    assert prompt
    assert not [w for w in LANGUAGE_SPECIFIC if w in prompt]
