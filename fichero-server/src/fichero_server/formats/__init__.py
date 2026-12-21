"""Interchange formats: the registry, validation, and the round-trip check (#4943).

`source.format.first-four` is DATA here, not a branch: PAGE XML, ALTO, TEI and YOLO
register themselves and the registry is the only thing that knows the list. Adding
a format adds a module and one `register()` call.
"""

from __future__ import annotations

import dataclasses

from fichero_server.formats.harness import (
    FormatSpec,
    Loss,
    LossReport,
    PageOrder,
    PageSegment,
    SourcePage,
)

__all__ = [
    "FormatSpec",
    "Loss",
    "LossReport",
    "PageOrder",
    "PageSegment",
    "SourcePage",
    "UnknownFormat",
    "FormatCannotRead",
    "FormatCannotWrite",
    "InvalidExport",
    "known_formats",
    "register",
    "format_named",
    "format_for",
    "read_page",
    "write_page",
    "validate",
    "round_trip",
]

_REGISTRY: dict[str, FormatSpec] = {}


class UnknownFormat(ValueError):
    """Raised for a format name nothing registered. Names what there is, because a
    caller that asked for `page-xml` when the name is `pagexml` should not have to
    read the source."""

    def __init__(self, name: str) -> None:
        self.name = name
        super().__init__(
            f"unknown interchange format {name!r}; this build has: "
            + ", ".join(sorted(_registry()))
        )


class FormatCannotRead(ValueError):
    """Raised when a format registered a writer and no reader.

    A real state, not a bug: YOLO labels can be written for training and read back,
    but a format may legitimately go one way only. Saying so beats a `None` call.
    """

    def __init__(self, name: str) -> None:
        super().__init__(f"{name} can be written but not read by this build")


class FormatCannotWrite(ValueError):
    def __init__(self, name: str) -> None:
        super().__init__(f"{name} can be read but not written by this build")


class InvalidExport(ValueError):
    """Raised when a written export fails its own schema
    (`source.format.export-validated`).

    An invalid export is a REPORTED FAILURE and no file: a file that exists and
    does not validate is worse than no file, because somebody will send it to a
    colleague and the error will surface in their tool, about our data, a week
    later.
    """

    def __init__(self, name: str, problems: list[str]) -> None:
        self.name = name
        self.problems = problems
        super().__init__(
            f"the {name} export does not validate against its own schema: "
            + "; ".join(problems[:5])
            + (f" (and {len(problems) - 5} more)" if len(problems) > 5 else "")
        )


def register(spec: FormatSpec) -> FormatSpec:
    """Add a format. Idempotent by name so an import twice is not two formats."""
    _REGISTRY[spec.name] = spec
    return spec


def known_formats() -> list[FormatSpec]:
    registry = _registry()
    return [registry[name] for name in sorted(registry)]


def format_named(name: str) -> FormatSpec:
    try:
        return _registry()[name]
    except KeyError as exc:
        raise UnknownFormat(name) from exc


def format_for(filename: str, data: bytes | None = None) -> FormatSpec | None:
    """Which format a file is, or None.

    The extension NARROWS and the bytes DECIDE: PAGE XML, ALTO, hOCR and TEI are
    all `.xml`, and only the root element tells them apart. A harness that trusted
    the extension would import an ALTO file as PAGE XML and report the emptiness as
    the file's fault.
    """
    suffix = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in filename else ""
    candidates = [spec for spec in known_formats() if suffix in spec.extensions]

    if data is not None:
        # The extension NARROWS; the bytes DECIDE. Candidates first, so a `.xml` file
        # is checked against the XML formats before anything else.
        for spec in candidates:
            if spec.sniff is not None and spec.sniff(data):
                return spec
        # Then EVERYTHING, because an extension is a hint and people rename files.
        # **This second pass was missing and the extension won by default**: an XML
        # file named `.txt` narrowed to YOLO (the only `.txt` format), YOLO's sniff
        # said no, and the single-candidate fallback below returned it anyway -- so the
        # importer tried to read PAGE XML as label lines and blamed the file.
        for spec in known_formats():
            if spec.sniff is not None and spec.sniff(data):
                return spec
        # A candidate with NO sniff cannot refuse, so its extension still decides; a
        # candidate whose sniff SAID NO has refused, and an extension must not overrule
        # that.
        unsniffable = [spec for spec in candidates if spec.sniff is None]
        return unsniffable[0] if len(unsniffable) == 1 else None

    return candidates[0] if len(candidates) == 1 else None


def read_page(name: str, data: bytes) -> SourcePage:
    spec = format_named(name)
    if spec.read is None:
        raise FormatCannotRead(name)
    return spec.read(data)


