"""Dataset views — the timeline is binned by the engine, not the client (#5743).

REAL DuckDB, no mocks. The bins are the whole filtered scope's counts, never the
page's: a one-row page still carries every bin.
"""

import pytest

from fichero_server.api.routes.document.dataset import (
    DatasetBins,
    DatasetFilter,
    DatasetQuery,
    dataset_query,
)
from fichero_server.db import Database
from fichero_server.models import DocType, Document

DATES = ["1890-01-05", "1890-01-20", "1890-03-02", "1891-07-09", "1891-07-10"]


@pytest.fixture
def timeline_db(tmp_path):
    db = Database(path=tmp_path / "t.duckdb")
    db.save(Document(id="folder", name="Diary", doc_type=DocType.folder))
    for i, date in enumerate(DATES):
        db.save(
            Document(
                id=f"d{i}",
                name=f"Entry {i}",
                parent_id="folder",
                doc_type=DocType.file,
                attributes={"date": date, "weather": "rain" if i % 2 else "fair"},
            )
        )
    db.save(
        Document(
            id="undated",
            name="Undated",
            parent_id="folder",
            doc_type=DocType.file,
            attributes={"weather": "fair"},
        )
    )
    return db


async def _bins(db, granularity, **extra):
    result = await dataset_query(
        DatasetQuery(
            parent_id="folder",
            limit=1,
            bins=DatasetBins(attr="date", granularity=granularity),
            **extra,
        ),
        db=db,
    )
    return {b["bin"]: b["count"] for b in result["bins"]}


@pytest.mark.asyncio
async def test_year_bins_cover_the_whole_scope_not_the_page(timeline_db):
    assert await _bins(timeline_db, "year") == {"1890": 3, "1891": 2}


@pytest.mark.asyncio
async def test_day_bins_are_one_per_distinct_day(timeline_db):
    assert await _bins(timeline_db, "day") == {
        "1890-01-05": 1,
        "1890-01-20": 1,
        "1890-03-02": 1,
        "1891-07-09": 1,
        "1891-07-10": 1,
    }


@pytest.mark.asyncio
async def test_bins_follow_the_filters(timeline_db):
    rain = [DatasetFilter(attr="weather", op="eq", value="rain")]
    assert await _bins(timeline_db, "month", filters=rain) == {"1890-01": 1, "1891-07": 1}


@pytest.mark.asyncio
async def test_no_bins_key_without_a_bins_request(timeline_db):
    result = await dataset_query(DatasetQuery(parent_id="folder"), db=timeline_db)
    assert "bins" not in result
