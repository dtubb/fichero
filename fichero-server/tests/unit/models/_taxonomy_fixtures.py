"""Shared builders for the taxonomy tests (generated, invented text only)."""

import shutil
import tempfile
from pathlib import Path

import pytest

from fichero_server.db import Database
from fichero_server.models.knowledge import (
    ClassificationDimension as D,
    ClassificationValue,
    KnowledgeEntity,
)


@pytest.fixture
def temp_db():
    tmpdir = tempfile.mkdtemp()
    db = Database(Path(tmpdir) / "test.duckdb")
    yield db
    db.close()
    shutil.rmtree(tmpdir)


def cat(db, key, parent=None, dim=D.thing_category):
    db.save(ClassificationValue(dimension=dim, key=key, label=key.title(), parent_key=parent))


def ent(name, *kinds, word=None):
    return KnowledgeEntity(canonical_name=name, kinds=list(kinds), source_word=word)
