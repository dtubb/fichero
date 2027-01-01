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


# --- Step 1.2: dedup (#9351) ---

def _f(**kw):
    base = dict(title="Export button does nothing", what_happened="w", steps_to_reproduce=("s",), expected="e", actual="a",
                severity="P2", source={"lane": "app-tester", "commit": "c2"})
    return intake.Finding(**{**base, **kw})


def _never_newer(commit, closed):
    return False


def test_a_duplicate_title_becomes_a_comment_with_a_count():
    known = [intake.Known(number=41, title="Export Button does nothing!", state="open", sightings=2)]
    acts = intake.plan([_f(title="bug: export  button, does nothing")], known, newer=_never_newer)
    assert [(a.kind, a.number) for a in acts] == [("comment", 41)]
    assert "3" in acts[0].comment and "app-tester" in acts[0].comment and "c2" in acts[0].comment


def test_the_same_stack_signature_is_one_issue():
    frames = ("/repo/a/Foo.swift:10 bar()", "/repo/a/Baz.swift:20 qux()")
    a = _f(title="first title", stack=frames)
    b = _f(title="quite another title", stack=("a/Foo.swift:99 bar()", "a/Baz.swift:7 qux()"))
    assert intake.signature(a) == intake.signature(b) != ""
    acts = intake.plan([a, b], [], newer=_never_newer)
    assert [(x.kind, x.count) for x in acts] == [("file", 2)]  # a second finding of the same run folds into the first
    assert intake.signature(_f(test="t.py::x", stack=frames)) == "t.py::x"
    assert intake.signature(_f()) == ""
    known = [intake.Known(number=7, title="unrelated", state="open", signature=intake.signature(a))]
    assert [(x.kind, x.number) for x in intake.plan([b], known, newer=_never_newer)] == [("comment", 7)]


def test_the_same_finding_read_twice_comments_once():
    f = _f()
    known = [intake.Known(number=41, title=f.title, state="open")]
    first = intake.plan([f], known, newer=_never_newer)
    assert len(first) == 1 and intake.finding_id(f) in first[0].comment
    seen = [intake.Known(number=41, title=f.title, state="open", seen_ids=frozenset({intake.finding_id(f)}))]
    assert intake.plan([f], seen, newer=_never_newer) == []
    assert intake.finding_id(f) != intake.finding_id(_f(actual="different"))


def test_a_closed_match_reopens_only_on_a_newer_commit():
    known = [intake.Known(number=9, title=_f().title, state="closed", closed_commit="c1")]
    assert intake.plan([_f()], known, newer=lambda c, closed: (c, closed) == ("c2", "c1"))[0].kind == "reopen"
    assert intake.plan([_f()], known, newer=_never_newer)[0].kind == "comment"
    assert intake.plan([_f(title="brand new")], known, newer=_never_newer)[0].kind == "file"


def test_a_finding_listed_twice_in_one_run_counts_once():
    f = _f()
    acts = intake.plan([f, f], [intake.Known(number=41, title=f.title, state="open")], newer=_never_newer)
    assert [(a.kind, a.number, a.count) for a in acts] == [("comment", 41, 2)]
    assert [(a.kind, a.count) for a in intake.plan([f, f], [], newer=_never_newer)] == [("file", 1)]


def test_an_open_issue_wins_over_a_closed_one_of_the_same_title():
    f = _f()
    known = [intake.Known(number=9, title=f.title, state="closed", closed_commit="c1"), intake.Known(number=10, title=f.title, state="open")]
    assert [(a.kind, a.number) for a in intake.plan([f], known, newer=lambda c, k: True)] == [("comment", 10)]


# --- Step 3.1: labels and the public-repository scrub (#9351) ---

HOME = "/" + "Users/alice/"  # built at run time: the public-boundary check reads this file and must not see a home path


