"""StorageSettings reads FICHERO_<FIELD> from the environment; explicit arguments win."""

from pathlib import Path

from fichero_server.db.storage import StorageSettings


def test_env_fills_fields_the_caller_did_not_pass(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("FICHERO_BASE_PATH", str(tmp_path / "env"))
    monkeypatch.setenv("FICHERO_QUALITY", "90")
    s = StorageSettings()
    assert s.base_path == tmp_path / "env"
    assert s.quality == 90
    assert s.thumb_dir == tmp_path / "env" / "thumbnails"


def test_explicit_argument_beats_env(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("FICHERO_BASE_PATH", str(tmp_path / "env"))
    assert StorageSettings(base_path=tmp_path / "arg").base_path == tmp_path / "arg"
