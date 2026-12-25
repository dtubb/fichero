"""#8373: the step model menu says how each candidate fits the project's script, the same words the models finder uses
(`recipes/assemble.script_fit`): not-read, measured, stated, unstated. Set Up's plan carries it per candidate, so the
Recipes window and the CLI/MCP read one ranking and one reason (`source.recipe.candidates-by-script`)."""
from __future__ import annotations

import pytest

from tests.unit.recipes.test_installed_model_first_to_spec import mac  # noqa: F401  (fixture)
from tests.unit.recipes.test_step_choices_on_the_plan import _plan, _read_choice, claude_row, project  # noqa: F401  (fixtures)

FITS = {"not-read", "measured", "stated", "unstated"}


def test_every_candidate_in_a_steps_menu_says_how_it_fits_the_projects_script(client, project):
    choice = _read_choice(_plan(client))
    assert choice["candidates"], "the step must list candidates to say how they fit"
    for c in choice["candidates"]:
        assert c["script_fit"] in FITS, f"{c['card']} has no script fit: {c.get('script_fit')!r}"
