"""#8649 Step 25.3: Project 16's fields kept in step by one module, against a fake GitHub client (no network)."""
from __future__ import annotations

import fcntl
import math

import pytest

from fichero_builder import project_sync as ps

FIELDS = {
    "Order": {"id": "F-order", "type": "NUMBER", "options": {}},
    "Build order": {"id": "F-bo", "type": "SINGLE_SELECT", "options": {"03 Gamma": "o3", "05 Alpha": "o5", "07 Beta": "o7", "Later": "oL"}},
    "Spec": {"id": "F-spec", "type": "SINGLE_SELECT", "options": {"alpha-spec": "sa", "beta-spec": "sb"}},
    "Step": {"id": "F-step", "type": "TEXT", "options": {}},
    "Wave": {"id": "F-wave", "type": "NUMBER", "options": {}},
    "Status": {"id": "F-status", "type": "SINGLE_SELECT", "options": {"Spec": "t0", "Queued": "t1", "Building": "t2", "Landed": "t3", "Done": "t4"}},
}
MS = {
    1: {"number": 1, "title": "05 Alpha", "description": "beta-spec first, then alpha-spec", "state": "open"},
    2: {"number": 2, "title": "07 Beta", "description": "", "state": "open"},
    3: {"number": 3, "title": "Gamma", "description": "Build order: 3", "state": "open"},
}


def issue(n, ms=1, labels=(), title=None, state="open", at=None):
    return {"number": n, "node_id": f"N{n}", "state": state, "title": title or f"issue {n}", "labels": [{"name": x} for x in labels],
            "milestone": MS[ms] if ms else None, "updated_at": at or f"2026-12-01T00:{n % 60:02d}:00Z"}


class Fake:
    """The GitHub client the module takes: records every call; budget in `gql_left` falls by `cost` a mutation request."""

    def __init__(self, issues, items=None, fields=FIELDS, gql_left=5000, cost=1):
        self.issues, self.items, self.fields, self.gql_left, self.cost = {i["number"]: i for i in issues}, items or {}, fields, gql_left, cost
        self.version, self.calls, self.writes, self.requests, self.reads = 0, [], [], [], 0

    def touch(self, i):
        self.version += 1
        self.issues[i["number"]] = i

    def rest(self, path, params=None, etag=None):
        self.calls.append(("rest", path))
        tag = f'"{path}-{self.version}"'
        if etag == tag:
            return ps.Resp(304, None, None, 4000, None, "core")
        if path.endswith("/milestones"):
            return ps.Resp(200, list(MS.values()), tag, 4000, None, "core")
        rows = sorted((i for i in self.issues.values() if i["updated_at"] >= params.get("since", "")), key=lambda i: (i["updated_at"], i["number"]))
        p = params.get("page", 1)
        return ps.Resp(200, rows[(p - 1) * 100:p * 100], tag, 4000, None, "core")

    def project_page(self, owner, number, cursor):
        self.calls.append(("read", cursor))
        self.reads += 1
        items = [{"id": v["id"], "number": n, "state": "OPEN", "values": dict(v["values"])} for n, v in sorted(self.items.items())]
        k = int(cursor or 0)
        nxt = str(k + 100) if k + 100 < len(items) else None
        return ps.Resp(200, {"id": "PROJ", "fields": self.fields, "items": items[k:k + 100], "next": nxt}, None, self.gql_left, None, "graphql")

    def mutate(self, project_id, ops):
        self.calls.append(("mutate", len(ops)))
        self.requests.append(len(ops))
        ids = {}
        for k, op in enumerate(ops):
            if op.kind == "add":
                self.items.setdefault(op.key, {"id": f"I{op.key}", "values": {}})
                ids[k] = self.items[op.key]["id"]
                self.writes.append((op.key, "add"))
                continue
            vals = next(v["values"] for v in self.items.values() if v["id"] == op.item_id)
            vals.pop(op.field, None) if op.kind == "clear" else vals.__setitem__(op.field, op.value)
            self.writes.append((op.key, op.field))
        self.gql_left -= self.cost
        return ps.Resp(200, {"item_ids": ids, "failed": {}}, None, self.gql_left, None, "graphql")


