"""A failed row of the jobs snapshot names its exception (`_with_error_detail` kept it in the job's detail)."""
from __future__ import annotations

import json
from typing import Any


def name_the_exceptions(db: Any, rows: list[dict[str, Any]]) -> None:
    """Set `detail` on each failed row to its exception's type and text, read as two fields, never the whole detail."""
    failed_ids = [r["id"] for r in rows if r["failed_at"] is not None]
    if not failed_ids:
        return
    kept = {
        jid: json.dumps({"error_type": etype, "error": text})
        for jid, etype, text in db.execute_fetchall(
            f"SELECT id, json_extract_string(detail, '$.error_type'), json_extract_string(detail, '$.error') FROM jobs "
            f"WHERE id IN ({', '.join('?' for _ in failed_ids)})", failed_ids, committed=True)
        if etype
    }
    for r in rows:
        if r["id"] in kept:
            r["detail"] = kept[r["id"]]
