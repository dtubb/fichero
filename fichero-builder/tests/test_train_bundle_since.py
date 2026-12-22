"""#8309: a train rung and a search step ship a delta bundle (since=base), never the full history."""
import subprocess

from fichero_builder import check_tool, journal, train


def _repo(tmp_path):
    r = tmp_path / "r"
    r.mkdir()
    (r / "harness.toml").write_text('[check]\nremote = ["imac:~/g"]\n')
    for a in (["init", "-q", "-b", "integration"], ["add", "."], ["commit", "-qm", "base"]):
        subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)
    base = subprocess.run(["git", "-C", str(r), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    pinned = tmp_path / "pinned"
    subprocess.run(["git", "clone", "-q", str(r), str(pinned)], check=True)
    return r, pinned, base


def test_every_train_scratch_tree_is_made_since_the_base_and_unit_and_whole_tests_lazily(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    r, pinned, base = _repo(tmp_path)
    made = []

    def tree(root, head, pinned_, cfg, **k):
        made.append((k.get("lazy", False), k.get("since", "")))
        raise RuntimeError("stop here")
    monkeypatch.setattr(check_tool, "_scratch_tree", tree)
    rung = train.real_runners(r, "integration", str(pinned), "t-1", base=base)[1]
    for name, only in (("unit", ()), ("whole-tests", ()), ("guards", ()), ("guards", ("check_a",))):
        try:
            rung(name, base, only=only)
        except Exception:  # the stub stops the rung after the tree is asked for
            pass
    assert made == [(True, base), (True, base), (False, base), (False, base)], made


def test_the_whole_tests_step_search_tree_is_materialized_here_because_rerun_files_reads_it(tmp_path, monkeypatch):
    """A search step (`only` named) reads the tree on this Mac through rerun_files, so it is not lazy; the delta bundle still applies."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    r, pinned, base = _repo(tmp_path)
    made = []

    def tree(root, head, pinned_, cfg, **k):
        made.append((k.get("lazy", False), k.get("since", "")))
        raise RuntimeError("stop here")
    monkeypatch.setattr(check_tool, "_scratch_tree", tree)
    rung = train.real_runners(r, "integration", str(pinned), "t-1", base=base)[1]
    try:
        rung("whole-tests", base, only=("tests/test_x.py::t",))
    except Exception:  # the stub stops the rung after the tree is asked for
        pass
    assert made == [(False, base)], made
