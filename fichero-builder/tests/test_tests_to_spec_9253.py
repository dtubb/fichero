"""#9253: the review asks whether every spec behaviour a batch cites has a test in the diff that names it (tests to spec)."""
from fichero_builder import review_lenses as rl

CITED = "Fix the close path\n\nBehaviour: dev-workflows.review.tests-to-spec\n"

SRC_ONLY = """diff --git a/fichero-builder/fichero_builder/review_lenses.py b/fichero-builder/fichero_builder/review_lenses.py
--- a/fichero-builder/fichero_builder/review_lenses.py
+++ b/fichero-builder/fichero_builder/review_lenses.py
@@ -1,0 +2,1 @@
+TESTS_TO_SPEC = "lens"
"""

TEST_CITES = SRC_ONLY + """diff --git a/fichero-builder/tests/test_tests_to_spec_9253.py b/fichero-builder/tests/test_tests_to_spec_9253.py
new file mode 100644
--- /dev/null
+++ b/fichero-builder/tests/test_tests_to_spec_9253.py
@@ -0,0 +1,2 @@
+# dev-workflows.review.tests-to-spec
+def test_it():
+    assert True
"""

CITED_IN_SOURCE_ONLY = """diff --git a/fichero-builder/fichero_builder/review_lenses.py b/fichero-builder/fichero_builder/review_lenses.py
--- a/fichero-builder/fichero_builder/review_lenses.py
+++ b/fichero-builder/fichero_builder/review_lenses.py
@@ -1,0 +2,1 @@
+# dev-workflows.review.tests-to-spec
"""


def test_the_lens_is_in_every_review_prompt_and_says_not_ready():
    assert "LENS: Tests to spec" in rl.LENSES
    assert "LENS: Tests to spec" in rl.lenses_for("M\tfichero-builder/fichero_builder/review_lenses.py")
    assert "LENS: Tests to spec" in rl.lenses_for("M\tharness.toml")
    assert "NOT READY" in rl.TESTS_TO_SPEC and "Done when" in rl.TESTS_TO_SPEC


def test_a_cited_behaviour_with_no_test_in_the_diff_is_a_finding():
    block = rl.tests_to_spec_block(CITED, SRC_ONLY)
    assert "NOT READY" in block and "dev-workflows.review.tests-to-spec" in block


def test_a_test_in_the_diff_that_names_the_behaviour_clears_it():
    block = rl.tests_to_spec_block(CITED, TEST_CITES)
    assert "NOT READY" not in block and "dev-workflows.review.tests-to-spec" in block


def test_a_source_line_naming_the_id_does_not_count_as_its_test():
    assert "NOT READY" in rl.tests_to_spec_block(CITED, CITED_IN_SOURCE_ONLY)


def test_a_batch_citing_no_behaviour_says_none():
    assert rl.tests_to_spec_block("Fix the close path\n", SRC_ONLY) == "TESTS TO SPEC: none (the batch cites no behaviour id)"
