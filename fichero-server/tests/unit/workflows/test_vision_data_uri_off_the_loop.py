"""Rendering a page for a vision call must not stop the event loop.

`process_vision` fans its files out with `asyncio.gather`, capped at
`VISION_FAN_OUT_CONCURRENCY`. Inside each task it built the image to send by
calling `_pdf_page_to_data_uri` / `file_to_data_uri` INLINE — both CPU-bound,
and the PDF one doubly so: it rasterizes the page at 300 dpi through Quartz
before encoding it.

Run on the event loop, that means the first page of a PDF to arrive halts every
other task in the process until the page has been rasterized — the
other fan-out slots, the run's own progress reporting, every unrelated request
the engine is serving. And nothing reports it, so it reads as "slow", which is
how a stall like this survives.

The fix does not make the render cheaper. It stops that work happening on the
thread whose job is to hand out work.

Both tests below use a fake that blocks a real thread, so they measure the
property rather than the implementation: with a correct wrapper the loop keeps
ticking, and with an inline call it cannot.

No engine, no PDF, no model.
"""

from __future__ import annotations

import asyncio
import threading

import pytest

from fichero_server.workflows.tools import vision_base


@pytest.mark.asyncio
async def test_pdf_render_runs_off_the_event_loop_thread(monkeypatch) -> None:
    """The blocking render happens on a worker thread, not the loop's."""
    loop_thread = threading.get_ident()
    ran_on: dict[str, int] = {}

    def fake_render(file_path, page_index=0, max_dimension=2048):
        ran_on["thread"] = threading.get_ident()
        return "data:image/png;base64,AAAA"

    monkeypatch.setattr(vision_base, "_pdf_page_to_data_uri", fake_render)

    uri = await vision_base._pdf_page_to_data_uri_async("/x.pdf", 0, 2048)

    assert uri == "data:image/png;base64,AAAA"
    assert ran_on["thread"] != loop_thread, (
        "the PDF render ran on the event loop thread — every other task in the "
        "process is stopped for the duration of the rasterization"
    )


@pytest.mark.asyncio
async def test_image_encode_runs_off_the_event_loop_thread(monkeypatch) -> None:
    """Same rule for the plain-image seam; PIL decode/resize is CPU-bound too."""
    loop_thread = threading.get_ident()
    ran_on: dict[str, int] = {}

    def fake_encode(file_path, max_dimension=2048):
        ran_on["thread"] = threading.get_ident()
        return "data:image/jpeg;base64,BBBB"

    monkeypatch.setattr(vision_base, "file_to_data_uri", fake_encode)

    await vision_base.file_to_data_uri_async("/x.jpg", 2048)

    assert ran_on["thread"] != loop_thread


@pytest.mark.asyncio
async def test_the_loop_keeps_running_during_a_slow_render(monkeypatch) -> None:
    """The property that actually matters, stated as behaviour.

    A neighbour task must make progress while a page is being rendered. This is
    what the fan-out needs and what an inline call cannot provide: a sibling
    counter that never advances is the stall the beta tester experienced as
    minutes of nothing.
    """
    render_started = threading.Event()
    release_render = threading.Event()

    def slow_render(file_path, page_index=0, max_dimension=2048):
        render_started.set()
        # Blocks a REAL thread, exactly as a Quartz rasterization does.
        release_render.wait(timeout=5)
        return "data:image/png;base64,CCCC"

    monkeypatch.setattr(vision_base, "_pdf_page_to_data_uri", slow_render)

    ticks = 0

    async def neighbour() -> None:
        nonlocal ticks
        while not release_render.is_set():
            ticks += 1
            await asyncio.sleep(0.005)

    async def render() -> str:
        uri = await vision_base._pdf_page_to_data_uri_async("/big.pdf", 0, 2048)
        return uri

    neighbour_task = asyncio.create_task(neighbour())
    render_task = asyncio.create_task(render())

    # Let the render actually start and the neighbour get some turns.
    await asyncio.sleep(0.1)
    started = render_started.is_set()
    ticks_during_render = ticks

    release_render.set()
    uri = await render_task
    await neighbour_task

    assert started, "the render never started"
    assert uri == "data:image/png;base64,CCCC"
    assert ticks_during_render > 0, (
        "no other task advanced while a page was rendering — the render is "
        "blocking the event loop, which is the whole defect"
    )


