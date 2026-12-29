"""Opening a library seeds the built-in document prototypes without reading the project's own (#8310)."""

import shutil
import tempfile
from pathlib import Path

import pytest

from fichero_server.db import _BUILTIN_DOCUMENT_PROTOTYPE_SEEDS, Database
from fichero_server.models.knowledge import ClassificationDimension, ClassificationValue

CUSTOM = 300
DIM = ClassificationDimension.document_prototype


@pytest.fixture
def db():
    tmpdir = tempfile.mkdtemp()
    database = Database(Path(tmpdir) / "test.duckdb")
    database.save_many([ClassificationValue(dimension=DIM, key=f"custom-{i}", label=f"Custom {i}") for i in range(CUSTOM)], new=True)
    database._seed_builtin_document_prototypes()  # the open that follows the first settles a built-in both lists define
    yield database
    database.close()
    shutil.rmtree(tmpdir)


def _reseed(db, monkeypatch):
    """Reseed and report (rows hydrated, single saves, rows batch-saved)."""
    hydrated, singles, batched = [], [], []
    real_hydrate, real_save, real_many = db._hydrate_rows, db.save, db.save_many
    monkeypatch.setattr(db, "_hydrate_rows", lambda model, columns, rows: hydrated.append(len(rows)) or real_hydrate(model, columns, rows))
    monkeypatch.setattr(db, "save", lambda obj, *a, **k: singles.append(obj) or real_save(obj, *a, **k))
    monkeypatch.setattr(db, "save_many", lambda objs, **k: batched.extend(objs) or real_many(objs, **k))
    db._seed_builtin_document_prototypes()
    return sum(hydrated), singles, batched


def test_a_reopen_reads_only_the_shipped_keys_and_writes_nothing_unchanged(db, monkeypatch):
    """WHY: every open hydrated every prototype of the project (1.15 s); the seed needs only the shipped keys."""
    hydrated, singles, batched = _reseed(db, monkeypatch)
    assert hydrated < CUSTOM
    assert singles == [] and batched == []
    assert len(db.query(ClassificationValue, dimension=DIM)) >= CUSTOM


def test_changed_builtins_are_saved_in_one_batch_and_custom_ones_are_kept(db, monkeypatch):
    seed = _BUILTIN_DOCUMENT_PROTOTYPE_SEEDS[0]
    row = next(v for v in db.query(ClassificationValue, dimension=DIM) if v.key == seed["key"])
    row.label = "edited"
    db.save(row)
    _hydrated, singles, batched = _reseed(db, monkeypatch)
    assert singles == []
    assert [v.key for v in batched] == [seed["key"]]
    assert next(v for v in db.query(ClassificationValue, dimension=DIM) if v.key == seed["key"]).label == seed["label"]
    assert {f"custom-{i}" for i in range(CUSTOM)} <= {v.key for v in db.query(ClassificationValue, dimension=DIM)}
