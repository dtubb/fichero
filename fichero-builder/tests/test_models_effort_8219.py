"""#8219: effort per role in harness.toml. OWNER 2026-12-21 (live harness): every role starts the harness's own default effort (None)."""
import tomllib
from pathlib import Path

from fichero_builder import models

CFG = tomllib.loads((Path(__file__).resolve().parents[2] / "harness.toml").read_text())["models"]


def test_effort_per_role():
    for role in ("builder", "reviewer_fast", "haiku-trial", "manager"):
        assert models.for_role(CFG, role).effort is None, f"{role}: the effort keys were removed from harness.toml (OWNER 2026-12-21, live harness); the role starts the harness's own default"
