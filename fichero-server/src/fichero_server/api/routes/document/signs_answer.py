"""The answer shape of a sign action route, shared by `signs.py` and `sign_lists.py`."""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel


class ActionAnswer(BaseModel):
    ok: bool
    result: dict[str, Any]
    audit_id: Optional[str] = None