def test_the_issue_carries_type_area_severity_and_source():
    f = _f(severity="P1", source={"lane": "app-tester", "commit": "abc1234"})
    assert intake.issue_labels(f, "area:engine") == ["type:bug", "area:engine", "severity:P1", "filed-by-claude"]
    body = intake.issue_body(f, "f00dbeef1234")
    assert "app-tester" in body and "abc1234" in body and "f00dbeef1234" in body


def test_a_private_path_is_refused_naming_the_field():
    f = _f(what_happened=f"the export opened {HOME}Library/Fichero/notes.fichero and failed")
    (r,) = intake.public_refusals(f)
    assert r.name == "what_happened" and "what_happened" in r.reason
    assert HOME not in r.reason
    assert intake.public_refusals(_f()) == []


def test_a_private_repo_finding_is_filed_publicly_only_in_generic_words():
    f = _f(repo="dtubb/private-thing", what_happened="w", expected="e", actual="a",
           steps_to_reproduce=("Tool: export", "open the vault"), evidence=("shot.png",), files=("Secret/File.swift",),
           stack=("Secret.swift:3 load",))
    pub = intake.public_form(f)
    assert (pub.title, pub.what_happened, pub.expected) == (f.title, "w", "e")
    assert pub.steps_to_reproduce == ("Tool: export",) and pub.evidence == () and pub.files == () and pub.stack == ()
    assert intake.public_refusals(pub) == []
    body = intake.issue_body(pub, "f00dbeef1234")
    assert "Secret/File.swift" not in body and "open the vault" not in body and "shot.png" not in body
    assert intake.public_form(_f()) == _f()  # a public repository's finding goes as it is


# --- Step 2.2: wave and blocked-by (#9351) ---

def _step(**kw):
    base = dict(number=9101, wave=3, files=("fichero_builder/intake.py",), done_when=("tests/test_intake.py::test_x",))
    return intake.PlanStep(**{**base, **kw})


def test_a_bug_joins_the_current_or_next_wave():
    f = _f(files=("fichero_builder/elsewhere.py",))
    assert intake.place_bug(f, current=3, current_running=False, in_flight=[]) == intake.Placement(wave=3, blocked_by=None)
    assert intake.place_bug(f, current=3, current_running=True, in_flight=[]) == intake.Placement(wave=4, blocked_by=None)
    assert intake.place_bug(f, current=3, current_running=True, in_flight=[_step()]) == intake.Placement(wave=4, blocked_by=None)


def test_a_bug_blocking_a_step_in_flight_takes_its_wave_and_blocks_it():
    by_test = _f(test="tests/test_intake.py::test_x")
    by_file = _f(files=("fichero_builder/intake.py",))
    for f in (by_test, by_file):
        assert intake.place_bug(f, current=3, current_running=True, in_flight=[_step()]) == intake.Placement(wave=3, blocked_by=9101)
    # near misses: membership is exact, so a longer test id or a short file name is not the step's entry
    for near in (_f(test="tests/test_intake.py::test_x_other"), _f(files=("intake.py",)), _f(test="tests/test_intake.py")):
        assert intake.place_bug(near, current=3, current_running=True, in_flight=[_step()]) == intake.Placement(wave=4, blocked_by=None)


# --- Step 4.1: builder intake runs one path; dry run and a second run (#9351) ---

def test_a_second_run_files_nothing():
    f = _f()
    written: list[intake.Action] = []
    first = intake.run_intake([f], [], newer=_never_newer, write=written.append, dry_run=False, say=lambda s: None)
    assert [a.kind for a in first] == ["file"] and len(written) == 1
    known = [intake.Known(number=1, title=f.title, state="open", seen_ids=frozenset({intake.finding_id(f)}))]
    second = intake.run_intake([f], known, newer=_never_newer, write=written.append, dry_run=False, say=lambda s: None)
    assert second == [] and len(written) == 1



def test_dry_run_prints_the_same_lines_and_writes_nothing():
    f = _f()
    wet_lines, dry_lines, written = [], [], []
    intake.run_intake([f], [], newer=_never_newer, write=written.append, dry_run=False, say=wet_lines.append)
    assert len(written) == 1
    dry_written: list[intake.Action] = []
    intake.run_intake([f], [], newer=_never_newer, write=dry_written.append, dry_run=True, say=dry_lines.append)
    assert dry_written == [] and dry_lines == wet_lines and dry_lines


