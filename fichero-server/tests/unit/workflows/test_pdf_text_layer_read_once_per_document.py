"""A PDF's text layer is read once per DOCUMENT, not once per page.

`process_vision` fans a PDF out to one task per page child, and every task
carried the parent PDF's path. Two of the things each task did with that path
opened the whole document and walked EVERY page:

* `_try_pdf_text_layer` — one open, the text of each page;
* `_pdf_text_layer_geometry` — the same walk, collecting word boxes.

Once per page, over an N-page document, that is N opens and N x N page
extractions. Seven pages meant forty-nine extractions where seven belong, on
the one path a loose image never touches — an image has no text layer to try.

The striking part is that this was already understood. `_pdf_text_layer_geometry`
HAS a cached wrapper, whose docstring says exactly why it exists: "a per-page
fan-out calls into the same parent PDF once per page; without this the word
extraction would be re-run O(N) times per document." The cure was written, and
then applied to one of the two twins — and one call site went on calling the
uncached geometry function directly while the cached wrapper sat beside it,
used elsewhere in the same file.

Counted, never timed: these assert how many times the document is opened. A
timing test would pass on a fast machine with the bug still in place.

No engine, no model, no real PDF.
"""

from __future__ import annotations

import pytest

from fichero_server.workflows.tools import vision_base

PAGE_TEXT = "Mis padecimientos en la causa que se me ha seguido. " * 2


class _FakePdf:
    """Stands in for `PdfPages`: seven pages of text, and a note of every open."""

    opens: list[str] = []
    count = 7

    def __init__(self, path) -> None:
        self.opens.append(str(path))

    def text(self, _index):
        return PAGE_TEXT

    def close(self):
        pass


@pytest.fixture
def counting_opens(monkeypatch):
    """A fake `PdfPages` that counts how many times a document is opened."""
    from fichero_server.media import pdf_render

    monkeypatch.setattr(_FakePdf, "opens", [])
    monkeypatch.setattr(pdf_render, "PdfPages", _FakePdf)

    # lru_cache is process-global: a previous test's entries would make this
    # one pass for the wrong reason.
    vision_base._try_pdf_text_layer_cached.cache_clear()
    yield _FakePdf.opens
    vision_base._try_pdf_text_layer_cached.cache_clear()


def test_seven_pages_open_the_document_once(counting_opens) -> None:
    """The whole point: one open for a 7-page fan-out."""
    for _page in range(7):
        result = vision_base._try_pdf_text_layer_cached("/soto.pdf")
        assert result is not None

    assert len(counting_opens) == 1, (
        f"the document was opened {len(counting_opens)} times for 7 pages — "
        "each page is re-extracting the entire PDF"
    )


def test_without_the_cache_it_really_is_once_per_page(counting_opens) -> None:
    """Proof the CACHE is what prevents it, not something else.

    If the uncached function did not open per call, the test above would be
    passing for a reason that has nothing to do with the fix.
    """
    for _page in range(7):
        vision_base._try_pdf_text_layer("/soto.pdf")

    assert len(counting_opens) == 7


def test_the_cache_returns_a_tuple_not_a_shared_list(counting_opens) -> None:
    """A cache must not hand two callers the same mutable object.

    This is why the cached geometry twin returns a tuple, and why this one
    does: a caller that mutated the list would corrupt every later caller's
    view of the document.
    """
    first = vision_base._try_pdf_text_layer_cached("/soto.pdf")
    second = vision_base._try_pdf_text_layer_cached("/soto.pdf")

    assert isinstance(first, tuple)
    assert first is second  # the cache is doing its job
    assert len(first) == 7


def test_different_documents_are_cached_separately(counting_opens) -> None:
    """Caching per document must not collapse two documents into one."""
    a = vision_base._try_pdf_text_layer_cached("/soto.pdf")
    b = vision_base._try_pdf_text_layer_cached("/other.pdf")

    assert len(counting_opens) == 2
    assert a is not b


def test_no_call_site_reads_the_text_layer_uncached() -> None:
    """The regression that produced this bug was a call site, not a function.

    The cached geometry wrapper already existed and was used elsewhere while
    `_process_file` called the uncached one directly. Guarding the functions
    alone would not have caught that, so this pins the CALL SITES: every use
    outside the cache wrappers themselves must go through a cache.
    """
    from pathlib import Path

    source = Path(vision_base.__file__).read_text(encoding="utf-8")

    offenders = []
    for lineno, line in enumerate(source.splitlines(), start=1):
        stripped = line.strip()
        if stripped.startswith(("def ", "#", '"""', "*")):
            continue
        for uncached in ("_try_pdf_text_layer(", "_pdf_text_layer_geometry("):
            if uncached in stripped and "_cached" not in stripped:
                # The cache wrappers are the one legitimate caller of each.
                if stripped.startswith("result = "):
                    continue
                offenders.append(f"{lineno}: {stripped}")

    assert not offenders, (
        "these call sites read a PDF's text layer WITHOUT the cache, so they "
        "re-open and re-walk the whole document once per page:\n  "
        + "\n  ".join(offenders)
    )
