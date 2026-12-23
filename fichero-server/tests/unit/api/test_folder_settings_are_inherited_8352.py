"""A language, script or direction set on a folder is its pages' (#8352): set once on the folder, everything
inside inherits, through every folder level, naming the folder; a page's own value or a file-stated value wins."""
from __future__ import annotations

import pytest

from fichero_server.actions.registry import ActionContext, registry
from fichero_server.llm.language_policy import LEVEL_DOCUMENT
from fichero_server.models import Document, DocType, FileType, Status
from fichero_server.api.routes.document.source_settings import _resolved_for

pytestmark = pytest.mark.source_model


def _node(db, name: str, doc_type: DocType, parent: Document | None = None, **extra) -> Document:
    doc = Document(
        name=name, doc_type=doc_type, file_type=FileType.image, path=f"/path/{name}", status=Status.completed,
        parent_id=parent.id if parent else None, **extra,
    )
    db.save(doc)
    return doc


def _set(db, doc: Document, key: str, value: str) -> None:
    registry.invoke(
        db, "source_setting.set", {"level": "node", "target_id": doc.id, "key": key, "value": value},
        ActionContext(actor="historian", is_bootstrap=True),
    )


def _answers(db, doc: Document) -> dict:
    return {item.key: item for item in _resolved_for(db, None, doc.id).settings}


@pytest.fixture
def tree(db):
    top = _node(db, "Archive box", DocType.folder)
    sub = _node(db, "Series two", DocType.folder, top)
    page = _node(db, "p1.jpg", DocType.page, sub)
    return top, sub, page


@pytest.mark.parametrize("key,value", [("language", "hin"), ("script", "Deva"), ("direction", "rtl")])
class TestAFolderValueReachesItsPages:
    def test_through_a_sub_folder_naming_the_folder(self, db, tree, key, value):
        top, _sub, page = tree
        _set(db, top, key, value)
        answer = _answers(db, page)[key]
        assert answer.value == value
        assert answer.level == LEVEL_DOCUMENT
        assert "Archive box" in answer.basis

    def test_the_nearest_folder_wins(self, db, tree, key, value):
        top, sub, page = tree
        other = {"language": "spa", "script": "Latn", "direction": "ltr"}[key]
        _set(db, top, key, value)
        _set(db, sub, key, other)
        answer = _answers(db, page)[key]
        assert answer.value == other
        assert "Series two" in answer.basis

    def test_the_pages_own_value_wins(self, db, tree, key, value):
        top, _sub, page = tree
        other = {"language": "spa", "script": "Latn", "direction": "ltr"}[key]
        _set(db, top, key, value)
        _set(db, page, key, other)
        assert _answers(db, page)[key].value == other


def test_a_file_stated_language_wins_over_the_folder(db, tree):
    top, sub, _page = tree
    stated = _node(db, "stated.jpg", DocType.page, sub, language="spa", language_meta={"source": "metadata"})
    _set(db, top, "language", "hin")
    assert _answers(db, stated)["language"].value == "spa"
