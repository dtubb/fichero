"""#8309: a train rung and a search step ship a delta bundle (since=base), never the full history."""
import subprocess

import pytest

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


@pytest.mark.parametrize("row,out,late", [({"name": "whole-tests"}, "whole-tests: NOT RUN: the rerun timed out\nx", False),
                                          ({"name": "whole-tests", "infra": "ssh timed out", "runner": "m4"}, "", True)])
def test_a_rerun_timeout_or_an_ssh_cut_at_the_deadline_ends_the_train_as_timeout(row, out, late):
    """#8309: not `cancelled` and not `infra`: both say nothing to the size memory; `timeout` halves the next train."""
    res = train.Result(id="t", steps=["a"])
    with pytest.raises(train.OutOfTime) as e:
        train._held(res, 0.0, row, out, late)
    assert type(e.value) is train.OutOfTime and len(e.value.args) < 3
    assert train._stopped(e.value, [{"key": "a"}], lambda: 5.0).result == "timeout"


def test_a_rung_drops_the_remote_scratch_copy_it_shipped_even_when_it_raises(tmp_path, monkeypatch):
    """#8309: the runner's copy of a rung's tree is removed when the rung ends, red or raising."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    r, pinned, base = _repo(tmp_path)
    dropped = []
    monkeypatch.setattr(check_tool, "_scratch_tree", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("stop here")))
    monkeypatch.setattr(check_tool, "_drop_remote", lambda cfg, marks=True: dropped.append(marks))
    rung = train.real_runners(r, "integration", str(pinned), "t-1", base=base)[1]
    with pytest.raises(RuntimeError):
        rung("guards", base)
    assert dropped == [False]


def test_a_rung_ending_leaves_the_shared_down_marks_alone(tmp_path, monkeypatch):
    """#8309: a rung's end removes its own shipped copies only; a runner another rung marked dead stays marked."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    r, pinned, base = _repo(tmp_path)
    monkeypatch.setattr(check_tool, "_scratch_tree", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("stop here")))
    monkeypatch.setitem(check_tool._DEAD, "imac:~/g", 1.0)
    monkeypatch.setattr(check_tool, "_DOWN", ["imac:~/g"])
    monkeypatch.setattr(check_tool, "_JAIL_USERS", [0])
    rung = train.real_runners(r, "integration", str(pinned), "t-1", base=base)[1]
    with pytest.raises(RuntimeError):
        rung("guards", base)
    assert "imac:~/g" in check_tool._DEAD and "imac:~/g" in check_tool._DOWN
