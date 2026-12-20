"""The language bench (scripts/fichero_language_bench.py, #8272): ground-truth parsing, the sample, the scores, the history
diff and the regression flag, and a whole run through a fake engine and a fake CLI (no engine is started)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "fichero_language_bench", Path(__file__).resolve().parents[4] / "scripts" / "fichero_language_bench.py")
bench = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench)

LINES = ["alpha beta gamma delta", "epsilon zeta eta theta iota"]
PAGE = ('<?xml version="1.0"?><PcGts xmlns="http://schema.primaresearch.org/PAGE/gts/pagecontent/2019-07-15"><Page>'
        "<TextRegion id='r'>{}</TextRegion></Page></PcGts>")


def page_xml(lines):
    return PAGE.format("".join(
        f"<TextLine id='l{i}'><Coords points='0,0 9,0 9,9 0,9'/><TextEquiv><Unicode>{t}</Unicode></TextEquiv></TextLine>"
        for i, t in enumerate(lines)))


def make_set(root: Path, slug: str, pages: int = 4, lines=LINES) -> Path:
    folder = root / slug
    folder.mkdir(parents=True)
    for n in range(pages):
        (folder / f"p{n}.png").write_bytes(b"png")
        (folder / f"p{n}.xml").write_text(page_xml(lines), encoding="utf-8")
    return folder


# --- the reference and the sample ----------------------------------------------------------------------------------

def test_reference_lines_read_page_alto_box_hocr_and_text(tmp_path):
    (tmp_path / "a.xml").write_text(page_xml(LINES), encoding="utf-8")
    assert bench.reference_lines(tmp_path / "a.xml") == LINES
    (tmp_path / "b.xml").write_text('<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#"><Layout><Page><PrintSpace><TextBlock>'
                                    '<TextLine><String CONTENT="one"/><String CONTENT="two"/></TextLine><TextLine><String CONTENT="three"/></TextLine>'
                                    "</TextBlock></PrintSpace></Page></Layout></alto>", encoding="utf-8")
    assert bench.reference_lines(tmp_path / "b.xml") == ["one two", "three"]
    (tmp_path / "c.box").write_text("a 0 0 10 10 0\nb 12 0 20 10 0\nc 0 50 10 60 0\n", encoding="utf-8")
    assert bench.reference_lines(tmp_path / "c.box") == ["ab", "c"]
    (tmp_path / "d.hocr").write_text("<p><span class='ocr_line'><span class='ocrx_word'>x</span> <span class='ocrx_word'>y</span></span></p>",
                                     encoding="utf-8")
    assert bench.reference_lines(tmp_path / "d.hocr") == ["x y"]
    (tmp_path / "e.txt").write_text("first\n\nsecond\n", encoding="utf-8")
    assert bench.reference_lines(tmp_path / "e.txt") == ["first", "second"]


def test_a_layout_only_reference_has_no_lines_so_its_set_is_skipped(tmp_path):
    folder = tmp_path / "layout"
    folder.mkdir()
    (folder / "p.png").write_bytes(b"x")
    (folder / "p.xml").write_text(page_xml([]), encoding="utf-8")
    assert bench.pairs_in(folder) == []


def test_script_is_read_from_the_letters(tmp_path):
    assert bench.script_of(["abc", "123"]) == "LATIN"
    assert bench.script_of(["αβγ δ"]) == "GREEK"
    assert bench.script_of(["123"]) == "NONE"


def test_the_sample_is_spread_over_the_set_and_the_same_every_time():
    items = list(range(10))
    assert bench.stratified(items, 3) == [0, 4, 9] == bench.stratified(items, 3)
    assert bench.stratified(items, 1) == [0]
    assert bench.stratified(items, 20) == items


# --- the scores ----------------------------------------------------------------------------------------------------

def test_a_canned_reading_has_the_error_rate_it_was_built_with():
    reference = ["abcdefghijklmnopqrst" * 5]  # 100 characters, every 20th dropped = 5 deletions
    reads = bench.canned(reference, 20)
    s = bench.score_pass([(reference, reads)])
    assert s["cer"] == pytest.approx(0.05)
    assert s["reference_chars"] == 100
    assert bench.score_pass([(reference, reference)])["cer"] == 0.0


def test_words_are_scored_beside_characters():
    s = bench.score_pass([(["one two three four"], ["one two thr four"])])
    assert s["wer"] == pytest.approx(0.25)


# --- the history diff and the regression flag ---------------------------------------------------------------------------

def row(cer, wer=0.1, mode="fake-cloud", slug="s"):
    return {"set": slug, "mode": mode, "script": "LATIN", "pages": 2, "passes": {"first-read": {"cer": cer, "wer": wer}}}


def test_last_row_is_the_latest_of_the_same_set_and_mode(tmp_path):
    h = tmp_path / "h.jsonl"
    h.write_text("\n".join(json.dumps(r) for r in (row(0.1), row(0.2), row(0.9, mode="local"), row(0.3, slug="t"),
                                                    {"set": "s", "mode": "fake-cloud", "skipped": "x"})) + "\n")
    assert bench.last_row(h, "s", "fake-cloud")["passes"]["first-read"]["cer"] == 0.2
    assert bench.last_row(h, "s", "cloud") is None
    assert bench.last_row(tmp_path / "none.jsonl", "s", "local") is None


def test_a_rise_beyond_the_threshold_is_flagged_and_a_smaller_one_is_not():
    worse = bench.compare(row(0.10), row(0.15), 0.02)
    assert worse["worse"] == ["first-read"]
    assert worse["changes"]["first-read"]["cer"] == pytest.approx(0.05)
    assert bench.compare(row(0.10), row(0.11), 0.02)["worse"] == []
    assert bench.compare(row(0.10), row(0.05), 0.02)["worse"] == []
    first = bench.compare(None, row(0.5), 0.02)
    assert first["worse"] == [] and not first["had_previous"]


def test_the_report_names_the_change_and_the_flag():
    r, previous = row(0.15), row(0.10)
    text = "\n".join(bench.say(r, bench.compare(previous, r, 0.02)))
    assert "+5.0 pts" in text and "WORSE" in text
    assert "skipped" in bench.say({"set": "s", "skipped": "no pages"}, {})[0]


# --- a whole run through a fake engine ---------------------------------------------------------------------------------

class FakeEngine:
    env = {}

    def __init__(self, work):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return None


class FakeCli:
    """What the CLI answers for the commands the bench sends: a library of the imported images, a pass per import-page."""
    imports: list[str] = []

    def __init__(self, env, library):
        self.library = library
        self.passes: dict[str, str] = {}

    def run(self, *args, library=True, check=True):
        if args[0] == "library":
            return {"status": "created"}
        if args[0] == "import":
            FakeCli.imports = sorted(p.name for p in Path(args[1]).iterdir())
            return {"documents": FakeCli.imports}
        if args[:2] == ("docs", "list-documents"):
            return {"items": [{"id": f"doc-{n}", "name": n, "doc_type": "page"} for n in FakeCli.imports]
                    + [{"id": "folder", "name": "Sources", "doc_type": "folder"}]}
        if args[0] == "import-page":
            self.passes[f"{args[1]}:{args[-1]}"] = Path(args[2]).read_text(encoding="utf-8")
            return {"pass_id": args[-1]}
        if args[:2] == ("export", "page"):
            out = Path(args[args.index("--output") + 1])
            out.write_text(self.passes[f"{args[2]}:{args[args.index('--pass') + 1]}"], encoding="utf-8")
            return {"path": str(out)}
        raise AssertionError(f"the bench sent a command the fake does not know: {args}")


@pytest.fixture
def fake_engine(monkeypatch):
    monkeypatch.setattr(bench, "ScratchEngine", FakeEngine)
    monkeypatch.setattr(bench, "Cli", FakeCli)


def run_bench(sets, history, work, *extra):
    return bench.main(["--sets", str(sets), "--history", str(history), "--work", str(work), "--pages-per-set", "2", *extra])


def test_a_run_samples_imports_reads_scores_and_appends_a_row_per_set(tmp_path, fake_engine, capsys):
    sets = tmp_path / "sets"
    long_lines = ["abcdefghijklmnopqrst" * 5] * 3
    make_set(sets, "one", lines=long_lines)
    make_set(sets, "two", pages=2, lines=long_lines)
    (sets / "layout").mkdir()
    history = tmp_path / "h" / "history.jsonl"
    assert run_bench(sets, history, tmp_path / "w") == 0
    rows = [json.loads(line) for line in history.read_text().splitlines()]
    assert [r["set"] for r in rows] == ["layout", "one", "two"]
    assert "skipped" in rows[0]
    one = rows[1]
    assert one["pages"] == 2 and one["script"] == "LATIN" and one["mode"] == "fake-cloud"
    assert one["passes"]["first-read"]["cer"] == pytest.approx(1 / bench.FIRST_READ_DROP, abs=0.002)  # the newlines between lines count as reference characters
    assert one["passes"]["review"]["cer"] == pytest.approx(2 / 100, abs=0.002)  # 100 chars a line, every 50th dropped
    assert FakeCli.imports == ["p0.png", "p1.png"]  # the last set read, "two": its two pages
    assert "first-read" in capsys.readouterr().out


def test_a_second_run_prints_the_change_and_a_worse_set_fails_the_run(tmp_path, fake_engine, capsys, monkeypatch):
    sets = tmp_path / "sets"
    make_set(sets, "one", lines=["abcdefghijklmnopqrst" * 5])
    history = tmp_path / "history.jsonl"
    assert run_bench(sets, history, tmp_path / "w1") == 0
    assert run_bench(sets, history, tmp_path / "w2") == 0
    assert "+0.0 pts" in capsys.readouterr().out
    # the engine reads worse: the first-read drop is every 10th character instead of every 20th
    monkeypatch.setattr(bench, "FIRST_READ_DROP", 10)
    assert run_bench(sets, history, tmp_path / "w3") == 1
    out = capsys.readouterr().out
    assert "WORSE" in out and "one" in out.splitlines()[-1]
    assert len(history.read_text().splitlines()) == 3


def test_a_set_that_fails_is_a_skipped_row_and_the_run_goes_on(tmp_path, fake_engine):
    sets = tmp_path / "sets"
    make_set(sets, "a", lines=["abcdefghijklmnopqrst" * 5])
    make_set(sets, "b", lines=["abcdefghijklmnopqrst" * 5])
    original = bench.run_set

    def broken(slug, *a, **k):
        if slug == "a":
            raise RuntimeError("engine down")
        return original(slug, *a, **k)

    import unittest.mock as mock
    with mock.patch.object(bench, "run_set", broken):
        assert run_bench(sets, tmp_path / "h.jsonl", tmp_path / "w") == 0
    rows = [json.loads(line) for line in (tmp_path / "h.jsonl").read_text().splitlines()]
    assert rows[0]["skipped"].startswith("failed: engine down") and "passes" in rows[1]