@pytest.mark.asyncio
async def test_a_render_failure_still_propagates(monkeypatch) -> None:
    """Moving work to a thread must not swallow the reason it failed."""

    def boom(file_path, page_index=0, max_dimension=2048):
        raise ValueError("Could not open PDF: /nope.pdf")

    monkeypatch.setattr(vision_base, "_pdf_page_to_data_uri", boom)

    with pytest.raises(ValueError, match="Could not open PDF"):
        await vision_base._pdf_page_to_data_uri_async("/nope.pdf", 0, 2048)


def _generated_pdf(path, pages: int) -> None:
    """A generated PDF of `pages` pages, each drawing its own marker (`MARK-<n>`)."""
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for n in range(1, pages + 1):
        page_id = len(objects) + 1
        kids.append(f"{page_id} 0 R")
        stream = f"BT /F1 24 Tf 72 700 Td (MARK-{n}) Tj ET".encode()
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> "
                       f"/Contents {page_id + 1} 0 R >>".encode())
        objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    objects[1] = f"<< /Type /Pages /Count {pages} /Kids [{' '.join(kids)}] >>".encode()
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    start = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % at for at in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, start)
    path.write_bytes(bytes(out))


@pytest.mark.asyncio
async def test_a_requested_page_is_the_only_page_rasterized(monkeypatch, tmp_path) -> None:
    """#8268: asking for page 117 of a 153-page PDF draws page 117 once, and nothing else.

    The render used to draw every page at 300 dpi and keep them all (~5 GB for 153 A4 pages) before handing
    over the one the model reads.
    """
    pdf = tmp_path / "manuscript.pdf"
    _generated_pdf(pdf, 153)
    drawn: list[tuple[str, int]] = []

    def one_page(pdf_path, page_index=0, dpi=300):
        drawn.append((pdf_path, page_index))
        return (f"MARK-{page_index + 1}", 153)

    def never_whole_document(*_a, **_k):
        raise AssertionError("the whole document was rasterized for one page")

    monkeypatch.setattr(vision_base, "_render_pdf_page_to_cgimage", one_page)
    monkeypatch.setattr(vision_base, "_batch_render_pdf_pages_to_cgimages", never_whole_document)
    monkeypatch.setattr(vision_base, "_cgimage_to_data_uri", lambda image, max_dimension=2048: f"data:,{image}")

    uri = await vision_base._pdf_page_to_data_uri_async(str(pdf), 116, 2048)

    assert drawn == [(str(pdf), 116)]
    assert uri == "data:,MARK-117"


@pytest.mark.asyncio
async def test_concurrent_pages_of_one_pdf_each_draw_only_their_own_page(monkeypatch, tmp_path) -> None:
    """#8268: seven pages of one PDF asked for at once are drawn once each, never as a whole document."""
    pdf = tmp_path / "manuscript.pdf"
    _generated_pdf(pdf, 153)
    asked = [3, 17, 40, 62, 99, 116, 152]
    drawn: list[int] = []

    def one_page(pdf_path, page_index=0, dpi=300):
        drawn.append(page_index)
        return (f"MARK-{page_index + 1}", 153)

    def never_whole_document(*_a, **_k):
        raise AssertionError("the whole document was rasterized for one page")

    monkeypatch.setattr(vision_base, "_render_pdf_page_to_cgimage", one_page)
    monkeypatch.setattr(vision_base, "_batch_render_pdf_pages_to_cgimages", never_whole_document)
    monkeypatch.setattr(vision_base, "_cgimage_to_data_uri", lambda image, max_dimension=2048: f"data:,{image}")

    uris = await asyncio.gather(*(vision_base._pdf_page_to_data_uri_async(str(pdf), i, 2048) for i in asked))

    assert sorted(drawn) == sorted(asked)
    assert uris == [f"data:,MARK-{i + 1}" for i in asked]
