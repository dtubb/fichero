"""spec: spec-to-close — every open behaviour of the spec-to-close member spec is owed by exactly one step of the Builder index spec's Build order."""
import re
from pathlib import Path

HARNESS = next(p for p in Path(__file__).resolve().parents if (p / "docs" / "contributor_manual" / "specs" / "harness").is_dir()) / "docs" / "contributor_manual" / "specs" / "harness"
ID = r"[a-z][a-z0-9+_-]*(?:\.[a-z0-9+_-]+)+"


def _open_ids(text: str) -> list[str]:
    return re.findall(rf"^- `({ID})` \[(?:GAP|PARTIAL|BROKEN)\]", text, flags=re.M)


def test_every_open_behaviour_is_in_exactly_one_step_of_the_index_spec_and_the_member_spec_has_none():
    spec = (HARNESS / "spec-to-close.md").read_text(encoding="utf-8")
    index = (HARNESS / "building-fichero-locally.md").read_text(encoding="utf-8")
    assert "**Status: APPROVED" in spec[:1500] and not re.search(r"(?m)^#{2,4} (Build order|Step \d)", spec), "approved, and no step section of its own"
    start = index.index("### Stage 17 —")
    order = index[start:index.index("### From `dev-workflows.md` — Build order", start)]
    cited = [i for ln in order.splitlines() if ln.startswith("- Behaviours:") for i in re.findall(rf"`({ID})`", ln)]
    for bid in _open_ids(spec):
        assert cited.count(bid) == 1, f"{bid} is cited by {cited.count(bid)} steps"
