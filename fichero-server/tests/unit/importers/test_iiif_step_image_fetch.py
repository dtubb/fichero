"""Pins `iiif_source.step_image`: a page imported by reference is fetched at the size a step reads it and
kept in the bounded step cache; no service, a cached copy, and a failed fetch each have a fixed answer.

The fetcher is a fake object with a `fetch` method, so nothing opens the network. Every file lives under
`tmp_path`.
"""

from __future__ import annotations

from types import SimpleNamespace

from fichero_server.importers.iiif_source import STEP_LONGEST, step_image
from fichero_server.media.iiif_fetch import FetchFailed

SERVICE = "https://iiif.example.test/image/abc123"


class _FakeFetcher:
    def __init__(
        self, data: bytes | None = None, error: Exception | None = None
    ) -> None:
        self.data = data
        self.error = error
        self.urls: list[str] = []

    def fetch(self, url: str) -> bytes:
        self.urls.append(url)
        if self.error is not None:
            raise self.error
        return self.data


def _doc(service: str | None = SERVICE, doc_id: str = "ab12cd"):
    metadata = {"iiif_service": service} if service is not None else {}
    return SimpleNamespace(id=doc_id, metadata=metadata)


def test_a_page_with_a_service_is_fetched_at_the_step_size_and_kept(tmp_path):
    """Normal input: the image is requested at STEP_LONGEST, written to the step cache under the first two
    characters of the id, and the same path is returned."""
    fetcher = _FakeFetcher(data=b"\xff\xd8jpeg")
    package = tmp_path / "pkg"

    dest = step_image(_doc(), package, fetcher=fetcher)

    assert (
        dest
        == package / "storage" / "iiif-steps" / str(STEP_LONGEST) / "ab" / "ab12cd.jpg"
    )
    assert dest.read_bytes() == b"\xff\xd8jpeg"
    assert fetcher.urls == [
        f"{SERVICE}/full/!{STEP_LONGEST},{STEP_LONGEST}/0/default.jpg"
    ]


def test_a_cached_page_is_returned_without_a_second_fetch(tmp_path):
    """Edge: a copy already in the cache is returned as it is; the fetcher is not called again."""
    package = tmp_path / "pkg"
    cached = (
        package / "storage" / "iiif-steps" / str(STEP_LONGEST) / "ab" / "ab12cd.jpg"
    )
    cached.parent.mkdir(parents=True)
    cached.write_bytes(b"old")
    fetcher = _FakeFetcher(data=b"new")

    assert step_image(_doc(), package, fetcher=fetcher) == cached
    assert cached.read_bytes() == b"old"
    assert fetcher.urls == []


def test_a_page_without_a_service_or_a_failed_fetch_gives_none(tmp_path):
    """Error and edge: no iiif_service in the metadata returns None without fetching; a fetch that raises
    FetchFailed also returns None and leaves nothing in the cache."""
    package = tmp_path / "pkg"
    no_service = _FakeFetcher(data=b"unused")

    assert step_image(_doc(service=None), package, fetcher=no_service) is None
    assert no_service.urls == []

    failing = _FakeFetcher(error=FetchFailed(SERVICE, 503, "unavailable"))

    assert step_image(_doc(), package, fetcher=failing) is None
    assert not (package / "storage").exists()
