"""Swift call sites that drop the engine's error body may only shrink (#3931)."""

from pathlib import Path

CEILING = 127
PATTERN = "case .undocumented(let statusCode, _)"
APP = Path(__file__).resolve().parents[4] / "fichero" / "fichero"


def test_sites_that_drop_the_engine_body_only_shrink() -> None:
    files = [f for d in ("Services", "Models", "Views", "App") for f in (APP / d).rglob("*.swift")]
    assert files, "no Swift sources found; the path is wrong"
    count = sum(f.read_text().count(PATTERN) for f in files)
    assert count <= CEILING, f"{count} sites drop the engine's error body; ceiling is {CEILING}"
