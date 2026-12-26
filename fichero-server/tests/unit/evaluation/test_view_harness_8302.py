"""The view harness (#8302, #8316): the walker on a fake AppleScript runner, the checks on fixture pages (public data only)."""
from __future__ import annotations

import subprocess
from pathlib import Path

from fichero_server.evaluation import view_harness as vh


def _facts(**over):
    base = {"script": "Armn", "reader_direction": "ltr", "shown_pass": "gt",
            "passes": [{"id": "gt", "kind": "ground_truth"}, {"id": "m", "kind": "machine"}],
            "text_area": [0, 0, 100, 100],
            "lines": [{"id": "l1", "text": "Բարեւ աշխարհ", "direction": "ltr", "bbox": [0, 0, 100, 60]}]}
    base.update(over)
    return base


def test_armenian_page_is_fine_when_everything_matches():
    assert vh.check_page(_facts(), max_uncovered=0.5) == []


def test_rtl_script_with_an_rtl_reader_is_fine_and_ltr_is_not():
    hebrew = _facts(script="Hebr", reader_direction="rtl",
                    lines=[{"id": "a", "text": "שלום עולם", "direction": "rtl", "bbox": [0, 0, 100, 100]}])
    assert vh.check_page(hebrew) == []
    hebrew["reader_direction"] = "ltr"
    assert [f["check"] for f in vh.check_page(hebrew)] == ["direction"]


def test_armenian_shown_right_to_left_is_a_direction_failure():
    got = vh.check_direction(_facts(reader_direction="rtl", lines=[{"id": "l1", "text": "x", "direction": "rtl", "bbox": [0, 0, 1, 1]}]))
    assert len(got) == 2 and all(f["check"] == "direction" for f in got)


def test_machine_pass_shown_over_ground_truth_fails():
    assert [f["check"] for f in vh.check_pass_shown(_facts(shown_pass="m"))] == ["pass-shown"]
    assert vh.check_pass_shown(_facts(passes=[{"id": "m", "kind": "machine"}], shown_pass="m")) == []


def test_uncovered_share_uses_the_union_of_overlapping_lines():
    lines = [{"id": "a", "text": "", "bbox": [0, 0, 100, 30]}, {"id": "b", "text": "", "bbox": [0, 20, 100, 30]}]
    assert vh.check_uncovered({"text_area": [0, 0, 100, 100], "lines": lines}, 0.5) == []
    got = vh.check_uncovered({"text_area": [0, 0, 100, 100], "lines": lines}, 0.4)
    assert got and "50%" in got[0]["detail"]


def test_a_line_outside_the_expected_script_is_flagged():
    page = _facts(lines=[{"id": "l1", "text": "Բարեւ", "bbox": [0, 0, 100, 100]}, {"id": "l2", "text": "hello", "bbox": [0, 0, 1, 1]}])
    got = vh.check_wrong_script(page)
    assert got and "l2" in got[0]["detail"] and "l1" not in got[0]["detail"]


class FakeUI:
    """Records the verbs the walker calls, as a fake AppleScript runner would see them."""

    def __init__(self, fail_pane=None):
        self.calls, self.fail_pane = [], fail_pane

    def open_node(self, nid): self.calls.append(("open", nid))
    def show_pane(self, pane): self.calls.append(("pane", pane))
    def show_inspector_tab(self, tab): self.calls.append(("tab", tab))

    def screenshot(self, path, pane=None):
        self.calls.append(("shot", Path(path).name, pane))
        if pane == self.fail_pane:
            raise RuntimeError("path error")
        return str(path)


def test_walker_opens_each_page_shoots_each_view_and_writes_a_manifest(tmp_path):
    ui = FakeUI()
    pages = [{"page_id": "p1"}, {"page_id": "p2"}]
    report = vh.walk(pages, ui, lambda pid: _facts(), tmp_path, sleep=lambda s: None)
    assert report["passed"] and report["pages"] == 2 and len(report["manifest"]) == 8
    assert ui.calls[0] == ("open", "p1") and ("tab", "Content") in ui.calls
    assert {r["view"] for r in report["manifest"]} == {"source", "reader", "inspector-content", "segments"}
    row = report["manifest"][0]
    assert row["pass_shown"] == "gt" and row["line_count"] == 1 and row["script"] == "Armn" and row["file"].endswith("p1-source.png")


def test_a_failing_check_and_a_failed_shot_are_report_rows_with_screenshots(tmp_path):
    ui = FakeUI(fail_pane="reader")
    report = vh.walk([{"page_id": "p1"}], ui, lambda pid: _facts(shown_pass="m"), tmp_path, sleep=lambda s: None)
    kinds = {f["check"] for f in report["failures"]}
    assert kinds == {"screenshot", "pass-shown"} and not report["passed"]
    assert all(len(f["screenshots"]) >= 1 for f in report["failures"])


def test_vision_review_is_capped_and_never_sees_a_private_library(tmp_path):
    seen = []
    def review(path):
        seen.append(path)
        return "ok"

    pages = [{"page_id": f"p{i}"} for i in range(5)]
    got = vh.walk(pages, FakeUI(), lambda pid: _facts(), tmp_path, sleep=lambda s: None, vision_review=review, vision_cap=2)
    assert len(got["vision"]) == 2 and len(seen) == 2
    seen.clear()
    got = vh.walk(pages, FakeUI(), lambda pid: _facts(), tmp_path, sleep=lambda s: None, vision_review=review, vision_cap=2, private=True)
    assert got["vision"] == [] and seen == []


def test_the_walker_drives_the_real_ui_control_verbs_through_a_fake_runner(tmp_path):
    from fichero_mcp import ui_control

    sent = []

    def runner(argv, **kw):
        sent.append(argv[-1] if isinstance(argv, list) else argv)
        return subprocess.CompletedProcess(argv, 0, "true\n", "")

    class Bound:
        def __getattr__(self, name):
            fn = getattr(ui_control, name)
            return lambda *a, **k: fn(*a, runner=runner, **k)

    vh.walk([{"page_id": "p1"}], Bound(), lambda pid: _facts(), tmp_path, sleep=lambda s: None)
    joined = "\n".join(sent)
    assert 'open node "p1"' in joined and 'show inspector tab "Content"' in joined and 'of pane "reader"' in joined
