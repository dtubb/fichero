"""Which layout file in a dropped folder belongs to which image (#5132).

An eScriptorium or Transkribus export is a folder of page images, each with a PAGE XML or
ALTO file describing it. Before this, a folder ingest turned every `.xml` into a raw text
document (`ingest.py`: `.xml -> FileType.text`), so the layout and transcription never
reached the image. This module decides the pairs, and nothing else: the pass is then
written by the existing audited `format.import` action, the same path as the one-file
menu import.

**The keys, strongest first:**

1. **The file's own `imageFilename`** (PAGE `Page@imageFilename`, ALTO `fileName`, hOCR
   `image`), matched by NAME against the images beside it. It is what the exporting tool
   wrote down, so it wins when stems differ -- Transkribus names its XML after the image
   *with* its extension (`0001.jpg.xml`), and exports are renamed.
2. **The same stem**, with the layout suffixes taken off (`.page.xml`, `.alto.xml`, `.xml`,
   `.hocr`, `.html`).

Looked for **in the same folder, then its parent**, because Transkribus puts the XML in a
`page/` subfolder beside the images and eScriptorium puts it flat.

**Never guessed.** A layout file with no image by either key, or with two images that
match equally, is UNPAIRED and named with the reason. It is then imported as an ordinary
file, as before, so nothing is lost; it just does not become a pass.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

#: The formats a folder of page images comes with. TEI is an edition, not one file per
#: image; YOLO labels have no image name to check against.
PAGED_FORMATS = ("pagexml", "alto", "hocr", "tesseract-box")

IMAGE_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".tif", ".tiff", ".jp2", ".webp", ".gif", ".bmp"})
# `.gt.txt` first: its `.gt` is part of the suffix (`0000.gt.txt` is the transcript of `0000.*`), not of the stem.
LAYOUT_SUFFIXES = (".page.xml", ".alto.xml", ".xml", ".hocr", ".html", ".htm", ".box", ".gt.txt", ".txt")


@dataclass
class PairingPlan:
    #: layout file -> the image it describes
    pairs: dict[Path, Path] = field(default_factory=dict)
    #: layout file -> why it could not be paired
    unpaired: dict[Path, str] = field(default_factory=dict)
    #: layout file -> its format name, for `format.import`
    formats: dict[Path, str] = field(default_factory=dict)
    #: A MULTI-PAGE file (TEI: one page per `<pb>`, #5143) -> image -> the file's page numbers
    #: (1-based) that describe that image. Two printed pages on one scan are one pass on it.
    pages: dict[Path, dict[Path, list[int]]] = field(default_factory=dict)
    #: the layout files that are ground truth by their suffix (`NAME.gt.txt`, #9509): their pass is ground truth
    ground_truth: set[Path] = field(default_factory=set)


def _layout_stem(path: Path) -> str:
    name = path.name
    lowered = name.lower()
    for suffix in LAYOUT_SUFFIXES:
        if lowered.endswith(suffix):
            return name[: -len(suffix)]
    return path.stem


def is_ground_truth_text(path: Path) -> bool:
    """A `NAME.gt.txt` is ground truth by its suffix, the Kraken convention (#9509)."""
    return path.name.lower().endswith(".gt.txt")


def _candidates(layout: Path, by_dir: dict[Path, list[Path]]) -> list[list[Path]]:
    """Images to look in, nearest first: the same folder, then its parent."""
    return [by_dir.get(layout.parent, []), by_dir.get(layout.parent.parent, [])]


def plan_pairs(files: list[Path]) -> PairingPlan:
    """Decide the pairs among `files` (every file of the dropped folder)."""
    from fichero_server.formats import format_for, read_page

    plan = PairingPlan()
    by_dir: dict[Path, list[Path]] = {}
    for path in files:
        if path.suffix.lower() in IMAGE_SUFFIXES:
            by_dir.setdefault(path.parent, []).append(path)

    for path in files:
        if path.suffix.lower() not in (".xml", ".hocr", ".html", ".htm", ".box", ".txt"):
            continue
        try:
            data = path.read_bytes()
        except OSError:
            continue
        spec = format_for(path.name, data)
        if spec is None and path.suffix.lower() == ".txt":
            # A plain-text transcription beside its image (#5174): paired by stem ONLY, never
            # guessed, and a .txt with no image of its stem stays an ordinary file, unnamed --
            # most .txt files in a folder are notes, not pages.
            match = _match(path, None, by_dir)
            if isinstance(match, Path):
                plan.formats[path] = "plain-text"
                plan.pairs[path] = match
                if is_ground_truth_text(path):
                    plan.ground_truth.add(path)
            continue
        if spec is not None and spec.name == "tei" and _plan_tei_pages(plan, path, data, by_dir):
            continue
        if spec is None or spec.name not in PAGED_FORMATS:
            # NEVER SILENTLY TEXT when it looks like interchange (#5132): a file whose root is
            # ALTO, PAGE or TEI but which is not paged layout -- or which no format claims --
            # is still imported as an ordinary file, and NAMED, so a person knows its layout
            # did not reach any image. An XML that is not interchange at all stays unnamed.
            looks = _looks_like_interchange(data)
            if looks:
                plan.unpaired[path] = (
                    f"{looks}, but TEI is an edition, not one file per image: imported as an ordinary file"
                    if spec is not None and spec.name == "tei"
                    else f"{looks}, but no reader here classifies it: imported as an ordinary file"
                )
            continue
        plan.formats[path] = spec.name
        try:
            # A Tesseract .box names no image (#5174): it pairs by its stem alone.
            stated = None if spec.name == "tesseract-box" else read_page(spec.name, data).image_name
        except Exception as exc:  # noqa: BLE001 -- the reason is reported by name
            plan.unpaired[path] = f"{spec.name} file could not be read: {exc}"
            continue

        match = _match(path, stated, by_dir)
        if isinstance(match, Path):
            plan.pairs[path] = match
        else:
            plan.unpaired[path] = match
    return plan


def _names_in(url: str | None) -> set[str]:
    """Every name a facsimile's image reference could match a file by: its last part, and each
    part of its path -- a IIIF URL names its image in the MIDDLE
    (`.../iiif/3437686/R0000022/full/full/0/default.jpg`)."""
    if not url:
        return set()
    from urllib.parse import urlparse

    path = urlparse(url).path if "://" in url else url
    parts = [part for part in path.replace("\\", "/").split("/") if part]
    if len(parts) > 4 and re.fullmatch(r"(default|color|colour|gray|grey|bitonal|native)\.\w+", parts[-1]):
        # A IIIF Image API request ends `/{region}/{size}/{rotation}/{quality}.{format}`: those
        # four parts name a rendering, not the image, and `default.jpg` would match every page.
        parts = parts[:-4]
    return set(parts)


def _plan_tei_pages(plan: PairingPlan, path: Path, data: bytes, by_dir: dict[Path, list[Path]]) -> bool:
    """Pair each page of a TEI file with the image its `<surface>` names (#5143).

    A page is paired when exactly ONE image beside the file (or in its parent folder) has a name
    or stem the surface's graphic reference names. True when at least one page paired: the file
    is then a set of passes, and its pages that named no image here are listed by name.
    """
    from fichero_server.formats.tei import describe_page, read_pages

    try:
        pages = read_pages(data)
    except Exception:  # noqa: BLE001 -- falls through to the ordinary "TEI is an edition" report
        return False
    by_image: dict[Path, list[int]] = {}
    missing: list[str] = []
    for number, page in enumerate(pages, start=1):
        names = _names_in(page.image_name)
        match: Path | None = None
        for images in _candidates(path, by_dir):
            folded = {name.casefold() for name in names}
            found = [image for image in images if image.name.casefold() in folded or image.stem.casefold() in folded]
            if len(found) == 1:
                match = found[0]
                break
            if len(found) > 1:
                break
        if match is None:
            missing.append(f"{describe_page(page, number)} names {page.image_name or 'no image'}")
        else:
            by_image.setdefault(match, []).append(number)
    if not by_image:
        return False
    plan.formats[path] = "tei"
    plan.pages[path] = by_image
    if missing:
        plan.unpaired[path] = (
            f"{len(missing)} of {len(pages)} pages name no image in the same or the parent folder, "
            "so they are not imported: " + "; ".join(missing)
        )
    return True


#: Root namespaces and names that mark a file as interchange, whatever else it is.
_INTERCHANGE_NAMESPACE_HINTS = ("loc.gov/standards/alto", "primaresearch.org/page", "tei-c.org")
_INTERCHANGE_ROOTS = {"alto", "pcgts", "tei", "teicorpus"}


def _looks_like_interchange(data: bytes) -> str | None:
    """`"its root is <alto> (namespace ...)"` when the ROOT marks it as interchange, else None."""
    from fichero_server.formats.validation import root_element

    root = root_element(data)
    if root is None:
        return None
    namespace, local = root
    if local.lower() in _INTERCHANGE_ROOTS or any(h in namespace.lower() for h in _INTERCHANGE_NAMESPACE_HINTS):
        return f"its root is <{local}>" + (f" in {namespace}" if namespace else "")
    return None


def _match(layout: Path, stated: str | None, by_dir: dict[Path, list[Path]]) -> Path | str:
    """The image, or the reason there is none."""
    stated_name = Path(stated.replace("\\", "/")).name if stated else None
    stem = _layout_stem(layout)
    # CASE-BLIND (Ajami ALTO states `ELIT_WAN_00130_003r.JPG` for `..._003r.jpg`): exports keep the
    # original camera's case and macOS does not care. Two images differing only by case are two
    # matches, so they are refused below as ambiguous -- never one picked.
    for images in _candidates(layout, by_dir):
        if stated_name:
            named = [image for image in images if image.name.casefold() == stated_name.casefold()]
            if len(named) == 1:
                return named[0]
            if len(named) > 1:
                return f"{len(named)} images match the stated name {stated_name!r} but for case: " + ", ".join(
                    sorted(image.name for image in named)
                )
        same_stem = [
            image for image in images
            # `0001.jpg.xml` -> `0001.jpg`
            if image.stem.casefold() == stem.casefold() or image.name.casefold() == stem.casefold()
        ]
        if len(same_stem) == 1:
            return same_stem[0]
        if len(same_stem) > 1:
            return f"{len(same_stem)} images share the stem {stem!r}: " + ", ".join(
                sorted(image.name for image in same_stem)
            )
    said = f"names {stated_name!r}, which is not beside it" if stated_name else "names no image"
    return f"no image in the same or the parent folder: the file {said}, and none has the stem {stem!r}"
