"""#5983: a trained-yolo model.pt is a pickle; only one this Mac trained (recorded at landing) is loaded."""
from __future__ import annotations

import pytest

from fichero_server.llm import yolo_runtime
from fichero_server.llm.failure import ModelBrokenError


@pytest.fixture(autouse=True)
def _store(tmp_path, monkeypatch):
    monkeypatch.setenv("FICHERO_MODEL_STORE_ROOT", str(tmp_path / "store"))


def test_a_trained_model_this_mac_did_not_land_is_refused(tmp_path):
    received = tmp_path / "model.pt"
    received.write_bytes(b"a pickle from a received project")
    with pytest.raises(ModelBrokenError):
        yolo_runtime._verify_pinned("trained-yolo-abcd1234", received)


def test_a_landed_model_loads_until_its_bytes_change(tmp_path):
    weights = tmp_path / "model.pt"
    weights.write_bytes(b"weights this Mac trained")
    yolo_runtime.trust_trained("trained-yolo-abcd1234", weights)
    yolo_runtime._verify_pinned("trained-yolo-abcd1234", weights)
    weights.write_bytes(b"swapped for another pickle")
    with pytest.raises(ModelBrokenError):
        yolo_runtime._verify_pinned("trained-yolo-abcd1234", weights)
