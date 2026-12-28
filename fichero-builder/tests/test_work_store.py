"""builder-console.work-store.host-agnostic: milestones, issues, comments and labels go through one interface; the GitHub store runs `gh`."""
from __future__ import annotations

import json

import pytest

from fichero_builder import work_store


class FakeGh:
    def __init__(self, out: str = "[]", fail: str = ""):
        self.calls, self.out, self.fail = [], out, fail

    def __call__(self, *args: str) -> str:
        self.calls.append(list(args))
        if self.fail:
            raise work_store.StoreError(self.fail)
        return self.out


def test_the_github_store_is_a_work_store():
    assert isinstance(work_store.GithubStore(run=FakeGh()), work_store.WorkStore)


def test_milestones_and_issues_are_read_through_gh():
    gh = FakeGh(json.dumps([{"number": 7, "title": "t", "body": "b", "labels": [{"name": "x"}]}]))
    s = work_store.GithubStore(run=gh)
    assert s.issues("Builder") == [{"number": 7, "title": "t", "body": "b", "labels": ["x"]}]
    assert gh.calls[0][:4] == ["issue", "list", "--milestone", "Builder"] and "--state" in gh.calls[0]
    gh.out = json.dumps([{"number": 2, "title": "Builder", "open_issues": 3, "closed_issues": 4}])
    assert s.milestones() == [{"number": 2, "title": "Builder", "open": 3, "closed": 4}]
    assert gh.calls[1] == ["api", "repos/{owner}/{repo}/milestones?state=all&per_page=100", "--paginate"]


def test_comment_label_close_and_create_write_through_gh():
    gh = FakeGh("https://example.invalid/issues/9\n")
    s = work_store.GithubStore(run=gh)
    s.comment(7, "hello")
    s.label(7, add=["a"], remove=["b"])
    s.close(7, "landed in abc")
    assert s.create("Builder", "title", "body", ["l1", "l2"]) == 9
    assert gh.calls == [
        ["issue", "comment", "7", "--body", "hello"],
        ["issue", "edit", "7", "--add-label", "a", "--remove-label", "b"],
        ["issue", "view", "7", "--json", "labels", "--jq", ".labels[].name"],
        ["issue", "close", "7", "--comment", "landed in abc"],
        ["issue", "create", "--milestone", "Builder", "--title", "title", "--body", "body", "--label", "l1", "--label", "l2"],
    ]


def test_a_gh_failure_is_an_error_not_an_empty_answer():
    s = work_store.GithubStore(run=FakeGh(fail="gh issue list: no network"))
    with pytest.raises(work_store.StoreError, match="no network"):
        s.issues("Builder")


def test_the_store_is_chosen_by_name_and_an_unknown_name_refuses(tmp_path):
    assert isinstance(work_store.open_store("github", run=FakeGh()), work_store.GithubStore)
    assert isinstance(work_store.open_store("github-private", run=FakeGh(), repo="o/r", token="t"), work_store.GithubStore)
    assert isinstance(work_store.open_store("fichero", path=tmp_path / "w.db"), work_store.FicheroStore)
    with pytest.raises(work_store.StoreError, match="nope"):
        work_store.open_store("nope")


def test_the_private_github_store_needs_a_repo_and_a_token_and_passes_them_to_gh(tmp_path):
    for kw in ({"repo": "o/r"}, {"token": "t"}):
        with pytest.raises(work_store.StoreError, match="github-private"):
            work_store.open_store("github-private", **kw)
    env = work_store.private_env("o/r", "tok")
    assert env == {"GH_REPO": "o/r", "GH_TOKEN": "tok"}


def test_the_fichero_store_keeps_items_and_answers_the_same_rows_as_the_interface(tmp_path):
    s = work_store.open_store("fichero", path=tmp_path / "w.db")
    assert isinstance(s, work_store.WorkStore)
    n = s.create("M1", "first", "body", ["step:1.1"])
    assert s.issues("M1") == [{"number": n, "title": "first", "body": "body", "labels": ["step:1.1"]}]
    assert s.milestone_of(n) == "M1" and s.milestone_of(999) == ""
    s.label(n, add=["x"], remove=["step:1.1"])
    s.comment(n, "hi")
    assert s.issues("M1")[0]["labels"] == ["x"]
    assert s.milestones() == [{"number": 1, "title": "M1", "open": 1, "closed": 0}]
    s.close(n, "landed")
    assert s.issues("M1") == [] and s.milestones()[0]["closed"] == 1
    assert work_store.open_store("fichero", path=tmp_path / "w.db").milestones()[0]["closed"] == 1  # one file, kept