def go(fake, tmp_path, lanes=(), **kw):
    kw.setdefault("sleep", lambda s: None)
    return ps.run(fake, state=tmp_path, lanes=list(lanes), out=lambda *a: None, **kw)


def vals(fake, n):
    return fake.items[n]["values"]


def test_every_field_is_set_from_the_spec_and_the_queue(tmp_path):
    f = Fake([issue(5, labels=["spec:alpha-spec", "step:2.3"]), issue(6, labels=["spec:beta-spec", "step:1.1"]), issue(7, ms=3)])
    lanes = [{"steps": [{"state": "queued", "issues": [5]}, {"state": "sent", "issues": [6]}]}]
    go(f, tmp_path, lanes)
    assert vals(f, 5) == {"Order": vals(f, 5)["Order"], "Build order": "05 Alpha", "Spec": "alpha-spec", "Step": "2.3", "Wave": 2, "Status": "Queued"}
    assert vals(f, 6)["Status"] == "Building" and vals(f, 6)["Spec"] == "beta-spec"
    assert vals(f, 7)["Build order"] == "03 Gamma"  # rank from "Build order: 3" in the description
    assert "Status" not in vals(f, 7) and vals(f, 7)["Spec"] is None if "Spec" in vals(f, 7) else True


def test_one_batched_read_and_only_changed_values_are_written(tmp_path):
    first = Fake([issue(5, labels=["spec:alpha-spec", "step:2.3"])])
    go(first, tmp_path / "a")
    order = vals(first, 5)["Order"]
    # the Project already holds every right value except the Step and the Wave
    held = {"Order": order, "Build order": "05 Alpha", "Spec": "alpha-spec", "Step": "1.0", "Wave": 9}
    f = Fake([issue(5, labels=["spec:alpha-spec", "step:2.3"])], items={5: {"id": "I5", "values": held}})
    go(f, tmp_path / "b")
    assert sorted(w[1] for w in f.writes) == ["Step", "Wave"]
    assert f.reads == 1


def test_a_second_run_with_no_change_makes_zero_writes_and_two_calls(tmp_path):
    f = Fake([issue(n, labels=["spec:alpha-spec", f"step:1.{n}"]) for n in range(1, 8)])
    go(f, tmp_path)
    assert f.writes
    go(f, tmp_path)  # takes the new watermark's ETag
    f.calls.clear(), f.writes.clear()
    r = go(f, tmp_path)
    assert f.writes == [] and r["writes"] == 0
    assert [c[0] for c in f.calls] == ["rest", "rest"] and r["calls"] == 2  # issues 304, milestones 304; no Project read
    assert f.reads == 1


def test_a_changed_label_writes_only_that_issues_changed_fields(tmp_path):
    f = Fake([issue(5, labels=["spec:alpha-spec", "step:2.3"]), issue(6, labels=["spec:alpha-spec", "step:1.1"])])
    go(f, tmp_path)
    f.writes.clear()
    f.touch(issue(5, labels=["spec:alpha-spec", "step:3.1"], at="2026-12-02T00:00:00Z"))
    go(f, tmp_path)
    assert sorted(w for w in f.writes) == [(5, "Order"), (5, "Step"), (5, "Wave")]


def test_a_removed_step_label_clears_step_and_wave(tmp_path):
    f = Fake([issue(5, labels=["spec:alpha-spec", "step:2.3"])])
    go(f, tmp_path)
    f.touch(issue(5, labels=["spec:alpha-spec"], at="2026-12-02T00:00:00Z"))
    go(f, tmp_path)
    assert "Step" not in vals(f, 5) and "Wave" not in vals(f, 5)


