"""builder-console.roadmap.eta: the backlog's reach-zero dates as a 20-80% range over the trailing 7- and 14-day net close rate."""
from __future__ import annotations

import json
import threading
import time
import urllib.request

from fichero_builder import console, eta, journal

TODAY = "2026-11-28"


def issues(open_n, closed_a_day, opened_a_day=0, milestone="m", days=14, today=TODAY):
    back = eta._days_back(today, days)
    out = [{"milestone": milestone, "created": "2026-09-01", "closed": ""} for _ in range(open_n)]
    out += [{"milestone": milestone, "created": "2026-09-01", "closed": d} for d in back for _ in range(closed_a_day)]
    out += [{"milestone": milestone, "created": d, "closed": d} for d in back for _ in range(opened_a_day)]  # opened and closed the same day: net 0
    return out


def test_a_steady_net_rate_gives_its_date_and_an_uneven_one_a_widening_range():
    e = eta.estimate(issues(30, 3), TODAY)["m"]
    assert e["open"] == 30 and e["14"]["p50"] == "2026-12-08" and e["14"]["p20"] == e["14"]["p80"] == "2026-12-08"
    uneven = [{"milestone": "m", "created": "2026-09-01", "closed": ""} for _ in range(30)]
    uneven += [{"milestone": "m", "created": "2026-09-01", "closed": d} for n, d in enumerate(eta._days_back(TODAY, 14)) for _ in range(6 if n % 2 else 0)]
    r = eta.estimate(uneven, TODAY)["m"]["14"]
    assert r["p20"] < r["p50"] < r["p80"], r


def test_a_net_rate_at_or_below_zero_is_not_converging_and_no_open_issue_is_today():
    bad = issues(10, 1) + [{"milestone": "m", "created": d, "closed": ""} for d in eta._days_back(TODAY, 14) for _ in range(2)]
    r = eta.estimate(bad, TODAY)["m"]["14"]
    assert r["not_converging"] and r["p50"] is None and r["opened_per_day"] == 2.0 and r["closed_per_day"] == 1.0
    assert "not converging" in eta.line(eta.estimate(bad, TODAY))
    assert eta.estimate(issues(0, 1), TODAY)["m"]["7"]["p50"] == TODAY


def test_phases_and_the_whole_backlog_add_up_their_milestones():
    iss = issues(10, 1, milestone="a") + issues(20, 1, milestone="b") + issues(5, 0, milestone="c")
    e = eta.estimate(iss, TODAY, groups={"phase-1": {"a", "b"}})
    assert e["phase-1"]["open"] == 30 and e[eta.ALL]["open"] == 35 and e["phase-1"]["14"]["net_per_day"] == 2.0
    h = eta.open_history(iss, TODAY, days=14, groups={"phase-1": {"a", "b"}})
    assert h["all"][-1] == 35 and h["all"][0] == 35 + 2 * 13 and h["phase-1"][-1] == 30


def test_the_page_splits_landings_by_kind_and_shows_each_days_estimate():
    rows = [{"ts": "2026-11-27T10:00:00", "event": "queue", "state": "landed", "lane": lane} for lane in ("seg", "spec-x", "builder-y", "seg")]
    rows += [{"ts": "2026-11-26T09:00:00", "event": "eta", "p50": {"all": "2027-01-01"}}]
    v = eta.view(issues(3, 1), TODAY, rows, days=14)
    n = v["landings"]["days"].index("2026-11-27")
    assert (v["landings"]["product"][n], v["landings"]["spec"][n], v["landings"]["builder"][n]) == (2, 1, 1)
    assert v["made"] == [{"day": "2026-11-26", "p50": {"all": "2027-01-01"}}]


def test_the_console_works_it_out_in_the_background_and_writes_the_days_estimate_once(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(console, "ROOT", tmp_path)
    monkeypatch.setattr(console, "_ROADMAP", {})
    monkeypatch.setattr(eta, "fetch", lambda root, gh="gh": issues(30, 3))
    srv = console.server("127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{srv.server_address[1]}/api/roadmap"
        got = json.loads(urllib.request.urlopen(url, timeout=10).read())
        for _ in range(50):
            if "estimates" in got:
                break
            time.sleep(0.1)
            got = json.loads(urllib.request.urlopen(url, timeout=10).read())
        assert got["estimates"]["m"]["open"] == 30 and got["made"][-1]["day"] == time.strftime("%Y-%m-%d")
        console._ROADMAP["at"] = 0
        console._ROADMAP_BUSY.acquire()
        console.roadmap_refresh()
    finally:
        srv.shutdown()
    assert len([r for r in journal.read() if r.get("event") == "eta"]) == 1, "one estimate row a day"
    page = console.PAGE.read_text()
    assert '["roadmap", "Roadmap"]' in page and "not converging" in page


def test_builder_eta_line_reads_github_when_no_console_answers(tmp_path, monkeypatch, capsys):
    from fichero_builder import __main__ as cli
    # the CLI estimates against the real date, so the closes sit in the 14 days before it, not before TODAY
    monkeypatch.setattr(eta, "fetch", lambda root, gh="gh": issues(30, 3, today=time.strftime("%Y-%m-%d")))
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(OSError("no console")))
    monkeypatch.setattr("sys.argv", ["builder", "eta", "--line", "--state", str(tmp_path), "--root", str(tmp_path)])
    assert cli.main() == 0
    assert capsys.readouterr().out.startswith("ETA to zero: 20")


def test_the_flow_line_counts_what_was_opened_and_closed_yesterday_and_over_a_week():
    """#8090: growth is visible daily: opened vs closed, yesterday and 7 days, and the open count."""
    rows = [{"milestone": "", "created": "2026-12-16", "closed": ""}, {"milestone": "", "created": "2026-12-16", "closed": "2026-12-16"},
            {"milestone": "", "created": "2026-12-12", "closed": "2026-12-14"}, {"milestone": "", "created": "2026-12-01", "closed": ""},
            {"milestone": "", "created": "2026-12-17", "closed": ""}]  # opened today: not a whole day yet
    text = eta.flow(rows, "2026-12-17")
    assert text == "issues yesterday 2 opened, 1 closed; 7 d 3 opened, 2 closed; 3 open"
    assert eta.line({}, text).endswith("; " + text) and eta.line({}, "") == "ETA: no estimate yet"