# --- Step 4.2 (part): the brief names where a worker writes its findings, and the schema (#9351) ---

def test_the_brief_names_the_findings_path_and_schema():
    from fichero_builder import brief_tool
    note = brief_tool.findings_note("wave-builder-7", "/Users/Shared/fichero-worker/wave-builder-7/findings")
    assert "/Users/Shared/fichero-worker/wave-builder-7/findings" in note
    for field in intake.REQUIRED + intake.OPTIONAL:
        assert f"`{field}`" in note
    for sev in intake.SEVERITIES:
        assert sev in note
    assert "never an issue" in note  # workers write a finding, not an issue


def test_bugs_sort_by_severity_inside_a_wave():
    rows = [(_f(severity="P2"), 5, 10), (_f(severity="P0"), 1, 30), (_f(severity="P2"), 9, 11), (_f(severity="P2"), 9, 5)]
    assert intake.sort_in_wave(rows) == [rows[1], rows[3], rows[2], rows[0]]


# --- Step 2.1: spec and milestone resolution (#9351) ---

def _root(tmp_path):
    specs = tmp_path / "docs/contributor_manual/specs"
    (specs / "ui").mkdir(parents=True)
    (specs / "harness").mkdir()
    (specs / "milestones.txt").write_text("# parked: Bugs - *\nsearching\nBuilder\n")
    (specs / "ui/search.md").write_text("> Milestone: searching\n\n- `search.accents` [OK] (#1) - text\n\n#### Step 1\n- Files: `api/routes/search.py`\n")
    (specs / "harness/builder.md").write_text("> Milestone: Builder\n\n- `builder.thing` [GAP] (#2) - text\n")
    (specs / "code-areas.yaml").write_text("roots: []\nareas:\n  - id: engine/api\n    path: fichero-server/src/api\n    specs: [ui/search.md]\n")
    return tmp_path


def test_a_behaviour_id_gives_its_spec_and_milestone(tmp_path):
    root = _root(tmp_path)
    got = intake.place(_f(behaviour="search.accents", files=("fichero-builder/x.py",)), root)
    assert (got.spec, got.milestone, got.spec_writer_step) == ("ui/search.md", "searching", False)
    assert intake.place(_f(behaviour="search.accents"), root) == got  # the same input, the same spec


def test_a_finding_with_only_a_file_path_maps_to_the_owning_spec(tmp_path):
    root = _root(tmp_path)
    by_area = intake.place(_f(files=("fichero-server/src/api/search.py",)), root)
    assert (by_area.spec, by_area.milestone) == ("ui/search.md", "searching")
    by_files = intake.place(_f(files=("fichero-server/src/other/api/routes/search.py",)), root)  # named in a spec's Files: line
    assert by_files.spec == "ui/search.md"
    assert isinstance(intake.place(_f(files=("x/xapi/routes/search.py",)), root), intake.Refusal)  # a tail must start at a /


def test_no_spec_files_a_spec_writer_step(tmp_path):
    got = intake.place(_f(files=("fichero-builder/fichero_builder/x.py",)), _root(tmp_path))
    assert (got.spec, got.milestone, got.spec_writer_step) == ("", "Builder", True)


def test_an_unplaceable_finding_is_refused_not_guessed(tmp_path):
    root = _root(tmp_path)
    for f in (_f(), _f(files=("Somewhere/Else.swift",)), _f(behaviour="no.such-id")):
        got = intake.place(f, root)
        assert isinstance(got, intake.Refusal) and "unplaced" in got.reason
    (root / "docs/contributor_manual/specs/milestones.txt").write_text("searching\n")  # Builder is not on the target list
    assert isinstance(intake.place(_f(files=("fichero-builder/x.py",)), root), intake.Refusal)
