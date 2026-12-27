"""Reading at scale reads the page's own lines (#8290, read-any-hand): the package carries each page's line segments
(polygon and baseline), the runner reads those and keeps their ids, and finds lines only for a page that has none."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server import formats
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.models import DocType, Document, FileType
from fichero_server.remote_read import runner
from fichero_server.remote_read.package import ReadStep, build_read_package

PERSON = ActionContext(actor="historian", library_path=None, is_bootstrap=True)
PAGE = """<?xml version="1.0" encoding="UTF-8"?>
<PcGts xmlns="http://schema.primaresearch.org/PAGE/gts/pagecontent/2019-07-15">
 <Metadata><Creator>test</Creator><Created>2020-01-01T00:00:00</Created><LastChange>2020-01-01T00:00:00</LastChange></Metadata>
 <Page imageFilename="p.jpg" imageWidth="300" imageHeight="400"><TextRegion id="r1">
  <Coords points="0,0 300,0 300,400 0,400"/>
{lines}
 </TextRegion></Page></PcGts>
"""


def _line(n: int) -> str:
    top = 20 + n * 60
    return (f'<TextLine id="t{n}"><Coords points="10,{top} 290,{top} 290,{top + 40} 10,{top + 40}"/>'
            f'<Baseline points="10,{top + 35} 290,{top + 35}"/><TextEquiv><Unicode>given {n}</Unicode></TextEquiv></TextLine>')


@pytest.fixture
def pages(db, tmp_path, monkeypatch):
    """One page with five stored lines, one with none."""
    from fichero_server.db import storage

    monkeypatch.setattr(storage, "resolve_source", lambda doc, library_root=None: Path(doc.path))
    folder = Document(name="f", doc_type=DocType.folder)
    db.save(folder)
    out = []
    for name, count in (("lined", 5), ("bare", 0)):
        image = tmp_path / f"{name}.jpg"
        Image.new("RGB", (300, 400), (210, 200, 190)).save(image)
        doc = Document(name=f"{name}.jpg", doc_type=DocType.file, file_type=FileType.image, path=str(image), parent_id=folder.id)
        db.save(doc)
        if count:
            xml = tmp_path / f"{name}.xml"
            xml.write_text(PAGE.format(lines="\n".join(_line(n) for n in range(count))), encoding="utf-8")
            registry.invoke(db, "format.import", {"document_id": doc.id, "path": str(xml)}, PERSON)
        out.append(doc)
    model = tmp_path / "m.safetensors"
    model.write_bytes(b"w")
    return tuple(out), ReadStep(reader="kraken", card="k", model_file=str(model))


def _read_all(pkg: Path, out: Path, asked: list):
    def reader(image, found=None):
        asked.append(found)
        return [{**line, "text": f"read {line['id']}"} for line in (found or [])]

    def finder(image):
        asked.append("segmented")
        return [{"id": "", "polygon": [[0, 0], [9, 0], [9, 9]], "baseline": [[0, 5], [9, 5]]}]

    return runner.run_shard(pkg, 0, out, reader=reader, lines_finder=finder)


def test_a_page_with_five_lines_is_read_on_those_five_ids_with_no_segmentation(db, tmp_path, pages):
    (lined, _bare), step = pages
    build_read_package(db, job_id="j", scope_ids=[lined.id], step=step, out_dir=tmp_path / "pkg", given_lines=True,
                       stage=("lines", "read"))
    (source,) = json.loads((tmp_path / "pkg" / "job.json").read_text())["sources"]
    assert len(source["lines"]) == 5 and all(len(x["baseline"]) >= 2 for x in source["lines"])
    asked: list = []
    outcome = _read_all(tmp_path / "pkg", tmp_path / "out", asked)
    assert outcome["sources"][lined.id]["ok"] and "segmented" not in asked
    page = formats.read_page("pagexml", (tmp_path / "out" / "shard-00000" / f"{lined.id}.xml").read_bytes())
    texts = [s.readings[0][1] for s in page.segments if s.kind == "line"]
    assert texts == [f"read {x['id']}" for x in source["lines"]] and len(texts) == 5


def test_a_page_with_no_lines_is_still_segmented_and_a_flag_forces_finding(db, tmp_path, pages):
    (lined, bare), step = pages
    build_read_package(db, job_id="j", scope_ids=[bare.id], step=step, out_dir=tmp_path / "pkg", given_lines=True)
    asked: list = []
    _read_all(tmp_path / "pkg", tmp_path / "out", asked)
    assert asked == [None], "no lines carried: the reader finds its own"
    build_read_package(db, job_id="j", scope_ids=[lined.id], step=step, out_dir=tmp_path / "pkg2", given_lines=False)
    (source,) = json.loads((tmp_path / "pkg2" / "job.json").read_text())["sources"]
    assert "lines" not in source
