"""The daily failure sweep, Part 1 (#9260): signatures, grouping, delay groups, noise rules and redaction. Pure functions only."""
from __future__ import annotations

from fichero_builder import failure_sweep as fs

LIB = "/srv/libraries/Private Thesis.fichero"  # a library path: never in an issue
TITLE = "Chapter 3 draft of the private thesis"


def _tb(line: int, exc: str = "KeyError", path: str = "fichero_server/core/loop_lag.py") -> fs.Failure:
    return fs.Failure(kind="engine", when="2026-12-30T03:00:00", exc=exc,
                      frames=((path, "poll"), ("fichero_server/api/main.py", "route")), text=f"{exc}: 'x' at line {line}",
                      milestone="engine-observability")


def test_the_same_exception_from_the_same_repo_frames_is_one_signature_whatever_the_line_number():
    assert fs.signature(_tb(10)) == fs.signature(_tb(999))


def test_a_different_exception_or_frame_is_another_signature():
    assert fs.signature(_tb(10)) != fs.signature(_tb(10, exc="ValueError"))
    assert fs.signature(_tb(10)) != fs.signature(_tb(10, path="fichero_server/core/single_flight.py"))


def test_a_frame_outside_the_repo_does_not_change_the_signature():
    outside = fs.Failure(kind="engine", when="t", exc="KeyError",
                         frames=((LIB + "/lib.py", "open_library"), ("fichero_server/core/loop_lag.py", "poll")), text="")
    inside = fs.Failure(kind="engine", when="t", exc="KeyError", frames=(("fichero_server/core/loop_lag.py", "poll"),), text="")
    assert fs.signature(outside) == fs.signature(inside)


def test_a_failure_with_no_frames_is_keyed_on_its_text_with_digits_and_ids_dropped():
    a = fs.Failure(kind="journal", when="t", exc="", text="red at 2026-12-30 on sha 96d045ff2, step 7")
    b = fs.Failure(kind="journal", when="t", exc="", text="red at 2026-12-31 on sha 1a2b3c4d5, step 9")
    assert fs.signature(a) == fs.signature(b)


def test_group_counts_sightings_and_keeps_first_last_and_the_milestones():
    recs = [_tb(1), _tb(2), fs.Failure(kind="engine", when="2026-12-31T03:00:00", exc="KeyError", frames=_tb(3).frames,
                                       text="", milestone="builder-queue")]
    (g,) = fs.group(recs)
    assert g.count == 3
    assert (g.first, g.last) == ("2026-12-30T03:00:00", "2026-12-31T03:00:00")
    assert g.milestones == ("builder-queue", "engine-observability")
    assert g.stack == ("fichero_server/core/loop_lag.py poll", "fichero_server/api/main.py route")


def test_a_noise_rule_drops_the_records_it_matches_and_nothing_else():
    noisy = fs.Failure(kind="engine", when="t", exc="ConnectionResetError", frames=(), text="connection reset by peer")
    kept = _tb(1)
    groups = fs.group([noisy, kept], noise=fs.NOISE)
    assert [g.exc for g in groups] == ["KeyError"]


def test_the_noise_table_is_data_of_patterns():
    assert all(isinstance(p, str) for p in fs.NOISE)


def test_delay_notes_group_by_route_step_and_stack_with_count_worst_and_median():
    def d(ms, route="/api/activity/poll", step="list_background_jobs"):
        return fs.Failure(kind="delay", when="t", exc="", frames=(("fichero_server/core/single_flight.py", "poll"),),
                          text="", route=route, step=step, ms=ms)
    (g,) = fs.delay_groups([d(1200), d(1500), d(3000)])
    assert (g.count, g.worst_ms, g.median_ms) == (3, 3000, 1500)
    assert g.route == "/api/activity/poll" and g.step == "list_background_jobs"


def test_delays_on_different_routes_are_separate_groups():
    recs = [fs.Failure(kind="delay", when="t", exc="", frames=(), text="", route=r, step="open", ms=1100) for r in ("/a", "/b")]
    assert len(fs.delay_groups(recs)) == 2


def test_redaction_replaces_a_library_path_and_a_document_title_so_neither_appears():
    text = f"slow open of {LIB} while reading '{TITLE}' in the poll"
    out = fs.redact(text, private=[LIB, TITLE])
    assert LIB not in out and TITLE not in out
    assert out.count(fs.PLACEHOLDER) == 2


def test_a_private_path_and_title_never_reach_a_public_issue_body():
    rec = fs.Failure(kind="crash", when="t", exc="EXC_BAD_ACCESS", frames=((LIB + "/x.py", "open"),), text=TITLE,
                     milestone="app-perf")
    body = fs.issue_body(fs.group([rec]), private=[LIB, TITLE])
    assert LIB not in body and TITLE not in body
    assert "app-perf" in body and "count: 1" in body
