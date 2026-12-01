"""#7194: a dependency bump is judged with the step's own manifests: the scratch tree the guards run in keeps head's copy of
pyproject.toml, requirements.txt, uv.lock and Package.resolved under a pinned path; the check scripts stay pinned."""

import subprocess

from fichero_builder import check_tool as ct


def _g(d, *a):
    return subprocess.run(["git", "-C", str(d), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()


def test_the_guards_tree_keeps_head_manifests_and_pins_the_scripts(tmp_path):
    w = tmp_path / "w"
    (w / "scripts").mkdir(parents=True)
    (w / "srv").mkdir()
    _g(w, "init", "-q", "-b", "main")
    (w / "harness.toml").write_text('[check]\ncheck_paths = ["scripts/", "srv/pyproject.toml", "srv/requirements.txt"]\n')
    (w / "scripts" / "check_x.py").write_text("old\n")
    (w / "srv" / "pyproject.toml").write_text("ultralytics==8.4.175\n")
    (w / "srv" / "requirements.txt").write_text("ultralytics==8.4.175\n")
    _g(w, "add", "."), _g(w, "commit", "-q", "-m", "base")
    pinned = tmp_path / "pinned"
    subprocess.run(["git", "clone", "-q", str(w), str(pinned)], check=True, capture_output=True)
    (w / "scripts" / "check_x.py").write_text("worker edit\n")
    (w / "srv" / "pyproject.toml").write_text("ultralytics==8.4.220\n")
    (w / "srv" / "requirements.txt").write_text("ultralytics==8.4.220\n")
    _g(w, "commit", "-qam", "bump")
    tree = ct._scratch_tree(w, "HEAD", pinned, ct.load(pinned))
    try:
        assert (tmp_path / tree / "srv" / "pyproject.toml").read_text() == "ultralytics==8.4.220\n"
        assert (tmp_path / tree / "srv" / "requirements.txt").read_text() == "ultralytics==8.4.220\n"
        assert (tmp_path / tree / "scripts" / "check_x.py").read_text() == "old\n"
    finally:
        ct.drop_tree(w, tree)
