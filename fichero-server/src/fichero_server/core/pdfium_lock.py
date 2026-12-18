"""The one process-wide lock around PDFium (#8042).

PDFium is not thread-safe: two threads in ``FPDF_LoadPage`` build its installed-font map at once and crash in
``std::__tree_balance_after_insert`` (the 2026-12-17 SIGSEGV; pypdfium2 documents the same). Every call into PDFium
-- opening a document, loading a page, rendering, extracting text, closing -- is made while holding ``PDFIUM_LOCK``.

``media/pdf_render.py`` (`PdfPages`) is the only module that imports pypdfium2 and takes the lock for its callers.
Kreuzberg binds a copy of the same library in this process, so its extraction takes the lock too, through
``async_pdfium`` (an ``await`` must not block the event loop on a thread lock).

It is a plain ``Lock``, not an ``RLock``: no PDFium call nests inside another, and the async guard acquires it in a
worker thread and releases it from the loop's thread.
"""

from __future__ import annotations

import asyncio
import threading
from contextlib import asynccontextmanager
from typing import AsyncIterator

PDFIUM_LOCK = threading.Lock()


@asynccontextmanager
async def async_pdfium() -> AsyncIterator[None]:
    """Hold ``PDFIUM_LOCK`` across an ``await`` (Kreuzberg's PDF extraction) without blocking the event loop."""
    loop = asyncio.get_running_loop()
    acquiring = loop.run_in_executor(None, PDFIUM_LOCK.acquire)
    try:
        await asyncio.shield(acquiring)
    except asyncio.CancelledError:
        # The worker may still get the lock after the caller gave up: release it once it does.
        acquiring.add_done_callback(lambda fut: PDFIUM_LOCK.release() if not fut.cancelled() and fut.result() else None)
        raise
    try:
        yield
    finally:
        PDFIUM_LOCK.release()
