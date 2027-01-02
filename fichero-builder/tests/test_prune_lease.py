"""#8746: the remote-branch prune is a delete with a lease on the sha it checked, so a commit pushed after the check is kept."""
from fichero_builder import queue


def test_prune_deletes_with_a_lease_on_the_checked_sha(monkeypatch):
    """local.landed.prune-branch: the delete is `--force-with-lease=refs/heads/<b>:<sha>` where <sha> is the head the merge check
    read from origin, so a commit that arrives after the check makes the push refuse instead of deleting it."""
    calls = []
    sha = "a" * 40

    def fake_cg(cwd, *a):
        calls.append(a)
        out = sha if a[:1] == ("rev-parse",) else ""
        return type("R", (), {"returncode": 0, "stdout": out, "stderr": ""})()

    monkeypatch.setattr(queue, "_cg", fake_cg)
    monkeypatch.setattr(queue, "_fully_on", lambda *a: True)
    monkeypatch.setattr(queue, "_cleanup_row", lambda *a, **k: None)
    queue.prune_remote({"id": "w1"}, "/c", "origin/integration", "w1")
    deletes = [a for a in calls if a[:1] == ("push",)]
    assert deletes == [("push", "-q", "origin", f"--force-with-lease=refs/heads/w1:{sha}", "--delete", "w1")]
