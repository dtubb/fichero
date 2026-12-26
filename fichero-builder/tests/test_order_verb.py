"""The owner's build order (console Milestones, owner 2026-11-02): one ordered list the owner rearranges; Save is one commit
on branch build-order, queued as a tiny external batch the loop checks and lands; saving until it lands."""
from __future__ import annotations

import subprocess

import pytest

from fichero_builder import journal, order, queue

TEXT = """# The target milestone list (header comment)
# parked: Bugs - *
# parked: delta
# parked: cand 14
alpha
beta
gamma
"""


def test_rewrite_reorders_parks_and_unparks_keeping_the_comment_lines():
    # Spec-change: the plan moved to the GitHub Project (owner 2026-12-23, #8513/#8514): the order is milestones.txt, not the old build order file.
    new = order.rewrite(TEXT, ["gamma", "alpha", "delta"], ["beta"])
    assert new.endswith("gamma\nalpha\ndelta\n"), new
    assert "# parked: delta" not in new and "# parked: Bugs - *" in new, "delta left the parked lines"
    assert "# parked: beta" in new and "# parked: cand 14" in new and new.startswith("# The target milestone list")
    from fichero_builder import target_milestones
    assert target_milestones.PARKED == "# parked:"
    try:
        order.rewrite(TEXT, ["alpha", "alpha"], [])
        raise AssertionError("a name twice must refuse")
    except ValueError:
        pass


def test_save_commits_on_the_build_order_branch_queues_a_tiny_batch_and_refuses_while_one_is_saving(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")

    def g(cwd, *a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()
    seed = tmp_path / "seed"
    (seed / "docs/contributor_manual/specs").mkdir(parents=True)
    (seed / order.FILE).write_text(TEXT)
    g(seed, "init", "-q", "-b", "integration"), g(seed, "add", "."), g(seed, "commit", "-qm", "base")
    g(tmp_path, "clone", "-q", "--bare", str(seed), "origin.git")
    root = tmp_path / "checkout"
    g(tmp_path, "clone", "-q", str(tmp_path / "origin.git"), str(root))
    rc, out = order.save(root, ["beta", "alpha", "gamma"], [])
    assert rc == 0 and "saving" in out, out
    wt = tmp_path / "build-order"
    assert g(wt, "rev-parse", "--abbrev-ref", "HEAD") == "build-order"
    assert (wt / order.FILE).read_text().endswith("beta\nalpha\ngamma\n")
    msg = g(wt, "log", "-1", "--format=%B")
    assert msg.startswith("docs(build-order): owner reorders: beta, alpha, gamma") and "Written-By: Claude" in msg and "Directed-By" not in msg  # one trailer (owner 2026-11-05)
    (lane,) = [x for x in queue.load() if x["id"] == "build-order"]
    assert lane["kind"] == "external" and lane["steps"][0]["state"] == "done" and lane["steps"][0]["head"] == g(wt, "rev-parse", "HEAD")
    assert order.pending()
    rc, out = order.save(root, ["alpha", "beta", "gamma"], [])
    assert rc == 1 and "still saving" in out
    assert (root / order.FILE).read_text() == TEXT, "the checkout's own file is untouched: the loop uses the landed order"


def test_cursor_is_the_committed_line_and_one_reader_returns_it(tmp_path):
    """#8622 plan.order.cursor-is-committed: `# cursor: NAME` in milestones.txt, read only by target_milestones.cursor."""
    from fichero_builder import target_milestones as tm
    f = tmp_path / tm.PATH
    f.parent.mkdir(parents=True)
    f.write_text("# header\n# cursor: beta\n# parked: x\nalpha\nbeta\ngamma\n")
    assert tm.cursor(tmp_path) == "beta" and tm.names(tmp_path) == ["alpha", "beta", "gamma"]
    assert "# cursor: beta" in order.rewrite(f.read_text(), ["gamma", "beta"], []), "a reorder keeps the cursor line"
    for text in ("alpha\n", "# cursor: alpha\n# cursor: beta\nalpha\nbeta\n", "# cursor: nowhere\nalpha\n", "# cursor:\nalpha\n"):
        f.write_text(text)
        with pytest.raises(ValueError):
            tm.cursor(tmp_path)
