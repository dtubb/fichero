"""
PDF loader using pypdfium2 (pages) and pypdf (text, metadata).

Primary use: Convert PDF pages to images for VLM processing.
Secondary use: Extract text from digital PDFs (selectable text).

pypdfium2 and pypdf have no system dependencies (unlike pdf2image, which needs poppler).
"""

import logging
from pathlib import Path

from fichero_server.core.pdfium_lock import async_pdfium
from fichero_server.loaders import kreuzberg_cache  # noqa: F401 — env-var side effect
from fichero_server.loaders.base import MediaContent, MediaLoader

# Bind pdfium and pre-import kreuzberg's FFI-callback dependencies before any
# extraction in this module can reach the Rust pipeline. Module scope on
# purpose: it must precede the lazy `import kreuzberg` below, and this module
# is NOT imported at engine startup, so the cost stays off the launch path.
kreuzberg_cache.prewarm_for_extraction()

logger = logging.getLogger(__name__)

PDF_FORMATS = {".pdf"}


class PDFLoader(MediaLoader):
    """
    Loader for PDF files using pypdfium2 and pypdf.

    Renders PDF pages to images at configurable DPI.
    Also extracts text if the PDF has selectable text.
    """

    def __init__(self, dpi: int = 300, extract_text: bool = True):
        """
        Initialize PDF loader.

        Args:
            dpi: Resolution for page rendering (default 300 for archival quality)
            extract_text: Whether to also extract text from the PDF
        """
        self.dpi = dpi
        self.extract_text = extract_text

    def can_handle(self, source: str | Path) -> bool:
        """Check if source is a PDF."""
        return Path(source).suffix.lower() in PDF_FORMATS

    async def load(self, source: str | Path) -> MediaContent:
        """Load PDF and convert pages to images."""
        path = Path(source)
        images = []
        text_parts = []

        metadata = {
            "original_format": "pdf",
            "filename": path.name,
            "dpi": self.dpi,
        }

        try:
            from fichero_server.media.pdf_render import PdfPages
            from fichero_server.media.pdf_text import PdfFile

            with PdfFile(path) as doc:
                metadata["page_count"] = doc.page_count
                # the info dictionary under the PDF's own keys (`Title`, `Author`, ...)
                metadata["pdf_metadata"] = doc.metadata()
                if self.extract_text:
                    for page_num in range(doc.page_count):
                        page_text = doc.text(page_num)
                        if page_text.strip():
                            text_parts.append(f"--- Page {page_num + 1} ---\n{page_text}")

            with PdfPages(path) as pdf:
                images.extend(pdf.render(index, self.dpi / 72.0) for index in range(pdf.count))

            # Combine extracted text
            extracted_text = "\n\n".join(text_parts) if text_parts else None

            # Determine if VLM is needed
            # If we got good text extraction, VLM may not be needed
            needs_vlm = True
            if extracted_text and len(extracted_text.strip()) > 100:
                # Decent amount of text extracted - probably a digital PDF
                metadata["text_extraction"] = "success"
                needs_vlm = False  # Can skip VLM if text is good
            else:
                metadata["text_extraction"] = "minimal"  # Likely scanned

            return MediaContent(
                source=str(path),
                text=extracted_text,
                images=images,
                metadata=metadata,
                mime_type="application/pdf",
                needs_vlm=needs_vlm,
            )

        except Exception as e:
            logger.error(f"Failed to load PDF {path}: {e}")
            raise


class PDFTextLoader(MediaLoader):
    """
    Alternative PDF loader focused on text extraction using Kreuzberg.

    Use this when you want high-quality text extraction from digital PDFs
    without needing images. Kreuzberg handles complex layouts better than
    the page text layer `PDFLoader` reads.
    """

    def can_handle(self, source: str | Path) -> bool:
        """Check if source is a PDF."""
        return Path(source).suffix.lower() in PDF_FORMATS

    async def load(self, source: str | Path) -> MediaContent:
        """Extract text from PDF using Kreuzberg."""
        try:
            import kreuzberg
        except ImportError:
            raise RuntimeError(
                "kreuzberg is missing from this build: it ships with the app, so this is a packaging problem"
            )

        path = Path(source)

        try:
            # Use Kreuzberg for text extraction
            # Disable OCR since we're just extracting digital text
            try:
                config = kreuzberg.ExtractionConfig(
                    force_ocr=False,
                    extract_tables=True,  # Kreuzberg can extract tables
                    extract_images=False,
                )
            except TypeError:
                try:
                    config = kreuzberg.ExtractionConfig(
                        force_ocr=False,
                    )
                except TypeError:
                    config = kreuzberg.ExtractionConfig()

            # Kreuzberg drives its own copy of PDFium: one at a time with every other PDFium call (#8042).
            async with async_pdfium():
                result = await kreuzberg.extract_file(str(path), config=config)

            metadata = {
                "original_format": "pdf",
                "filename": path.name,
                "extractor": "kreuzberg",
            }

            # Preserve structured outputs (tables, annotations, image
            # descriptions, keywords, …) so ingest can persist them as
            # Artifact rows. Primary text save behaviour is unchanged.
            # (#885)
            try:
                from fichero_server.loaders.kreuzberg_artifacts import (
                    extract_artifact_payloads,
                )

                payloads = extract_artifact_payloads(result)
                if payloads:
                    metadata["_kreuzberg_artifacts"] = payloads
            except Exception as exc:  # pragma: no cover — defensive
                logger.debug("Kreuzberg artifact extraction failed: %s", exc)

            # If we got good text, no VLM needed
            needs_vlm = len(result.content.strip()) < 100

            return MediaContent(
                source=str(path),
                text=result.content,
                images=[],  # No images - text only
                metadata=metadata,
                mime_type="application/pdf",
                needs_vlm=needs_vlm,
            )

        except Exception as e:
            logger.error(f"Failed to extract text from PDF {path}: {e}")
            raise
