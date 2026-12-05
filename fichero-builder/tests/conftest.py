import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest


@pytest.fixture(autouse=True)
def _no_gui_proof_between_tests():
    """The per-account GUI proof cache (check_tool.GUI_PROOFS) is process state: no test inherits another's proof."""
    from fichero_builder import check_tool
    check_tool.GUI_PROOFS.clear()
    yield
    check_tool.GUI_PROOFS.clear()
