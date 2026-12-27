"""plan.audit.two-tiers (#8622, finding 5): the script tier proposes closes from the bullets and the landed commits; the model
tier only proposes and never closes; every close or comment goes through closure.decide with its evidence."""
from fichero_builder import audit, closure


def test_a_fully_done_issue_with_a_landed_commit_closes_with_the_evidence_comment():
    issue = audit.Issue(7, labels=(), behaviours=(("a.b", "[OK]"), ("a.c", "[BUILT]")), landed_sha="0123456789abcdef")
    (p,) = audit.script_tier([issue])
    d = audit.act(issue, p)
    assert d.action == "close" and "012345678" in d.comment and "a.b" in d.comment and "a.c" in d.comment


def test_a_partly_done_issue_gets_one_comment_saying_what_remains_and_stays_open():
    issue = audit.Issue(7, labels=(), behaviours=(("a.b", "[OK]"), ("a.c", "[PARTIAL]")), landed_sha="0123456789abcdef")
    (p,) = audit.script_tier([issue])
    d = audit.act(issue, p)
    assert d.action == "comment" and "a.c is [PARTIAL]" in d.comment
    assert audit.act(issue, p, said=d.comment).action == "hold", "the same remainder is not commented twice"


def test_no_landed_commit_means_no_script_close_even_with_every_bullet_done():
    issue = audit.Issue(7, labels=(), behaviours=(("a.b", "[OK]"),), landed_sha="")
    assert audit.script_tier([issue]) == []


def test_an_issue_no_bullet_owns_is_listed_not_closed_by_the_script_tier():
    assert audit.script_tier([audit.Issue(7, labels=(), behaviours=(), landed_sha="abc")]) == []


def test_the_model_tier_proposes_and_never_closes_even_when_the_script_would():
    issue = audit.Issue(7, labels=(), behaviours=(("a.b", "[OK]"),), landed_sha="0123456789abcdef")
    lines = "Already built: #7 tests/test_x.py::test_y\nDuplicate: #7 of #8\n"
    proposals = audit.model_tier(lines)
    assert [p.why for p in proposals] == ["already-built", "duplicate"]
    for p in proposals:
        assert p.tier == "model" and audit.act(issue, p).action != "close"


def test_a_model_duplicate_of_an_issue_an_open_bullet_owns_holds():
    issue = audit.Issue(7, labels=(), behaviours=(("a.b", "[GAP]"),))
    (p,) = audit.model_tier("Duplicate: #7 of #8\n")
    assert audit.act(issue, p).action == "hold"


def test_the_script_tier_reads_the_citing_commits_of_the_landed_log():
    log = "\x1f".join(["aaa111", "fix(x): y (#7)\n\nPart of #7\nBehaviour: a.b\n", ""]) + "\x1e" + \
          "\x1f".join(["bbb222", "fix(z): w\n\nFixes #8\n", ""]) + "\x1e"
    cited = audit.cited_by_landed(log)
    assert cited[7] == "aaa111" and cited[8] == "bbb222"
    assert closure.decide(labels=[], why="done", behaviours=(("a.b", "[OK]"),), sha=cited[7]).action == "close"


def test_a_model_proposal_on_a_needs_your_test_issue_holds_even_when_every_bullet_is_done():
    issue = audit.Issue(7, labels=("needs-your-test",), behaviours=(("a.b", "[OK]"),))
    (p,) = audit.model_tier("Already built: #7 tests/test_x.py::test_y\n")
    assert audit.act(issue, p).action == "hold"
