"""#8373: the step model menu says how each candidate fits the project's script, the same words the models finder uses
(`recipes/assemble.script_fit`): not-read, measured, stated, unstated. Set Up's plan carries it per candidate, so the
Recipes window and the CLI/MCP read one ranking and one reason (`source.recipe.candidates-by-script`)."""
from __future__ import annotations

from tests.unit.recipes.test_installed_model_first_to_spec import mac  # noqa: F401  (fixture)
from tests.unit.recipes.test_step_choices_on_the_plan import _plan, _read_choice, claude_row, project  # noqa: F401  (fixtures)

FITS = {"not-read", "measured", "stated", "unstated"}


def test_every_candidate_in_a_steps_menu_says_how_it_fits_the_projects_script(client, project):  # noqa: F811
    choice = _read_choice(_plan(client))
    assert choice["candidates"], "the step must list candidates to say how they fit"
    for c in choice["candidates"]:
        assert c["script_fit"] in FITS, f"{c['card']} has no script fit: {c.get('script_fit')!r}"


def test_the_step_menu_orders_its_candidates_as_the_cli_ranks_them(client, project):  # noqa: F811
    # `recipes model-candidates` (GET /api/recipes/candidates) is the ranking the CLI and MCP show; the step menu on Set Up's
    # plan (and so the Recipes window) must rank the same cards the same way (#8373 expected item 4).
    choice = _read_choice(_plan(client))
    menu = [c["card"] for c in choice["candidates"]]
    # the project's own answers (the fixture's mac_memory_gb), so both rankings read the same machine
    cli = client.get("/api/recipes/candidates", params={"scripts": "Latn", "languages": "es", "mac_memory_gb": 32,
                                                        "material": "handwriting", "job": "read-a-line"})
    assert cli.status_code == 200, cli.text
    cli_order = [i["id"] for i in cli.json()["items"]]
    shared = set(menu) & set(cli_order)
    assert shared, "the menu and the CLI must share at least one card to compare"
    assert [c for c in menu if c in shared] == [c for c in cli_order if c in shared]
