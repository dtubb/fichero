"""A planted set for the terms tests: PAGE XML pages whose lines are known, imported as a person imports them."""
from __future__ import annotations

from pathlib import Path

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.models import Artifact, ContentRepresentation, DocType, Document, FileType, Status

PERSON = ActionContext(actor="historian", library_path=None, is_bootstrap=True)

#: page name -> (Julian day number of the document or None, its lines)
PAGES: dict[str, tuple[int | None, list[str]]] = {
    "p1": (2300000, ["viuda de Juan Perez", "casada con Maria, viuda", "Viuda y doncella"]),
    "p2": (2310000, ["la viuda dijo", "doncella de Sevilla, viuda."]),
    "p3": (None, ["bruja o hechicera", "viuda"]),
}


def page_xml(lines: list[str]) -> str:
    rows = "".join(
        f'<TextLine id="l{i}"><Coords points="10,{100 * i + 10} 900,{100 * i + 10} 900,{100 * i + 90} 10,{100 * i + 90}"/>'
        f'<Baseline points="10,{100 * i + 80} 900,{100 * i + 80}"/><TextEquiv><Unicode>{text}</Unicode></TextEquiv></TextLine>'
        for i, text in enumerate(lines)
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<PcGts xmlns="http://schema.primaresearch.org/PAGE/gts/pagecontent/2013-07-15"><Page imageFilename="x.jpg" '
        f'imageWidth="1000" imageHeight="{100 * len(lines) + 100}"><TextRegion id="r"><Coords points="0,0 1000,0 1000,'
        f'{100 * len(lines) + 100} 0,{100 * len(lines) + 100}"/>{rows}</TextRegion></Page></PcGts>'
    )


def plant(db, tmp_path: Path, pages=None) -> tuple[str, dict[str, str]]:
    """A folder holding the pages of `pages` (PAGES when none); returns (folder id, page name -> document id)."""
    folder = Document(name="register", doc_type=DocType.folder, status=Status.completed)
    db.save(folder)
    ids: dict[str, str] = {}
    for sequence, (name, (jdn, lines)) in enumerate((pages or PAGES).items()):
        doc = Document(name=name, doc_type=DocType.file, file_type=FileType.image, path=f"/p/{name}.jpg",
                       status=Status.completed, parent_id=folder.id, sequence=sequence, date_jdn=jdn)
        db.save(doc)
        xml = tmp_path / f"{name}.page.xml"
        xml.write_text(page_xml(lines), encoding="utf-8")
        registry.invoke(db, "format.import", {"document_id": doc.id, "path": str(xml)}, PERSON)
        ids[name] = doc.id
    return folder.id, ids


def read_by_kraken(db, document_id: str, text: str, confidence: float) -> None:
    """Give the line `text` a Kraken reading with one confidence figure for every character."""
    for rep in db.query_in(ContentRepresentation, "document_id", [document_id]):
        if rep.content != text:
            continue
        made_by = Artifact(document_id=document_id, artifact_type="transcription", provider="kraken", model="reader-x",
                           content=text)
        db.save(made_by)
        db.save(rep.model_copy(update={"char_confidences": [confidence] * len(text), "producer_model": "reader-x",
                                       "derived_from_artifact_id": made_by.id}))
        return
    raise AssertionError(f"no reading of {text!r}")
