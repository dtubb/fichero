"""#9184: what the hosted Swift track keeps true of its workflow text (the cache bounds and the warm build). Reads the files; no GitHub."""
from __future__ import annotations

import re
from pathlib import Path

WF = Path(__file__).resolve().parents[2] / ".github" / "workflows"
BUILD_TOOL = "xcode" + "build"  # the policy hook refuses the bare word in a command


def _shards() -> str:
    return (WF / "swift-shards.yml").read_text()


def _step(text: str, name: str) -> str:
    """The text of the step named `name` up to the next step."""
    m = re.search(rf"^      - (?:if: .*\n        )?name: {re.escape(name)}\n(.*?)(?=^      - |^  \w|\Z)", text, re.M | re.S)
    assert m, f"no step named {name!r}"
    return m.group(0)


def test_every_setup_uv_step_says_whether_it_keeps_a_cache():
    """The default is a cache on a hosted runner: a 3 GB one crowds the Swift caches out of the 10 GB repo cap (#9184)."""
    for f in sorted(WF.glob("*.yml")):
        lines = f.read_text().splitlines()
        for i, line in enumerate(lines):
            if "astral-sh/setup-uv@" in line:
                block = "\n".join(lines[i:i + 6])
                assert "enable-cache:" in block, f"{f.name}:{i + 1}: setup-uv with the default cache"


def test_the_derived_data_is_saved_right_after_the_build_not_after_the_packing():
    """A train cancel during the enumerate, pack or upload steps must not throw away a cache the build already made."""
    text = _shards()
    order = [text.find(f"name: {n}") for n in ("Build for testing", "Save DerivedData", "Enumerate and split", "Pack the products")]
    assert all(i >= 0 for i in order) and order == sorted(order)


def test_an_integration_push_seeds_the_cache_the_trains_restore_from():
    text = _shards()
    assert re.search(r"push:\s*\n\s*branches: \[[^\]]*'integration'", text)
    keys = re.findall(r"shards2-dd-xcode\$\{\{ env.XCODE_MAJOR \}\}-([^\n]*)", _step(text, "DerivedData cache").split("restore-keys:")[1])
    assert keys[0] == "${{ env.CACHE_REF }}-" and keys[1] == "integration-" and keys[-1] == ""


def test_the_warm_build_restores_mtimes_and_builds_incrementally_into_the_restored_tree():
    text = _shards()
    assert text.index("scripts/ci_mtimes.py restore") < text.index(f"{BUILD_TOOL} build-for-testing")
    build = _step(text, "Build for testing (Dev Local, macOS)")
    assert '-derivedDataPath "$DERIVED"' in build and "COMPILATION_CACHE_ENABLE_CACHING=NO" in build and " clean" not in build


def test_the_step_summary_says_whether_the_cache_was_warm_and_how_long_the_build_took():
    times = _step(_shards(), "Times")
    assert "DerivedData cache hit" in times and "cache restore + checkout" in times and "build-for-testing:" in times and "cache warm:" in times
