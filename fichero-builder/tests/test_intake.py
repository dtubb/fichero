"""builder-intake Step 1.1 (#9351): the finding schema and the reader."""
from __future__ import annotations

from pathlib import Path

from fichero_builder import intake

FIX = Path(__file__).parent / "fixtures" / "findings"


def _refusal(refused, name):
    return next(r for r in refused if r.name == name)


def test_a_finding_missing_a_field_is_refused_by_name():
    found, refused = intake.read_findings(FIX)
    assert "missing_field.json" in {r.name for r in refused}
    assert "expected" in _refusal(refused, "missing_field.json").reason
    assert [f.title for f in found] == ["Export button does nothing"]  # the others are still read


def test_unknown_field_and_severity_are_refused(tmp_path):
    base = '"title":"t","what_happened":"w","steps_to_reproduce":["s"],"expected":"e","actual":"a","source":{"lane":"l","commit":"c"}'
    (tmp_path / "a.json").write_text('{%s,"severity":"P9"}' % base)
    (tmp_path / "b.json").write_text('{%s,"severity":"P1","colour":"red"}' % base)
    found, refused = intake.read_findings(tmp_path)
    assert not found
    assert "severity" in _refusal(refused, "a.json").reason
    assert "colour" in _refusal(refused, "b.json").reason


def test_an_evidence_path_outside_the_directory_is_refused():
    _, refused = intake.read_findings(FIX)
    assert "evidence" in _refusal(refused, "outside_evidence.json").reason


def test_research_bugs_md_sections_become_findings():
    found, refused = intake.read_research_bugs(FIX / "fichero-bugs.md")
    assert [f.title for f in found] == ["Search ignores accents"]
    f = found[0]
    assert (f.what_happened, f.expected, f.repo, f.files) == ('Searching "cafe" misses "café".', "Both match.", intake.FICHERO_REPO, ())
    assert intake.FICHERO_REPO == "dtubb/fichero"
    assert "What" not in refused[0].reason and "Expected" in refused[0].reason
    assert refused[0].name == "Incomplete section"


def test_a_wrongly_typed_field_is_refused_and_the_rest_are_read(tmp_path):
    ok = '"title":"t","what_happened":"w","steps_to_reproduce":["s"],"expected":"e","actual":"a","severity":"P1","source":{"lane":"l","commit":"c"}'
    (tmp_path / "ok.json").write_text("{%s}" % ok)
    bad = {
        "evidence_int.json": ok + ',"evidence":[5]',
        "steps_str.json": ok.replace('["s"]', '"abc"'),
        "evidence_str.json": ok + ',"evidence":"abc"',
        "title_int.json": ok.replace('"title":"t"', '"title":5'),
        "source_str.json": ok.replace('{"lane":"l","commit":"c"}', '"l"'),
        "source_nocommit.json": ok.replace(',"commit":"c"', ""),
    }
    for name, body in bad.items():
        (tmp_path / name).write_text("{%s}" % body)
    (tmp_path / "dir.json").mkdir()
    found, refused = intake.read_findings(tmp_path)
    assert [f.title for f in found] == ["t"]
    assert {r.name for r in refused} == set(bad) | {"dir.json"}
    for name, field in (("evidence_int.json", "evidence"), ("steps_str.json", "steps_to_reproduce"), ("evidence_str.json", "evidence"),
                        ("title_int.json", "title"), ("source_str.json", "source"), ("source_nocommit.json", "source")):
        assert field in _refusal(refused, name).reason
