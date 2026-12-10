"""audit.applescript-is-a-door-onto-the-action-layer (#5262): the dictionaries carry one verb per registered action."""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[4] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import check_sdef_current  # noqa: E402

from fichero_server.actions.registry import registry  # noqa: E402


def _generated_commands(path: Path) -> dict[str, ET.Element]:
    root = ET.parse(path).getroot()
    return {
        c.get("name"): c
        for c in root.iter("command")
        if c.find("cocoa") is not None
        and c.find("cocoa").get("class") == check_sdef_current.COMMAND_CLASS
    }


def test_every_registered_action_has_a_verb_or_an_excluded_reason():
    check_sdef_current.registered_actions()  # importing the app registers every action
    verbs = _generated_commands(check_sdef_current.SDEFS[0])
    for reg in registry.all():
        if reg.name in check_sdef_current.EXCLUDED:
            assert check_sdef_current.EXCLUDED[reg.name].strip()
            assert check_sdef_current.verb_for(reg.name) not in verbs or reg.name == "import.file"
        else:
            assert check_sdef_current.verb_for(reg.name) in verbs, (
                f"{reg.name} has no AppleScript verb"
            )
    assert len(verbs) == len(registry.all()) - len(check_sdef_current.EXCLUDED)


def test_the_debug_dictionary_repeats_the_generated_verbs():
    user = _generated_commands(check_sdef_current.SDEFS[0])
    debug = _generated_commands(check_sdef_current.SDEFS[1])
    assert {n: c.get("code") for n, c in user.items()} == {
        n: c.get("code") for n, c in debug.items()
    }


def test_verb_codes_are_unique_across_the_dictionary():
    root = ET.parse(check_sdef_current.SDEFS[0]).getroot()
    codes = [c.get("code") for c in root.iter("command")]
    assert len(codes) == len(set(codes))


def test_the_committed_dictionaries_match_a_fresh_generation():
    assert check_sdef_current.stale(check_sdef_current.generate()) == []


def test_a_stale_dictionary_is_named(tmp_path):
    fresh = check_sdef_current.generate()
    path = next(iter(fresh))
    assert check_sdef_current.stale({path: fresh[path] + "<!-- drift -->"}) == [
        str(path.relative_to(check_sdef_current.ROOT))
    ]


def test_the_swift_verb_table_names_every_verb_with_its_action():
    files = check_sdef_current.render_verb_tables(check_sdef_current.registered_actions())
    table = "\n".join(files.values())
    assert '"acl set": "acl.set"' in table
    assert '"activity continue all": "activity.continue_all"' in table
    assert "mcp.call_tool" not in table


def test_every_generated_swift_file_is_named_for_its_type_and_within_the_lint_limits():
    files = check_sdef_current.render_verb_tables(check_sdef_current.registered_actions())
    for path, text in files.items():
        assert f"enum {path.stem} {{" in text
        assert len(text.splitlines()) < 400


def test_a_verb_row_file_the_registry_no_longer_needs_is_named(tmp_path, monkeypatch):
    monkeypatch.setattr(check_sdef_current, "VERB_DIR", tmp_path)
    (tmp_path / "ActionVerbRows9.swift").write_text("")
    assert check_sdef_current.leftover_rows({}) == [tmp_path / "ActionVerbRows9.swift"]