def parents_first(page: SourcePage) -> SourcePage:
    """The same page with every segment after its parent, otherwise in the order given.

    HERE, not in each writer (#5138): a writer meeting a line before its region cannot place it,
    and the PAGE writer then invented a `fichero {implicit:true;}` region for it -- a library
    export, whose rows came in database order, turned Syriac's 3 regions into 15. The segments'
    own order is kept wherever it does not put a child first; a page already in order is
    returned as it is.
    """
    by_ref = {s.ref: s for s in page.segments if s.ref}
    placed: set[int] = set()
    out: list = []

    def place(segment, trail: frozenset = frozenset()) -> None:
        if id(segment) in placed:
            return
        parent = by_ref.get(segment.parent_ref) if segment.parent_ref else None
        if parent is not None and id(parent) not in trail:  # a cycle is left as given
            place(parent, trail | {id(segment)})
        placed.add(id(segment))
        out.append(segment)

    for segment in page.segments:
        place(segment)
    if all(a is b for a, b in zip(out, page.segments)):
        return page
    return dataclasses.replace(page, segments=out)


def write_page(name: str, page: SourcePage) -> tuple[bytes, LossReport]:
    """Write one page, validate it, and hand back the bytes with the loss report.

    Validation happens HERE rather than in each writer, which is the point of the
    harness: `source.format.export-validated` cannot be forgotten by the fifth
    format because no format implements it.
    """
    spec = format_named(name)
    if spec.write is None:
        raise FormatCannotWrite(name)
    report = LossReport(format=name)
    data = spec.write(parents_first(page), report)
    if page.signs and not spec.carries_declared_signs:
        # HERE, not in each writer, so no format can forget it (`source.sign.export-honest`).
        report.note(
            "declared signs",
            len(page.signs),
            f"{name} carries each sign's private-use character but not what it means (its name "
            "and sign-list references); TEI does",
        )
    problems = validate(spec, data)
    if problems:
        raise InvalidExport(name, problems)
    return data, report


def validate(spec: FormatSpec, data: bytes) -> list[str]:
    """Problems with these bytes against the format's own schema, or [].

    **An unvalidatable format returns [] and a format whose schema is MISSING
    raises**, because those are opposite facts: YOLO has no schema by nature, while
    a PAGE XML schema absent from the install is a broken build that would otherwise
    report every export as valid. This is the `[]`-means-two-things hazard, and the
    distinction is the whole reason `FormatSpec.schema` may be `None` explicitly.
    """
    if spec.schema is None:
        return spec.check(data) if spec.check is not None else []
    path = spec.schema_path()
    if path is None or not path.exists():
        raise FileNotFoundError(
            f"the schema for {spec.name} is not installed at {path} -- validation "
            "cannot pass vacuously, so this is a broken build rather than a valid "
            "export"
        )
    from fichero_server.formats.validation import validate_xml

    return validate_xml(data, path)


_builtins_loaded = False


def _registry() -> dict[str, FormatSpec]:
    """The registry, with the shipped formats in it.

    Loaded on FIRST USE, not when this package is imported: the import route imports
    this package at app start, and loading every format there put seven format modules
    (and their XML stack) on the engine's start-up path (#3950). Every reader of the
    registry comes through here, so `from fichero_server.formats import known_formats`
    is still enough -- a caller that had to import each format first would be a caller
    that can forget one, and `first-four` would stop being data.
    """
    global _builtins_loaded
    if not _builtins_loaded:
        _builtins_loaded = True
        from fichero_server.formats import (  # noqa: F401
            alto, hocr, iiif_georef, pagexml, plain_text, qgis_points, tei, tesseract_box, w3c_annotation, yolo,
        )
    return _REGISTRY


# ---------------------------------------------------------------------------
# The round trip every format is held to
# ---------------------------------------------------------------------------


def round_trip(name: str, page: SourcePage) -> tuple[SourcePage, LossReport]:
    """Write `page`, read the bytes back, and hand over the pair.

    The acceptance test for every format (`source.format.round-trip-*`), and the
    comparison belongs to the CALLER because what may differ is format-specific —
    but the rules are the same everywhere and are worth stating once:

    * **ids are not compared.** A re-import mints new ones, and demanding stability
      would demand the format carry our uuids, which is asking it to be our
      database.
    * **positions are compared as SEQUENCE, not as numbers.** Slice 10's positions
      are spacing, not identity, and no format carries them.
    * **floats are compared to the precision the format declares.** PAGE XML writes
      integer pixels, so a normalised 0.3333 returns 0.3333 ± half a pixel;
      asserting equality would be asserting the format is lossless when it is not.
    * **the loss report's `what`s are subtracted, and nothing else is.** Anything
      missing that the report did not name is a failure.

    And the trap this helper cannot protect against, so it is named here: **a round
    trip passes if both directions share one mistake.** A writer that drops
    `direction` and a reader that supplies a default agree with each other
    perfectly. That is why the FIRST test of a format reads a file another tool
    wrote, and why the comparisons below assert against the MODEL's values rather
    than against what the other end of our own code produced.
    """
    data, report = write_page(name, page)
    return read_page(name, data), report
