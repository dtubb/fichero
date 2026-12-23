"""No Swift call site drops the engine's error body through `case .undocumented(let statusCode, _)` (#3931)."""

from pathlib import Path

from _scan_files import scan_rglob

CEILING = 0
PATTERN = "case .undocumented(let statusCode, _)"
APP = Path(__file__).resolve().parents[4] / "fichero" / "fichero"


def test_sites_that_drop_the_engine_body_only_shrink() -> None:
    files = [f for d in ("Services", "Models", "Views", "App") for f in scan_rglob(APP / d, "*.swift")]
    assert files, "no Swift sources found; the path is wrong"
    count = sum(f.read_text().count(PATTERN) for f in files)
    assert count <= CEILING, f"{count} sites drop the engine's error body; ceiling is {CEILING}"


def test_api_key_route_throws_the_engine_refusal_body() -> None:
    source = (APP / "Services" / "ProviderAPIService.swift").read_text()
    assert "case .undocumented(let statusCode, let payload):\n            throw await ProviderAPIServiceError.refused(statusCode, payload)" in source
