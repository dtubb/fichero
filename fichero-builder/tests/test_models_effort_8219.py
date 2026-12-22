"""#8219: effort per role in harness.toml: medium for the builder and reviewer_fast, low for haiku-trial and the manager."""
import tomllib
from pathlib import Path

from fichero_builder import models

CFG = tomllib.loads((Path(__file__).resolve().parents[2] / "harness.toml").read_text())["models"]


def test_effort_per_role():
    for role, effort in (("builder", "medium"), ("reviewer_fast", "medium"), ("haiku-trial", "low"), ("manager", "low")):
        assert models.for_role(CFG, role).effort == effort