def test_closed_issues_stay_done_and_the_queue_never_overwrites_them(tmp_path):
    f = Fake([issue(5, state="closed", labels=["spec:alpha-spec", "step:1.1"]), issue(6, labels=["step:1.1", "spec:alpha-spec"])],
             items={5: {"id": "I5", "values": {"Status": "Done"}}})
    lanes = [{"steps": [{"state": "sent", "issues": [5, 6]}, {"state": "landed", "issues": [5]}]}]
    go(f, tmp_path, lanes)
    assert vals(f, 5)["Status"] == "Done" and (5, "Status") not in f.writes
    assert vals(f, 6)["Status"] == "Building"
    f.touch(issue(6, state="closed", labels=["step:1.1", "spec:alpha-spec"], at="2026-12-02T00:00:00Z"))  # closed since: Done, whatever the queue says
    go(f, tmp_path, lanes)
    assert vals(f, 6)["Status"] == "Done"


def test_a_live_step_beats_a_landed_one_and_a_queued_one_never_demotes_building():
    lanes = [{"steps": [{"state": "sent", "issues": [1]}, {"state": "landed", "issues": [1]}, {"state": "queued", "issues": [1, 2]},
                        {"state": "landed", "issues": [2]}]}]
    assert ps.queue_status(lanes) == {1: "Building", 2: "Queued"}


def test_batching_packs_n_writes_into_ceil_n_over_25_requests(tmp_path):
    f = Fake([issue(n, labels=["spec:alpha-spec", f"step:1.{n % 50}"]) for n in range(1, 61)])
    r = go(f, tmp_path)
    adds = 60
    sets = r["writes"] - adds
    assert sets == 60 * 5  # Order, Build order, Spec, Step, Wave
    assert len(f.requests) == math.ceil(adds / 25) + math.ceil(sets / 25)
    assert all(n <= 25 for n in f.requests) and sum(f.requests) == r["writes"]


def test_order_is_unique_and_ordered_milestone_then_spec_then_step_then_number(tmp_path):
    iss = [issue(4, labels=["spec:beta-spec", "step:2.1"]), issue(5, labels=["spec:alpha-spec", "step:1.2"]), issue(6, labels=["spec:beta-spec", "step:1.1"]),
           issue(7), issue(8, labels=["spec:alpha-spec", "step:1.2"]), issue(9, labels=["spec:beta-spec"]), issue(10, labels=["spec:alpha-spec", "step:10.1"]),
           issue(11, labels=["spec:alpha-spec", "step:2.99"]), issue(12, ms=2, labels=["spec:alpha-spec", "step:1.1"]), issue(13, ms=3, labels=["spec:beta-spec"]),
           issue(14, labels=["spec:alpha-spec", "step:2.100"])]  # the minor clamps (no overflow into the major)
    f = Fake(iss)
    go(f, tmp_path)
    o = {n: vals(f, n)["Order"] for n in f.items}
    assert len(set(o.values())) == len(o)
    want = [13, 6, 4, 9, 5, 8, 11, 14, 10, 7, 12]  # Gamma(3) first; Alpha(5): beta-spec named first in its description, steps, stepless last, no spec last; Beta(7)
    assert sorted(o, key=o.get) == want


def test_unspecced_issues_follow_specced_ones_and_ties_break_by_number_mod_20():
    a = ps.order_value(5, 1, ("1.1", 1, 1), 900)
    assert ps.order_value(5, 1, ("1.1", 1, 1), 901) == a + 1
    assert ps.order_value(5, 99, None, 1) > ps.order_value(5, 97, None, 999999) > ps.order_value(5, 1, ("99.99", 99, 99), 999999)
    assert ps.order_value(5, 1, ("1.1", 1, 1), 5) < ps.order_value(6, 0, None, 1)
    assert ps.order_value(5, 1, ("1.1", 1, 1), 19) < ps.order_value(5, 1, ("1.2", 1, 2), 20)  # the tie-break never reaches the next step


