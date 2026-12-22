"""An imported file that DESCRIBES how its text was made files the pass accordingly (#8394).

WHY: a CC-BY Latin set imported with its ALTO ground truth produced passes the evaluation would not
score ("none of the held-out pages has a reading made by a person") until each was marked by hand.
If this regresses, a corrected file reads as a machine's again, a machine file claims a person's
judgement, or a file that says nothing is silently treated as machine.
"""

from __future__ import annotations

from pathlib import Path

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.models import DocType, Document, FileType, Status
from fichero_server.models.segments import SegmentPass, made_by_a_person

PERSON = ActionContext(actor="historian", library_path=None, is_bootstrap=True)

ALTO = """<?xml version="1.0" encoding="UTF-8"?>
<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#">
  <Description>
    <MeasurementUnit>pixel</MeasurementUnit>
    <sourceImageInformation><fileName>p.jpg</fileName></sourceImageInformation>
    {processing}
  </Description>
  <Layout><Page ID="P1" WIDTH="1000" HEIGHT="1000"><PrintSpace>
    <TextBlock ID="b1"><TextLine ID="l1" HPOS="10" VPOS="10" WIDTH="300" HEIGHT="40">
      <String CONTENT="Gallia" HPOS="10" VPOS="10" WIDTH="100" HEIGHT="40"/>
    </TextLine></TextBlock>
  </PrintSpace></Page></Layout>
</alto>
"""

MACHINE = """<Processing ID="p1"><processingCategory>contentGeneration</processingCategory>
      <processingDateTime>2024-05-01T10:00:00</processingDateTime>
      <processingStepDescription>text recognition</processingStepDescription>
      <processingSoftware><softwareName>Kraken</softwareName><softwareVersion>5.2</softwareVersion></processingSoftware>
    </Processing>"""

CORRECTED = """<Processing ID="p1"><processingCategory>contentModification</processingCategory>
      <processingStepDescription>transcription checked by hand</processingStepDescription>
    </Processing>"""


def _doc(db) -> Document:
    doc = Document(name="p.jpg", doc_type=DocType.file, file_type=FileType.image,
                   path="/p/p.jpg", status=Status.completed)
    db.save(doc)
    return doc


def _import(db, tmp_path: Path, processing: str, **params):
    path = tmp_path / "p.alto.xml"
    path.write_text(ALTO.format(processing=processing), encoding="utf-8")
    doc = _doc(db)
    result = registry.invoke(db, "format.import", {"document_id": doc.id, "path": str(path), **params}, PERSON)
    return result.result, db.get(SegmentPass, result.result["pass_id"])


def test_alto_with_processing_software_is_a_machine_pass_with_its_software(db, tmp_path):
    result, row = _import(db, tmp_path, MACHINE)
    assert row.import_made == "machine"
    assert not row.ground_truth and not made_by_a_person(row)
    assert "Kraken" in row.provider and "Kraken 5.2" in row.import_description
    assert "text recognition" in row.import_description, "the file's own description is kept"
    assert "question" not in result


def test_alto_from_a_ground_truth_set_is_ground_truth(db, tmp_path):
    result, row = _import(db, tmp_path, CORRECTED)
    assert row.import_made == "corrected"
    assert row.ground_truth and made_by_a_person(row)
    assert "checked by hand" in row.import_description
    assert result["ground_truth"] is True and "question" not in result


def test_a_description_without_a_maker_takes_the_sets_own_metadata(db, tmp_path):
    (tmp_path / "set.yaml").write_text("name: Latin lines\nlicence: CC-BY-4.0\nground truth: true\n", encoding="utf-8")
    result, row = _import(db, tmp_path, "")
    assert row.import_made == "corrected" and row.ground_truth
    assert "set.yaml" in row.import_description
    assert "question" not in result


def test_a_file_that_says_nothing_asks_once_and_is_never_taken_for_machine(db, tmp_path):
    result, row = _import(db, tmp_path, "")
    assert row.import_made is None and not row.ground_truth
    assert result["question"] == "Are these transcriptions checked (ground truth) or machine readings?"


def test_the_persons_answer_is_the_answer(db, tmp_path):
    result, row = _import(db, tmp_path, "", ground_truth=False)
    assert row.import_made == "machine" and "question" not in result


def test_the_pass_menu_row_carries_the_provenance(db, tmp_path):
    from fichero_server.models.segments import pass_read_from_row

    _, row = _import(db, tmp_path, MACHINE)
    shown = pass_read_from_row(row)
    assert (shown.import_made, shown.import_description) == ("machine", row.import_description)


def test_a_set_file_in_the_shared_folder_above_an_upload_is_not_read(db, tmp_path):
    (tmp_path / "set.yaml").write_text("ground truth: true\n", encoding="utf-8")
    inner = tmp_path / "upload"
    inner.mkdir()
    path = inner / "upload.xml"
    path.write_text(ALTO.format(processing=""), encoding="utf-8")
    doc = _doc(db)
    result = registry.invoke(db, "format.import", {"document_id": doc.id, "path": str(path), "uploaded": True}, PERSON)
    assert db.get(SegmentPass, result.result["pass_id"]).import_made is None


def test_a_comment_or_a_false_in_the_set_does_not_make_it_ground_truth(db, tmp_path):
    (tmp_path / "set.yaml").write_text("# not ground truth\nname: x\nground_truth: false\n", encoding="utf-8")
    _, row = _import(db, tmp_path, "")
    assert row.import_made is None


TEI = """<?xml version="1.0" encoding="UTF-8"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader><fileDesc><titleStmt><title>t</title></titleStmt>
<publicationStmt><p>x</p></publicationStmt><sourceDesc><p>y</p></sourceDesc></fileDesc>{header}</teiHeader>
<text><body><pb n="1"/><lb/>Gallia est omnis<pb n="2"/><lb/>divisa in partes</body></text></TEI>
"""
CHANGE = '<revisionDesc><change when="2024-01-01">transcription corrected by hand</change></revisionDesc>'


def _tei_passes(db, tmp_path, header: str) -> list[SegmentPass]:
    from fichero_server.api.routes.document.format_import import import_file_as_pages

    path = tmp_path / "e.tei.xml"
    path.write_text(TEI.format(header=header), encoding="utf-8")
    doc = Document(name="e", doc_type=DocType.file, file_type=FileType.image, path=str(path), status=Status.completed)
    db.save(doc)
    assert import_file_as_pages(db, doc, path, PERSON)
    return [p for p in db.all(SegmentPass) if p.import_format == "tei"]


def test_a_multi_page_tei_whose_header_says_corrected_is_ground_truth_on_every_page(db, tmp_path):
    rows = _tei_passes(db, tmp_path, CHANGE)
    assert len(rows) == 2 and all(r.import_made == "corrected" and r.ground_truth for r in rows)


def test_a_multi_page_tei_that_says_nothing_is_left_undeclared_not_machine(db, tmp_path):
    rows = _tei_passes(db, tmp_path, "")
    assert len(rows) == 2 and all(r.import_made is None and not r.ground_truth for r in rows)