def test_the_fichero_store_holds_a_needs_your_test_issue_like_the_github_store(tmp_path):
    s = work_store.open_store("fichero", path=tmp_path / "w.db")
    n = s.create("M1", "t", "b", ["needs-your-test"])
    with pytest.raises(ValueError, match="hold"):
        s.close(n, "landed")
    assert len(s.issues("M1")) == 1


def test_the_setting_names_the_store_and_defaults_to_github(tmp_path):
    assert work_store.configured_name(tmp_path) == "github"
    (tmp_path / "harness.toml").write_text('[project]\nwork_store = "fichero"\n')
    assert work_store.configured_name(tmp_path) == "fichero"


def test_the_store_reads_the_labels_and_never_closes_a_needs_your_test_issue():
    """#8414: the work store's close goes through closure.decide on the labels read now."""
    gh = FakeGh("needs-your-test\n")
    with pytest.raises(ValueError, match="hold"):
        work_store.GithubStore(run=gh).close(7, "landed in abc")
    assert gh.calls == [["issue", "view", "7", "--json", "labels", "--jq", ".labels[].name"]]


class FlakyStore:
    """A store that answers from `rows` until `down` is set, then raises like an unreachable host."""

    def __init__(self):
        self.down, self.rows = False, [{"number": 7, "title": "t", "body": "b", "labels": []}]

    def _answer(self):
        if self.down:
            raise work_store.StoreError("gh issue list: no route to host")
        return self.rows

    def milestones(self):
        return self._answer()

    def issues(self, milestone):
        return self._answer()

    def milestone_of(self, issue):
        return self._answer() and "Builder"

    def comment(self, issue, text):
        if self.down:
            raise work_store.StoreError("gh issue comment: no route to host")

    def label(self, issue, add=(), remove=()):
        if self.down:
            raise work_store.StoreError("gh issue edit: no route to host")

    def close(self, issue, residue):
        if self.down:
            raise work_store.StoreError("gh issue close: no route to host")

    def create(self, milestone, title, body, labels):
        if self.down:
            raise work_store.StoreError("gh issue create: no route to host")
        return 1


def test_an_unreachable_store_serves_its_last_copy_and_raises_one_alert_per_outage():
    inner, alerts = FlakyStore(), []
    s = work_store.LastCopyStore(inner, alert=alerts.append)
    first = s.issues("Builder")
    inner.down = True
    assert s.issues("Builder") == first  # the lane goes on from the last copy
    assert s.issues("Builder") == first
    assert len(alerts) == 1 and "no route to host" in alerts[0]
    inner.down = False
    assert s.issues("Builder") == first
    inner.down = True
    s.issues("Builder")
    assert len(alerts) == 2  # a new outage raises a new alert


def test_an_unreachable_store_with_no_copy_yet_is_an_error():
    inner = FlakyStore()
    inner.down = True
    with pytest.raises(work_store.StoreError, match="no route"):
        work_store.LastCopyStore(inner, alert=lambda m: None).milestones()


def test_a_write_to_an_unreachable_store_is_an_error_never_a_silent_drop():
    inner, alerts = FlakyStore(), []
    inner.down = True
    s = work_store.LastCopyStore(inner, alert=alerts.append)
    with pytest.raises(work_store.StoreError):
        s.comment(7, "hello")
    with pytest.raises(work_store.StoreError):
        s.close(7, "landed")
    assert alerts == []  # writes are the caller's to surface; only reads fall back to the copy


def test_milestone_of_falls_back_to_its_last_copy_too():
    inner = FlakyStore()
    s = work_store.LastCopyStore(inner, alert=lambda m: None)
    assert s.milestone_of(7) == "Builder"
    inner.down = True
    assert s.milestone_of(7) == "Builder"
