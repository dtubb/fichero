from __future__ import annotations

import unicodedata
from datetime import datetime
from pathlib import Path

from fichero_server.api.routes.library import registry as registry_routes
from fichero_server.models import KnownLibrary, UnicodeLibraryCollisionIdentity


def _identity(raw_path: str) -> UnicodeLibraryCollisionIdentity:
    name = Path(raw_path).name
    return UnicodeLibraryCollisionIdentity(
        raw_path=raw_path,
        raw_path_escaped=raw_path.encode("unicode_escape").decode("ascii"),
        name=name,
        name_escaped=name.encode("unicode_escape").decode("ascii"),
        document_count=0,
        document_count_error=None,
        duckdb_size_bytes=0,
        files_size_bytes=0,
        modified_at=datetime(2026, 7, 4, 12, 0, 0),
    )


def test_detect_unicode_collisions_returns_empty_for_empty_registry() -> None:
    assert registry_routes._detect_unicode_library_collisions([]) == []


def test_detect_unicode_collisions_flags_composed_and_decomposed_paths(
    monkeypatch,
) -> None:
    left = "/tmp/" + unicodedata.normalize("NFD", "Chocó.fichero")
    right = "/tmp/" + unicodedata.normalize("NFC", "Chocó.fichero")

    monkeypatch.setattr(
        registry_routes,
        "_registry_collision_paths",
        lambda _libraries: [(left, right)],
    )
    monkeypatch.setattr(registry_routes, "_sibling_collision_paths", lambda _libraries: [])
    monkeypatch.setattr(
        registry_routes,
        "_identity_report",
        lambda raw_path: _identity(raw_path),
    )
    monkeypatch.setattr(registry_routes, "_same_inode", lambda *_args: False)

    collisions = registry_routes._detect_unicode_library_collisions([])

    assert len(collisions) == 1
    assert collisions[0].collision_case == "case_b_distinct_packages"
    assert collisions[0].nfc_name == unicodedata.normalize("NFC", "Chocó.fichero")
    assert collisions[0].nfc_path == right


def test_detect_unicode_collisions_marks_same_inode_aliases_case_a(
    monkeypatch,
) -> None:
    left = "/tmp/" + unicodedata.normalize("NFD", "Chocó.fichero")
    right = "/tmp/" + unicodedata.normalize("NFC", "Chocó.fichero")

    monkeypatch.setattr(
        registry_routes,
        "_registry_collision_paths",
        lambda _libraries: [(left, right)],
    )
    monkeypatch.setattr(registry_routes, "_sibling_collision_paths", lambda _libraries: [])
    monkeypatch.setattr(
        registry_routes,
        "_identity_report",
        lambda raw_path: _identity(raw_path),
    )
    monkeypatch.setattr(registry_routes, "_same_inode", lambda *_args: True)

    collisions = registry_routes._detect_unicode_library_collisions([])

    assert len(collisions) == 1
    assert collisions[0].collision_case == "case_a_same_inode"


def test_detect_unicode_collisions_ignores_ascii_vs_latin1_mojibake(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        registry_routes,
        "_registry_collision_paths",
        lambda _libraries: [("/tmp/Choco.fichero", "/tmp/ChocoÌ\x81.fichero")],
    )
    monkeypatch.setattr(registry_routes, "_sibling_collision_paths", lambda _libraries: [])

    assert registry_routes._detect_unicode_library_collisions([]) == []


def test_registry_collision_paths_skips_already_normalized_singletons() -> None:
    library = KnownLibrary(path="/tmp/Library.fichero", name="Library.fichero")

    assert registry_routes._registry_collision_paths([library]) == []


# `storage.mojibake-surface-only` (#3077): a library name whose bytes were once read in the wrong encoding
# ("ChocÃ³" for "Chocó") is the same library name written two ways. It is reported beside the real one, with
# both spellings as they are on disk, and the detector changes nothing.


def _report_without_opening(monkeypatch) -> None:
    monkeypatch.setattr(registry_routes, "_identity_report", lambda raw_path: _identity(raw_path))


def test_a_utf8_name_read_as_windows_1252_is_reported_beside_the_real_name(monkeypatch) -> None:
    real = "/tmp/Chocó.fichero"
    garbled = "/tmp/" + "Chocó.fichero".encode("utf-8").decode("cp1252")
    assert garbled == "/tmp/ChocÃ³.fichero"
    monkeypatch.setattr(registry_routes, "_sibling_collision_paths", lambda _libraries: [])
    _report_without_opening(monkeypatch)

    collisions = registry_routes._detect_unicode_library_collisions(
        [KnownLibrary(path=real, name="Chocó.fichero"), KnownLibrary(path=garbled, name="ChocÃ³.fichero")]
    )

    assert len(collisions) == 1
    assert collisions[0].collision_case == "case_c_mojibake"
    assert collisions[0].nfc_name == "Chocó.fichero"
    assert {collisions[0].left.raw_path, collisions[0].right.raw_path} == {real, garbled}


def test_a_decomposed_name_read_as_latin_1_is_reported_beside_the_real_name(monkeypatch) -> None:
    real = "/tmp/Chocó.fichero"
    garbled = "/tmp/" + unicodedata.normalize("NFD", "Chocó.fichero").encode("utf-8").decode("latin-1")
    assert garbled == "/tmp/ChocoÌ\x81.fichero"
    monkeypatch.setattr(registry_routes, "_sibling_collision_paths", lambda _libraries: [])
    _report_without_opening(monkeypatch)

    collisions = registry_routes._detect_unicode_library_collisions(
        [KnownLibrary(path=real, name="Chocó.fichero"), KnownLibrary(path=garbled, name="garbled")]
    )

    assert [c.collision_case for c in collisions] == ["case_c_mojibake"]


def test_a_garbled_package_beside_a_known_library_is_found_on_disk_and_left_there(tmp_path, monkeypatch) -> None:
    real = tmp_path / "Chocó.fichero"
    garbled = tmp_path / "ChocÃ³.fichero"
    other = tmp_path / "Cauca.fichero"
    for package in (real, garbled, other):
        package.mkdir()
    _report_without_opening(monkeypatch)

    collisions = registry_routes._detect_unicode_library_collisions(
        [KnownLibrary(path=str(real), name="Chocó.fichero")]
    )

    assert [c.collision_case for c in collisions] == ["case_c_mojibake"]
    assert {Path(collisions[0].left.raw_path).name, Path(collisions[0].right.raw_path).name} == {
        real.name, garbled.name,
    }
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted([real.name, garbled.name, other.name])


def test_two_spellings_of_one_accent_are_still_a_normalisation_collision_not_mojibake(monkeypatch) -> None:
    composed = "/tmp/" + unicodedata.normalize("NFC", "Chocó.fichero")
    decomposed = "/tmp/" + unicodedata.normalize("NFD", "Chocó.fichero")
    monkeypatch.setattr(registry_routes, "_sibling_collision_paths", lambda _libraries: [])
    monkeypatch.setattr(registry_routes, "_same_inode", lambda *_args: False)
    _report_without_opening(monkeypatch)

    collisions = registry_routes._detect_unicode_library_collisions(
        [KnownLibrary(path=composed, name="a"), KnownLibrary(path=decomposed, name="b")]
    )

    assert [c.collision_case for c in collisions] == ["case_b_distinct_packages"]
