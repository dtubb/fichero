"""Step 40.1 (#9352): one Builder, more than one repo; the [repos.<name>] table, a lane per repo, the plan per repo."""
import pytest

from fichero_builder import journal, repos, waves

TOML = """
[brief]
rules = ""
[repos.alpha]
slug = "o/alpha"
base = "integration"
default = true
[repos.beta]
slug = "o/beta"
remote = "upstream"
base = "trunk"
"""


def lane(lane_id, repo=None):
    return {"id": lane_id, "worktree": f"/wt/{lane_id}", "cursor": 0, "steps": [], **({"repo": repo} if repo else {})}


class FakeQueue:
    def __init__(self, lanes):
        self._lanes, self.added = lanes, []

    def load(self):
        return self._lanes

    def add(self, lane_id, worktree, step, brief, issues, **kw):
        self.added.append((lane_id, step, issues, kw))
        return step


def _table(tmp_path):
    (tmp_path / "harness.toml").write_text(TOML)
    return repos.load(tmp_path)


def test_two_fake_repos_each_have_a_lane_and_a_train(tmp_path):
    table = _table(tmp_path)
    assert set(table) == {"alpha", "beta"}
    a, b = lane("wave-builder-1"), lane("wave-builder-2", "beta")
    assert repos.lane_repo(table, a).slug == "o/alpha"  # no repo named: the default
    assert repos.lane_repo(table, b).slug == "o/beta"
    # a train per repo: each repo's trains and pushes act on its own remote and base branch
    assert repos.base_ref(table["alpha"]) == "origin/integration"
    assert repos.base_ref(table["beta"]) == "upstream/trunk"
    q = FakeQueue([a, b])
    assert [x["id"] for x in repos.view(q, table, "beta").load()] == ["wave-builder-2"]
    assert [x["id"] for x in repos.view(q, table, "alpha").load()] == ["wave-builder-1"]


def test_a_lane_naming_an_unknown_repo_is_refused_naming_it(tmp_path):
    table = _table(tmp_path)
    with pytest.raises(repos.UnknownRepo, match="gamma"):
        repos.lane_repo(table, lane("wave-builder-3", "gamma"))


def test_the_default_repo_is_the_one_marked_default_and_never_guessed(tmp_path):
    (tmp_path / "harness.toml").write_text('[repos.a]\nslug = "o/a"\n[repos.b]\nslug = "o/b"\n')
    with pytest.raises(ValueError, match="default"):
        repos.load(tmp_path)


def test_sync_and_feed_run_per_repo(tmp_path, monkeypatch):
    _table(tmp_path)
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    monkeypatch.setattr(journal, "append", lambda *a, **k: None)
    monkeypatch.setattr(waves, "open_milestone_titles", lambda client: [f"M-{client.slug}"])
    monkeypatch.setattr(waves, "read_milestone", lambda title, client=None: [
        {"number": 5 if client.slug == "o/alpha" else 6, "title": "t", "labels": [], "blocked_by": [], "files": [], "state": "open"}])

    class Client:
        def __init__(self, slug):
            self.slug = slug

    seen = []

    def fetch_for(slug):
        def fetch(n):
            seen.append((slug, n))
            return {"number": n, "title": "t", "body": "b", "comments": []}
        return fetch

    q = FakeQueue([lane("wave-builder-1"), lane("wave-builder-2", "beta")])
    out = repos.feed_all(tmp_path, q, Client, fetch_for=fetch_for, cluster=lambda issues, **k: "brief")
    assert out["alpha"]["milestone"] == "M-o/alpha" and out["beta"]["milestone"] == "M-o/beta"
    # one repo's step is never fed to another repo's lane, and each issue is read from its own repo
    assert [(a[0], a[2], a[3].get("repo")) for a in q.added] == [("wave-builder-1", [5], "alpha"), ("wave-builder-2", [6], "beta")]
    assert sorted(seen) == [("o/alpha", 5), ("o/beta", 6)]


def test_the_loop_feeds_each_repo_of_the_table_through_when_due(tmp_path, monkeypatch):
    import threading

    (tmp_path / "harness.toml").write_text('[github]\nrepo = "o/main"\n[land]\nbranch = "trunk"\n[repos.main]\ndefault = true\n[repos.beta]\nslug = "o/beta"\n')
    table = repos.load(tmp_path)
    assert (table["main"].slug, table["main"].base, table["beta"].base) == ("o/main", "trunk", "integration")
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    (tmp_path / "state").mkdir()
    seen = []
    monkeypatch.setattr(waves, "run_feed", lambda root, client, q, **kw: seen.append(client.repo) or {})
    assert waves.when_due(tmp_path, every_s=0) is True
    for t in threading.enumerate():
        if t.name == "waves-feed":
            t.join(5)
    assert sorted(seen) == ["o/beta", "o/main"]


def test_a_head_parked_30_minutes_is_swept_in_each_repo_against_that_repos_own_base(tmp_path, monkeypatch):
    """#9520: the feed round's head sweep goes through the repo's queue view (which has `landed` and `reorder`) and reads that repo's land branch."""
    _table(tmp_path)
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    monkeypatch.setattr(journal, "append", lambda *a, **k: None)
    monkeypatch.setattr(waves, "open_milestone_titles", lambda client: [])
    branches = []
    monkeypatch.setattr(waves, "base_sha_of", lambda root, branch=None: branches.append(branch) or (lambda ln, s: ""))

    def stuck(lane_id, repo=None):
        old = 1.0  # entered_at long ago
        steps = [{"step": "wb-1", "issues": [1], "state": "parked", "entered_at": old, "why": "x"}, {"step": "wb-2", "issues": [2], "state": "queued", "entered_at": old}]
        return {**lane(lane_id, repo), "steps": steps}

    class Q(FakeQueue):
        moved = []

        def reorder(self, lane_id, step, action, to=None, why=""):
            self.moved.append((lane_id, step, action))
            return ""

    q = Q([stuck("wave-builder-1"), stuck("wave-builder-2", "beta")])
    repos.feed_all(tmp_path, q, lambda slug: None, fetch_for=lambda slug: None)
    assert sorted(branches) == ["integration", "trunk"]
    assert sorted(q.moved) == [("wave-builder-1", "wb-1", "move"), ("wave-builder-2", "wb-1", "move")]