def test_every_order_is_an_integer_below_2_to_the_31():
    worst = ps.order_value(10**6, 10**6, ("999.999", 999, 999), 10**9 - 1)
    assert isinstance(worst, int) and worst < 2**31 - 1
    assert ps.order_value(99, 99, ("99.99", 99, 99), 19) < 2**31 - 1
    assert ps.order_value(56, 3, ("1.1", 1, 1), 8649) == 56 * 20_000_000 + 3 * 200_000 + 2_000 + 20 + 8649 % 20


def test_a_closed_issue_is_only_made_done_never_given_order_or_other_fields(tmp_path):
    f = Fake([issue(5, state="closed", labels=["spec:alpha-spec", "step:1.1"])], items={5: {"id": "I5", "values": {"Order": 1, "Spec": "beta-spec"}}})
    go(f, tmp_path)
    assert f.writes == [(5, "Status")] and vals(f, 5) == {"Order": 1, "Spec": "beta-spec", "Status": "Done"}
    f.writes.clear()
    go(f, tmp_path)
    assert f.writes == []


def test_an_open_issue_of_a_closed_milestone_gets_no_order_or_build_order(tmp_path):
    MS[8] = {"number": 8, "title": "04 Old", "description": "", "state": "closed"}
    try:
        f = Fake([issue(5, ms=8, labels=["spec:alpha-spec"])], items={5: {"id": "I5", "values": {}}})
        go(f, tmp_path)
    finally:
        MS.pop(8)
    assert "Order" not in vals(f, 5) and "Build order" not in vals(f, 5) and vals(f, 5)["Spec"] == "alpha-spec"


def test_an_issue_on_the_project_in_an_unranked_milestone_is_ordered_as_rank_99(tmp_path):
    MS[9] = {"number": 9, "title": "Unranked", "description": "", "state": "open"}
    try:
        f = Fake([issue(5, ms=9)], items={5: {"id": "I5", "values": {}}})
        go(f, tmp_path)
    finally:
        MS.pop(9)
    assert vals(f, 5)["Order"] >= 99 * 20_000_000 and "Build order" not in vals(f, 5)


def test_spec_names_are_whole_words_and_one_option_without_a_number_is_skipped(tmp_path):
    assert ps.spec_index("the alpha-spec-two then alpha spec", {"alpha-spec"}) == {"alpha-spec": 1}
    assert ps.spec_index("only alpha-spec-two", {"alpha-spec"}) == {"alpha-spec": 98}
    f = Fake([issue(5, labels=["spec:alpha-spec"])])
    go(f, tmp_path)  # the "Later" option has no leading number: no crash
    assert vals(f, 5)["Build order"] == "05 Alpha"


def test_an_unknown_spec_option_is_reported_and_written_once_it_exists(tmp_path):
    f = Fake([issue(5, labels=["spec:new-spec", "step:1.1"])])
    r = go(f, tmp_path)
    assert r["unknown_spec"] == ["new-spec"] and "Spec" not in vals(f, 5)
    f.fields = {**FIELDS, "Spec": {"id": "F-spec", "type": "SINGLE_SELECT", "options": {"new-spec": "sn"}}}
    go(f, tmp_path, full=True)
    assert vals(f, 5)["Spec"] == "new-spec"


def test_spec_comes_from_a_spec_parent_title_the_title_prefix_or_the_milestones_one_spec(tmp_path):
    f = Fake([issue(1, labels=["spec-parent"], title="Spec track: beta-spec"), issue(2, title="beta-spec Step 1.1: do it"),
              issue(3, labels=["step:1.1", "spec:alpha-spec"]), issue(4, labels=["step:2.2"])])
    go(f, tmp_path)
    assert [vals(f, n).get("Spec") for n in (1, 2, 3)] == ["beta-spec", "beta-spec", "alpha-spec"]
    assert vals(f, 4).get("Spec") is None  # the milestone has two specs: no guess


