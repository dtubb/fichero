"""#8561: test_route's least-loaded test failed after test_remote_list (a runner it marked dead stayed in check_tool._DEAD), and three
test_remote_list tests failed after test_runner_fallback_8091 (its ladder slot and held set stayed). Each test starts with the
process's runner marks and ladder slot clear (tests/conftest.py); these two run in file order, the first leaving every mark set."""
from fichero_builder import check_tool, runner_wait


def test_a_test_that_leaves_every_runner_mark_set():
    check_tool._DEAD["imac:~/g"] = 1e12
    check_tool._DOWN.append("imac: down")
    check_tool._ALERTED.add("imac:~/g")
    runner_wait.WHY["imac:~/g"] = "down"
    check_tool.SLOT[0] = 1
    check_tool.HELD.add(1)


def test_the_next_test_starts_with_them_clear():
    assert not check_tool._DEAD and not check_tool._DOWN and not check_tool._ALERTED and not runner_wait.WHY
    assert check_tool.SLOT[0] == 0 and not check_tool.HELD
