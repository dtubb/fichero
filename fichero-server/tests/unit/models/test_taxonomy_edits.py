"""proto.taxonomy.edits-keep-what-rests-on-them: a value whose field is no longer declared on its prototype is kept
and read as "no longer asked"; a value whose field is still declared is not."""

import pytest

from fichero_server.db import Database
from fichero_server.models import DocType, Document
from fichero_server.models.knowledge import ClassificationDimension, ClassificationValue
from fichero_server.models.node_prototypes import effective_node_attributes


@pytest.fixture
def db(tmp_path):
    d = Database(tmp_path / "t.duckdb")
    d.save(ClassificationValue(
        dimension=ClassificationDimension.document_prototype, key="tfolder", label="folder",
        attributes={"title": {"type": "text"}}))
    yield d
    d.close()


def test_a_value_whose_field_is_no_longer_declared_is_kept_and_shown_as_no_longer_asked(db):
    db.save(Document(id="f1", name="f1", path="/f1", doc_type=DocType.folder, prototype_key="tfolder",
                     attributes={"title": "kept", "material": "silk"}))
    out = effective_node_attributes(db, db.get(Document, "f1"))
    assert out["material"]["value"] == "silk"
    assert out["material"]["origin"] == "here"
    assert out["material"]["no_longer_asked"] is True
    assert out["title"]["no_longer_asked"] is False
    assert db.get(Document, "f1").attributes == {"title": "kept", "material": "silk"}
