"""`_tree_ids` places a whole-tests run's failing ids in the tree for the base run (#7410). The ids are the ones pytest names
in `whole_tests_rung`: relative to the package (the tests dir's parent, whose pyproject is the `-c`)."""
from fichero_builder import check_tool
from fichero_builder.check_tool import Config


def _tree(root):
    pkg = root / "fichero-builder"
    (pkg / "tests").mkdir(parents=True)
    (pkg / "pyproject.toml").write_text('[tool.pytest.ini_options]\naddopts = ""\n')
    (pkg / "tests" / "test_old.py").write_text("def test_old():\n    assert False\n")
    return pkg


def test_the_ids_a_whole_tests_run_names_are_placed_at_files_in_the_tree(tmp_path):
    root = tmp_path.resolve()
    _tree(root)
    ids = check_tool._failing_ids(check_tool.whole_tests_rung(root, "fichero-builder/tests", Config(), 120))
    assert ids == ["tests/test_old.py::test_old"], "pytest names the id from the package"
    placed = check_tool._tree_ids(root, ids, ("fichero-builder/tests",))
    assert placed == {"tests/test_old.py::test_old": "fichero-builder/tests/test_old.py::test_old"}
    assert (root / placed[ids[0]].partition("::")[0]).is_file()


def test_an_id_already_named_from_the_tree_root_stays(tmp_path):
    _tree(tmp_path)
    i = "fichero-builder/tests/test_old.py::test_old"
    assert check_tool._tree_ids(tmp_path, [i], ("fichero-builder/tests",)) == {i: i}


def test_a_package_with_no_pytest_config_names_its_ids_from_the_tests_dir_and_they_are_placed_there(tmp_path):
    (_tree(tmp_path) / "pyproject.toml").unlink()
    i = "test_old.py::test_old"
    assert check_tool._tree_ids(tmp_path, [i], ("fichero-builder/tests",)) == {i: "fichero-builder/tests/test_old.py::test_old"}


def test_an_id_found_in_no_package_stays_as_named(tmp_path):
    _tree(tmp_path)
    assert check_tool._tree_ids(tmp_path, ["test_gone.py::test_x"], ("fichero-builder/tests",)) == {"test_gone.py::test_x": "test_gone.py::test_x"}


def test_a_whole_tests_file_entry_adds_no_prefix(tmp_path):
    _tree(tmp_path)
    whole = ("fichero-builder/tests/test_old.py",)
    assert check_tool._tree_ids(tmp_path, ["tests/test_old.py::test_old"], whole) == {"tests/test_old.py::test_old": "tests/test_old.py::test_old"}