def test_closed_issues_and_issues_of_unranked_milestones_are_not_added(tmp_path):
    MS[9] = {"number": 9, "title": "Unranked", "description": "", "state": "open"}
    try:
        f = Fake([issue(1, state="closed"), issue(2, ms=9), issue(3, ms=None)])
        r = go(f, tmp_path)
    finally:
        MS.pop(9)
    assert f.items == {} and r["no_rank"] == ["Unranked"]


def test_an_issue_not_yet_on_the_project_is_added_before_its_fields_are_set(tmp_path):
    f = Fake([issue(5, labels=["spec:alpha-spec"])])
    go(f, tmp_path)
    assert f.writes[0] == (5, "add") and f.items[5]["id"] == "I5"


def test_the_lock_refuses_a_second_run(tmp_path):
    f = Fake([issue(5)])
    held = open(tmp_path / "project-sync.lock", "w")
    fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
    with pytest.raises(ps.Busy):
        go(f, tmp_path)
    assert f.calls == []
    fcntl.flock(held, fcntl.LOCK_UN)
    go(f, tmp_path)  # released: it runs
    assert f.writes


def test_a_low_budget_stops_early_and_the_next_run_resumes_without_rereading(tmp_path):
    f = Fake([issue(n, labels=["spec:alpha-spec", f"step:1.{n}"]) for n in range(1, 41)], gql_left=ps.RESERVE + 150, cost=100)
    r1 = go(f, tmp_path)
    assert r1["stopped"] and 0 < r1["writes"] < 40 * 6 and len(f.requests) == 2  # budget 650 -> 550 -> 450: stops before a third request
    done = list(f.writes)
    f.gql_left = 5000
    r2 = go(f, tmp_path)
    assert not r2["stopped"] and f.reads == 1 and not (set(done) & set(f.writes[len(done):]))  # nothing written twice
    assert len(f.writes) == 40 * 6 and r1["writes"] + r2["writes"] == 40 * 6
    f.writes.clear()
    assert go(f, tmp_path)["writes"] == 0


def test_a_low_rest_budget_stops_before_any_write(tmp_path):
    f = Fake([issue(5)])
    orig = f.rest
    f.rest = lambda *a, **k: (lambda r: (setattr(r, "remaining", 10), r)[1])(orig(*a, **k))
    r = go(f, tmp_path)
    assert r["stopped"] and f.writes == []


def test_dry_run_reads_but_writes_nothing(tmp_path):
    f = Fake([issue(5, labels=["spec:alpha-spec"])])
    r = go(f, tmp_path, dry_run=True)
    assert f.writes == [] and r["pending"] > 0 and f.requests == []


def test_a_hundred_changes_make_few_calls(tmp_path):
    f = Fake([issue(n, labels=["spec:alpha-spec", "step:1.1"]) for n in range(1, 21)])
    go(f, tmp_path)
    f.writes.clear(), f.calls.clear()
    for n in range(1, 21):  # five fields change on each of 20 issues: 100 field writes
        f.touch(issue(n, labels=["spec:beta-spec", "step:2.2"], at="2026-12-03T00:00:00Z"))
        vals(f, n).update({"Status": "Queued"})
    ch = go(f, tmp_path)
    assert ch["writes"] == len(f.writes) and ch["writes"] in range(40, 101)
    assert f.calls.count(("read", None)) == 0 and len([c for c in f.calls if c[0] == "mutate"]) == math.ceil(ch["writes"] / 25)


# ---- the real client's request text and page parsing (no network)

