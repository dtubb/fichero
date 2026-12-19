"""The volume rule (#8082): a network volume or a synced folder is named; a local volume is not."""

from __future__ import annotations

import pytest

from fichero_server.db import volume_kind as vk


@pytest.mark.parametrize("fstype", ["smbfs", "nfs", "afpfs", "webdav", "SMBFS"])
def test_a_network_volume_is_named(monkeypatch, tmp_path, fstype):
    monkeypatch.setattr(vk, "_fstypename", lambda path: fstype)
    kind, warning = vk.volume_kind(tmp_path)
    assert kind == "network"
    assert fstype in warning


@pytest.mark.parametrize("fstype", ["apfs", "hfs"])
def test_a_local_volume_has_no_warning(monkeypatch, tmp_path, fstype):
    monkeypatch.setattr(vk, "_fstypename", lambda path: fstype)
    assert vk.volume_kind(tmp_path) == ("local", None)


def test_icloud_and_file_provider_folders_are_synced(monkeypatch, tmp_path):
    monkeypatch.setattr(vk, "_fstypename", lambda path: "apfs")
    for folder in ("Library/Mobile Documents/com~apple~CloudDocs", "Library/CloudStorage/Dropbox-Me"):
        package = tmp_path / folder / "A.fichero"
        package.mkdir(parents=True)
        kind, warning = vk.volume_kind(package)
        assert kind == "synced" and warning


def test_a_volume_that_cannot_be_read_is_unknown_not_local(monkeypatch, tmp_path):
    monkeypatch.setattr(vk, "_fstypename", lambda path: None)
    assert vk.volume_kind(tmp_path) == ("unknown", None)


def test_a_sibling_folder_is_not_synced(monkeypatch, tmp_path):
    monkeypatch.setattr(vk, "_fstypename", lambda path: "apfs")
    package = tmp_path / "Library" / "Mobile Documents-old" / "A.fichero"
    package.mkdir(parents=True)
    assert vk.volume_kind(package) == ("local", None)


def test_the_open_response_names_the_volume(monkeypatch, tmp_path):
    from fichero_server.api.routes.library import registry

    monkeypatch.setattr(vk, "_fstypename", lambda path: "smbfs")
    monkeypatch.setattr(registry.db_manager, "open_library_paths", lambda: [str(tmp_path)])
    handle = registry.list_open_libraries().libraries[0]
    assert handle.volume_kind == "network" and "smbfs" in handle.volume_warning
