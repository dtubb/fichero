from fichero_builder import closure


def test_needs_your_test_holds_even_when_everything_is_done():
    assert closure.decide(labels=["needs-your-test"], sha="abc").action == "hold"
    assert closure.decide(labels=["needs-your-test"], at_release=True, visible=True).action == "hold"


def test_what_remains_is_one_comment_not_repeated():
    d = closure.decide(labels=["residue"], remaining=["lane/s2"], behaviours=[("a.b", "[GAP]")])
    assert d.action == "comment" and "lane/s2" in d.comment and "residue" in d.comment and "a.b is [GAP]" in d.comment
    assert closure.decide(labels=["residue"], remaining=["lane/s2"], behaviours=[("a.b", "[GAP]")], said=d.comment).action == "hold"
    assert closure.decide(labels=[], on_integration=False).action == "comment"
    assert closure.decide(labels=[], checks_green=False).action == "comment"


def test_internal_closes_with_evidence_visible_labels_then_closes_at_release():
    kw = dict(labels=[], sha="0123456789abc", behaviours=[("x.y", "[OK]")], test="t.py::t", train="tr1")
    d = closure.decide(**kw)
    assert d.action == "close" and all(w in d.comment for w in ("012345678", "x.y", "t.py::t", "tr1"))
    assert closure.decide(**kw, visible=True).action == "label-landed"
    assert closure.decide(**kw, visible=True, at_release=True).action == "close"


def test_a_milestone_rolls_up_only_at_zero_of_each():
    assert closure.milestone_done(0, 0, 0)
    assert not closure.milestone_done(1, 0, 0) and not closure.milestone_done(0, 1, 0) and not closure.milestone_done(0, 0, 1)
