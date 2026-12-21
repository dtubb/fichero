"""#8289: a transcription brought in with `import-page` (PAGE, ALTO) is a trainable reading. A file that names no engine was
brought in by a person, so its lines count under the teacher `person`, marked imported in the manifest; a file that names an
engine (PAGE Metadata/Creator, ALTO processingSoftware) counts under that engine and not under the person."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.models import DocType, Document, FileType, Status
from fichero_server.training.kraken_set import MANIFEST, PERSON, EmptyTrainingSet, build_training_set, export_training_set

BOOT = ActionContext(actor="historian", library_path=None, is_bootstrap=True)
TEXTS = ["first imported line", "second imported line", "third imported line"]


def page_file(path: Path, creator: str | None) -> Path:
    meta = f"<Metadata><Creator>{creator}</Creator></Metadata>" if creator else "<Metadata/>"
    lines = "".join(
        f'<TextLine id="l{i}"><Coords points="5,{4 + i * 8} 35,{4 + i * 8} 35,{10 + i * 8} 5,{10 + i * 8}"/>'
        f'<Baseline points="5,{9 + i * 8} 35,{9 + i * 8}"/><TextEquiv><Unicode>{t}</Unicode></TextEquiv></TextLine>'
        for i, t in enumerate(TEXTS))
    path.write_text('<?xml version="1.0" encoding="UTF-8"?><PcGts xmlns="http://schema.primaresearch.org/PAGE/gts/pagecontent/2019-07-15">'
                    f'{meta}<Page imageFilename="x.jpg" imageWidth="40" imageHeight="30"><TextRegion id="r0">'
                    f'<Coords points="0,0 40,0 40,30 0,30"/>{lines}</TextRegion></Page></PcGts>', encoding="utf-8")
    return path


def alto_file(path: Path, engine: str | None) -> Path:
    software = f"<Processing ID='p'><processingStep><processingSoftware><softwareName>{engine}</softwareName></processingSoftware></processingStep></Processing>" if engine else ""
    lines = "".join(
        f'<TextLine ID="l{i}" HPOS="5" VPOS="{4 + i * 8}" WIDTH="30" HEIGHT="6" BASELINE="5 {9 + i * 8} 35 {9 + i * 8}"><String CONTENT="{t}" HPOS="5" VPOS="{4 + i * 8}" WIDTH="30" HEIGHT="6"/></TextLine>'
        for i, t in enumerate(TEXTS))
    path.write_text('<?xml version="1.0" encoding="UTF-8"?><alto xmlns="http://www.loc.gov/standards/alto/ns-v4#">'
                    f'<Description><MeasurementUnit>pixel</MeasurementUnit><sourceImageInformation><fileName>x.jpg</fileName></sourceImageInformation>{software}</Description>'
                    f'<Layout><Page ID="pg" WIDTH="40" HEIGHT="30"><PrintSpace HPOS="0" VPOS="0" WIDTH="40" HEIGHT="30"><TextBlock ID="b" HPOS="0" VPOS="0" WIDTH="40" HEIGHT="30">{lines}</TextBlock></PrintSpace></Page></Layout></alto>',
                    encoding="utf-8")
    return path


@pytest.fixture
def imported(db, tmp_path, monkeypatch):
    monkeypatch.setattr("fichero_server.training.held_out.SHARE", 10**9)  # the page is not drawn held out

    def make(source: Path) -> Document:
        folder = Document(name="folder", doc_type=DocType.folder)
        db.save(folder)
        photo = tmp_path / "photos" / "x.jpg"
        photo.parent.mkdir(exist_ok=True)
        Image.new("RGB", (40, 30), (220, 220, 210)).save(photo)
        doc = Document(name="x.jpg", doc_type=DocType.file, file_type=FileType.image, path=str(photo), parent_id=folder.id,
                       status=Status.completed)
        db.save(doc)
        registry.invoke(db, "format.import", {"document_id": doc.id, "path": str(source)}, BOOT)
        return folder
    return make


def test_a_page_file_naming_no_engine_counts_under_person_as_imported(db, tmp_path, imported):
    folder = imported(page_file(tmp_path / "a.xml", None))
    out = tmp_path / "set"
    made = export_training_set(db, scope_ids=[folder.id], teacher=PERSON, held_out_ids=[], out_dir=out)
    assert made.lines == len(TEXTS) and made.lines_imported == len(TEXTS)
    manifest = json.loads((out / MANIFEST).read_text(encoding="utf-8"))
    assert manifest["lines_imported"] == len(TEXTS) and manifest["lines_typed_by_a_person"] == 0
    assert "first imported line" in (out / made.pages[0].xml).read_text(encoding="utf-8")


def test_a_page_file_naming_an_engine_counts_under_that_engine_not_the_person(db, tmp_path, imported):
    folder = imported(page_file(tmp_path / "a.xml", "SomeOcr 3.1"))
    assert build_training_set(db, scope_ids=[folder.id], teacher="SomeOcr 3.1", held_out_ids=[], out_dir=None).lines == len(TEXTS)
    with pytest.raises(EmptyTrainingSet):
        export_training_set(db, scope_ids=[folder.id], teacher=PERSON, held_out_ids=[], out_dir=tmp_path / "p")


def test_an_alto_file_naming_an_ocr_engine_counts_under_that_engine(db, tmp_path, imported):
    folder = imported(alto_file(tmp_path / "a.alto.xml", "OcrEngine 5"))
    assert build_training_set(db, scope_ids=[folder.id], teacher="OcrEngine 5", held_out_ids=[], out_dir=None).lines == len(TEXTS)
    assert build_training_set(db, scope_ids=[folder.id], teacher=PERSON, held_out_ids=[], out_dir=None).lines == 0


def test_an_alto_file_naming_no_engine_counts_under_person(db, tmp_path, imported):
    folder = imported(alto_file(tmp_path / "a.alto.xml", None))
    made = build_training_set(db, scope_ids=[folder.id], teacher=PERSON, held_out_ids=[], out_dir=None)
    assert made.lines == len(TEXTS) and made.lines_imported == len(TEXTS)
