"""#8512: the review asks whether a diff adds a second code path for one job, and is given the means to answer."""
from fichero_builder import review_lenses as rl

EXISTING = [("fichero_builder/closure.py", 12, "close_issue"), ("fichero_builder/closure.py", 40, "_helper"),
            ("fichero_builder/other.py", 3, "render_page"), ("tests/test_closure.py", 5, "close_issue_direct")]

SECOND_CLOSER = """diff --git a/fichero_builder/landed.py b/fichero_builder/landed.py
--- a/fichero_builder/landed.py
+++ b/fichero_builder/landed.py
@@ -10,0 +11,3 @@ import x
+def close_issue_direct(n):
+    gh("close", n)
+    return n
"""

REPLACED = SECOND_CLOSER + """diff --git a/fichero_builder/closure.py b/fichero_builder/closure.py
--- a/fichero_builder/closure.py
+++ b/fichero_builder/closure.py
@@ -12,2 +11,0 @@
-def close_issue(n):
-    pass
"""


def test_a_second_code_path_is_not_ready_naming_both_file_lines():
    block = rl.one_path_block(SECOND_CLOSER, EXISTING, [])
    assert "NEW function fichero_builder/landed.py:11 close_issue_direct" in block
    assert "SAME JOB AS fichero_builder/closure.py:12 close_issue" in block
    assert "tests/test_closure.py" not in block and "_helper" not in block and "render_page" not in block


def test_a_diff_that_removes_the_old_path_lists_no_second_one():
    block = rl.one_path_block(REPLACED, EXISTING, [])
    assert "close_issue_direct" in block and "SAME JOB AS" not in block


def test_the_review_prompt_lists_the_diffs_new_public_symbols():
    diff = """diff --git a/api/routes/x.py b/api/routes/x.py
--- a/api/routes/x.py
+++ b/api/routes/x.py
@@ -1,0 +5,3 @@
+@router.post("/close")
+def _quiet():
+    pass
diff --git a/scripts/close_all.sh b/scripts/close_all.sh
new file mode 100644
--- /dev/null
+++ b/scripts/close_all.sh
@@ -0,0 +1 @@
+echo
"""
    block = rl.one_path_block(diff, [], ["scripts/close_all.sh", "scripts/close_all_issues.sh"])
    assert "NEW route api/routes/x.py:5 /close" in block
    assert "NEW file scripts/close_all.sh" in block and "scripts/close_all_issues.sh" in block
    assert "_quiet" not in block


def test_an_empty_diff_says_none_and_the_lens_is_in_every_prompt():
    assert rl.one_path_block("", EXISTING, []).endswith("none")
    for status in ("M\tharness.toml", "M\tfichero/Views/A.swift"):
        assert "LENS: One path" in rl.lenses_for(status)
    text = rl.ONE_PATH
    assert "NOT READY unless the diff removes" in text and "BOTH paths as `file:line`" in text


def test_same_job_needs_the_same_words_or_two_shared_inside_the_longer_name():
    assert rl.same_job("closeIssue", "close_issue_direct") and not rl.same_job("close", "close_issue") and not rl.same_job("open_issue", "close_issue")


def test_a_new_function_under_tests_is_not_listed():
    diff = """diff --git a/fichero-builder/tests/test_x.py b/fichero-builder/tests/test_x.py
--- a/fichero-builder/tests/test_x.py
+++ b/fichero-builder/tests/test_x.py
@@ -1,0 +4,2 @@
+def test_x():
+    pass
"""
    block = rl.one_path_block(diff, EXISTING, [])
    assert "test_x" not in block and block.endswith("none")


def test_an_existing_path_that_only_contains_test_in_its_name_still_counts():
    block = rl.one_path_block(SECOND_CLOSER, [("fichero_builder/latest.py", 3, "close_issue")], [])
    assert "SAME JOB AS fichero_builder/latest.py:3 close_issue" in block


def test_the_review_can_search_the_code_index():
    """local.review.sees-new-symbols-and-searches-the-index: the listing carries the new names and names both index searches."""
    block = rl.one_path_block(SECOND_CLOSER, EXISTING, [])
    assert "NEW function fichero_builder/landed.py:11 close_issue_direct" in block
    assert "search_symbols" in block and "search_text" in block
    assert "git grep" in block  # the fallback when the index is not there
    assert "search_symbols" in rl.one_path_block("", EXISTING, [])  # every prompt carries it, also when nothing is new
