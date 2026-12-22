"""#8219: the committed harness turns every autofix class on, so the loop applies each printed mechanical fix itself."""
from pathlib import Path

from fichero_builder import autofix, check_tool

ROOT = Path(__file__).resolve().parents[2]


def test_the_committed_harness_enables_every_autofix_class():
    assert set(check_tool.load(ROOT).autofix) == set(autofix.CLASSES)