def test_the_mutation_text_has_one_alias_per_op_and_escapes_values():
    ops = [ps.Op("add", 1, content_id="N1"), ps.Op("set", 1, item_id="I\"1", field_id="F", vkind="text", payload='3."x"'),
           ps.Op("set", 1, item_id="I1", field_id="F2", vkind="number", payload=7), ps.Op("set", 1, item_id="I1", field_id="F3", vkind="single", payload="o1"),
           ps.Op("clear", 1, item_id="I1", field_id="F")]
    q = ps.build_mutation("P", ops)
    assert [f"m{i}:" in q for i in range(5)] == [True] * 5 and "m5:" not in q
    assert 'text:"3.\\"x\\""' in q and "number:7" in q and 'singleSelectOptionId:"o1"' in q and "clearProjectV2ItemFieldValue" in q
    assert q.startswith("mutation{") and q.endswith("}") and "rateLimit" not in q  # #9319: GitHub's Mutation type has no rateLimit


def test_the_real_client_reads_rate_limit_and_parses_items_and_mutation_errors():
    import io
    import json

    class R(io.BytesIO):
        status, headers = 200, {"ETag": "e"}

    def reply(body):
        return lambda req, timeout=0: R(json.dumps(body).encode())
    page = {"data": {"repositoryOwner": {"projectV2": {"id": "P", "fields": {"nodes": [{"id": "f1", "name": "Spec", "dataType": "SINGLE_SELECT", "options": [{"id": "o", "name": "x"}]}, {}]},
            "items": {"pageInfo": {"hasNextPage": True, "endCursor": "c"}, "nodes": [
                {"id": "I1", "content": {"number": 4, "state": "OPEN"}, "fieldValues": {"nodes": [{"name": "x", "field": {"name": "Spec"}}, {"number": 3, "field": {"name": "Wave"}}, {"text": "1.2", "field": {"name": "Step"}}, {}]}},
                {"id": "I2", "content": {}, "fieldValues": {"nodes": []}}]}}}, "rateLimit": {"remaining": 4321, "resetAt": "2026-12-27T10:00:00Z", "cost": 1}}}
    r = ps.GhClient("t", reply(page)).project_page("o", 16, None)
    assert r.remaining == 4321 and r.reset and r.body["next"] == "c" and r.body["fields"]["Spec"]["options"] == {"x": "o"}
    assert r.body["items"] == [{"id": "I1", "number": 4, "state": "OPEN", "values": {"Spec": "x", "Wave": 3, "Step": "1.2"}}]
    class H(R):
        headers = {"ETag": "e", "X-RateLimit-Remaining": "9", "X-RateLimit-Reset": "1790000000"}
    mbody = {"data": {"m0": {"item": {"id": "I9"}}, "m1": None}, "errors": [{"path": ["m1"], "message": "nope"}]}
    m = ps.GhClient("t", lambda req, timeout=0: H(json.dumps(mbody).encode())).mutate("P", [ps.Op("add", 1, content_id="N"), ps.Op("clear", 2, item_id="I", field_id="F")])
    assert m.body == {"item_ids": {0: "I9", 1: None}, "failed": {1: "nope"}} and m.remaining == 9 and m.reset == 1790000000.0


def test_a_mutation_error_with_no_alias_path_is_reported_once_and_the_aliased_results_are_kept():
    # #9111: an error whose path is ['mutation'] used to crash mutate() on int('ation'); it must be reported, not fatal
    import io
    import json

    class R(io.BytesIO):
        status, headers = 200, {"ETag": "e"}
    body = {"data": {"m0": {"item": {"id": "I0"}}, "m1": None},
            "errors": [{"path": ["mutation"], "message": "x"}, {"path": ["m1"], "message": "y"}]}
    m = ps.GhClient("t", lambda req, timeout=0: R(json.dumps(body).encode())).mutate(
        "P", [ps.Op("add", 1, content_id="N"), ps.Op("clear", 2, item_id="I", field_id="F")])
    assert m.body == {"item_ids": {0: "I0", 1: None}, "failed": {1: "y"}, "errors": ["x"]}
