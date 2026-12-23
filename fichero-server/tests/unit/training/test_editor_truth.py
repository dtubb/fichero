"""`training-window.truth.editors-only` (#7712): the ground truth a step trains on is the answers of the project's named
editors; another person's answers are listed beside it, counted, with who gave each, and train nothing."""
from __future__ import annotations

from pathlib import Path

import pytest

from fichero_server.db.app import get_app_db
from fichero_server.models import DocType, Document
from fichero_server.models.knowledge import ProvenanceKind
from fichero_server.models.segments import SegmentPass
from fichero_server.security.authz import normalize_library_path
from tests.unit.training.test_kraken_training_set import _page


def _page_by(db, tmp_path, name, folder, actor):
    doc = _page(db, tmp_path, name, folder)
    (made,) = db.query(SegmentPass, document_id=doc.id)
    made.provenance_kind, made.actor = ProvenanceKind.human, actor
    db.save(made)
    return doc


@pytest.fixture
def folder(db):
    made = Document(name="C01", doc_type=DocType.folder)
    db.save(made)
    return made


def _roles(db, **roles) -> dict[str, str]:
    """Each named person as an account holding the role; their ids."""
    path = normalize_library_path(Path(db.path).parent)
    ids = {}
    for name, role in roles.items():
        user = get_app_db().create_user(username=name, display_name=name, password_hash="x")
        get_app_db().set_library_role(user_id=user.id, library_path=path, role=role)
        ids[name] = user.id
    return ids


def test_a_non_editors_correction_is_listed_and_trains_nothing(client, db, tmp_path, folder):
    from fichero_server.training.editor_truth import editors_ground_truth
    who = _roles(db, ed="editor", visitor="viewer")
    _page_by(db, tmp_path, "mine", folder, who["ed"])
    _page_by(db, tmp_path, "theirs", folder, who["visitor"])
    truth = editors_ground_truth(db, Path(db.path).parent)
    assert [p["name"] for p in truth["pages"]] == ["mine.jpg"]  # only the editor's page is ground truth
    assert truth["others"]["count"] >= 1 and truth["others"]["by"][0]["who"] == who["visitor"]


def test_a_library_with_no_roles_counts_every_answer_as_the_owners(client, db, tmp_path, folder):
    from fichero_server.training.editor_truth import editors_ground_truth
    _page_by(db, tmp_path, "a", folder, "someone")
    _page_by(db, tmp_path, "b", folder, None)
    truth = editors_ground_truth(db, Path(db.path).parent)
    assert len(truth["pages"]) == 2 and truth["others"] == {"count": 0, "by": []}
